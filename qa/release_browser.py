"""Compare the source dashboard to clean installed releases (no repository imports)."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ROUTES = {
    "/": "Executive overview",
    "/intelligence": "Cost Intelligence",
    "/suppliers": "Supplier Intelligence",
    "/recurring": "Recurring Expenses",
    "/investigations": "Investigations",
    "/recovery": "Financial Recovery",
    "/audit": "Audit Trail",
    "/reports": "Reports",
    "/datasets": "Dataset management",
    "/warehouse": "Financial warehouse",
    "/help": "Help & guidance",
    "/system": "System information",
    "/qa-missing-page": "Page not found",
}
FIXTURE = """
from decimal import Decimal
import polars as pl
from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator
from costleak.ingestion.warehouse import save
price = '900000000000000000.01'
rows = [
    dict(transaction_id=f'T{i}', invoice_id='INV-SAME', supplier_id='S', supplier_name='Synthetic',
         product_id='P', product_name='Product', category='Goods', department='Operations',
         payment_date=f'2025-01-0{i+1}', quantity=1, unit_price=price, total_amount=price,
         payment_status='Paid', payment_method='Card', currency='USD')
    for i in range(3)
]
frame = DataLoader.apply_schema(pl.DataFrame(rows))
assert DataValidator().validate(frame).is_valid
print(save(frame, {'name':'Cent precision fixture', 'rows':frame.height}))
"""


def wait_for(url):
    for _ in range(120):
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(.25)
    raise RuntimeError(f"URL did not become ready: {url}")


@contextmanager
def service(name, wheel_python, evidence, source_python=None):
    with TemporaryDirectory(prefix="costleak-release-gate-") as folder:
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("COSTLEAK_") and key != "PYTHONPATH"}
        env.update(
            COSTLEAK_WAREHOUSE=f"{folder}/warehouse", COSTLEAK_WORKFLOW_DIR=f"{folder}/workflow",
            COSTLEAK_AUDIT_DIR=f"{folder}/audit", POLARS_MAX_THREADS="4",
        )
        processes = []
        with (evidence / f"{name}-app.log").open("wb") as log:
            try:
                if wheel_python:
                    origin = "http://127.0.0.1:8000"
                    code = "from costleak.cli import main; main()"
                    exe = str(wheel_python.absolute())
                    # A disposable cwd plus -I prevents resolving source-tree modules.
                    path_check = subprocess.check_output(
                        [exe, "-I", "-c", (
                            "import costleak; from costleak.version import VERSION; "
                            "from importlib.metadata import version; from packaging.version import Version; "
                            "assert Version(VERSION) == Version(version('costleak')); "
                            "print(costleak.__file__)"
                        )],
                        cwd=folder, env=env, text=True,
                    ).strip()
                    assert Path(path_check).is_relative_to(wheel_python.parent.resolve().parent), path_check
                    subprocess.run([exe, "-I", "-c", FIXTURE], cwd=folder, env=env, check=True)
                    processes.append(subprocess.Popen(
                        [exe, "-I", "-c", code, "launch", "--no-browser", "--root", folder], cwd=folder, env=env,
                        stdout=log, stderr=log, start_new_session=True,
                    ))
                else:
                    origin = "http://127.0.0.1:5173"
                    exe = str(Path(source_python or sys.executable).absolute())
                    subprocess.run([exe, "-c", FIXTURE], cwd=ROOT, env=env, check=True)
                    processes.append(subprocess.Popen(
                        [exe, "-m", "uvicorn", "costleak.api.main:app", "--port", "8000"],
                        cwd=ROOT, env=env, stdout=log, stderr=log, start_new_session=True,
                    ))
                    processes.append(subprocess.Popen(
                        ["npm", "run", "dev", "--", "--strictPort"], cwd=ROOT / "frontend",
                        env=env, stdout=log, stderr=log, start_new_session=True,
                    ))
                wait_for(f"{origin}/api/v1/health")
                yield origin
            finally:
                for process in reversed(processes):
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGTERM)
                        try:
                            process.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid, signal.SIGKILL)
                            process.wait()


def recorded_click(page, button, target):
    with page.expect_response(lambda response: target in response.url) as response:
        button.click()
    assert response.value.ok, f"{response.value.status} {response.value.url}: {response.value.text()}"
    return response.value.json()


def workspaces(browser, origin, route_guard=None):
    page = browser.new_page(accept_downloads=True, viewport={"width": 1440, "height": 900})
    if route_guard:
        page.context.route("**/*", route_guard)
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("requestfailed", lambda request: (
        errors.append(f"{request.failure} {request.url}")
        if request.failure != "net::ERR_ABORTED" else None
    ))
    page.on("response", lambda response: (
        errors.append(f"HTTP {response.status} {response.url}") if response.status >= 400 else None
    ))
    main = page.locator("main")
    nav = page.get_by_role("navigation", name="Main navigation")

    try:
        page.goto(f"{origin}/datasets")
        demo = recorded_click(page, page.get_by_role("button", name="Run demo analysis"), "/analysis/demo")
        assert demo["is_demo"]
        expect(main.get_by_role("heading", name="Executive overview", exact=True)).to_be_visible()

        routes = {}
        for route, heading in ROUTES.items():
            if route == "/qa-missing-page":
                # Check a genuine deep link without replacing the active demo page.
                missing = browser.new_page()
                try:
                    missing.goto(f"{origin}{route}")
                    marker = missing.locator("main").get_by_role("heading", name=heading, exact=True)
                    expect(marker).to_be_visible()
                    routes[route] = marker.inner_text().strip()
                finally:
                    missing.close()
            else:
                nav.locator(f'a[href="{route}"]').click()
                marker = main.get_by_role("heading", name=heading, exact=True)
                expect(marker).to_be_visible()
                routes[route] = marker.inner_text().strip()

        # Real persistent demo workflow (the app intentionally forbids it on uploaded data).
        nav.get_by_role("link", name="Investigations", exact=True).click()
        row = main.get_by_role("row").filter(has_text="historical").filter(has_text="Pending").first
        button = row.get_by_role("button", name=re.compile("Toggle details"))
        expect(button).to_be_visible()
        label = button.get_attribute("aria-label")
        button.click()
        page.get_by_label("Reviewer").fill("Synthetic release gate")
        page.get_by_label("Reason").fill("Start synthetic review")
        started = recorded_click(page, page.get_by_role("button", name="Start review"), "/review")
        expect(page.get_by_role("button", name="Save decision")).to_be_visible()
        page.get_by_label("Reviewer").fill("Synthetic release gate")
        page.get_by_label("Reason").fill("Confirm synthetic evidence")
        page.get_by_label(re.compile("Amount")).fill("1.00")
        confirmed = recorded_click(page, page.get_by_role("button", name="Save decision"), "/review")
        nav.get_by_role("link", name="Recovery", exact=True).click()
        main.get_by_role("textbox").first.fill(label.removeprefix("Toggle details for "))
        page.get_by_role("button", name=label, exact=True).click()
        page.get_by_label("Reviewer").fill("Synthetic release gate")
        page.get_by_label("Reason").fill("Simulated receipt only")
        page.get_by_label(re.compile("Amount")).fill("0.40")
        page.get_by_label("Unique recovery reference").fill("RELEASE-GATE-RECEIPT")
        recovered = recorded_click(
            page, page.get_by_role("button", name="Record simulated recovery"), "/recovery",
        )
        assert recovered["recovered_amount"] == "0.40"
        audit = recorded_click(
            page, nav.get_by_role("link", name="Audit Trail", exact=True), "/workflow/audit",
        )
        assert audit["verified"] and "RELEASE-GATE-RECEIPT" in json.dumps(audit["items"])
        expect(main.get_by_text("Persistent demo events", exact=True)).to_be_visible()

        nav.get_by_role("link", name="Reports", exact=True).click()
        reports = {}
        for kind in ("JSON", "PDF"):
            with page.expect_download() as event:
                page.get_by_role("button", name=f"Download {kind}").click()
            download = event.value
            raw = Path(download.path()).read_bytes()
            assert raw.startswith(b"%PDF-") if kind == "PDF" else isinstance(json.loads(raw), dict)
            reports[kind] = download.suggested_filename.rsplit(".", 1)[-1]

        # Preseeded synthetic fixture; real browser requests perform all checks below.
        nav.get_by_role("link", name="Warehouse", exact=True).click()
        expect(page.get_by_role("heading", name="Unusual payments and spending forecast")).to_be_visible()
        result = recorded_click(
            page, page.get_by_role("button", name="Validate active snapshot"), "/warehouse/validation/",
        )
        assert result["integrity"] and result["row_count_matches"] and result["rows"] == 3
        intelligence = recorded_click(
            page, page.get_by_role("button", name="Run intelligence"), "/warehouse/intelligence/",
        )
        assert intelligence["sample_rows"] == 3
        kpis = recorded_click(
            page, page.get_by_role("button", name="Analyze Cent precision fixture in Overview"),
            "/warehouse/analyze/",
        )["financial_kpis"]
        assert kpis[0]["reconciled_exposure"] == "1800000000000000000.02"
        nav.get_by_role("link", name="Cost Intelligence", exact=True).click()
        card = page.get_by_role("button", name=re.compile("Duplicate payments", re.I)).filter(
            has_text="Raw historical exposure",
        )
        exact = "USD 1,800,000,000,000,000,000.02"
        expect(card.get_by_text(exact, exact=True)).to_be_visible()
        assert not errors, errors
        return {
            "routes": routes, "reports": reports, "warehouse_rows": result["rows"],
            "intelligence_rows": intelligence["sample_rows"],
            "reconciled_exposure": kpis[0]["reconciled_exposure"], "display": exact,
            "workflow": {"review": started["status"], "confirmation": confirmed["status"],
                         "simulated_recovery": recovered["recovered_amount"]},
        }
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--installed", type=Path, action="append", required=True)
    parser.add_argument("--chromium", type=Path)
    parser.add_argument("--source-python", type=Path)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    evidence = args.evidence.absolute()
    evidence.mkdir(parents=True, exist_ok=True)
    reports = {}
    with sync_playwright() as playwright:
        options = {"executable_path": str(args.chromium.absolute())} if args.chromium else {}
        browser = playwright.chromium.launch(**options)
        try:
            for name, executable in [("source", None)] + [
                (f"installed-{i}", path) for i, path in enumerate(args.installed, 1)
            ]:
                with service(name, executable, evidence, args.source_python) as origin:
                    reports[name] = workspaces(browser, origin)
        finally:
            browser.close()
            (evidence / "release-browser-parity.json").write_text(
                json.dumps(reports, indent=2) + "\n", encoding="utf-8",
            )
    assert all(value == reports["source"] for value in reports.values()), reports
    print(f"Passed: source and {len(args.installed)} clean installations; {len(ROUTES)} route checks each.")


if __name__ == "__main__":
    main()
