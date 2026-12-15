"""Loopback account portal. Each account has a separate process and browser origin."""
import argparse
import atexit
import hashlib
import html
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time
import webbrowser

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool
from costleak.enterprise.workspace import FORM, account, login


def create_portal(base, port=8000):
    base = Path(base).resolve()
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    if base.stat().st_mode & 0o077:
        raise ValueError('Account directory must be private')
    origin = f'http://127.0.0.1:{port}'
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    workers = {}
    lock = threading.Lock()

    def stop():
        for proc, _ in workers.values():
            if proc.poll() is None:
                proc.terminate()
        for proc, _ in workers.values():
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    atexit.register(stop)

    def page(signup=False, message=''):
        text = FORM.replace('Access your private local workspace. On first use, create your administrator password in the terminal launcher.', 'Your account and financial data remain on this computer.')
        text = text.replace('action="/workspace/login"', 'action="/signup"' if signup else 'action="/login"')
        if signup:
            text = text.replace('<h2>Sign in</h2>', '<h2>Create account</h2>').replace('autocomplete=current-password','autocomplete=new-password').replace('<button>Sign in</button>', '<label for=confirm>Confirm password</label><input id=confirm name=confirm type=password required autocomplete=new-password><button>Create account</button>')
        link = '<p><a href="/login">Already registered? Log in</a></p>' if signup else '<p><a href="/signup">New here? Create account</a></p>'
        return text.replace('</form></aside>', '</form>'+link+'<p role=alert>'+html.escape(message)+'</p></aside>')

    def start(root, slug):
        with lock:
            old = workers.get(slug)
            if old and old[0].poll() is None:
                return old[1]
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                worker_port = sock.getsockname()[1]
            tmp = root / 'temp'
            tmp.mkdir(mode=0o700, exist_ok=True)
            proc = subprocess.Popen([sys.executable, '-m', 'costleak.enterprise.workspace', str(root), '--tenant', slug, '--port', str(worker_port)], env=dict(os.environ, TMPDIR=str(tmp), COSTLEAK_ACCOUNT_PORTAL=origin))
            workers[slug] = proc, worker_port
            for _ in range(150):
                if proc.poll() is not None:
                    break
                try:
                    with socket.create_connection(('127.0.0.1', worker_port), timeout=.2):
                        return worker_port
                except OSError:
                    time.sleep(.1)
            proc.terminate() if proc.poll() is None else None
            raise RuntimeError('Workspace startup failed')

    @app.middleware('http')
    async def protect(request, call_next):
        if request.headers.get('host') != f'127.0.0.1:{port}' or (request.method == 'POST' and request.headers.get('origin') != origin):
            return HTMLResponse('Invalid local origin', 403)
        response = await call_next(request)
        response.headers.update({'Cache-Control':'no-store','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'})
        return response

    @app.get('/')
    @app.get('/login')
    async def login_page():
        return HTMLResponse(page())

    @app.get('/signup')
    async def signup_page():
        return HTMLResponse(page(True))

    @app.post('/signup')
    @app.post('/login')
    async def submit(request: Request):
        signup = request.url.path == '/signup'
        form = await request.form()
        name = str(form.get('user','')).lower()
        password = str(form.get('password',''))
        if not re.fullmatch('[a-z0-9_-]{1,48}',name) or not 14 <= len(password) <= 256:
            return HTMLResponse(page(signup,'Use a username and a password of 14–256 characters.'),400)
        slug = 'u'+hashlib.sha256(name.encode()).hexdigest()[:28]
        root = base / slug
        if signup:
            if password != form.get('confirm'):
                return HTMLResponse(page(True,'Passwords do not match.'),400)
            try:
                root.mkdir(mode=0o700)
            except FileExistsError:
                return HTMLResponse(page(True,'Account unavailable. Choose another username or log in.'),409)
            await run_in_threadpool(account,root,name,password,'admin')
            return RedirectResponse('/login',303)
        if not (root / 'accounts.db').is_file():
            return HTMLResponse(page(False,'Sign-in failed.'),401)
        token = await run_in_threadpool(login,root,name,password)
        if not token:
            return HTMLResponse(page(False,'Sign-in failed.'),401)
        worker_port = await run_in_threadpool(start,root,slug)
        target = f'http://{slug}.localhost:{worker_port}/workspace/exchange'
        return HTMLResponse(f'<html><form method="post" action="{target}"><input type="hidden" name="token" value="{html.escape(token,quote=True)}"><button>Open private workspace</button></form><script>document.forms[0].submit()</script></html>')
    return app


def launch(no_browser=False, port=8000):
    import uvicorn
    os.umask(0o077)
    app = create_portal(Path.home()/'.costleak-accounts',port)
    server = uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,proxy_headers=False,access_log=False))
    if not no_browser:
        def open_browser():
            for _ in range(200):
                if server.started:
                    webbrowser.open(f'http://127.0.0.1:{port}/login')
                    return
                time.sleep(.1)
        threading.Thread(target=open_browser,daemon=True).start()
    server.run()
