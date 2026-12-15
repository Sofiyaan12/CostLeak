"""Offline recovery drill. All resources are generated specifically for this run."""
import subprocess
import sys
import time
import uuid

from docker_compatibility import docker, MOUNT, STORE

image, cpu = sys.argv[1:]
project = "clqa" + uuid.uuid4().hex
volumes = []
containers = []
probe = """
import json, socket, urllib.request
assert not open("/proc/net/route").read().splitlines()[1:]
for target in [("192.0.2.1",443),("2001:db8::1",443)]:
    with socket.socket(socket.AF_INET6 if ":" in target[0] else socket.AF_INET,socket.SOCK_DGRAM) as sock:
        assert sock.connect_ex(target) != 0
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def read(path, data=None):
    return opener.open('http://127.0.0.1:8000'+path, data, timeout=60).read()
assert b'html' in read('/welcome').lower()
result=json.loads(read('/api/v1/analysis/demo', b''))
assert result['financial_kpis'][0]['reconciled_exposure']=='70449948.31'
assert json.loads(read("/api/v1/analysis/"+result["analysis_id"]+"/workflow/audit"))["verified"]
"""


def launch(vol, *cmd, detached=False, root=False, readonly=False, entry=None, data=None):
    args = ["docker","run","--pull","never","--platform","linux/"+cpu,"--network","none",
            "--cap-drop","ALL","--security-opt","no-new-privileges","--read-only",
            "--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=384m,mode=1777",
            "--mount",f"type=volume,src={vol},dst={MOUNT}"+(",readonly" if readonly else "")]
    args += ["-d"] if detached else ["--rm"]
    if entry:
        args += ["--entrypoint",entry]
    if root:
        args += ["--user","0"]
    if data:
        args += ["-i"]
    return subprocess.run([*args,image,*cmd],input=data,capture_output=True,timeout=120)


def start(vol):
    result = launch(vol,detached=True)
    result.check_returncode()
    cid = result.stdout.decode().strip()
    containers.append(cid)
    for _ in range(60):
        try:
            docker("exec",cid,"python","health.py")
            break
        except RuntimeError:
            if docker("inspect","--format","{{.State.Running}}",cid) != "true":
                raise RuntimeError(docker("logs",cid))
            time.sleep(1)
    docker("exec",cid,"python","-c",probe)
    return cid


def refuse(reason, root=False):
    r = launch(source,root=root)
    assert r.returncode and reason in r.stderr, r.stderr[-400:]


try:
    for suffix in ("source","restore"):
        volumes.append(docker("volume","create","--label","costleak.qa="+project,project+suffix))
    source, dest = volumes
    cid = start(source)
    refuse(b"BlockingIOError")
    refuse(b"unprivileged",True)
    docker("exec",cid,"sh","-ec",f"umask 077; echo synthetic > {STORE}/marker")
    docker("stop",cid)
    def snapshot(vol):
        return launch(vol,"-ec","cd "+STORE+" && find . -type f -exec sha256sum {} + | sort",
                      entry="sh",readonly=True)
    before = snapshot(source)
    before.check_returncode()
    assert b"demo.sqlite3" in before.stdout
    archive = launch(source,"-C",MOUNT,"-czf","-","workspace",entry="tar",readonly=True)
    archive.check_returncode()
    launch(dest,"-C",MOUNT,"--no-same-owner","-xzf","-",entry="tar",data=archive.stdout).check_returncode()
    after = snapshot(dest)
    after.check_returncode()
    assert before.stdout == after.stdout
    restored = start(dest)
    docker("exec",restored,"python","-c",
           f"import sqlite3; assert sqlite3.connect('file:{STORE}/workflow/demo.sqlite3?mode=ro',uri=True).execute('pragma integrity_check').fetchone()==('ok',)")
    assert docker("exec",restored,"cat",STORE+"/marker") == "synthetic"
    for command, reason in [("chmod 644 marker",b"permissions"),
                            ("chmod 600 marker && ln -s marker link",b"Workspace")]:
        launch(source,"-ec","cd "+STORE+" && "+command,entry="sh").check_returncode()
        refuse(reason)
    print("PASS disconnected demo, restore, lock, non-root, permissions and link refusal")
finally:
    for cid in containers:
        docker("rm","-f",cid)
    for vol in volumes:
        if docker("volume","inspect","--format",'{{index .Labels "costleak.qa"}}',vol)==project:
            docker("volume","rm",vol)
