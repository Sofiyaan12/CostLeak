"""Exact recurring financial boundaries on synthetic transactions."""
from datetime import date, timedelta
from decimal import Decimal

import polars as pl
import pytest
from fastapi.testclient import TestClient

from costleak.api.main import app
from costleak.detectors.recurring import RecurringExpenseDetector
from costleak.ingestion import warehouse
from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator


def make_frame(*series):
    rows = []
    for group, payments in enumerate(series):
        for entry, price in enumerate(payments):
            rows.append({
                "transaction_id": f"TX{group}-{entry}",
                "invoice_id": f"INV{group}-{entry}",
                "payment_date": date(2025, 1, 1) + timedelta(days=30 * entry),
                "supplier_id": f"S{group}", "supplier_name": f"Vendor {group}",
                "product_id": f"P{group}", "product_name": f"Plan {group}",
                "category": "Subscription - Analytics", "quantity": 1,
                "unit_price": price, "total_amount": price, "currency": "USD",
                "department": "Finance", "payment_method": "Card",
                "payment_status": "Paid",
            })
    return DataLoader.apply_schema(pl.DataFrame(rows))


@pytest.mark.parametrize("outside", ["9.04", "11.06"])
def test_exact_tolerance_rejects_half_cent_outside(outside):
    df = make_frame(["10.05"] * 5 + [outside])
    assert RecurringExpenseDetector().detect(df).recurring_subscriptions == 0


@pytest.mark.parametrize("inside", ["9.05", "11.05"])
def test_exact_tolerance_accepts_inside(inside):
    df = make_frame(["10.05"] * 5 + [inside])
    assert RecurringExpenseDetector().detect(df).recurring_subscriptions == 1


def test_monthly_amount_is_exact_near_admitted_limit():
    price = "999999999999999999.99"
    df = make_frame([price] * 6)
    assert DataValidator().validate(df).is_valid
    out = RecurringExpenseDetector().detect(df)
    assert out.monthly_spend_by_currency == {"USD": Decimal(price)}
    assert out.annual_spend_by_currency == {"USD": Decimal(price) * 12}


@pytest.mark.parametrize("low, high, display, annualized",
                         [("10.00", "10.01", "10.00", "120.06"),
                          ("10.01", "10.02", "10.02", "120.18")])
def test_even_median_rounding_only_for_monthly_display(low, high, display, annualized):
    out = RecurringExpenseDetector().detect(make_frame([low] * 3 + [high] * 3))
    assert out.monthly_spend_by_currency == {"USD": Decimal(display)}
    assert out.annual_spend_by_currency == {"USD": Decimal(annualized)}


def test_annualized_pair_selection_uses_unrounded_basis():
    # Four series display 10.00, but the first series is more expensive than
    # the other three. It must not become their cheaper half merely by ID.
    out = RecurringExpenseDetector().detect(make_frame(
        ["10.00"] * 3 + ["10.01"] * 3, ["10.00"] * 6, ["10.00"] * 6, ["10.00"] * 6,
    ))
    assert out.redundancy_candidates == 6
    assert out.review_exposure_by_currency == {"USD": Decimal("360.00")}


def test_api_recurring_high_value_at_exact_tolerance_boundary(tmp_path, monkeypatch):
    df = make_frame(
        ["100000000000000000.05"] * 5 + ["110000000000000000.05"],
        ["200000000000000000.00"] * 6,
    )
    assert DataValidator().validate(df).is_valid
    monkeypatch.setenv("COSTLEAK_WAREHOUSE", str(tmp_path))
    key = warehouse.save(df, {"name": "Synthetic exact tolerance", "rows": df.height})
    with TestClient(app) as client:
        response = client.post(f"/api/v1/warehouse/analyze/{key}")
    assert response.status_code == 200
    assert response.json()["financial_kpis"][0]["annualized_review_exposure"] == "1200000000000000000.60"
