"""PEP 517 backend: require fresh, complete dashboard assets in release artifacts."""
import hashlib
import json
from pathlib import Path
import tarfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
MANIFEST = Path("costleak/frontend-build-manifest.json")
FRONTEND = Path("frontend")
WEB = Path("costleak/web")
FRONTEND_FILES = (
    "index.html", "package.json", "package-lock.json", "vite.config.ts",
    "tsconfig.json", "tsconfig.app.json", "tsconfig.node.json",
)


def file_digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def file_tree(root, relative):
    folder = root / relative
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"Expected a regular directory: {folder}")
    result = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not supported: {path}")
        if not path.is_dir():
            result[path.relative_to(folder).as_posix()] = file_digest(path)
    return result


def frontend_inputs(root):
    # Vite automatically reads .env files; refuse unofficial inputs.
    if list((root / FRONTEND).glob(".env*")):
        raise ValueError("Remove frontend/.env* files from the release checkout")
    files = {name: file_digest(root / FRONTEND / name) for name in FRONTEND_FILES}
    for directory in ("src", "public"):
        for path, digest in file_tree(root, FRONTEND / directory).items():
            files[f"{directory}/{path}"] = digest
    return files


def verify_dashboard(root=ROOT):
    try:
        manifest = root / MANIFEST
        if manifest.is_symlink():
            raise ValueError("Build manifest is a symlink")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if data["format"] != 1:
            raise ValueError("Unrecognized dashboard manifest format")
        if data["inputs"] != frontend_inputs(root):
            raise ValueError("Frontend sources differ from the staged build")
        assets = file_tree(root, WEB)
        if not ("index.html" in assets and any(p.startswith("assets/") for p in assets)):
            raise ValueError("Dashboard entry point or assets are missing")
        if data["assets"] != assets:
            raise ValueError("Staged dashboard file set or SHA-256 does not match")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(
            f"Dashboard freshness check failed: {exc}. "
            "From a trusted checkout run python scripts/build_frontend.py first."
        ) from exc
    return data


def _verify_output(path, dashboard, source_distribution=False):
    """Fail closed even if the build frontend reuses a dirty build directory."""
    expected = {f"{WEB.as_posix()}/{name}": digest
                for name, digest in dashboard["assets"].items()}
    expected[MANIFEST.as_posix()] = file_digest(ROOT / MANIFEST)
    if source_distribution:
        expected.update({f"{FRONTEND.as_posix()}/{name}": digest
                         for name, digest in dashboard["inputs"].items()})
    try:
        actual = {}
        if source_distribution:
            with tarfile.open(path) as archive:
                for member in archive:
                    relative = member.name.partition("/")[2]
                    include = relative in expected or relative.startswith(f"{WEB.as_posix()}/")
                    if not include or member.isdir():
                        continue
                    if not member.isfile() or relative in actual:
                        raise RuntimeError(f"Nonregular or duplicate sdist member: {relative}")
                    with archive.extractfile(member) as stream:
                        actual[relative] = hashlib.file_digest(stream, "sha256").hexdigest()
        else:
            with ZipFile(path) as archive:
                for member in archive.infolist():
                    name = member.filename
                    include = name in expected or name.startswith(f"{WEB.as_posix()}/")
                    if not include or member.is_dir():
                        continue
                    if name in actual:
                        raise RuntimeError(f"Duplicate wheel member: {name}")
                    with archive.open(member) as stream:
                        actual[name] = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise RuntimeError(
                f"Dashboard archive verification failed for {path.name}. "
                "Use a fresh build checkout or remove stale local build output and retry."
            )
    except Exception:
        path.unlink(missing_ok=True)
        raise


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    from setuptools import build_meta

    dashboard = verify_dashboard()
    filename = build_meta.build_wheel(wheel_directory, config_settings, metadata_directory)
    _verify_output(Path(wheel_directory) / filename, dashboard)
    return filename


def build_sdist(sdist_directory, config_settings=None):
    from setuptools import build_meta

    dashboard = verify_dashboard()
    filename = build_meta.build_sdist(sdist_directory, config_settings)
    _verify_output(Path(sdist_directory) / filename, dashboard, source_distribution=True)
    return filename


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    from setuptools import build_meta

    verify_dashboard()
    return build_meta.build_editable(wheel_directory, config_settings, metadata_directory)


def __getattr__(name):
    # The staging script can import the hashing/verification helpers without
    # installing setuptools into the invoking Python interpreter.
    if name in {
        "get_requires_for_build_wheel", "get_requires_for_build_sdist",
        "get_requires_for_build_editable", "prepare_metadata_for_build_wheel",
        "prepare_metadata_for_build_editable",
    }:
        from setuptools import build_meta
        return getattr(build_meta, name)
    raise AttributeError(name)
