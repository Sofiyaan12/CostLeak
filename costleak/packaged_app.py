from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route
from costleak.api.main import app
from costleak.api.routes import analysis

root = Path(__file__).resolve().parent
web = root / "web"
analysis.DEMO_DATASET = root / "resources" / "integrated_transactions.csv"
if not (web / "index.html").is_file() or not analysis.DEMO_DATASET.is_file():
    raise RuntimeError("Packaged resources missing; rebuild CostLeak distribution.")
app.router.routes[:] = [r for r in app.router.routes if not (isinstance(r, Route) and r.path == "/" and "GET" in r.methods)]
app.mount("/assets", StaticFiles(directory=web / "assets"), name="dashboard-assets")

@app.get("/{path:path}", include_in_schema=False)
def dashboard(path: str):
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404)
    candidate = (web / path).resolve()
    if candidate.is_relative_to(web.resolve()) and candidate.is_file():
        return FileResponse(candidate)
    return FileResponse(web / "index.html")
