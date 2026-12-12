import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from costleak.api.main import app
from costleak.core.schema import REQUIRED_COLUMNS

ROOT = "/api/v1/analysis/import/"
CSV = Path("data/synthetic/integrated_transactions.csv")
MAP = {key:key for key in REQUIRED_COLUMNS}


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def send(client, content, action="preview", mapping=None, ext="csv", order="auto"):
    return client.post(ROOT+action, params={"date_order":order},
        files={"file":("ledger."+ext,content,"application/octet-stream")},
        data={"mapping":json.dumps(MAP if mapping is None else mapping)})


def test_manual_analysis(client):
    src = CSV.read_bytes().replace(b"supplier_id", b"Payee key", 1)
    p = send(client,src).json()
    assert len(p["rows"]) == 5 and "supplier_id" not in p["suggested"]
    m = dict(p["suggested"],supplier_id="Payee key")
    assert send(client,src,"validate",m).json()["count"] == 10700
    result = send(client,src,"analyze",m).json()
    assert result["transactions"] == 10700 and result["findings"] == 310
    assert result["evidence_verified"]


@pytest.mark.parametrize("m",[{},dict(MAP,quantity="supplier_id"),dict(MAP,quantity="missing")])
def test_mapping_required(client,m):
    assert send(client,CSV.read_bytes(),"analyze",m).status_code == 422


def test_csv_duplicate(client):
    assert send(client,b"Qty,Qty\n1,2\n").status_code == 422


def test_alias_conflict(client):
    assert send(client,b"Qty,quantity\n1,2\n").json()["suggested"] == {}


def test_empty(client):
    assert send(client,b"").status_code == 422


def test_wrong_type(client):
    assert send(client,b"Bad",ext="xls").status_code == 415


def test_date_order(client):
    data = (",".join(REQUIRED_COLUMNS)+"\n001,002,03/04/2025,003,Acme,004,Pen,Office,2,3.00,6.00,INR,IT,Card,Paid\n").encode()
    assert send(client,data,"validate").status_code == 422
    assert send(client,data,"validate",order="DMY").json()["currencies"] == ["INR"]
    assert send(client,data.replace(b"Acme",b""),"validate",order="DMY").json()["diagnostics"]["fields"][0]["sample_rows"] == [1]


@pytest.mark.parametrize("ext",["xlsx","parquet"])
def test_other_formats(client,ext):
    import polars as pl
    from openpyxl import Workbook
    buffer = io.BytesIO()
    row = ["001","002","2025-03-31","003","Acme","004","Pen","Office","2","3.00","6.00","INR","IT","Card","Paid"]
    headers = ["Customer reference",*REQUIRED_COLUMNS[1:]]
    if ext=="xlsx":
        book = Workbook()
        book.active.append(headers)
        book.active.append(row)
        book.save(buffer)
        book.close()
    else:
        pl.DataFrame([dict(zip(headers,row))]).write_parquet(buffer)
    data = buffer.getvalue()
    assert send(client,data,ext=ext).json()["rows"][0][0]=="001"
    assert send(client,data,"validate",dict(MAP,transaction_id=headers[0]),ext).json()["count"]==1


@pytest.mark.parametrize("field,bad", [("currency","$"),("quantity","2.5")])
def test_invalid_row_number(client,field,bad):
    row = ["001","002","2025-03-31","003","Acme","004","Pen","Office","2","3.00","6.00","INR","IT","Card","Paid"]
    row[REQUIRED_COLUMNS.index(field)] = bad
    data = (",".join(REQUIRED_COLUMNS)+"\n"+",".join(row)+"\n").encode()
    response = send(client,data,"validate")
    assert response.status_code == 422
    assert "data row 1" in response.json()["detail"]
