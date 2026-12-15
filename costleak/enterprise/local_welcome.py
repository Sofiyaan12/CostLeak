"""Single-user, loopback-only dashboard launcher."""
import os
import threading
import time
import webbrowser
from pathlib import Path

from costleak.enterprise.private_storage import prepare_workspace, private_umask


def launch(no_browser=False, port=8000, root=None):
    import uvicorn
    from fastapi.responses import PlainTextResponse
    private_umask()
    if os.getenv("COSTLEAK_ADMIN_TOKEN") or os.getenv("COSTLEAK_READER_TOKEN"):
        raise RuntimeError("Unset legacy token settings for local-only mode")
    root = prepare_workspace(root)

    os.environ.update(
        COSTLEAK_WAREHOUSE=str(root / "warehouse"),
        COSTLEAK_WORKFLOW_DIR=str(root / "workflow"),
        COSTLEAK_AUDIT_DIR=str(root / "audit"),
    )
    from costleak.packaged_app import app
    if (Path(__file__).resolve().parents[2] / "costleak_build.py").is_file():
        from costleak_build import verify_dashboard
        verify_dashboard()
    host = f"127.0.0.1:{port}"
    origin = f"http://{host}"

    @app.middleware("http")
    async def local_only(request, call_next):
        if request.headers.get("host") != host:
            return PlainTextResponse("Invalid local host", 403)
        if request.headers.get("origin") not in (None, origin) or request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
            return PlainTextResponse("Invalid local origin", 403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, proxy_headers=False))
    if not no_browser:
        def open_browser():
            for _ in range(200):
                if server.started:
                    webbrowser.open(origin + "/welcome")
                    return
                time.sleep(.1)
        threading.Thread(target=open_browser, daemon=True).start()
    print(origin + "/welcome", flush=True)
    server.run()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    launch(args.no_browser, args.port, args.root)
