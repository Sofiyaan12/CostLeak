"""Local, one process and private directory per workspace. No network deployment."""

import sys
import argparse, getpass, hashlib, hmac, os, re, secrets, sqlite3, time
from contextlib import contextmanager
from pathlib import Path
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool


@contextmanager
def database(root):
    db = sqlite3.connect(root / "accounts.db", timeout=8)
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,salt BLOB,verifier BLOB,role TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS sessions(digest BLOB PRIMARY KEY,name TEXT,expires INTEGER)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS events(at INTEGER,name TEXT,action TEXT,status INTEGER)"
            )
            yield db
    finally:
        db.close()


def password_hash(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=2, maxmem=64 * 1024**2
    )


def account(root, name, password, role):
    if not re.fullmatch("[A-Za-z0-9_-]{1,48}", name) or role not in (
        "admin",
        "reader",
        "disabled",
    ):
        raise ValueError("Invalid account or role")
    if role != "disabled" and not 14 <= len(password) <= 256:
        raise ValueError("Use 14–256 characters")
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    salt = secrets.token_bytes(16)
    with database(root) as db:
        db.execute(
            "INSERT OR REPLACE INTO users VALUES(?,?,?,?)",
            (name, salt, password_hash(password, salt), role),
        )
        db.execute("DELETE FROM sessions WHERE name=?", (name,))
        db.execute(
            "INSERT INTO events VALUES(?,?,?,200)", (int(time.time()), name, role)
        )


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def login(root, name, password):
    now = int(time.time())
    with database(root) as db:
        db.execute("BEGIN IMMEDIATE")
        if (
            db.execute(
                "select count(*) from events where action='login' and status=401 and at>?",
                (now - 60,),
            ).fetchone()[0]
            >= 10
        ):
            return None
        item = db.execute(
            "select salt,verifier,role from users where name=?", (name,)
        ).fetchone()
        salt, expected, role = item or (bytes(16), bytes(64), "disabled")
        ok = (
            hmac.compare_digest(password_hash(password, salt), expected)
            and role != "disabled"
        )
        db.execute(
            "insert into events values(?,?,'login',?)",
            (now, name if item else "unknown", 200 if ok else 401),
        )
        db.execute("delete from sessions where expires<=?", (now,))
        if ok:
            token = secrets.token_urlsafe(32)
            db.execute(
                "insert into sessions values(?,?,?)", (digest(token), name, now + 3600)
            )
            return token


FORM = """<!doctype html><html lang=en><meta charset=utf-8><title>Sign in · CostLeak</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style> *{box-sizing:border-box}body{background:#0d1727;color:#e8f2f5;font:16px system-ui;margin:0;padding:clamp(20px,5vw,80px)}main{max-width:1100px;margin:auto;display:grid;grid-template-columns:1.2fr 1fr;gap:48px;align-items:center;min-height:80vh}section,aside{min-width:0}aside{background:#152536;border:1px solid #345064;border-radius:20px;padding:32px}h1{font-size:clamp(36px,5vw,64px);margin:12px 0}h2{margin-top:0}p{line-height:1.6;color:#c1d3df}label{display:block;margin-top:18px}input,button{font:inherit;padding:12px;border-radius:8px}input{width:100%;margin-top:8px;background:#0d1727;color:white;border:1px solid #587184}button{cursor:pointer;background:#5eead4;color:#102827;border:0;font-weight:bold}form>button{width:100%;margin-top:24px}.password{display:flex;align-items:center;gap:8px}.password button{margin-top:8px}.metrics{display:flex;gap:12px;flex-wrap:wrap}.metrics div{flex:1;min-width:130px;padding:16px;background:#152536;border-radius:12px}.metrics strong{display:block;font-size:25px;color:#5eead4}details{margin-top:20px}summary{cursor:pointer}a{color:#5eead4}.intro{animation:appear .65s ease-out}@keyframes appear{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}@media(prefers-reduced-motion:reduce){.intro{animation:none}}@media(max-width:760px){main{grid-template-columns:1fr;gap:24px}aside{padding:20px}}</style>
<main><section class=intro><small>LOCAL BUSINESS FINANCIAL INTELLIGENCE</small><h1>CostLeak</h1><p>Understand business spending, identify unusual payments, review potential duplicate invoices and track recovery with financial evidence.</p><h2>Chicago public payments case study</h2><div class=metrics><div><strong>494,327</strong>Source records</div><div><strong>374,207</strong>Dated records reviewed</div><div><strong>1,718</strong>Priority voucher groups</div></div><details><summary>How the case study works</summary><p>The December 12, 2026 public export was screened for repeated voucher numbers and matching payment details. Older year-only records were excluded from this review. Priority groups are review candidates, not proven losses or fraud.</p><a href="https://data.cityofchicago.org/Administration-Finance/Payments/s4vu-giwb/about_data" rel="noreferrer">Public data source</a></details><p>Developed by Mohammed Sofiyaan for business financial analysis.</p></section>
<aside><h2>Sign in</h2><p>Access your private local workspace. On first use, create your administrator password in the terminal launcher.</p><form method=post action="/workspace/login"><label for=user>Username</label><input id=user required name=user autocomplete=username><label for=password>Password</label><div class=password><input id=password required name=password type=password autocomplete=current-password><button type=button id=visibility aria-label="Show password" aria-pressed=false><svg width=22 height=22 viewBox="0 0 24 24" fill=none stroke=currentColor stroke-width=2 aria-hidden=true><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7Z"/><circle cx=12 cy=12 r=3/></svg></button></div><button>Sign in</button></form></aside></main><script>const p=document.getElementById('password'),b=document.getElementById('visibility');b.addEventListener('click',()=>{const show=p.type==='password';p.type=show?'text':'password';b.setAttribute('aria-pressed',String(show));b.setAttribute('aria-label',show?'Hide password':'Show password')});</script>"""

