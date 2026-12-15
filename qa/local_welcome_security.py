"""Local launcher security regression checks."""
import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx


def check(python, default_root=False):
    python = str(Path(python).absolute())

    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        home.mkdir(mode=0o700)
        root = home / ".costleak" if default_root else Path(tmp) / "workspace"
        if not default_root:
            root.mkdir(mode=0o700)

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        origin = f"http://127.0.0.1:{port}"

        env = {
            key: value for key, value in os.environ.items()
            if not key.startswith("COSTLEAK_")
        }
        env["HOME"] = env["USERPROFILE"] = str(home)
        for key in (
            "COSTLEAK_ADMIN_TOKEN",
            "COSTLEAK_READER_TOKEN",
            "PYTHONPATH",
        ):
            env.pop(key, None)

        process = subprocess.Popen(
            [
                python, "-m",
                "costleak.cli", "launch",
                *([] if default_root else ["--root", str(root)]),
                "--port", str(port),
                "--no-browser",
            ],
            env=env,
            cwd=Path(__file__).resolve().parents[1]
            if python == str(Path(sys.executable).absolute())
            else Path(tmp),
        )

        try:
            with httpx.Client(
                timeout=5, trust_env=False
            ) as client:
                for _ in range(120):
                    if process.poll() is not None:
                        raise RuntimeError("Launcher exited early")
                    try:
                        response = client.get(origin + "/welcome")
                        if response.status_code == 200:
                            break
                    except httpx.RequestError:
                        pass
                    time.sleep(0.25)
                else:
                    raise RuntimeError("Launcher startup timed out")

                cases = [
                    ("Normal access", {}, 200),
                    ("Invalid host",
                     {"Host": "example.com"}, 403),
                    ("Foreign origin",
                     {"Origin": "https://example.com"}, 403),
                    ("Null origin",
                     {"Origin": "null"}, 403),
                    ("Cross-site request",
                     {"Sec-Fetch-Site": "cross-site"}, 403),
                    ("Same-site foreign request",
                     {"Sec-Fetch-Site": "same-site"}, 403),
                    ("Same-origin request",
                     {"Origin": origin,
                      "Sec-Fetch-Site": "same-origin"}, 200),
                ]

                for name, headers, expected in cases:
                    response = client.get(
                        origin + "/welcome", headers=headers
                    )
                    assert response.status_code == expected, (
                        name, response.status_code, expected
                    )
                    if expected == 200:
                        assert response.headers.get(
                            "Cache-Control"
                        ) == "no-store"
                        assert response.headers.get(
                            "X-Frame-Options"
                        ) == "DENY"
                    print(f"PASS: {name}")

                print("PASS: Security response headers")

                for directory in (
                    root,
                    root / "warehouse",
                    root / "workflow",
                    root / "audit",
                ):
                    assert directory.is_dir(), directory
                    assert not directory.is_symlink(), directory
                    if os.name == "nt":
                        import win32security as sec
                        sd = sec.GetNamedSecurityInfo(
                            str(directory), sec.SE_FILE_OBJECT, sec.DACL_SECURITY_INFORMATION
                        )
                        assert sd.GetSecurityDescriptorControl()[0] & sec.SE_DACL_PROTECTED
                        assert sd.GetSecurityDescriptorDacl() is not None
                    else:
                        assert directory.stat().st_mode & 0o777 == 0o700, directory

                if not default_root:
                    assert not (home / ".costleak").exists()

                print("PASS: Private workspace directories")
                print("PASS: Workspace selection")
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--installed", nargs="*", default=[]
    )
    args = parser.parse_args()

    for executable in [sys.executable, *args.installed]:
        print(f"Testing: {executable}", flush=True)
        print("Explicit workspace:", flush=True)
        check(executable)
        print("Default workspace:", flush=True)
        check(executable, default_root=True)

    print("Local welcome security checks passed.")
