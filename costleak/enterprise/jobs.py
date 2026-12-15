"""Trusted local job runner. PostgreSQL credentials stay outside job files."""
from contextlib import contextmanager, closing
import csv, json, os, re, sqlite3, time, argparse
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
import polars as pl
from costleak.ingestion import warehouse
from costleak.ingestion.canonical import normalize

from costleak.enterprise.private_storage import private_umask

PROFILES = {
    "sap": {
        "invoice_id": "XBLNR",
        "supplier_id": "LIFNR",
        "total_amount": "WRBTR",
        "currency": "WAERS",
        "payment_date": "AUGDT",
    },
    "oracle": {
        "invoice_id": "INVOICE_NUM",
        "supplier_id": "VENDOR_ID",
        "currency": "INVOICE_CURRENCY_CODE",
        "total_amount": "INVOICE_AMOUNT",
        "payment_date": "CHECK_DATE",
    },
}


@contextmanager
def source(job):
    if job["kind"] in ("sap", "oracle"):
        from .erp import records
        import requests

        if not job.get("mapping"):
            raise ValueError("API jobs require explicit verified field mapping")
        with requests.Session() as client:
            client.trust_env = False
            yield list(job["mapping"].values()), records(job, client)
        return
    if job["kind"] == "csv":
        with Path(job["file"]).open(encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f, strict=True)
            yield next(reader, []), reader
        return
    view = job["view"]
    if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*(\.[A-Za-z_][A-Za-z_0-9]*)?", view):
        raise ValueError("Expected a view name")
    if job["kind"] == "postgres":
        import psycopg
        from psycopg import sql

        with psycopg.connect(os.environ["COSTLEAK_PG_DSN"], connect_timeout=10) as db:
            db.execute("SET TRANSACTION READ ONLY")
            db.execute("SET LOCAL statement_timeout='60s'")
            with db.cursor(name="cl_export") as cursor:
                cursor.execute(
                    sql.SQL("SELECT * FROM {}").format(sql.Identifier(*view.split(".")))
                )
                cursor.itersize = 2048
                yield [c.name for c in cursor.description], cursor
    elif job["kind"] == "sqlite":
        with closing(
            sqlite3.connect(Path(job["file"]).resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            db.execute("pragma query_only=ON")
            cursor = db.execute("SELECT * FROM " + view)
            yield [c[0] for c in cursor.description], cursor
    else:
        raise ValueError("Unsupported source")


def ingest(job):
    profile = job.get("profile")
    mapping = job.get("mapping") or PROFILES.get(profile)
    if not mapping or not {"currency", "total_amount"} <= mapping.keys():
        raise ValueError("Map amount and currency")
    count = 0
    with TemporaryDirectory() as folder, source(job) as (headers, records):
        if len(set(headers)) != len(headers) or not set(mapping.values()) <= set(
            headers
        ):
            raise ValueError("Missing or ambiguous columns")
        while batch := list(islice(records, 4096)):
            if any(len(row) != len(headers) for row in batch):
                raise ValueError("Column count changed")
            rows = [[None if v is None else str(v) for v in row] for row in batch]
            frame = pl.DataFrame(
                rows, schema={h: pl.String for h in headers}, orient="row"
            )
            clean, info = normalize(frame, mapping, job.get("order", "auto"))
            if (
                any(info["invalid"].values())
                or info["nulls"]["currency"]
                or info["nulls"]["total_amount"]
            ):
                raise ValueError(
                    "Missing amount/currency or invalid mapped values. Review the export."
                )
            clean.write_parquet(Path(folder) / f"{count:018}.parquet")
            count += len(rows)
        if not count:
            raise ValueError("No rows")
        return warehouse.save(
            pl.scan_parquet(str(Path(folder) / "*.parquet")),
            {
                "name": job["name"],
                "mapped": mapping,
                "headers": headers,
                "rows": count,
                "source": job["kind"],
            },
        )


def run(job):
    limits = {k: Decimal(str(v)) for k, v in job.get("net_limits", {}).items()}
    if any(
        not re.fullmatch("[A-Z]{3}", k) or not v.is_finite() for k, v in limits.items()
    ):
        raise ValueError("Invalid limits")
    key = ingest(job)
    totals = warehouse.analytics(key)["totals"]
    alerts = [
        dict(currency=r["currency"], net=r["net"], limit=str(limits[r["currency"]]))
        for r in totals
        if r["currency"] in limits and Decimal(r["net"]) > limits[r["currency"]]
    ]
    result = dict(snapshot=key, alerts=alerts)
    with closing(sqlite3.connect(warehouse.root() / "job-history.db")) as db, db:
        db.execute(
            "create table if not exists jobs(snapshot text,at integer,alerts text)"
        )
        db.execute(
            "insert into jobs values(?,?,?)",
            (key, int(time.time()), json.dumps(alerts)),
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("job", type=Path)
    p.add_argument("--interval", type=int, default=0)
    a = p.parse_args()
    if a.interval and a.interval < 60:
        p.error("Minimum interval is 60 seconds")
    private_umask()
    while True:
        print(json.dumps(run(json.loads(a.job.read_text(encoding="utf-8")))), flush=True)
        if not a.interval:
            break
        time.sleep(a.interval)
