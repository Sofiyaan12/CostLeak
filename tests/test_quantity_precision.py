"""Independent CL-003 detector and CSV upload contract regressions."""
from decimal import Decimal
from fractions import Fraction
import csv
import io
from pathlib import Path

import polars as pl
import pytest
from fastapi.testclient import TestClient

from costleak.api.main import app
from costleak.detectors.anomaly import StatisticalAnomalyDetector
from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator

CASES = {
    "one-extra-unit": ([2**53] * 29 + [2**53 + 1], "100.00",
                       "100.00", "9007199254740992.00", "1.00"),
    "half-cent": ([1] * 17 + [2] * 16 + [10], "0.01",
                  "0.09", "1.50", "8.50"),
    "wide-quantity": ([1] * 29 + [2_000_000_000_000_000_000], "0.01",
                      "19999999999999999.99", "1.00", "1999999999999999999.00"),
}


def rows(quantities, price):
    return [
        dict(
            transaction_id=f"T{i:03}", invoice_id=f"I{i:03}", supplier_id="S1",
            supplier_name="Synthetic Supplier", product_id="P1", product_name="Box",
            category="Hardware", department="Ops", payment_date="2025-01-01",
            payment_status="Paid", payment_method="Card", quantity=q,
            unit_price=price, total_amount=str(Decimal(price) * q), currency="USD",
        )
        for i, q in enumerate(quantities)
    ]


def csv_bytes(quantities, price):
    data = rows(quantities, price)
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=list(data[0]))
    writer.writeheader()
    writer.writerows(data)
    return out.getvalue().encode()


@pytest.mark.parametrize("case", CASES)
def test_detector_exposure_and_quantity(case):
    quantities, price, exposure, median, excess = CASES[case]
    frame = DataLoader.apply_schema(pl.DataFrame(rows(quantities, price)))
    assert DataValidator().validate(frame).is_valid
    result = StatisticalAnomalyDetector().detect(frame)
    assert result.findings["transaction_id"].to_list() == [f"T{len(quantities)-1:03}"]
    assert result.exposure_by_currency == {"USD": Decimal(exposure)}
    assert Decimal(str(result.findings["median_quantity"].item())) == Decimal(median)
    assert Decimal(str(result.findings["excess_quantity"].item())) == Decimal(excess)


@pytest.mark.parametrize("case", CASES)
def test_upload_exposure(case):
    quantities, price, exposure, _, _ = CASES[case]
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/api/v1/analysis/upload",
                               files={"file": (f"{case}.csv", csv_bytes(quantities, price), "text/csv")})
    assert response.status_code == 200, response.text
    kpi = response.json()["financial_kpis"][0]
    assert kpi["affected_transactions"] == 1
    assert kpi["raw_exposure"] == kpi["reconciled_exposure"] == exposure


@pytest.mark.parametrize("difference", [349999, 350000, 350001, 599999, 600000,
                                       600001, 999999, 1000000, 1000001])
def test_modified_z_strict_cutoff_and_inclusive_severity(difference):
    history = [32551] * 10 + [100000] * 11 + [167449] * 10
    values = history + [100000 + difference]
    z = Fraction(67449, 100000) * Fraction(difference, 67449)
    expected = [] if z <= Fraction("3.5") else [
        "Critical" if z >= 10 else "High" if z >= 6 else "Medium"
    ]
    frame = DataLoader.apply_schema(pl.DataFrame(rows(values, "1.00")))
    result = StatisticalAnomalyDetector().detect(frame)
    assert result.findings["severity"].to_list() == expected


@pytest.mark.parametrize("quantity, expected", [(19, []), (20, []), (21, ["Review"])])
def test_iqr_fence_strict_when_mad_zero(quantity, expected):
    values = [10] * 20 + [14] * 10 + [quantity]
    frame = DataLoader.apply_schema(pl.DataFrame(rows(values, "1.00")))
    result = StatisticalAnomalyDetector().detect(frame)
    assert result.findings["severity"].to_list() == expected


def test_exact_quartiles_median_and_mad_at_large_offset():
    # Same quartile structure as [1,2,3,10]; Type 7 Q1=1.75, Q3=4.75,
    # median=2.5 and MAD=1; only their location shifts by offset.
    from costleak.core.config import AnomalyConfig
    offset = 2**53
    data = [offset + q for q in [1, 2, 3, 10]]
    frame = DataLoader.apply_schema(pl.DataFrame(rows(data, "1.00")))
    row = StatisticalAnomalyDetector(
        AnomalyConfig(min_reference_transactions=4)
    ).detect(frame).benchmarks.row(0, named=True)
    assert row["q1"] == Decimal(offset) + Decimal("1.75")
    assert row["median_quantity"] == Decimal(offset) + Decimal("2.50")
    assert row["q3"] == Decimal(offset) + Decimal("4.75")
    assert row["mad"] == Decimal("1.00")
