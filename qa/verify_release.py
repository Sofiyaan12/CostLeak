"""Check exact member parity and fail-closed PEP 517 hooks on local artifacts."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from costleak_build import MANIFEST, ROOT, WEB, verify_dashboard


def check_wheel(path, manifest):
    with ZipFile(path) as wheel:
        assets = {}
        for name in wheel.namelist():
            if name.startswith(f"{WEB.as_posix()}/"):
                relative = name.removeprefix(f"{WEB.as_posix()}/")
                if relative in assets:
                    raise ValueError(f"Duplicate wheel member: {name}")
                assets[relative] = hashlib.sha256(wheel.read(name)).hexdigest()
        assert assets == manifest["assets"], f"Wheel has stale or missing assets: {path}"
        assert json.loads(wheel.read(MANIFEST.as_posix())) == manifest
        assert "costleak/resources/integrated_transactions.csv" in wheel.namelist()
    print(f"{path.name}: verified {len(assets)} dashboard files, manifest and demo data")


def assert_build_rejected(root, option, diagnostic, out):
    proc = subprocess.run(
        [sys.executable, "-m", "build", option, "--outdir", str(out), str(root)],
        capture_output=True, text=True,
    )
    assert proc.returncode and diagnostic in (proc.stdout + proc.stderr), proc.stdout + proc.stderr
    print(f"{option}: rejected ({diagnostic})")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--wheel", type=Path, required=True, action="append")
    cli.add_argument("--sdist", type=Path, required=True)
    cli.add_argument("--negative", action="store_true")
    args = cli.parse_args()
    manifest = verify_dashboard()
    for wheel in args.wheel:
        check_wheel(wheel, manifest)
    with TemporaryDirectory() as folder:
        out = Path(folder) / "blocked"
        with tarfile.open(args.sdist) as archive:
            archive.extractall(folder, filter="data")
        source, = [path for path in Path(folder).iterdir() if path.is_dir()]
        assert verify_dashboard(source) == manifest
        print(f"{args.sdist.name}: verified complete frontend inputs and dashboard digest")
        if args.negative:
            with (source / "frontend/index.html").open("a") as stream:
                stream.write("\n<!-- stale input guard -->\n")
            assert_build_rejected(source, "--sdist", "Frontend sources differ", out)
            shutil.copyfile(ROOT / "frontend/index.html", source / "frontend/index.html")
            (source / WEB / "assets/stale-test.js").write_text("// stale test\n")
            assert_build_rejected(source, "--wheel", "file set or SHA-256", out)
            (source / WEB / "assets/stale-test.js").unlink()
            stale_build_asset = source / "build/lib" / WEB / "assets/stale-build-test.js"
            stale_build_asset.parent.mkdir(parents=True, exist_ok=True)
            stale_build_asset.write_text("// stale setuptools build-cache test\n")
            build_out = Path(folder) / "dirty-build-test"
            dirty = subprocess.run(
                [sys.executable, "-m", "build", "--wheel", "--outdir", str(build_out), str(source)],
                capture_output=True, text=True,
            )
            if dirty.returncode:
                assert "Dashboard archive verification failed" in dirty.stdout + dirty.stderr
                assert not list(build_out.glob("*.whl"))
                print("--wheel: rejected stale setuptools build cache, no wheel left")
            else:
                check_wheel(next(build_out.glob("*.whl")), manifest)
                print("--wheel: build system excluded stale cache, wheel remained exact")
            stale_build_asset.unlink(missing_ok=True)
            (source / MANIFEST).unlink()
            assert_build_rejected(source, "--sdist", "Dashboard freshness check failed", out)
            assert_build_rejected(source, "--wheel", "Dashboard freshness check failed", out)
            assert not out.exists() or not list(out.iterdir())


if __name__ == "__main__":
    main()
