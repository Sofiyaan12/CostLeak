import pytest

from costleak.ingestion.schema_intelligence import (
    recognize,
    normalize,
)


@pytest.mark.parametrize("header,expected", [
    ("Vendor Name", "supplier_name"),
    ("Invoice Reference", "invoice_id"),
    ("Net Payment Amount", "total_amount"),
    ("Zahlungsdatum", "payment_date"),
    ("Montant payé", "total_amount"),
    ("Fecha de pago", "payment_date"),
    ("Cost Centre", "department"),
    ("Cantidad", "quantity"),
    ("Währung", "currency"),
    ("Prix unitaire", "unit_price"),
    ("Invoce Number", "invoice_id"),
])
def test_recognition(header, expected):
    result = recognize([header])[0]
    assert result["candidates"][0]["field"] == expected
    assert result["requires_confirmation"] is True


@pytest.mark.parametrize("header", [
    "Voucher Number",
    "Contract Number",
    "Unrelated Notes",
    "",
])
def test_unknown_columns(header):
    assert recognize([header])[0]["candidates"] == []


def test_normalization():
    assert normalize("Montant Payé") == "montant paye"
    assert normalize("Vendor_Name") == "vendor name"


def test_multiple_columns():
    result = recognize([
        "Vendor Name",
        "Fecha de pago",
        "Amount",
    ])
    assert len(result) == 3


def test_exact_score():
    result = recognize(["supplier_name"])[0]
    assert result["candidates"][0]["score"] == 1.0
