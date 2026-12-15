from decimal import Decimal
import os, sqlite3
import polars as pl
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from costleak.enterprise import workspace as ws, jobs, partitioned
from costleak.enterprise.statistics import isolation_screen
from costleak.enterprise.forecast import forecast
from costleak.ingestion import warehouse as wh

ORIGIN = "http://127.0.0.1:8181"
PW = "sample-only-passphrase"


def client(root):
    app = FastAPI()
    app.middleware("http")(ws.gate(root, 8181))

    @app.post("/write")
    def write():
        return True

    return TestClient(
        app, base_url=ORIGIN, headers={"origin": ORIGIN}, follow_redirects=False
    )


@pytest.mark.parametrize("role,expected", [("admin", 200), ("reader", 403)])
def test_workspace(tmp_path, role, expected):
    ws.account(tmp_path, "amy", PW, role)
    c = client(tmp_path)
    assert c.get("/workspace/me").status_code == 401
    assert c.get("/", headers={"accept": "text/html"}).status_code == 200
    assert (
        c.post("/workspace/login", data={"user": "amy", "password": "bad"}).status_code
        == 401
    )
    assert (
        c.post("/workspace/login", data={"user": "amy", "password": PW}).status_code
        == 303
    )
    assert c.get("/workspace/me").json()["role"] == role
    assert c.post("/write").status_code == expected
    assert (
        c.post("/write", headers={"origin": "http://localhost:9999"}).status_code == 403
    )
    other = tmp_path / "other"
    ws.account(other, "amy", PW, "admin")
    assert (
        client(other)
        .get(
            "/workspace/me",
            headers={"Cookie": "cl_session_8181=" + c.cookies["cl_session_8181"]},
        )
        .status_code
        == 401
    )
    ws.account(tmp_path, "amy", "", "disabled")
    assert c.get("/workspace/me").status_code == 401


def test_logout_expiry(tmp_path):
    ws.account(tmp_path, "amy", PW, "admin")
    c = client(tmp_path)
    for action in ["expiry", "logout"]:
        c.post("/workspace/login", data={"user": "amy", "password": PW})
        assert c.post("/write").status_code == 200
        if action == "expiry":
            with ws.database(tmp_path) as db:
                db.execute("update sessions set expires=0")
        else:
            assert c.post("/workspace/logout").status_code == 303
        assert c.get("/workspace/me").status_code == 401


@pytest.fixture
def job(tmp_path, monkeypatch):
    monkeypatch.setenv("COSTLEAK_WAREHOUSE", str(tmp_path / "private" / "warehouse"))
    path = tmp_path / "source.csv"
    path.write_text(
        "XBLNR,LIFNR,WRBTR,WAERS,AUGDT\nA,01,9.99,USD,2025-01-01\nB,01,0.02,USD,\n"
    )
    return {
        "kind": "csv",
        "file": str(path),
        "profile": "sap",
        "name": "demo",
        "net_limits": {"USD": "10.00"},
    }


def test_mixed_job_merge(job):
    report = jobs.run(job)
    assert report["alerts"] == [dict(currency="USD", net="10.01", limit="10.00")]
    key = report["snapshot"]
    assert jobs.run(job)["snapshot"] == key
    second = jobs.ingest(dict(job, name="other"))
    total = wh.analytics(wh.merge([key, second]))["totals"][0]
    assert total["net"] == "20.02" and total["undated"] == 2
    assert total["months"][0]["net"] == "19.98"


def test_archive(tmp_path, job):
    pytest.importorskip("cryptography")
    from cryptography.exceptions import InvalidTag
    from costleak.enterprise.vault import backup, restore

    root = tmp_path / "private"
    ws.account(root, "amy", PW, "admin")
    assert ws.login(root, "amy", PW)
    snap = jobs.run(job)["snapshot"]
    dest = tmp_path / "safe"
    key = os.urandom(32)
    backup(root, dest, key)
    new = tmp_path / "restored"
    with pytest.raises(InvalidTag):
        restore(dest, new, os.urandom(32))
    assert not new.exists()
    restore(dest, new, key)
    assert (new / "warehouse" / snap / "data.parquet").is_file()
    with ws.database(new) as db:
        assert not db.execute("select * from sessions").fetchall()
    with pytest.raises(FileExistsError):
        restore(dest, new, key)


