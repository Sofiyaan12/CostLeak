"""Browser check for the opt-in local workspace using disposable credentials and storage."""

import os, secrets, socket, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def check():
    from costleak.enterprise.workspace import account

    with tempfile.TemporaryDirectory() as folder, sync_playwright() as engine:
        root = Path(folder)
        pw = secrets.token_hex(16)
        account(root, "demo", pw, "admin")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "costleak.enterprise.workspace",
                folder,
                "--port",
                str(port),
            ]
        )
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Service exited")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        break
                except OSError:
                    time.sleep(0.2)
            browser = engine.chromium.launch(
                executable_path=os.environ.get("QA_CHROMIUM")
            )
            page = browser.new_page()
            page.goto(url)
            expect(page.get_by_role("button", name="Sign in")).to_be_visible()
            page.get_by_label("Username").fill("demo")
            page.get_by_label("Password", exact=True).fill(pw)
            page.get_by_role("button", name="Sign in").click()
            expect(page.get_by_role("button", name="Sign out")).to_be_visible()
            page.goto(url + "/help")
            expect(page.get_by_role("heading", name="Help & guidance")).to_be_visible()
            assert page.request.get(url + "/workspace/me").json()["role"] == "admin"
            page.get_by_role("button", name="Sign out").click()
            expect(page.get_by_role("button", name="Sign in")).to_be_visible()
            assert page.request.get(url + "/api/v1/warehouse").status == 401
            browser.close()
            print(
                "Workspace sign-in, Help, logout and post-logout access checks passed"
            )
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    check()
