"""Cross-compile standalone local setup apps. No image builds or registry writes."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import plistlib
import re
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.1.0"
REPOSITORY = "ghcr.io/sofiyaan12/costleak"
TAG = f"{REPOSITORY}:{VERSION}"
PLATFORMS = {"darwin": "macOS", "windows": "Windows", "linux": "Linux"}


def package(system, arch, out, image, project):
    volume = project + "-data"
    config = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    assert TAG in config and config.count("costleak-data") == 2
    config = config.replace(TAG, image).replace("costleak-data", volume)
    encoded = base64.b64encode(config.encode()).decode()
    flags = f"-s -w -X main.compose64={encoded} -X main.image={image} -X main.project={project} -X main.volume={volume}"
    if system == "windows":
        flags += " -H=windowsgui"
    name = f"CostLeak-{VERSION}-{PLATFORMS[system]}-{arch}"
    if project != "costleak":
        name += "-QA"
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch)
        exe = folder / ("CostLeak Setup.exe" if system == "windows" else "CostLeak Setup")
        if system == "darwin":
            contents = folder / "CostLeak Setup.app/Contents"
            exe = contents / "MacOS/CostLeak Setup"
            exe.parent.mkdir(parents=True)
            (contents / "Info.plist").write_bytes(plistlib.dumps(dict(
                CFBundleIdentifier="io.github.sofiyaan12.costleak.setup",
                CFBundleExecutable=exe.name, CFBundleName="CostLeak Setup",
                CFBundlePackageType="APPL", CFBundleVersion=VERSION,
                CFBundleShortVersionString=VERSION, LSUIElement=True,
            )))
        subprocess.run(["go", "build", "-trimpath", "-buildvcs=false", "-ldflags", flags, "-o", str(exe), "."],
                       cwd=ROOT / "docker/setup", check=True,
                       env=dict(os.environ, CGO_ENABLED="0", GOOS=system, GOARCH=arch))
        exe.chmod(0o755)
        with zipfile.ZipFile(out / (name + ".zip"), "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(folder.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(folder))
    file = out / (name + ".zip")
    print(hashlib.sha256(file.read_bytes()).hexdigest(), file.name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--system", choices=PLATFORMS)
    parser.add_argument("--arch", choices=["amd64", "arm64"])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--digest", help="Verified registry manifest digest for official setup")
    mode.add_argument("--qa", help="Isolated local project identifier, beginning with clqa")
    args = parser.parse_args()
    if args.qa and not re.fullmatch("clqa[a-z0-9]{6,30}", args.qa):
        parser.error("Choose a distinct QA project")
    if args.digest and not re.fullmatch("sha256:[a-f0-9]{64}", args.digest):
        parser.error("Invalid image index digest")
    for system in [args.system] if args.system else PLATFORMS:
        for arch in [args.arch] if args.arch else ["arm64", "amd64"]:
            image = f"costleak-qa:dev-{arch}" if args.qa else f"{REPOSITORY}@{args.digest}"
            package(system, arch, args.out, image, args.qa or "costleak")
