import pytest
from costleak.ingestion.csv_headers import normalize_csv_headers as normalize


def test_aliases_preserve_body():
    body = b'001,"A, B",2,100.00\r\n'
    assert normalize(b'\xef\xbb\xbfTxn ID,Vendor Name,Qty,Line Total\r\n' + body) == (
        b'transaction_id,supplier_name,quantity,total_amount\r\n' + body)


def test_canonical_unchanged():
    data = b'transaction_id,invoice_id\n001,002\n'
    assert normalize(data) == data


def test_keep_unknown():
    assert normalize(b'Invoice No,"Other, Field"\n1,2\n') == (
        b'invoice_id,"Other, Field"\n1,2\n')


@pytest.mark.parametrize("header", [b"vendor_id,supplier_id", b"Qty,Quantity", b"Qty,Qty", b'"abc'])
def test_invalid_headers(header):
    with pytest.raises(ValueError):
        normalize(header + b"\n1,2\n")


def test_upload_aliases():
    from fastapi.testclient import TestClient
    from costleak.api.main import app
    from pathlib import Path
    data = Path("data/synthetic/integrated_transactions.csv").read_bytes()
    head, _, body = data.partition(b"\n")
    changed = head.replace(b"supplier_id", b"Vendor ID").replace(b"quantity", b"Qty")
    assert changed != head
    with TestClient(app) as client:
        def upload(payload):
            return client.post("/api/v1/analysis/upload", files={"file": ("input.csv", payload, "text/csv")})
        a = upload(data)
        b = upload(changed + b"\n" + body)
        assert a.status_code == b.status_code == 200
        for key in ("financial_kpis", "findings", "investigation_cases", "transactions", "evidence_records"):
            assert a.json()[key] == b.json()[key]
        assert b.json()["evidence_verified"] is True
        assert upload(b"Qty,quantity\n1,2\n").status_code == 422


def test_current_version():
    from fastapi.testclient import TestClient
    from costleak.api.main import app
    from costleak.version import VERSION
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json()["version"] == app.version == VERSION