def gate(root, port, tenant=None):
    host = f"{tenant}.localhost:{port}" if tenant else f"127.0.0.1:{port}"
    cookie = f"cl_session_{port}"

    async def protect(request, call_next):
        path = request.url.path
        if request.headers.get("host") != host or (
            request.method not in ("GET", "HEAD")
            and request.headers.get("origin") != "http://" + host
            and not (path == "/workspace/exchange" and os.getenv("COSTLEAK_ACCOUNT_PORTAL") and request.headers.get("origin") == os.getenv("COSTLEAK_ACCOUNT_PORTAL"))
        ):
            return JSONResponse({"detail": "Use this workspace origin"}, 403)
        headers = {
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "same-origin",
            "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
        }
        if path == "/workspace/exchange" and request.method == "POST":
            if not os.getenv("COSTLEAK_ACCOUNT_PORTAL") or request.headers.get("origin") != os.getenv("COSTLEAK_ACCOUNT_PORTAL"):
                return JSONResponse({"detail": "Invalid exchange"}, 403, headers)
            form = await request.form()
            key = digest(str(form.get("token", ""))[:128])
            with database(root) as db:
                db.execute("BEGIN IMMEDIATE")
                item = db.execute("select name from sessions where digest=? and expires>?", (key,int(time.time()))).fetchone()
                if not item:
                    return JSONResponse({"detail": "Invalid exchange"},401,headers)
                db.execute("delete from sessions where digest=?",(key,))
                token = secrets.token_urlsafe(32)
                db.execute("insert into sessions values(?,?,?)",(digest(token),item[0],int(time.time())+3600))
            response = RedirectResponse("/",303,headers)
            response.set_cookie(cookie,token,max_age=3600,httponly=True,samesite="strict")
            response.set_cookie(cookie+"_ui","1",max_age=3600,samesite="strict")
            return response
        if path == "/workspace/login" and request.method == "POST":
            form = await request.form()
            name, password = (
                str(form.get("user", ""))[:49],
                str(form.get("password", ""))[:257],
            )
            token = await run_in_threadpool(login, root, name, password)
            if not token:
                return HTMLResponse(
                    FORM
                    + "<p role=alert>Sign-in failed. Check your details or wait one minute.</p>",
                    401,
                    headers,
                )
            response = RedirectResponse("/", 303, headers)
            response.set_cookie(cookie + "_ui", "1", max_age=3600, samesite="strict")
            response.set_cookie(
                cookie, token, max_age=3600, httponly=True, samesite="strict"
            )
            return response
        key = digest(request.cookies.get(cookie, ""))
        with database(root) as db:
            if path == "/workspace/logout" and request.method == "POST":
                db.execute("delete from sessions where digest=?", (key,))
                response = RedirectResponse(os.getenv("COSTLEAK_ACCOUNT_PORTAL", "/"), 303, headers)
                response.delete_cookie(cookie)
                response.delete_cookie(cookie + "_ui")
                response.headers["Clear-Site-Data"] = '"storage"'
                return response
            item = db.execute(
                "select users.name,role from sessions join users using(name) where digest=? and expires>?",
                (key, int(time.time())),
            ).fetchone()
        if not item:
            if (
                request.method == "GET"
                and "text/html" in request.headers.get("accept", "")
                and not path.startswith("/api/")
            ):
                return HTMLResponse(FORM, 200, headers)
            return JSONResponse({"detail": "Sign in required"}, 401, headers)
        name, role = item
        if role != "admin" and request.method not in ("GET", "HEAD"):
            response = JSONResponse({"detail": "Read-only account"}, 403)
        elif path == "/workspace/operations":
            import json

            data = {"user": name, "role": role, "tenant": tenant or "Local", "jobs": []}
            if role == "admin":
                with database(root) as db:
                    data["sessions"] = db.execute(
                        "select count(*) from sessions where expires>?",
                        (int(time.time()),),
                    ).fetchone()[0]
                    data["events"] = db.execute(
                        "select at,name,action,status from events order by rowid desc limit 10"
                    ).fetchall()
                history = root / "warehouse" / "job-history.db"
                if history.is_file():
                    from contextlib import closing

                    with closing(
                        sqlite3.connect(
                            history.resolve().as_uri() + "?mode=ro", uri=True
                        )
                    ) as db:
                        data["jobs"] = [
                            dict(at=at, snapshot=key, alerts=json.loads(alerts))
                            for at, key, alerts in db.execute(
                                "select at,snapshot,alerts from jobs order by rowid desc limit 10"
                            )
                        ]
            response = JSONResponse(data)
        elif path == "/workspace/me":
            response = JSONResponse({"user": name, "role": role})
        else:
            response = await call_next(request)
        response.headers.update(headers)
        if path.startswith("/api/") and not path.endswith("/health"):
            with database(root) as db:
                route = getattr(request.scope.get("route"), "path", "request")
                db.execute(
                    "insert into events values(?,?,?,?)",
                    (
                        int(time.time()),
                        name,
                        request.method + " " + route,
                        response.status_code,
                    ),
                )
        return response

    return protect


