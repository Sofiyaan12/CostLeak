import argparse
import os
from pathlib import Path
import threading
import webbrowser
from costleak.version import VERSION


def main():
    parser = argparse.ArgumentParser(prog="costleak")
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    launch = commands.add_parser("launch", help="Start local dashboard")
    launch.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    os.environ.setdefault("COSTLEAK_WORKFLOW_DIR", str(Path.home()/".costleak"/"workflows"))
    import uvicorn
    from costleak.packaged_app import app
    config = uvicorn.Config(app, host="127.0.0.1", port=8000)
    server = uvicorn.Server(config)
    if not args.no_browser:
        def open_when_ready():
            import time
            for _ in range(200):
                if server.started:
                    webbrowser.open("http://127.0.0.1:8000/")
                    return
                time.sleep(0.1)
        threading.Thread(target=open_when_ready, daemon=True).start()
    server.run()
    if not server.started:
        raise SystemExit(1)
