"""One independent map per non-overlapping canonical Parquet file, then one global reducer."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import duckdb


def connect(folder, mb):
    if not 128 <= mb <= 65536:
        raise ValueError("Memory budget must be 128–65536 MiB")
    db = duckdb.connect(
        config={
            "memory_limit": f"{mb}MiB",
            "threads": 2,
            "temp_directory": str(folder),
            "preserve_insertion_order": False,
        }
    )
    return db


def worker(source, target, mb=512):
    source, target = Path(source).resolve(strict=True), Path(target)
    if (
        not source.is_file()
        or not source.name.endswith(".parquet")
        or any(c in str(source) for c in "*?[]")
    ):
        raise ValueError("One literal Parquet file required")
    with TemporaryDirectory(dir=target.parent) as tmp, connect(tmp, mb) as db:
        db.read_parquet(str(source)).create_view("raw_rows")
        cols = {c[0]: c[1] for c in db.execute("describe raw_rows").fetchall()}
        if not cols.get("total_amount", "").endswith(",2)") or not cols[
            "total_amount"
        ].startswith("DECIMAL("):
            raise ValueError("Use canonical DECIMAL with scale 2")
        if cols.get("currency") != "VARCHAR":
            raise ValueError("Canonical currency required")
        for field in ("supplier_id", "invoice_id"):
            if field in cols and cols[field] != "VARCHAR":
                raise ValueError("Expected string identifiers")
        supplier = "supplier_id" if "supplier_id" in cols else "NULL::VARCHAR"
        invoice = "invoice_id" if "invoice_id" in cols else "NULL::VARCHAR"
        db.sql(f"""select case when regexp_full_match(currency,'[A-Z]{{3}}') and total_amount is not null then currency end as cur,
         total_amount as amount, nullif(trim({supplier}),'') as supplier, nullif(trim({invoice}),'') as invoice,
         count(*) as n from raw_rows group by all""").write_parquet(
            str(Path(tmp) / "part.parquet")
        )
        os.link(Path(tmp) / "part.parquet", target)


def reduce_parts(parts, mb=512):
    paths = [Path(p).resolve(strict=True) for p in parts]
    if (
        not paths
        or len(set(paths)) != len(paths)
        or any(any(c in str(p) for c in "*?[]") for p in paths)
    ):
        raise ValueError("Provide distinct worker outputs")
    with TemporaryDirectory() as tmp, connect(tmp, mb) as db:
        db.read_parquet(list(map(str, paths))).create_view("parts")
        result = []
        for cur, rows, net, covered, repeats in db.execute("""
        with global_keys as (
        select cur,amount,supplier,invoice,sum(n)::BIGINT as copies from parts group by all)
        select cur,sum(copies),sum(amount*copies),
        sum(case when supplier is not null and invoice is not null and amount>0 then copies else 0 end),
        sum(case when supplier is not null and invoice is not null and amount>0 then copies-1 else 0 end)
        from global_keys group by cur order by cur""").fetchall():
            result.append(
                dict(
                    currency=cur,
                    rows=rows,
                    net=str(net) if cur else None,
                    eligible=covered if cur else 0,
                    extra_references=repeats if cur else 0,
                )
            )
        return {"rows": sum(r["rows"] for r in result), "groups": result}


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mb", type=int, default=512)
    p.add_argument("action", choices=["map", "reduce"])
    p.add_argument("files", nargs="+")
    a = p.parse_args()
    if a.action == "map":
        worker(*a.files, mb=a.mb)
    else:
        print(json.dumps(reduce_parts(a.files, a.mb), indent=2))
