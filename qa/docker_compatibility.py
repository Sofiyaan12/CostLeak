"""Exercise a local Linux image using unique disposable synthetic volumes only."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import uuid

import httpx
from playwright.sync_api import sync_playwright

from compatibility import ORIGIN, API, PORT, upload
from release_browser import FIXTURE, workspaces

ROOT = Path(__file__).resolve().parents[1]
MOUNT = "/var/lib/costleak"
STORE = MOUNT + "/workspace"
BASE = "ghcr.io/sofiyaan12/costleak:1.1.0"


def docker(*args, data=None, timeout=180):
    result = subprocess.run(["docker", *args], input=data, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"Docker {args[:2]} failed: {result.stderr[-1200:]} {result.stdout[-500:]}")
    return result.stdout.strip()


def wait_ready(client, since):
    while time.monotonic() - since < 110:
        try:
            response = client.get(API + "/health", timeout=2)
            if response.is_success and response.json()["application"] == "CostLeak":
                return round(time.monotonic() - since, 3)
        except httpx.TransportError:
            pass
        time.sleep(.2)
    raise RuntimeError("Timed out waiting for loopback health check")


def inventory(container):
    return json.loads(docker("inspect", container))[0]


def check_deployment(container, client):
    spec = inventory(container)
    host = spec["HostConfig"]
    assert spec["Config"]["User"] == "10001:10001"
    assert host["ReadonlyRootfs"] and host["CapDrop"] == ["ALL"]
    assert any("no-new-privileges" in x for x in host["SecurityOpt"])
    assert host["PortBindings"] == {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8000"}]}
    for net in spec["NetworkSettings"]["Networks"].values():
        network = json.loads(docker("network", "inspect", net["NetworkID"]))[0]
        assert network["Driver"] == "bridge"
        assert network["Options"]["com.docker.network.bridge.host_binding_ipv4"] == "127.0.0.1"
    assert spec["NetworkSettings"]["Ports"]["8000/tcp"] == host["PortBindings"]["8000/tcp"]
    assert client.get(ORIGIN + "/welcome").status_code == 200
    for bad in [{"Host": "other.example"}, {"Origin": "null"}, {"Sec-Fetch-Site": "same-site"},
                {"Sec-Fetch-Site": "cross-site"}, {"Origin": "https://other.example"},
                {"Origin": "http://localhost:8000"}]:
        assert client.get(API + "/health", headers=bad).status_code == 403, bad
    local = client.get(API + "/health", headers={"Host": "localhost:8000", "Origin": "http://localhost:8000"})
    assert local.status_code == 200 and local.headers["x-frame-options"] == "DENY"
    assert local.headers["cache-control"] == "no-store"
    docker("exec", container, "python", "-c", """
import os, pathlib, socket, stat
assert os.geteuid()==10001 and os.getegid()==10001

for name in ('warehouse','workflow','audit'):
    p=pathlib.Path('/var/lib/costleak/workspace')/name
    assert stat.S_IMODE(p.stat().st_mode)==0o700 and p.stat().st_uid==10001
