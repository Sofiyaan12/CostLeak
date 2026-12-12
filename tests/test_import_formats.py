from datetime import date
from decimal import Decimal
import polars as pl
import pytest
from openpyxl import Workbook
from costleak.ingestion.loader import DataLoader
from costleak.core.schema import TRANSACTION_SCHEMA

ROW = {
    "Txn ID": "0007", "Invoice No": "0009", "Date Paid": "2025-12-03",
    "Vendor ID": "0021", "Vendor Name": "Café", "Item Code": "0042",
    "Item Name": "Chair", "Product Category": "Office", "Qty": 3,
    "Price Per Unit": "10.05", "Line Total": "30.15", "Currency Code": "INR",
    "Department Name": "HR", "Payment Mode": "Card", "Payment State": "Paid",
}


def write(path, row):
    if path.suffix == ".xlsx":
        book = Workbook()
        book.active.append(list(row))
        book.active.append(list(row.values()))
        book.save(path)
        book.close()
    elif path.suffix == ".csv":
        pl.DataFrame([row]).write_csv(path)
    else:
        pl.DataFrame([row]).write_parquet(path)


@pytest.mark.parametrize("ext", ["xlsx", "parquet", "csv"])
def test_alias_import(tmp_path, ext):
    path = tmp_path / ("data." + ext)
    write(path, ROW)
    frame = DataLoader().load(path)
    assert dict(frame.schema) == TRANSACTION_SCHEMA
    assert frame.row(0) == ("0007", "0009", date(2025,12,3), "0021", "Café",
                            "0042", "Chair", "Office", 3, Decimal("10.05"),
                            Decimal("30.15"), "INR", "HR", "Card", "Paid")


@pytest.mark.parametrize("ext", ["xlsx", "parquet"])
def test_ambiguous_alias(tmp_path, ext):
    path = tmp_path / ("data." + ext)
    write(path, dict(ROW, supplier_id="999"))
    with pytest.raises(ValueError, match="Ambiguous"):
        DataLoader().load(path)


@pytest.mark.parametrize("ext", ["xlsx", "parquet"])
def test_missing_required(tmp_path, ext):
    path = tmp_path / ("data." + ext)
    write(path, {k:v for k,v in ROW.items() if k != "Qty"})
    with pytest.raises(ValueError, match="quantity"):
        DataLoader().load(path)


def test_typed_parquet(tmp_path):
    row = ROW | {"Date Paid": date(2025,12,3), "Price Per Unit": Decimal("10.05"),
                 "Line Total": Decimal("30.15"), "Other Field": "extra"}
    path = tmp_path / "typed.parquet"
    write(path, row)
    result = DataLoader().load(path).row(0, named=True)
    assert result["payment_date"] == row["Date Paid"]
    assert result["total_amount"] == row["Line Total"]
    assert result["other_field"] == "extra"


def test_duplicate_excel_header(tmp_path):
    path = tmp_path / "duplicate.xlsx"
    book = Workbook()
    book.active.append(["Qty", "Qty"])
    book.active.append([1, 2])
    book.save(path)
    book.close()
    with pytest.raises(ValueError, match="Ambiguous"):
        DataLoader().load(path)
