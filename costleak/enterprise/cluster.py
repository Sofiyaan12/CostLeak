"""Batch coordinator for immutable Parquet files on a trusted shared POSIX filesystem."""

import argparse, hashlib, json, os, sys, subprocess, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from costleak.enterprise.partitioned import worker, reduce_parts


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(p, data):
    with tempfile.NamedTemporaryFile(dir=p.parent, mode="w", delete=False) as f:
        json.dump(data, f, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, p)


def plan(root, files):
    import pyarrow.parquet as pq

    items = []
    seen = set()
    for file in files:
        path = Path(file).resolve(strict=True)
        digest = sha(path)
        if digest in seen:
            raise ValueError(
                "Duplicate input content. Resolve overlapping exports before planning."
            )
        seen.add(digest)
        items.append(
            dict(
                path=str(path),
                digest=digest,
                rows=pq.ParquetFile(path).metadata.num_rows,
            )
        )
    if not items:
        raise ValueError("No inputs")
    root.mkdir(mode=0o700)
    write(root / "plan.json", items)


def run_slot(root, slot, slots, mb=256):
    import fcntl

    if not 0 <= slot < slots <= 1024:
        raise ValueError("Invalid slot")
    items = json.loads((root / "plan.json").read_text())
    for i in range(slot, len(items), slots):
        item = items[i]
        file = Path(item["path"])
        out = root / f"{i}.parquet"
        marker = root / f"{i}.json"
        with (root / f"{i}.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if sha(file) != item["digest"]:
                raise ValueError("Source changed")
            if (
                marker.exists()
                and out.exists()
                and json.loads(marker.read_text()) == dict(input=item, output=sha(out))
            ):
                continue
            marker.unlink(missing_ok=True)
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                staged = Path(tmp) / "result.parquet"
                worker(file, staged, mb)
                if sha(file) != item["digest"]:
                    raise ValueError("Source changed during map")
                staged.replace(out)
            write(marker, dict(input=item, output=sha(out)))


def finish(root, mb=512):
    items = json.loads((root / "plan.json").read_text())
    parts = []
    for i, item in enumerate(items):
        part = root / f"{i}.parquet"
        if json.loads((root / f"{i}.json").read_text()) != dict(
            input=item, output=sha(part)
        ):
            raise ValueError("Invalid checkpoint")
        parts.append(part)
    result = reduce_parts(parts, mb)
    if result["rows"] != sum(item["rows"] for item in items):
        raise ValueError("Row count mismatch")
    write(root / "summary.json", result)
    return result


def local(root, n, mb):
    if not 1 <= n <= 8:
        raise ValueError("Use 1 to 8 workers")

    def launch(i):
        subprocess.run(
            [
                sys.executable,
                "-m",
                __spec__.name,
                "worker",
                root,
                "--slots",
                str(n),
                "--slot",
                str(i),
                "--mb",
                str(mb),
            ],
            check=True,
        )

    with ThreadPoolExecutor(n) as pool:
        list(pool.map(launch, range(n)))
    return finish(root, mb)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["plan", "worker", "local", "finish"])
    p.add_argument("root", type=Path)
    p.add_argument("inputs", nargs="*")
    p.add_argument("--slots", type=int, default=2)
    p.add_argument("--slot", type=int, default=0)
    p.add_argument("--mb", type=int, default=256)
    a = p.parse_args()
    os.umask(0o077)
    if a.action == "plan":
        plan(a.root, a.inputs)
    elif a.action == "worker":
        run_slot(a.root, a.slot, a.slots, a.mb)
    else:
        print(
            json.dumps(
                local(a.root, a.slots, a.mb)
                if a.action == "local"
                else finish(a.root, a.mb)
            )
        )