assert os.statvfs('/').f_flag & os.ST_RDONLY
assert not pathlib.Path('/var/run/docker.sock').exists()
""")


def counters(cid):
    raw = docker("exec", cid, "sh", "-c", "cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.peak /sys/fs/cgroup/cpu.stat")
    mem, peak, *stats = raw.splitlines()
    return int(mem), int(peak), int(dict(s.split() for s in stats)["usage_usec"])


def run(image, cpu, previous=None):
    if PORT != 8000:
        raise ValueError("Container QA needs loopback port 8000")
    with socket.socket() as s:
        if os.name == "posix":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", PORT))
        s.listen(1)
    project = "clqa" + uuid.uuid4().hex[:12]
    vol = project + "-store"
    template = (ROOT / "compose.yaml").read_text().replace("costleak-data", vol)
    assert BASE in template and vol in template
    template = template.replace("    image:", f"    platform: linux/{cpu}\n    image:")

    def compose(*args):
        return docker("compose", "-p", project, "-f", "-", *args, data=template.replace(BASE, active))

    active = previous or image
    spec = json.loads(docker("image", "inspect", image))[0]
    assert spec["Architecture"] == cpu
    metrics = {"image": spec["Id"], "bytes": spec["Size"], "target": cpu,
               "engine": docker("info", "--format", "{{.Architecture}}")}
    print(project, metrics, flush=True)
    docker("volume", "create", "--label", "costleak.qa="+project, vol)
    cid = None
    try:
        with httpx.Client(trust_env=False, timeout=100) as client:
            start = time.monotonic()
            compose("up", "-d", "--pull", "never", "--no-build")
            cid = compose("ps", "-aq", "costleak")
            metrics["baseline_cold_seconds" if previous else "cold_seconds"] = wait_ready(client, start)
            check_deployment(cid, client)
            print("Ready", metrics, flush=True)
            time.sleep(2)
            m, _, usage = counters(cid)
            t = time.monotonic()
            time.sleep(6)
            _, _, end = counters(cid)
            metrics.update(idle_mib=round(m/2**20, 2), idle_cpu_pct=round((end-usage)/1e4/(time.monotonic()-t), 3))
            # docker exec starts a separate process outside the app's private umask.
            docker("exec", cid, "python", "-c", "import os; os.umask(0o077)\n" + FIXTURE)
            outside = []
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                try:
                    def restrict(route):
                        if route.request.url.startswith(ORIGIN + "/"):
                            return route.continue_()
                        outside.append(route.request.url.split("?")[0])
                        route.abort()
                    page = browser.new_page()
                    page.route("**/*", restrict)
                    page.goto(ORIGIN + "/welcome")
                    page.locator("h1").wait_for()
                    page.close()
                    result = workspaces(browser, ORIGIN, restrict)
                    print(result, flush=True)
                finally:
                    browser.close()
            assert not outside, outside
            usage_before = counters(cid)[2]
            t = time.monotonic()
            key = upload(client, ROOT / "costleak/resources/integrated_transactions.csv")
            metrics["upload_analysis_seconds"] = round(time.monotonic()-t, 3)
            _, peak, usage_after = counters(cid)
            metrics["peak_mib"] = round(peak/2**20, 2)
            metrics["analysis_cpu_pct"] = round((usage_after-usage_before)/1e4/(time.monotonic()-t), 2)
            def checksum():
                return docker("exec", cid, "sha256sum", STORE+"/warehouse/"+key+"/data.parquet")
            digest = checksum()
            def reopened():
                assert checksum() == digest
                assert client.get(API+"/warehouse/analytics/"+key).raise_for_status().json()["rows"] == 10700
                demo = client.post(API+"/analysis/demo").raise_for_status().json()
                kpi = demo["financial_kpis"][0]
                assert [kpi[k] for k in ("total_paid_spend","raw_exposure","overlap_adjustment","reconciled_exposure")] == [
                    "450315777.26","81267087.35","10817139.04","70449948.31"]
                audit = client.get(API+"/analysis/"+demo["analysis_id"]+"/workflow/audit").raise_for_status().json()
                assert audit["verified"] and "RELEASE-GATE-RECEIPT" in json.dumps(audit)
            docker("exec", cid, "python", "-c", """
from pathlib import Path
for p in Path('/var/lib/costleak/workspace').rglob('*'):
    mode=p.stat().st_mode & 0o777
    assert not mode & 0o077,(p.name,oct(mode))
""")
            logs = compose("logs", "--no-color")
            for sensitive in [key, "Synthetic ledger", "RELEASE-GATE-RECEIPT", "70449948.31", "/api/v1/"]:
                assert sensitive not in logs
            compose("stop")
            assert not inventory(cid)["State"]["Running"]
            with socket.socket() as probe:
                probe.settimeout(2)
                assert probe.connect_ex(("127.0.0.1", PORT)) != 0
            start = time.monotonic()
            compose("start")
            metrics["baseline_warm_seconds" if previous else "warm_seconds"] = wait_ready(client, start)
            reopened()
            compose("down")
            active = image
            start = time.monotonic()
            compose("up", "-d", "--pull", "never", "--no-build")
            old = cid
            cid = compose("ps", "-aq", "costleak")
            assert cid and cid != old
            metrics["recreate_seconds"] = wait_ready(client, start)
            reopened()
            assert inventory(cid)["Image"] == spec["Id"]
            print("PASS restart, recreation, persisted audit and snapshot", metrics, flush=True)
            return metrics
    except Exception:
        if cid:
            print(compose("logs", "--tail", "20"), flush=True)
        raise
    finally:
        compose("down")
        if docker("volume","inspect","--format",'{{index .Labels "costleak.qa"}}',vol)==project:
            docker("volume","rm",vol)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("architecture",choices=["arm64","amd64"])
    parser.add_argument("--previous")
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    metrics=run(args.image,args.architecture,args.previous)
    if args.out:
        args.out.write_text(json.dumps(metrics,indent=2)+"\n")
