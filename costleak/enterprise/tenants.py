"""Trusted operator launcher for separate loopback tenant processes and encrypted Mac volumes."""
import argparse, os, re, sys, subprocess, tempfile
from pathlib import Path
from contextlib import contextmanager

from costleak.enterprise.private_storage import private_directory, private_umask


def tenant_path(base, slug):
    if not re.fullmatch("[a-z][a-z0-9-]{0,30}", slug):
        raise ValueError("Use a short lowercase tenant name")
    base = private_directory(base)
    path = base / slug
    if path.is_symlink() or path.is_junction():
        raise ValueError("Tenant path must be a directory")
    return path


@contextmanager
def volume(path):
    if sys.platform != "darwin":
        raise RuntimeError("Encrypted disk image support requires macOS")
    image = path.with_suffix(".sparsebundle")
    if image.is_symlink():
        raise ValueError("Invalid disk image")
    tool = "/usr/bin/hdiutil"
    if not image.exists():
        print(
            "Create an encrypted disk password. Keep it separately from the app password.",
            flush=True,
        )
        subprocess.run(
            [
                tool,
                "create",
                "-size",
                "16g",
                "-type",
                "SPARSEBUNDLE",
                "-fs",
                "APFS",
                "-volname",
                "CostLeak",
                "-encryption",
                "AES-256",
                image,
            ],
            check=True,
        )
    mount = Path(tempfile.mkdtemp(prefix="cl-volume-"))
    subprocess.run(
        [tool, "attach", "-owners", "on", "-nobrowse", "-mountpoint", mount, image],
        check=True,
    )
    try:
        if not os.path.ismount(mount):
            raise RuntimeError("Encrypted volume not mounted")
        yield mount / "private"
    finally:
        subprocess.run([tool, "detach", mount], check=True)
        if mount.exists():
            mount.rmdir()


def start(root, slug, port):
    if not (root / "accounts.db").exists():
        subprocess.run(
            [
                sys.executable,
                "-m",
                "costleak.enterprise.workspace",
                root,
                "--user",
                "admin",
                "--role",
                "admin",
            ],
            check=True,
        )
    print(
        f"Open http://{slug}.localhost:{port} in Chrome and sign in as admin",
        flush=True,
    )
    tmp = root / "temp"
    tmp.mkdir(mode=0o700, exist_ok=True)
    child = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "costleak.enterprise.workspace",
            root,
            "--tenant",
            slug,
            "--port",
            str(port),
        ],
        env=dict(os.environ, TMPDIR=str(tmp), TEMP=str(tmp), TMP=str(tmp)),
        start_new_session=os.name == "posix",
    )
    try:
        if child.wait():
            raise RuntimeError("Workspace failed")
    except KeyboardInterrupt:
        child.terminate()
        child.wait()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tenant")
    p.add_argument("--base", type=Path, default=Path.home() / ".costleak-tenants")
    p.add_argument("--encrypted", action="store_true")
    p.add_argument("--port", type=int, default=8282)
    a = p.parse_args()
    private_umask()
    path = tenant_path(a.base, a.tenant)
    if a.encrypted:
        if path.exists():
            p.error("Use a new tenant for encryption. Existing files are not migrated.")
        with volume(path) as root:
            start(root, a.tenant, a.port)
    else:
        if path.with_suffix(".sparsebundle").exists():
            p.error("Use --encrypted for this tenant")
        start(path, a.tenant, a.port)