def main():
    import uvicorn

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--user")
    p.add_argument("--tenant")
    p.add_argument("--role", choices=["admin", "reader", "disabled"], default="reader")
    p.add_argument("--port", type=int, default=8181)
    a = p.parse_args()
    root = a.root.resolve()
    os.umask(0o077)
    if root.exists() and root.stat().st_mode & 0o077:
        p.error("Use a private directory with permissions 700")
    if a.user:
        return account(
            root,
            a.user,
            "" if a.role == "disabled" else getpass.getpass("New password: "),
            a.role,
        )
    if not (root / "accounts.db").is_file():
        p.error("Create an admin first with --user NAME --role admin")
    if os.getenv("COSTLEAK_ADMIN_TOKEN") or os.getenv("COSTLEAK_READER_TOKEN"):
        p.error("Use separate sessions for legacy token mode")
    os.environ.update(
        COSTLEAK_WAREHOUSE=str(root / "warehouse"),
        COSTLEAK_WORKFLOW_DIR=str(root / "workflow"),
        COSTLEAK_AUDIT_DIR=str(root / "audit"),
    )
    from costleak.packaged_app import app

    if (Path(__file__).resolve().parents[2] / "costleak_build.py").is_file():
        from costleak_build import verify_dashboard

        verify_dashboard()
    if a.tenant and not re.fullmatch("[a-z][a-z0-9-]{0,30}", a.tenant):
        p.error("Invalid tenant")
    if sys.platform != "win32":
        import fcntl

        lock = (root / "workspace.lock").open("a")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    app.middleware("http")(gate(root, a.port, a.tenant))
    uvicorn.run(
        app, host="127.0.0.1", port=a.port, proxy_headers=False, access_log=False
    )


if __name__ == "__main__":
    main()
