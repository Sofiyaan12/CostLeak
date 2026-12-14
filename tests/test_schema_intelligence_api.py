from fastapi.testclient import TestClient

from costleak.api.main import app


def preview(content):
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analysis/import/preview",
            files={
                "file": (
                    "enterprise.csv",
                    content.encode("utf-8"),
                    "text/csv",
                )
            },
        )
        assert response.status_code == 200
        return response.json()


def test_multilingual_preview():
    result = preview(
        "Zahlungsdatum,Montant payé,Vendor Name\n"
        "2026-01-01,500,Example Supplier\n"
    )

    recognized = {
        item["column"]: item
        for item in result["schema_intelligence"]
    }

    assert recognized["Zahlungsdatum"]["candidates"][0]["field"] == "payment_date"
    assert recognized["Montant payé"]["candidates"][0]["field"] == "total_amount"
    assert recognized["Vendor Name"]["candidates"][0]["field"] == "supplier_name"


def test_ambiguous_financial_meaning():
    result = preview(
        "Amount,Voucher Number\n"
        "500,A001\n"
    )

    assert result["suggested"] == {}

    recognized = {
        item["column"]: item
        for item in result["schema_intelligence"]
    }

    assert recognized["Amount"]["requires_confirmation"]
    assert recognized["Voucher Number"]["candidates"] == []


def test_existing_mapping_preserved():
    result = preview(
        "Vendor Name,Qty,Invoice No\n"
        "Example Supplier,5,INV001\n"
    )

    assert result["suggested"] == {
        "supplier_name": "Vendor Name",
        "quantity": "Qty",
        "invoice_id": "Invoice No",
    }
