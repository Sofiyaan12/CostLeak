// CostLeak Setup uses only the Go standard library and the local Docker CLI.
package main

import (
	"context"
	"crypto/rand"
	_ "embed"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Injected by scripts/build_setup.py. No runtime configuration file is trusted.
var compose64, image, project, volume string

//go:embed index.html
var page []byte

const label = "io.costleak.workspace"

type setup struct {
	mu               sync.Mutex
	dir, cli, config string
	status           state
}
type state struct {
	Stage   string
	Message string
}

func (s *setup) set(stage, msg string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.status = state{stage, msg}
}
func command(name string, args ...string) *exec.Cmd {
	c := exec.Command(name, args...)
	quiet(c)
	return c
}
func open(url string) error {
	switch runtime.GOOS {
	case "darwin":
		return command("/usr/bin/open", url).Run()
	case "windows":
		return command("rundll32.exe", "url.dll,FileProtocolHandler", url).Run()
	default:
		return command("xdg-open", url).Run()
	}
}
func findDocker() string {
	var paths []string
	switch runtime.GOOS {
	case "darwin":
		paths = []string{"/Applications/Docker.app/Contents/Resources/bin/docker", "/opt/homebrew/bin/docker", "/usr/local/bin/docker"}
	case "windows":
		paths = []string{filepath.Join(os.Getenv("ProgramFiles"), "Docker", "Docker", "resources", "bin", "docker.exe")}
	default:
		paths = []string{"/usr/bin/docker", "/usr/local/bin/docker", "/opt/docker-desktop/bin/docker"}
	}
	for _, p := range paths {
		if info, err := os.Stat(p); err == nil && !info.IsDir() && filepath.IsAbs(p) {
			return p
		}
	}
	p, _ := exec.LookPath("docker")
	return p
}
func (s *setup) run(args ...string) (string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Minute)
	defer cancel()
	c := exec.CommandContext(ctx, s.cli, args...)
	quiet(c)
	c.Dir = s.dir
	c.Env = []string{"PATH=" + filepath.Dir(s.cli) + string(os.PathListSeparator) + os.Getenv("PATH")}
	for _, v := range os.Environ() {
		if !strings.HasPrefix(strings.ToUpper(v), "COMPOSE_") && !strings.HasPrefix(strings.ToUpper(v), "PATH=") {
			c.Env = append(c.Env, v)
		}
	}
	if args[0] == "compose" {
		c.Stdin = strings.NewReader(s.config)
	}
	out, err := c.Output()
	return strings.TrimSpace(string(out)), err
}
func local(address string) bool {
	return strings.HasPrefix(address, "unix:///") || strings.HasPrefix(address, "npipe:////./pipe/")
}
func (s *setup) engine() error {
	s.cli = findDocker()
	if s.cli == "" {
		return errors.New("Install Docker Desktop, start it, then try again.")
	}
	if address := os.Getenv("DOCKER_HOST"); address != "" && !local(address) {
		return errors.New("Choose a local Docker engine. Remote hosts are disabled.")
	}
	endpoint, err := s.run("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
	if err != nil || !local(endpoint) {
		return errors.New("Select your local Docker Desktop context and try again.")
	}
	v, err := s.run("version", "--format", "{{.Server.Os}} {{.Server.Version}}")
	if err != nil {
		return errors.New("Start Docker Desktop and wait for Engine running. Then try again.")
	}
	major, _ := strconv.Atoi(strings.Split(strings.TrimPrefix(v, "linux "), ".")[0])
	if major < 28 || !strings.HasPrefix(v, "linux ") {
		return errors.New("Use Linux containers with Docker Engine 28 or newer.")
	}
	if _, err = s.run("compose", "version"); err != nil {
		return errors.New("Install the Docker Compose plugin or update Docker Desktop.")
	}
	return nil
}
func (s *setup) install() error {
	if err := s.engine(); err != nil {
		return err
	}
	existing, err := s.run("ps", "-aq", "--filter", "label=com.docker.compose.project="+project)
	if err != nil {
		return errors.New("Could not check existing containers. Restart Docker Desktop.")
	}
	for _, id := range strings.Fields(existing) {
		owner, e := s.run("inspect", "--format", `{{index .Config.Labels "io.costleak.workspace"}}`, id)
		if e != nil || owner != volume {
			return errors.New("A different Docker project already uses this name. Nothing was replaced.")
		}
	}
	if existing == "" {
		listener, err := net.Listen("tcp4", "127.0.0.1:8000")
		if err != nil {
			return errors.New("Port 8000 is busy. Close your other local CostLeak instance or free that port, then try again.")
		}
		listener.Close()
	}
	s.set("working", "Checking the local image…")
	if _, err = s.run("image", "inspect", image); err != nil {
		s.set("working", "Downloading the verified image. Keep this window open. The first download can take several minutes.")
		if _, err = s.run("pull", image); err != nil {
			return errors.New("The CostLeak image could not be downloaded. Check your connection, disk space and release version, then try again.")
		}
	}
	s.set("working", "Checking private storage…")
	list, err := s.run("volume", "ls", "--format", "{{.Name}}")
	if err != nil {
		return errors.New("Cannot check your Docker volumes. No storage was changed.")
	}
	if strings.Contains("\n"+list+"\n", "\n"+volume+"\n") {
		owner, e := s.run("volume", "inspect", "--format", `{{index .Labels "io.costleak.workspace"}}:{{.Driver}}:{{if .Options}}1{{else}}0{{end}}`, volume)
		if e != nil || owner != volume+":local:0" {
			return errors.New("The storage name is already in use by another volume. Setup left it untouched.")
		}
	} else {
		if len(existing) > 0 {
			return errors.New("Your saved volume is missing. Check your Docker context or restore a backup before continuing.")
		}
		if _, err = s.run("volume", "create", "--label", label+"="+volume, volume); err != nil {
			return errors.New("Could not create private storage. Check Docker Desktop disk space.")
		}
	}
	s.set("working", "Starting CostLeak and checking the dashboard…")
	if _, err = s.run("compose", "-p", project, "-f", "-", "up", "--detach", "--no-build", "--pull", "never", "--wait", "--wait-timeout", "120"); err != nil {
		var exit *exec.ExitError
		if errors.As(err, &exit) && strings.Contains(string(exit.Stderr), "8000") {
			return errors.New("Port 8000 is busy. Close your other local CostLeak instance or free that port, then try again.")
		}
		return errors.New("CostLeak did not start. Check the CostLeak logs in Docker Desktop. Keep your data volume.")
	}
	cid, err := s.run("compose", "-p", project, "-f", "-", "ps", "-q", "costleak")
	if err != nil || cid == "" {
		return errors.New("Docker could not confirm the running container.")
	}
	binding, err := s.run("port", cid, "8000/tcp")
	if err != nil || binding != "127.0.0.1:8000" {
		_, _ = s.run("stop", cid)
		return errors.New("Could not confirm local-only access. Check that CostLeak is stopped in Docker Desktop.")
	}
	client := http.Client{Timeout: 5 * time.Second, Transport: &http.Transport{}, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	resp, err := client.Get("http://127.0.0.1:8000/api/v1/health")
	if err != nil {
		return errors.New("Docker started but local port 8000 is unavailable. Check your Docker network settings.")
	}
	defer resp.Body.Close()
	var h struct{ Application, Status string }
	if resp.StatusCode != 200 || json.NewDecoder(resp.Body).Decode(&h) != nil || h.Application != "CostLeak" || h.Status != "ok" {
		return errors.New("The dashboard did not respond as expected. Check the container logs.")
	}
	return nil
}
func (s *setup) handler(host, secret string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("Referrer-Policy", "no-referrer")
		w.Header().Set("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
		if r.Host != host || !strings.HasPrefix(r.URL.Path, secret) {
			http.NotFound(w, r)
			return
		}
		action := strings.TrimPrefix(r.URL.Path, secret)
		switch {
		case action == "" && r.Method == "GET":
			w.Header().Set("Content-Type", "text/html; charset=utf-8")
			w.Write(page)
		case action == "status" && r.Method == "GET":
			s.mu.Lock()
			defer s.mu.Unlock()
			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(s.status)
		case action == "install" && r.Method == "POST" && r.Header.Get("Origin") == "http://"+host && r.Header.Get("X-CostLeak-Setup") == "1":
			s.mu.Lock()
			defer s.mu.Unlock()
			if s.status.Stage == "working" || s.status.Stage == "ready" {
				http.Error(w, "Already started", 409)
				return
			}
			s.status = state{"working", "Checking Docker Desktop…"}
			go func() {
				if err := s.install(); err != nil {
					s.set("error", err.Error())
					return
				}
				s.set("ready", "Open CostLeak and bookmark the welcome page. Next time, use Start or Stop beside costleak in Docker Desktop.")
			}()
			w.WriteHeader(http.StatusAccepted)
		default:
			http.NotFound(w, r)
		}
	}
}
func main() {
	config, err := base64.StdEncoding.DecodeString(compose64)
	if err != nil || image == "" || volume == "" || project == "" || !strings.Contains(string(config), "image: "+image+"\n") {
		panic("Use the packaged installer")
	}
	dir, err := os.MkdirTemp("", "costleak-setup-")
	if err != nil {
		panic(err)
	}
	defer os.Remove(dir)
	s := setup{dir: dir, config: string(config)}
	l, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		panic(err)
	}
	buf := make([]byte, 32)
	if _, err = rand.Read(buf); err != nil {
		panic(err)
	}
	path := "/" + hex.EncodeToString(buf) + "/"
	url := "http://" + l.Addr().String() + path
	server := &http.Server{Handler: s.handler(l.Addr().String(), path), ReadHeaderTimeout: 4 * time.Second, IdleTimeout: 15 * time.Second}
	go func() { _ = server.Serve(l) }()
	if os.Getenv("COSTLEAK_SETUP_TEST") == "1" {
		fmt.Println(url)
	} else if err = open(url); err != nil {
		fmt.Println("Open", url)
	}
	for start := time.Now(); ; {
		time.Sleep(time.Second)
		s.mu.Lock()
		stage := s.status.Stage
		s.mu.Unlock()
		if stage == "ready" {
			time.Sleep(10 * time.Second)
			break
		}
		if stage != "working" && time.Since(start) > 15*time.Minute {
			break
		}
	}
	server.Close()
}
