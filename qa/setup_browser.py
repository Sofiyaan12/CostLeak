"""Run the host-native QA installer twice against a cached local QA image."""
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import uuid
import zipfile

from docker_compatibility import ROOT, docker, sync_playwright, STORE

project = "clqa"+uuid.uuid4().hex[:16]
volume = project+"-data"
cpu = "arm64" if platform.machine().lower() in ("arm64","aarch64") else "amd64"
docker("image","inspect","costleak-qa:dev-"+cpu)


def container():
    return docker("ps","-aq","--filter","label=com.docker.compose.project="+project)


def install(browser, exe, busy=False):
    app = subprocess.Popen([exe],env=dict(os.environ,COSTLEAK_SETUP_TEST="1"),
                           stdout=subprocess.PIPE,text=True)
    page = browser.new_page()
    try:
        url = app.stdout.readline().strip()
        assert url.startswith("http://127.0.0.1:")
        page.goto(url)
        assert page.request.post(url+"install").status == 404
        page.locator("button").click()
        page.wait_for_function("()=>!document.querySelector('a').hidden || document.querySelector('h1').textContent.includes('attention')",timeout=160000)
        if busy:
            assert "Port 8000 is busy" in page.locator("p").inner_text()
            assert not container()
            return
        assert page.locator("a").is_visible(), page.locator("p").inner_text()
        page.locator("a").click()
        page.wait_for_url("http://127.0.0.1:8000/welcome")
        assert page.locator("body").inner_text() != "Invalid local origin"
        page.locator("h1").wait_for()
    finally:
        page.close()
        app.terminate()
        app.wait(timeout=10)


with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    subprocess.run([sys.executable,ROOT/"scripts/build_setup.py","--qa",project,"--out",tmp,
                    "--system",sys.platform,"--arch",cpu],check=True)
    with zipfile.ZipFile(next(Path(tmp).glob("*.zip"))) as z:
        z.extractall(tmp)
    exe = next(Path(tmp).rglob("CostLeak Setup"))
    exe.chmod(0o755)
    browser = pw.chromium.launch()
    try:
        with socket.socket() as busy:
            busy.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            busy.bind(("127.0.0.1",8000))
            busy.listen()
            install(browser,exe,busy=True)
        install(browser,exe)
        first = container()
        docker("exec",first,"sh","-ec","umask 077; echo saved > "+STORE+"/marker")
        docker("stop",first)
        docker("rm",first)
        install(browser,exe)
        assert container()!=first and docker("exec",container(),"cat",STORE+"/marker")=="saved"
        print("PASS installer, welcome and persistent reinstall")
    finally:
        browser.close()
        if container():
            docker("rm","-f",container())
        if project+"_default" in docker("network","ls","--format","{{.Name}}").splitlines():
            docker("network","rm",project+"_default")
        if volume in docker("volume","ls","--format","{{.Name}}").splitlines():
            if docker("volume","inspect","--format",'{{index .Labels "io.costleak.workspace"}}',volume)==volume:
                docker("volume","rm",volume)
