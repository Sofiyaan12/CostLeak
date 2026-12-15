"""Synthetic generated rows, deliberately low cardinality. No financial engine or file ingest."""

import argparse, json, resource, sys, time
from concurrent.futures import ProcessPoolExecutor


def task(bounds):
    import duckdb

    start, end = bounds
    with duckdb.connect(config={"threads": 1, "memory_limit": "256MiB"}) as db:
        rows = db.execute(
            """SELECT (i%100000)::INTEGER AS ref, count(*), sum(1+i%10000)
            FROM range(?,?) t(i) GROUP BY ref""",
            [start, end],
        ).fetchall()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rows, round(peak / (1048576 if sys.platform == "darwin" else 1024), 2)


def run(n, workers):
    if not 1 <= workers <= 8 or not 1 <= n <= 10**10:
        raise ValueError("Invalid size")
    start = time.monotonic()
    counts = [0] * 100000
    totals = [0] * 100000
    rss = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for rows, peak in pool.map(
            task, [(i * n // workers, (i + 1) * n // workers) for i in range(workers)]
        ):
            rss.append(peak)
            for key, c, v in rows:
                counts[key] += c
                totals[key] += v
    for k, count in enumerate(counts):
        expected = n // 100000 + int(k < n % 100000)
        if count != expected or totals[k] != expected * (1 + k % 10000):
            raise ArithmeticError(k)
    return dict(
        rows=sum(counts),
        cents=sum(totals),
        extra_refs=sum(max(c - 1, 0) for c in counts),
        seconds=round(time.monotonic() - start, 3),
        worker_peak_mib=rss,
        workers=workers,
        scope="DuckDB range aggregation, 100k repeating integer keys, single host, no files or production detectors",
        reconciled=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rows", type=int, default=1000000)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    print(json.dumps(run(a.rows, a.workers)))
