
from datetime import date
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from costleak.core.config import AnomalyConfig
from costleak.ingestion.loader import DataLoader
from costleak.detectors.anomaly import (
    StatisticalAnomalyDetector,
)


ROOT = Path(__file__).resolve().parents[1]


SCHEMA = {
    "transaction_id": pl.String,
    "invoice_id": pl.String,
    "supplier_id": pl.String,
    "product_id": pl.String,
    "product_name": pl.String,
    "department": pl.String,
    "currency": pl.String,
    "payment_date": pl.Date,
    "payment_status": pl.String,
    "quantity": pl.Int64,
    "unit_price": pl.Decimal(20, 2),
    "total_amount": pl.Decimal(20, 2),
}


def purchase(i, quantity=50, **overrides):

    row = {
        "transaction_id": f"TXN-{i:06d}",
        "invoice_id": f"INV-{i:06d}",
        "supplier_id": f"SUP-{i % 3 + 1}",
        "product_id": "PRD-001",
        "product_name": "Test Product",
        "department": "Operations",
        "currency": "INR",
        "payment_date": date(2025, 1, 1),
        "payment_status": "Paid",
        "quantity": quantity,
        "unit_price": Decimal("100.00"),
    }

    row.update(overrides)

    row["total_amount"] = (
        row["unit_price"] * row["quantity"]
    )

    return row


def make_df(rows):

    return pl.DataFrame(
        rows,
        schema=SCHEMA,
    )


def normal_purchases():

    quantities = [40, 45, 50, 55, 60] * 6

    return [
        purchase(i, quantity=q)
        for i, q in enumerate(
            quantities,
            start=1,
        )
    ]


@pytest.fixture
def detector():

    return StatisticalAnomalyDetector()


def test_normal_quantities(detector):

    result = detector.detect(
        make_df(normal_purchases())
    )

    assert result.flagged_transactions == 0
    assert result.benchmarked_transactions == 30


def test_extreme_quantity(detector):

    rows = normal_purchases()
    rows.append(purchase(31, quantity=500))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 1

    assert result.exposure_by_currency == {
        "INR": Decimal("45000.00")
    }


def test_critical_severity(detector):

    rows = normal_purchases()
    rows.append(purchase(31, quantity=500))

    result = detector.detect(make_df(rows))

    assert result.findings[
        "severity"
    ].to_list() == ["Critical"]


def test_high_severity(detector):

    rows = normal_purchases()
    rows.append(purchase(31, quantity=100))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 1

    assert result.findings[
        "severity"
    ].to_list() == ["High"]


def test_medium_severity(detector):

    rows = normal_purchases()
    rows.append(purchase(31, quantity=80))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 1

    assert result.findings[
        "severity"
    ].to_list() == ["Medium"]


def test_low_quantity_not_flagged(detector):

    rows = normal_purchases()
    rows.append(purchase(31, quantity=1))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 0


def test_insufficient_reference_records(detector):

    rows = [
        purchase(i, quantity=50)
        for i in range(1, 10)
    ]

    rows.append(purchase(10, quantity=500))

    result = detector.detect(make_df(rows))

    assert result.benchmarked_transactions == 0
    assert result.flagged_transactions == 0


def test_constant_baseline(detector):

    rows = [
        purchase(i, quantity=50)
        for i in range(1, 31)
    ]

    rows.append(purchase(31, quantity=500))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 1

    assert result.findings[
        "detection_method"
    ].to_list() == [
        "Constant baseline deviation"
    ]

    assert result.findings[
        "modified_z_score"
    ].to_list() == [None]


def test_constant_normal_quantities(detector):

    rows = [
        purchase(i, quantity=50)
        for i in range(1, 31)
    ]

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 0


def test_zero_mad_iqr_fallback(detector):

    quantities = [50] * 20 + [60] * 10

    rows = [
        purchase(i, quantity=q)
        for i, q in enumerate(
            quantities,
            start=1,
        )
    ]

    rows.append(purchase(31, quantity=500))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 1

    assert result.findings[
        "detection_method"
    ].to_list() == ["IQR fallback"]


