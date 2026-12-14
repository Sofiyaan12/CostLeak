
from datetime import date
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from costleak.core.config import SupplierPriceConfig
from costleak.ingestion.loader import DataLoader
from costleak.detectors.overpayment import (
    SupplierOverpaymentDetector,
)


ROOT = Path(__file__).resolve().parents[1]

SCHEMA = {
    "transaction_id": pl.String,
    "invoice_id": pl.String,
    "supplier_id": pl.String,
    "product_id": pl.String,
    "product_name": pl.String,
    "payment_date": pl.Date,
    "payment_status": pl.String,
    "quantity": pl.Int64,
    "unit_price": pl.Decimal(20, 2),
    "total_amount": pl.Decimal(20, 2),
    "currency": pl.String,
}


def purchase(i, price="100.00", **overrides):

    row = {
        "transaction_id": f"TXN-{i:06d}",
        "invoice_id": f"INV-{i:06d}",
        "supplier_id": f"SUP-{i % 3 + 1}",
        "product_id": "PRD-001",
        "product_name": "Test Product",
        "payment_date": date(2025, 1, 1),
        "payment_status": "Paid",
        "quantity": 10,
        "unit_price": Decimal(price),
        "currency": "INR",
    }

    row.update(overrides)

    row["total_amount"] = (
        row["unit_price"] * row["quantity"]
    )

    return row


def make_df(rows):
    return pl.DataFrame(rows, schema=SCHEMA)


def normal_purchases():
    return [purchase(i) for i in range(1, 11)]


@pytest.fixture
def detector():
    return SupplierOverpaymentDetector()


def test_normal_prices(detector):

    result = detector.detect(
        make_df(normal_purchases())
    )

    assert result.flagged_transactions == 0
    assert result.benchmarked_transactions == 10


def test_inflated_price(detector):

    rows = normal_purchases()
    rows.append(purchase(11, "160.00"))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 1

    assert result.savings_by_currency == {
        "INR": Decimal("600.00")
    }


def test_exact_threshold(detector):

    rows = normal_purchases()
    rows.append(purchase(11, "120.00"))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 0


def test_above_threshold(detector):

    rows = normal_purchases()
    rows.append(purchase(11, "120.01"))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 1

    assert result.savings_by_currency["INR"] == (
        Decimal("200.10")
    )


def test_below_reference_price(detector):

    rows = normal_purchases()
    rows.append(purchase(11, "70.00"))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 0


def test_insufficient_transactions(detector):

    rows = [
        purchase(1),
        purchase(2),
        purchase(3, "200.00"),
    ]

    result = detector.detect(make_df(rows))

    assert result.benchmarked_transactions == 0
    assert result.flagged_transactions == 0


def test_insufficient_suppliers(detector):

    rows = [
        purchase(i, supplier_id="SUP-001")
        for i in range(1, 11)
    ]

    rows.append(
        purchase(
            11,
            "200.00",
            supplier_id="SUP-001",
        )
    )

    result = detector.detect(make_df(rows))

    assert result.benchmarked_transactions == 0
    assert result.flagged_transactions == 0


def test_separate_products(detector):

    rows = normal_purchases()

    rows.extend([
        purchase(
            i,
            "500.00",
            product_id="PRD-002",
        )
        for i in range(11, 21)
    ])

    result = detector.detect(make_df(rows))

    assert result.benchmarks.height == 2
    assert result.flagged_transactions == 0


def test_separate_currencies(detector):

    rows = normal_purchases()

    rows.extend([
        purchase(i, "10.00", currency="USD")
        for i in range(11, 21)
    ])

    rows.append(purchase(21, "150.00"))

    rows.append(
        purchase(22, "15.00", currency="USD")
    )

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 2

    assert result.savings_by_currency == {
        "INR": Decimal("500.00"),
        "USD": Decimal("50.00"),
    }


@pytest.mark.parametrize(
    "status",
    ["Pending", "Failed", "Cancelled"],
)
def test_unpaid_transactions(detector, status):

    rows = normal_purchases()

    rows.append(
        purchase(
            11,
            "200.00",
            payment_status=status,
        )
    )

    result = detector.detect(make_df(rows))

    assert result.eligible_transactions == 10
    assert result.flagged_transactions == 0


