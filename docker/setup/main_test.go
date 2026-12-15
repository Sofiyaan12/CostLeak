package main

import (
	"net/http/httptest"
	"testing"
)

func TestLocal(t *testing.T) {
	for address, want := range map[string]bool{"unix:///run/docker.sock": true, "npipe:////./pipe/docker_engine": true, "tcp://remote": false, "ssh://remote": false, "": false} {
		if local(address) != want {
			t.Fatal(address)
		}
	}
}
func TestSetup(t *testing.T) {
	s := setup{status: state{Stage: "working"}}
	host := "127.0.0.1:9876"
	handler := s.handler(host, "/secret/")
	for _, tc := range []struct {
		host, path, origin, header string
		code                       int
	}{
		{host, "/secret/install", "http://" + host, "1", 409},
		{"foreign", "/secret/install", "http://" + host, "1", 404},
		{host, "/secret/install", "http://foreign", "1", 404},
		{host, "/secret/install", "http://" + host, "", 404},
		{host, "/install", "http://" + host, "1", 404},
	} {
		r := httptest.NewRequest("POST", "http://"+tc.host+tc.path, nil)
		r.Header.Set("Origin", tc.origin)
		r.Header.Set("X-CostLeak-Setup", tc.header)
		w := httptest.NewRecorder()
		handler(w, r)
		if w.Code != tc.code {
			t.Fatal(tc, w.Code)
		}
	}
}
