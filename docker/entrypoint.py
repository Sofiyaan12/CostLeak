"""Single-process container entry point. Never invoked by the native CLI."""
import os
from pathlib import Path
import stat

from costleak.enterprise.local_welcome import configure_app
from costleak.enterprise.private_storage import exclusive_lock, private_directory, private_umask


def check_tree(root):
    for path in root.iterdir():
        info = path.lstat()
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("Workspace entry has unsafe ownership or permissions")
        if stat.S_ISDIR(info.st_mode):
            check_tree(path)
        elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Workspace links and special files are unsupported")


def main():
    import uvicorn
    if os.geteuid() != 10001 or os.getegid() != 10001:
        raise SystemExit("Run as the image's unprivileged user")
    private_umask()
    volume = Path("/var/lib/costleak")
    if not any(line.split()[4] == str(volume) for line in Path("/proc/self/mountinfo").read_text().splitlines()):
        raise SystemExit("Mount a dedicated CostLeak data volume before starting")
    root = private_directory(volume / "workspace", create=False)
    check_tree(root)
    with exclusive_lock(root / "workspace.lock"):
        app = configure_app(root, 8000, desktop=True)
        print("Open http://127.0.0.1:8000/welcome")
        uvicorn.run(app, host="0.0.0.0", port=8000, proxy_headers=False,
                    access_log=False, server_header=False, workers=1)


if __name__ == "__main__":
    main()
