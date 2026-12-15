"""Synthetic two-file global repeat benchmark, including generation and reconciliation."""

import tempfile, time, argparse, resource, json, sys
from pathlib import Path
import duckdb
from costleak.enterprise.partitioned import worker, reduce_parts


def run(rows, mb):
    start = time.monotonic()
    if not 2 <= rows <= 10**10:
        raise ValueError("2 to 10 billion rows")
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, n in enumerate([rows // 2, rows - rows // 2]):
            src = Path(tmp) / f"input{i}.parquet"
            with duckdb.connect(
                config={"threads": 2, "memory_limit": f"{mb}MiB"}
            ) as db:
                db.sql(f"""select 'USD' currency_code, 'USD' as currency, 1.01::decimal(20,2) total_amount,
                (i%1000)::varchar supplier_id, i::varchar invoice_id from range({n}) t(i)""").write_parquet(
                    str(src)
                )
            parts.append(Path(tmp) / f"part{i}.parquet")
            worker(src, parts[-1], mb)
        report = reduce_parts(parts, mb)
        group = report["groups"][0]
        assert report["rows"] == rows and group["extra_references"] == rows // 2
        assert group["net"] == f"{101 * rows // 100}.{101 * rows % 100:02}"
        print(
            json.dumps(
                dict(
                    report,
                    seconds=round(time.monotonic() - start, 3),
                    peak_rss_mib=round(
                        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                        / (1048576 if sys.platform == "darwin" else 1024),
                        1,
                    ),
                    memory_setting_mib=mb,
                    scope="synthetic two-file reference screen only",
                )
            )
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rows", type=int, default=100000)
    p.add_argument("--mb", type=int, default=512)
    a = p.parse_args()
    run(a.rows, a.mb)
