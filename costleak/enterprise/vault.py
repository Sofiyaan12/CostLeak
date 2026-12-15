"""Offline encrypted local workspace backup. Restore only to a new directory."""
import argparse, os, sqlite3, tarfile, tempfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from costleak.enterprise.private_storage import private_directory, private_key, private_umask


def crypt(key, iv, tag=None):
    if len(key) != 32:
        raise ValueError("Use a 32 byte key")
    return Cipher(algorithms.AES(key), modes.GCM(iv, tag))


def backup(root, dest, key):
    root = root.resolve(strict=True)
    if not (root / "accounts.db").is_file() or dest.resolve().is_relative_to(root):
        raise ValueError("Choose a workspace and an external backup path")
    iv = os.urandom(12)
    enc = crypt(key, iv).encryptor()
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        stage = Path(folder) / "archive"
        with stage.open("wb") as output:
            output.write(iv)

            class Writer:
                def write(self, data):
                    output.write(enc.update(data))
                    return len(data)

            with tarfile.open(mode="w|", fileobj=Writer()) as tar:
                for path in root.rglob("*"):
                    if path.is_symlink() or path.is_junction() or (
                        not path.is_dir()
                        and (not path.is_file() or path.stat().st_nlink != 1)
                    ):
                        raise ValueError("Links and special files unsupported")
                    if path.is_file():
                        tar.add(
                            path, arcname=str(path.relative_to(root)), recursive=False
                        )
            output.write(enc.finalize() + enc.tag)
        os.link(stage, dest)


def restore(src, dest, key):
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder, src.open("rb") as f:
        folder = Path(folder)
        if os.name == "nt":
            private_directory(folder)
        iv = f.read(12)
        remaining = f.seek(-16, 2) - 12
        dec = crypt(key, iv, f.read(16)).decryptor()
        f.seek(12)
        with tempfile.TemporaryFile(dir=folder) as tmp:
            while remaining > 0:
                buf = f.read(min(1048576, remaining))
                if not buf:
                    raise ValueError("Truncated archive")
                tmp.write(dec.update(buf))
                remaining -= len(buf)
            tmp.write(dec.finalize())
            tmp.seek(0)
            stage = folder / "workspace"
            stage.mkdir(mode=0o700)
            with tarfile.open(fileobj=tmp, mode="r:") as tar:
                for member in tar:
                    if not member.isfile():
                        raise ValueError("Unexpected archive entry")
                    tar.extract(member, stage, filter="data")
        if not (stage / "accounts.db").is_file():
            raise ValueError("Missing accounts")
        db = sqlite3.connect(stage / "accounts.db")
        try:
            with db:
                if db.execute("pragma integrity_check").fetchone() != ("ok",):
                    raise ValueError("Invalid account store")
                db.execute("delete from sessions")
        finally:
            db.close()
        from costleak.enterprise.validation import verify_files

        for snapshot in (stage / "warehouse").glob("*"):
            if snapshot.name == "job-history.db" and snapshot.is_file():
                continue
            if not verify_files(snapshot, snapshot.name):
                raise ValueError("Snapshot failed verification")
        if os.name == "nt":
            # Windows rename fails if the destination exists, even when empty.
            stage.rename(dest)
            return
        dest.mkdir(mode=0o700)
        try:
            stage.replace(dest)
        except Exception:
            dest.rmdir()
            raise


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["backup", "restore"])
    for arg in ("source", "destination", "key"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    private_umask()
    private_key(args.key)
    if (
        args.mode == "backup"
        and args.key.resolve().is_relative_to(args.source.resolve())
    ):
        p.error("Keep key private and outside workspace")
    (backup if args.mode == "backup" else restore)(
        args.source, args.destination, args.key.read_bytes()
    )
