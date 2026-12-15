# Docker maintenance and validation

## Deployment contract

The [setup app](../docker/setup/main.go) embeds the [Compose file](../compose.yaml), selects a local Linux daemon and uses a pinned GHCR index in official builds. It uses a temporary loopback page with a random secret and origin checks. There is no privileged installer service. Use Docker Engine 28+ to avoid the [older loopback publication issue](https://docs.docker.com/engine/network/port-publishing/). Keep standard bridge isolation and host firewall rules. Direct routing, a shared daemon and forwarded ports are outside this single-user deployment model.

The dedicated external local volume is costleak-data, labeled io.costleak.workspace=costleak-data. Rootless application UID and GID 10001 own workspace/ with mode 0700. Empty volume initialization uses Docker copy-up. Avoid bind mounts, nocopy, custom drivers, additional replicas or running a second writer. Temporary storage is volatile. A private umask and an exclusive lock protect persistent files. The container runs one server with a read-only root, dropped capabilities and a private temporary filesystem. It binds the container interface so the engine can forward the host loopback port.

### Free Linux Engine alternative

After publication, download compose.yaml from the matching release source. On a **fresh** installation check for name collisions before creating storage. If the volume already exists, check its owner and labels and omit creation. Use a trusted local engine with the Compose plugin.

```sh
docker volume create --label io.costleak.workspace=costleak-data costleak-data
docker compose up -d --wait
docker compose stop
docker compose start
```

For an offline restart use start. The manual Compose file uses a version tag. To pin it, substitute the verified release index reference ghcr.io/sofiyaan12/costleak@sha256:… in the image field. The desktop app handles this automatically.

### Local backup without Desktop sign-in

Use a POSIX shell with the cached matching container. For PowerShell use the Desktop procedure or a binary-safe Linux shell. Stop the app and all writers first. Use trusted, private storage. Keep the named volume even after a successful backup.

```sh
set -eu
umask 077
image=$(docker inspect --format '{{.Image}}' costleak-costleak-1)
docker stop costleak-costleak-1
docker volume inspect costleak-data >/dev/null
archive="costleak-$(date +%Y%m%d-%H%M%S).tar.gz"
set -C
docker run --pull never --network none --rm --read-only --cap-drop ALL --mount type=volume,src=costleak-data,dst=/var/lib/costleak,readonly --entrypoint tar "$image" -C /var/lib/costleak -czf - workspace > "$archive"
tar -tzf "$archive" >/dev/null
shasum -a 256 "$archive" > "$archive.sha256"
```

For a recovery drill use a **fresh, separate local engine** with the same trusted image cached. Copy the archive and checksum securely. Set archive to the filename and image to the local matching image ID. Only use your own verified backups. Never extract arbitrary archives. The following deliberately refuses an existing destination. Run Setup after restoring to recreate the service. Verify totals, audit and Warehouse records before switching computers.

```sh
set -eu
shasum -a 256 -c "$archive.sha256"
names=$(docker volume ls --format '{{.Name}}')
if printf '%s\n' "$names" | grep -Fxq costleak-data; then exit 1; fi
docker volume create --label io.costleak.workspace=costleak-data costleak-data
docker run --pull never --network none --rm -i --read-only --cap-drop ALL --mount type=volume,src=costleak-data,dst=/var/lib/costleak --entrypoint tar "$image" -C /var/lib/costleak --no-same-owner -xzf - < "$archive"
```

## Local checks

Use Python 3.12 with httpx and Playwright Chromium plus Go 1.24 or newer. Use a disposable local Docker context with port 8000 free. On macOS the installer discovers the bundled CLI. For development shells add /Applications/Docker.app/Contents/Resources/bin to PATH if needed.

```sh
set -eu
cpu=arm64   # use amd64 on x86-64
image=costleak-qa:dev-$cpu
docker compose config -q
docker buildx build --load --platform "linux/$cpu" -t "$image" .
python qa/docker_compatibility.py "$image" "$cpu"
python qa/docker_offline.py "$image" "$cpu"
(cd docker/setup && go test ./... && go vet ./...)
python qa/setup_browser.py
```

Pass --previous with a trusted local prior image to test upgrade behavior. QA creates random temporary project and volume names. The browser test uses a QA installer compiled for the local Mac or Linux host with a cached QA tag. The Windows CI job checks Go logic and packaging. Test native Desktop on each supported host before distribution, including opening the downloaded app, Play/Stop, blocked ports, signed download policy, restore and an offline computer reboot.

## Distribution gate

The compatibility workflow uses standard public runners. Confirm free eligibility and artifact quotas before enabling workflows. Private repositories are excluded. The separate manual workflow validates by default. Before any future approval, configure required reviewers on the registry-release environment and protect release tags. Only explicit publish-v1.1.0 authorization on tag v1.1.0 in the upstream public repository stages tested images, pushes versioned platform tags and assembles their index. No latest alias or GitHub release is created. The workflow builds six installers from that index digest and generates checksums. Restrict package writes and verify the digest, package visibility, anonymous fresh pulls and installer checksums before separately approving public downloads. Never distribute QA builds. Signing and notarization require separate planning.
