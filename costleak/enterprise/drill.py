"""Make a new offline backup and rehearse a full restore before reporting success."""

import argparse, json, os, sqlite3, tempfile, uuid
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing
from costleak.enterprise.vault import backup, restore


def drill(root, destination, key):
    import fcntl

    root = root.resolve(strict=True)
    dest = destination.resolve()
    if (
        dest.is_relative_to(root)
        or key.resolve().is_relative_to(root)
        or key.stat().st_mode & 0o077
    ):
        raise ValueError("Private key and backup outside workspace required")
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    secret = key.read_bytes()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = dest / f"{stamp}-{uuid.uuid4().hex}.enc"
    with (
        (root / "workspace.lock").open("a") as lock,
        tempfile.TemporaryDirectory(dir=root.parent) as tmp,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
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
    os.umask(0o077)
    print(json.dumps(drill(a.root, a.destination, a.key)))
