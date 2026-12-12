import pytest
import polars as pl
from costleak.core.schema import REQUIRED_COLUMNS
from costleak.ingestion.diagnostics import check_required_data, MissingDataError


def frame(n=2):
    return pl.DataFrame({k: ["PRIVATE"] * n for k in REQUIRED_COLUMNS})


def report(df):
    with pytest.raises(MissingDataError) as exc:
        check_required_data(df)
    assert "PRIVATE" not in str(exc.value)
    return exc.value.diagnostics


def test_complete_and_extra():
    check_required_data(frame().with_columns(pl.lit(None).alias("extra")))


def test_empty_rows():
    assert report(frame().head(0))["data_rows"] == 0


def test_missing_all():
    assert report(pl.DataFrame({"other":[1]}))["missing_columns"] == list(REQUIRED_COLUMNS)


@pytest.mark.parametrize("value", [None, "", "   ", "\t", "\u00a0"])
def test_blank_values(value):
    df = frame().with_columns(pl.Series("supplier_name", ["PRIVATE", value]))
    assert report(df)["fields"] == [{"column":"supplier_name","count":1,"sample_rows":[2]}]


def test_nan_and_zero():
    df = frame().with_columns(pl.Series("quantity", [0.0,float("nan")]))
    assert report(df)["fields"][0]["sample_rows"] == [2]


def test_multiple_and_limit():
    df = frame(9).drop("currency").with_columns(pl.lit(None).alias("quantity"))
    result = report(df)
    assert result["missing_columns"] == ["currency"]
    assert result["fields"] == [{"column":"quantity","count":9,"sample_rows":[1,2,3,4,5]}]


def test_upload_diagnostics():
    from costleak.api.main import app
    from fastapi.testclient import TestClient
    with TestClient(app) as client:
        r = client.post("/api/v1/analysis/upload", files={"file": (
            "example.csv", b"Vendor Name,Qty,Line Total\nPRIVATE,,  \n,2,12.00\n", "text/csv")})
    assert r.status_code == 422
    assert "PRIVATE" not in r.text
    body = r.json()
    assert isinstance(body["detail"], str)
    diagnostics = body["diagnostics"]
    assert "transaction_id" in diagnostics["missing_columns"]
    assert {x["column"]:x["sample_rows"] for x in diagnostics["fields"]} == {
        "supplier_name":[2], "quantity":[1], "total_amount":[1]}