def test_duplicate_exclusion(detector):

    rows = normal_purchases()

    inflated = purchase(11, "200.00")

    duplicate = inflated.copy()
    duplicate["transaction_id"] = "TXN-000012"

    rows.extend([inflated, duplicate])

    result = detector.detect(make_df(rows))

    assert result.total_transactions == 12
    assert result.eligible_transactions == 11
    assert result.flagged_transactions == 1

    assert result.savings_by_currency["INR"] == (
        Decimal("1000.00")
    )


def test_zero_price(detector):

    rows = normal_purchases()
    rows.append(purchase(11, "0.00"))

    result = detector.detect(make_df(rows))

    assert result.eligible_transactions == 10
    assert result.flagged_transactions == 0


def test_empty_dataset(detector):

    result = detector.detect(make_df([]))

    assert result.total_transactions == 0
    assert result.flagged_transactions == 0
    assert result.savings_by_currency == {}


def test_custom_threshold():

    detector = SupplierOverpaymentDetector(
        SupplierPriceConfig(
            deviation_threshold=Decimal("0.50")
        )
    )

    rows = normal_purchases()
    rows.append(purchase(11, "140.00"))

    result = detector.detect(make_df(rows))

    assert result.flagged_transactions == 0


@pytest.mark.parametrize(
    "settings",
    [
        {"deviation_threshold": Decimal("0")},
        {"min_reference_transactions": 0},
        {"min_reference_suppliers": 0},
    ],
)
def test_invalid_configuration(settings):

    with pytest.raises(ValueError):
        SupplierPriceConfig(**settings)


def test_shuffled_input(detector):

    rows = normal_purchases()
    rows.append(purchase(11, "180.00"))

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
        original.savings_by_currency
        == shuffled.savings_by_currency
    )


def test_full_synthetic_dataset(detector):

    df = DataLoader().load(
        ROOT / "data/synthetic/supplier_transactions.csv"
    )

    result = detector.detect(df)

    truth = pl.read_csv(
        ROOT / "data/synthetic/supplier_ground_truth.csv",
        schema_overrides={
            "leakage_amount": pl.Decimal(20, 2)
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

    actual_leakage = sum(
        truth["leakage_amount"].to_list(),
        Decimal("0.00"),
    )

    estimated = result.savings_by_currency["INR"]

    relative_error = (
        abs(estimated - actual_leakage)
        / actual_leakage
    )

    assert relative_error <= Decimal("0.10")


@pytest.mark.parametrize(
    "candidate, expected_savings",
    [
        ("120000000000000000.05", None),
        ("120000000000000000.06", None),
        ("120000000000000000.07", Decimal("20000000000000000.02")),
    ],
)
def test_exact_extreme_price_threshold(detector, candidate, expected_savings):
    # All inputs fit the canonical Decimal(20, 2) schema.
    baseline = "100000000000000000.05"
    rows = [purchase(i, baseline, quantity=1) for i in range(1, 11)]
    rows.append(purchase(11, candidate, quantity=1))
    result = detector.detect(make_df(rows))
    assert result.benchmarks["reference_unit_price"].item() == Decimal(baseline)
    assert result.savings_by_currency == (
        {"INR": expected_savings} if expected_savings is not None else {}
    )


@pytest.mark.parametrize(
    "lower, upper, expected",
    [
        ("10.00", "10.01", Decimal("10.00")),
        ("10.01", "10.02", Decimal("10.02")),
        ("999999999999999999.98", "999999999999999999.99",
         Decimal("999999999999999999.98")),
    ],
)
def test_even_group_reference_rounds_half_even(detector, lower, upper, expected):
    rows = [purchase(i, lower, quantity=1) for i in range(1, 6)]
    rows += [purchase(i, upper, quantity=1) for i in range(6, 11)]
    result = detector.detect(make_df(rows))
    assert result.benchmarks["reference_unit_price"].item() == expected
    assert not result.savings_by_currency


def test_fractional_cent_threshold_is_not_rounded_up(detector):
    rows = [purchase(i, "10.01", quantity=1) for i in range(1, 11)]
    rows.append(purchase(11, "12.02", quantity=1))
    rows.append(purchase(12, "12.03", quantity=1))
    result = detector.detect(make_df(rows))
    # 10.01 × 1.20 = 12.012, so both amounts exceed the exact threshold.
    assert result.findings["unit_price"].to_list() == [Decimal("12.03"), Decimal("12.02")]
    assert result.savings_by_currency == {"INR": Decimal("4.03")}
