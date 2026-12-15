"""Drive an installed CostLeak wheel only, in a disposable Unicode user profile."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
from tempfile import TemporaryDirectory
import time

import httpx
from playwright.sync_api import expect, sync_playwright
from release_browser import FIXTURE, workspaces

# Both origins are accepted by the workflow write guard. Never use a live server.
PORT = int(os.environ.get("COSTLEAK_QA_PORT", "8000"))
if PORT not in (8000, 5173):
    raise ValueError("Choose a supported workflow port")
ORIGIN = f"http://127.0.0.1:{PORT}"
API = ORIGIN + "/api/v1"


def stop(process):
    if os.name == "nt":
        # Windows venv launchers may have a child interpreter. Target this group only.
        try:
            process.send_signal(signal.CTRL_BREAK_EVENT)
            process.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            if process.poll() is None:
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=True)
    else:
        process.terminate()
    process.wait(timeout=15)
    with socket.socket() as sock:
        assert sock.connect_ex(("127.0.0.1", PORT)) != 0, "server still listening"


@contextmanager
def launch(command, home, env):
    with socket.socket() as sock:
        if os.name == "posix":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", PORT))
        sock.listen(1)
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    with httpx.Client(trust_env=False, timeout=45) as client:
        proc = subprocess.Popen(command + ["launch", "--no-browser", "--port", str(PORT)], cwd=home, env=env,
                                creationflags=flags)
        try:
            for _ in range(180):
                if proc.poll() is not None:
                    raise RuntimeError(f"CostLeak exited during startup: {proc.returncode}")
                try:
                    if client.get(API + "/health", timeout=1).is_success:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(.25)
            else:
                raise TimeoutError("CostLeak never became ready")
            yield client
            assert proc.poll() is None
        finally:
            if proc.poll() is None:
                stop(proc)


def upload(client, source):
    files = {"file": ("Synthetic ledger.csv", source.read_bytes(), "text/csv")}

    def post(action, **fields):
        response = client.post(API + "/analysis/import/" + action, files=files, data=fields)
        return response.raise_for_status().json()

    mapping = json.dumps(post("preview")["suggested"])
    assert post("validate", mapping=mapping)["count"] == 10700
    key = post("profile", mapping=mapping, persist="true")["warehouse_id"]
    result = post("analyze", mapping=mapping)
    assert result["transactions"] == 10700 and result["findings"] == 310
    assert result["evidence_verified"] and not result["is_demo"]
    assert result["financial_kpis"][0]["reconciled_exposure"] == "70449948.31"
    return key


def run(python, home):
    root = home / ".costleak"
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("COSTLEAK_") and k not in ("PYTHONPATH", "PYTHONHOME")}
    env.update(HOME=str(home), USERPROFILE=str(home), POLARS_MAX_THREADS="4")
    python = python.absolute()
    cli = python.with_name("costleak.exe" if os.name == "nt" else "costleak")
    module = [str(python), "-I", "-m", "costleak.cli"]
    for cmd in ([str(cli)], module):
        assert subprocess.check_output(cmd + ["--version"], env=env, cwd=home).strip() == b"1.0.1"
    code = (
        "import costleak,sys; from pathlib import Path; "
        "from importlib.metadata import version; "
        "assert version('costleak')=='1.0.1'; "
        "base=Path(costleak.__file__).resolve().parent; "
        "assert base.is_relative_to(Path(sys.prefix).resolve()); "
        "print(base/'resources'/'integrated_transactions.csv')"
    )
    source = Path(subprocess.check_output(
        [python, "-I", "-X", "utf8", "-c", code], cwd=home, env=env, encoding="utf-8"
    ).strip())
    assert not root.exists()
    with launch([str(cli)], home, env) as client:
        assert client.get(ORIGIN + "/welcome").status_code == 200
        subprocess.run([python, "-I", "-c", FIXTURE], env=env, cwd=home, check=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page()
                page.goto(ORIGIN + "/welcome")
                expect(page.locator("h1")).to_contain_text("Understand spending")
                page.close()
                print(json.dumps(workspaces(browser, ORIGIN), indent=2))
            finally:
                browser.close()
        key = upload(client, source)
    db = root / "workflow" / "demo.sqlite3"
    assert db.stat().st_size and (root / "warehouse" / key / "data.parquet").is_file()
    with launch(module, home, env) as client:
        items = client.get(API + "/warehouse").raise_for_status().json()
        assert any(i["id"] == key and i["rows"] == 10700 for i in items)
        assert client.get(API + "/warehouse/analytics/" + key).raise_for_status().json()["rows"] == 10700
        demo = client.post(API + "/analysis/demo").raise_for_status().json()
        audit = client.get(API + "/analysis/" + demo["analysis_id"] + "/workflow/audit").raise_for_status().json()
        assert audit["verified"] and "RELEASE-GATE-RECEIPT" in json.dumps(audit)
    # Renaming immediately after shutdown also checks for outstanding Windows handles.
    root.rename(home / "closed")
    print("PASS: installed wheel, launch, upload, verified recovery, exports, restart and shutdown")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("python", type=Path, help="Python executable in the wheel venv")
    with TemporaryDirectory(prefix="CostLeak QA é 会社 ") as folder:
        run(parser.parse_args().python, Path(folder))
