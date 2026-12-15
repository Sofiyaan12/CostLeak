"""Two concurrent loopback tenants, different warehouse fixtures, shared Chromium profile."""

from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import ExitStack
import os, secrets, sys, subprocess, time, socket
import polars as pl
from playwright.sync_api import sync_playwright, expect
from costleak.enterprise.workspace import account
from costleak.ingestion import warehouse
from costleak.ingestion.canonical import normalize


def stop(p):
    p.terminate()
    p.wait(timeout=12)


def check():
    with TemporaryDirectory() as tmp, ExitStack() as stack, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("QA_CHROMIUM"))
        ctx = browser.new_context()
        urls = []
        for slug in ("north", "south"):
            root = Path(tmp) / slug
            pw1 = secrets.token_hex(12)
            account(root, "admin", pw1, "admin")
            os.environ["COSTLEAK_WAREHOUSE"] = str(root / "warehouse")
            frame, _ = normalize(
                pl.DataFrame({"c": ["EUR"], "a": ["25.50"]}),
                {"total_amount": "a", "currency": "c"},
            )
            warehouse.save(frame, dict(name=slug + " fixture", rows=1))
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "costleak.enterprise.workspace",
                    root,
                    "--tenant",
                    slug,
                    "--port",
                    str(port),
                ]
            )
            stack.callback(stop, proc)
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("Service exited")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                        break
                except OSError:
                    time.sleep(0.2)
            url = f"http://{slug}.localhost:{port}"
            page = ctx.new_page()
            page.goto(url)
            page.get_by_label("Username").fill("admin")
            page.get_by_label("Password", exact=True).fill(pw1)
            page.get_by_role("button", name="Sign in").click()
            expect(page.get_by_role("button", name="Sign out")).to_be_visible()
            page.goto(url + "/system")
            expect(
                page.get_by_role("heading", name="Workspace activity")
            ).to_be_visible()
            expect(page.get_by_text(slug + " · admin", exact=False)).to_be_visible()
            urls.append((slug, url, page))
        for slug, url, page in urls:
            page.goto(url + "/warehouse")
            expect(
                page.get_by_role("button", name="Active · " + slug + " fixture")
            ).to_be_visible()
            assert page.evaluate(
                "async()=> (await (await fetch('/api/v1/warehouse')).json()).map(x=>x.name)"
            ) == [slug + " fixture"]
        browser.close()
        print("Two signed-in tenant processes returned only their own fixtures.")


if __name__ == "__main__":
    check()
