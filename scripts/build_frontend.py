"""Build and atomically stage the complete dashboard from locked frontend sources."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from costleak_build import FRONTEND, MANIFEST, ROOT, WEB, file_tree, frontend_inputs, verify_dashboard


def main():
    frontend = ROOT / FRONTEND
    manifest = ROOT / MANIFEST
    npm = shutil.which("npm")
    node = shutil.which("node")
    if not npm or not node:
        raise SystemExit("Node 24 and npm are needed in the release checkout")
    node_version = subprocess.check_output([node, "--version"], text=True).strip()
    if not node_version.startswith("v24."):
        raise SystemExit(f"Expected Node 24, found {node_version}")

    # Any failed build leaves the checkout unable to produce a release artifact.
    manifest.unlink(missing_ok=True)
    inputs = frontend_inputs(ROOT)
    dist = frontend / "dist"
    if dist.exists():
        shutil.rmtree(dist)

    env = {key: value for key, value in os.environ.items() if not key.startswith("VITE_")}
    env["NODE_ENV"] = "production"
    subprocess.run([npm, "ci", "--include=dev"], cwd=frontend, env=env, check=True)
    subprocess.run([npm, "run", "build"], cwd=frontend, env=env, check=True)
    if inputs != frontend_inputs(ROOT):
        raise RuntimeError("Frontend changed during build; rerun in a clean checkout")
    assets = file_tree(frontend, Path("dist"))
    if not ("index.html" in assets and any(p.startswith("assets/") for p in assets)):
        raise RuntimeError("Vite did not produce a dashboard entry point and assets")

    web = ROOT / WEB
    # Replace the tree, not individual files; orphaned chunks cannot be shipped.
    # The manifest is published last and atomically; interrupted sync fails closed.
    with TemporaryDirectory(dir=web.parent) as folder:
        stage = Path(folder) / "web"
        previous = Path(folder) / "previous"
        shutil.copytree(dist, stage)
        if web.exists():
            web.rename(previous)
        try:
            stage.rename(web)
        except OSError:
            if previous.exists() and not web.exists():
                previous.rename(web)
            raise
        staged_manifest = Path(folder) / "manifest.json"
        staged_manifest.write_text(json.dumps({
            "format": 1,
            "node": node_version,
            "npm": subprocess.check_output([npm, "--version"], text=True).strip(),
            "inputs": inputs,
            "assets": assets,
        }, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        staged_manifest.replace(manifest)
    verify_dashboard()
    print(f"Staged and verified {len(assets)} dashboard files.")


if __name__ == "__main__":
    main()
