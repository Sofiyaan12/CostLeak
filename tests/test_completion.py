import json
from decimal import Decimal
from unittest.mock import MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
import polars as pl
import pytest
from costleak.enterprise import cluster, tenants, workspace, jobs, evaluate
from costleak.ingestion import warehouse


def test_checkpoint_pipeline(tmp_path):
    inputs = []
    for i in range(2):
        path = tmp_path / f"{i}.parquet"
        pl.DataFrame(
            dict(
                currency=["USD", "USD"],
                total_amount=[Decimal("10.01"), Decimal("1.01")],
                supplier_id=["A", "B"],
                invoice_id=["I", str(i)],
            ),
            schema_overrides={"total_amount": pl.Decimal(20, 2)},
        ).write_parquet(path)
        inputs.append(path)
    root = tmp_path / "plan"
    with pytest.raises(ValueError):
        cluster.plan(root, inputs * 2)
    cluster.plan(root, inputs)
    cluster.run_slot(root, 0, 2)
    with pytest.raises(FileNotFoundError):
        cluster.finish(root)
    before = (root / "0.parquet").stat().st_mtime_ns
    result = cluster.local(root, 2, 256)
    assert before == (root / "0.parquet").stat().st_mtime_ns
    assert result["groups"][0] == dict(
        currency="USD", net="22.04", rows=4, eligible=4, extra_references=1
    )
    (root / "1.parquet").write_bytes(b"broken")
    with pytest.raises(ValueError):
        cluster.finish(root)
    cluster.run_slot(root, 1, 2)
    assert cluster.finish(root) == result
    inputs[0].write_bytes(b"invalid")
    with pytest.raises(ValueError):
        cluster.run_slot(root, 0, 2)


def fake(page):
    response = MagicMock()
    response.__enter__.return_value = response
    response.status_code = 200
    response.iter_content.return_value = [json.dumps(page).encode()]
    return response


@pytest.mark.parametrize("kind", ["oracle", "sap"])
def test_pages(tmp_path, monkeypatch, kind):
    monkeypatch.setenv("COSTLEAK_WAREHOUSE", str(tmp_path))
    monkeypatch.setenv(f"COSTLEAK_{kind.upper()}_URL", "https://example.invalid/items")
    monkeypatch.setenv(f"COSTLEAK_{kind.upper()}_TOKEN", "fake")
    row = dict(code="USD", amt="100.01")
    pages = (
        [
            {"items": [row], "hasMore": True},
            {"items": [row], "hasMore": False, "offset": 1},
        ]
        if kind == "oracle"
        else [{"d": {"results": [row], "__next": "?page=2"}}, {"value": [row]}]
    )
    session = MagicMock()
    client = session.return_value.__enter__.return_value
    client.get.side_effect = [fake(p) for p in pages]
    monkeypatch.setattr("requests.Session", session)
    job = dict(
        name="test", kind=kind, mapping=dict(total_amount="amt", currency="code")
    )
    key = jobs.ingest(job)
    assert warehouse.analytics(key)["totals"][0]["net"] == "200.02"
    assert client.get.call_count == 2
    assert client.get.call_args.args[0].endswith(
        "offset=1" if kind == "oracle" else "page=2"
    )
    client.get.side_effect = [fake(pages[0])]
    with pytest.raises(ValueError):
        jobs.ingest(dict(job, max_pages=1))
    assert len(warehouse.catalog()) == 1


def test_evaluator():
    pytest.importorskip("sklearn")
    data = [
        dict(transaction_id=str(i), amount="1", currency="USD", unusual="0")
        for i in range(40)
    ]
    data.append(dict(transaction_id="X", amount="1000", currency="USD", unusual="1"))
    result = evaluate.evaluate(data)["USD"]
    assert result["tp"] == 1 and result["tn"] == 40
    with pytest.raises(ValueError):
        evaluate.evaluate(data * 2)


@pytest.mark.parametrize("invalid", ["..", "A", "a/b", ""])
def test_tenant_names(invalid, tmp_path):
    with pytest.raises(ValueError):
        tenants.tenant_path(tmp_path, invalid)


def test_tenant_sessions(tmp_path):
    clients = []
    for name in ("red", "blue"):
        root = tenants.tenant_path(tmp_path, name)
        workspace.account(root, "operator", "example-only-pass", "admin")
        app = FastAPI()
        app.middleware("http")(workspace.gate(root, 8181, name))
        url = f"http://{name}.localhost:8181"
        clients.append(
            TestClient(
                app, base_url=url, headers={"origin": url}, follow_redirects=False
            )
        )
    red, blue = clients
    assert (
        red.post(
            "/workspace/login",
            data={"user": "operator", "password": "example-only-pass"},
        ).status_code
        == 303
    )
    assert red.get("/workspace/operations").json()["tenant"] == "red"
    assert (
        blue.get(
            "/workspace/operations",
            headers={"cookie": "cl_session_8181=" + red.cookies["cl_session_8181"]},
        ).status_code
        == 401
    )
    assert (
        red.get("/workspace/me", headers={"host": "blue.localhost:8181"}).status_code
        == 403
    )


def test_recovery_drill(tmp_path):
    pytest.importorskip("cryptography")
    fcntl = pytest.importorskip("fcntl")
    from costleak.enterprise.drill import drill

    root = tmp_path / "local"
    workspace.account(root, "local", "test-only-password", "admin")
    key = tmp_path / "key"
    key.write_bytes(b"1" * 32)
    key.chmod(0o600)
    with (root / "workspace.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(BlockingIOError):
            drill(root, tmp_path / "backup", key)
    result = drill(root, tmp_path / "backup", key)
    assert result["restored"] and result["databases"] == 1