def test_separate_departments(detector):

    rows = normal_purchases()

    rows.extend([
        purchase(
            i,
            quantity=500,
            department="Manufacturing",
        )
        for i in range(31, 61)
    ])

    result = detector.detect(make_df(rows))

    assert result.benchmarks.height == 2
    assert result.flagged_transactions == 0


def test_separate_products(detector):

    rows = normal_purchases()

    rows.extend([
        purchase(
            i,
            quantity=500,
            product_id="PRD-002",
        )
        for i in range(31, 61)
    ])

    result = detector.detect(make_df(rows))

    assert result.benchmarks.height == 2
    assert result.flagged_transactions == 0


def test_separate_currencies(detector):

    rows = normal_purchases()

    rows.extend([
        purchase(
            i,
            quantity=50,
            currency="USD",
            unit_price=Decimal("10.00"),
        )
        for i in range(31, 61)
    ])

    rows.append(
        purchase(61, quantity=500)
    )

    rows.append(
        purchase(
            62,
            quantity=500,
            currency="USD",
            unit_price=Decimal("10.00"),
        )
    )

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 2

    assert result.exposure_by_currency == {
        "INR": Decimal("45000.00"),
        "USD": Decimal("4500.00"),
    }


@pytest.mark.parametrize(
    "status",
    ["Pending", "Failed", "Cancelled"],
)
def test_unpaid_transactions(detector, status):

    rows = normal_purchases()

    rows.append(
        purchase(
            31,
            quantity=500,
            payment_status=status,
        )
    )

    result = detector.detect(make_df(rows))

    assert result.eligible_transactions == 30
    assert result.flagged_transactions == 0


def test_duplicate_exclusion(detector):

    rows = normal_purchases()

    anomaly = purchase(31, quantity=500)

    duplicate = anomaly.copy()
    duplicate["transaction_id"] = "TXN-000032"

    rows.extend([anomaly, duplicate])

    result = detector.detect(make_df(rows))

    assert result.total_transactions == 32
    assert result.eligible_transactions == 31
    assert result.flagged_transactions == 1


def test_zero_quantity(detector):

    rows = normal_purchases()
    rows.append(purchase(31, quantity=0))

    result = detector.detect(make_df(rows))

    assert result.eligible_transactions == 30
    assert result.flagged_transactions == 0


def test_empty_dataset(detector):

    result = detector.detect(make_df([]))

    assert result.total_transactions == 0
    assert result.flagged_transactions == 0
    assert result.exposure_by_currency == {}


def test_custom_threshold():

    detector = StatisticalAnomalyDetector(
        AnomalyConfig(
            modified_z_threshold=100.0
        )
    )

    rows = normal_purchases()
    rows.append(purchase(31, quantity=500))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 0


@pytest.mark.parametrize(
    "settings",
    [
        {"modified_z_threshold": 0},
        {"iqr_multiplier": 0},
        {"min_reference_transactions": 3},
    ],
)
def test_invalid_configuration(settings):

    with pytest.raises(ValueError):

        AnomalyConfig(**settings)


def test_shuffled_input(detector):

    rows = normal_purchases()
    rows.append(purchase(31, quantity=500))

    df = make_df(rows)

    original = detector.detect(df)

    shuffled = detector.detect(
        df.sample(
            fraction=1.0,
            shuffle=True,
            seed=42,
        )
    )

    assert original.findings.equals(
        shuffled.findings
    )

    assert (
        original.exposure_by_currency
        == shuffled.exposure_by_currency
    )


def test_full_synthetic_dataset(detector):

    df = DataLoader().load(
        ROOT / "data/synthetic/anomaly_transactions.csv"
    )

    result = detector.detect(df)

    truth = pl.read_csv(
        ROOT / "data/synthetic/anomaly_ground_truth.csv",
        schema_overrides={
            "injected_excess_amount": pl.Decimal(20, 2)
        },
    )

    predicted = set(
        result.findings["transaction_id"].to_list()
    )

    actual = set(
        truth["transaction_id"].to_list()
    )

    assert predicted == actual
    assert result.flagged_transactions == 100

    actual_excess = sum(
        truth["injected_excess_amount"].to_list(),
        Decimal("0.00"),
    )

    estimated = result.exposure_by_currency["INR"]

    relative_error = (
        abs(estimated - actual_excess)
        / actual_excess
    )

    assert relative_error <= Decimal("0.10")
