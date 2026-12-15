"""Make a new offline backup and rehearse a full restore before reporting success."""
import argparse, json, sqlite3, tempfile, uuid
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing
from costleak.enterprise.vault import backup, restore

from costleak.enterprise.private_storage import exclusive_lock, private_key, private_umask


def drill(root, destination, key):
    private_key(key)

    root = root.resolve(strict=True)
    dest = destination.resolve()
    if (
        dest.is_relative_to(root)
        or key.resolve().is_relative_to(root)
    ):
        raise ValueError("Private key and backup outside workspace required")
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    secret = key.read_bytes()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = dest / f"{stamp}-{uuid.uuid4().hex}.enc"
    with (
        exclusive_lock(root / "workspace.lock"),
        tempfile.TemporaryDirectory(dir=root.parent) as tmp,
    ):
        stage = Path(tmp) / "restored"
        backup(root, out, secret)
        restore(out, stage, secret)
        databases = 0
        for db in stage.rglob("*"):
            if db.suffix not in (".db", ".sqlite3", ".sqlite") or not db.is_file():
                continue
            with closing(
                sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
            ) as conn:
                if conn.execute("pragma integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("SQLite check failed")
                databases += 1
    return dict(
        backup=out.name, bytes=out.stat().st_size, databases=databases, restored=True
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "destination", "key"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    private_umask()
    print(json.dumps(drill(a.root, a.destination, a.key)))