def test_sqlite_oracle(job, tmp_path):
    path = tmp_path / "oracle.db"
    with sqlite3.connect(path) as db:
        db.execute(
            "create table bills as select 'a' INVOICE_NUM,'b' VENDOR_ID,'USD' INVOICE_CURRENCY_CODE,'10.00' INVOICE_AMOUNT,'2025-01-15' CHECK_DATE"
        )
    assert not jobs.run(
        dict(job, kind="sqlite", profile="oracle", view="bills", file=path)
    )["alerts"]


def test_pg(job, tmp_path, monkeypatch):
    pytest.importorskip("psycopg")
    pgserver = pytest.importorskip("pgserver")
    import psycopg

    import subprocess, socket, secrets
    from pathlib import Path

    tools = Path(pgserver.__file__).parent / "pginstall" / "bin"
    folder = tmp_path / "pg"
    password = secrets.token_hex()
    secret = tmp_path / "password"
    secret.write_text(password + "\n")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    subprocess.run(
        [
            tools / "initdb",
            "-D",
            folder,
            "-U",
            "postgres",
            "-A",
            "scram-sha-256",
            "--pwfile",
            secret,
        ],
        check=True,
    )
    dsn = f"postgresql://postgres:{password}@127.0.0.1:{port}/postgres"
    ctl = [tools / "pg_ctl", "-D", folder, "-w"]
    subprocess.run(
        [
            *ctl,
            "-l",
            tmp_path / "pg.log",
            "-o",
            f"-h 127.0.0.1 -p {port} -c unix_socket_directories=''",
            "start",
        ],
        check=True,
    )
    try:
        monkeypatch.setenv("COSTLEAK_PG_DSN", dsn)
        with psycopg.connect(dsn) as db:
            db.execute(
                "create view payments as select 'USD' as cur, 90.01::numeric as net"
            )
        assert (
            jobs.run(
                dict(
                    job,
                    kind="postgres",
                    view="public.payments",
                    mapping={"currency": "cur", "total_amount": "net"},
                )
            )["alerts"][0]["net"]
            == "90.01"
        )
    finally:
        subprocess.run([*ctl, "stop"], check=True)


def test_invalid_job(job):
    with pytest.raises(ValueError):
        jobs.ingest(dict(job, profile="oracle"))
    assert wh.catalog() == []


def test_screen(tmp_path):
    parts = []
    for i in range(2):
        p = tmp_path / f"input{i}.parquet"
        pl.DataFrame(
            {
                "currency": ["USD", "EUR", "USD", None],
                "supplier_id": ["A"] * 4,
                "invoice_id": ["I", "I", None, "I"],
                "total_amount": [
                    Decimal("999999999999999999.99"),
                    Decimal("-1.00"),
                    Decimal("0.02"),
                    None,
                ],
            },
            schema_overrides={"total_amount": pl.Decimal(20, 2)},
        ).write_parquet(p)
        parts.append(tmp_path / f"out{i}.parquet")
        partitioned.worker(p, parts[-1])
    report = partitioned.reduce_parts(parts)
    assert report["rows"] == 8
    eur, usd, excluded = report["groups"]
    assert eur["extra_references"] == 0 and usd["extra_references"] == 1
    assert usd["net"] == "2000000000000000000.02" and excluded["net"] is None
    with pytest.raises(ValueError):
        partitioned.reduce_parts(parts * 2)


def test_season():
    result = forecast(
        [
            dict(month=f"{y}-{m:02d}", net=str(m))
            for y in [2024, 2025]
            for m in range(1, 13)
        ]
    )
    assert result["seasonal"]["net"] == "1.00" and result["seasonal"]["mae"] == "0.00"
    assert result["seasonal"]["baseline_mae"] != "0.00"


def test_ml_exact_display():
    pytest.importorskip("sklearn")
    high = "999999999999999999.99"
    assert isolation_screen([1] * 40 + [high])[-1]["amount"] == high


def test_mixed_dashboard(job):
    from costleak.enterprise.universal import review

    summary = review(jobs.ingest(job))["report"]["insights"]["totals"][0]
    assert summary["net"] == "10.01" and summary["undated_rows"] == 1
    assert summary["months"] == [["2025-01", "9.99"]]
