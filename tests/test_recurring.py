
from datetime import date
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from costleak.core.config import RecurringExpenseConfig
from costleak.ingestion.loader import DataLoader
from costleak.detectors.recurring import (
    RecurringExpenseDetector,
)


ROOT = Path(__file__).resolve().parents[1]


SCHEMA = {
    "transaction_id": pl.String,
    "invoice_id": pl.String,
    "supplier_id": pl.String,
    "supplier_name": pl.String,
    "product_id": pl.String,
    "product_name": pl.String,
    "department": pl.String,
    "category": pl.String,
    "currency": pl.String,
    "payment_date": pl.Date,
    "payment_status": pl.String,
    "total_amount": pl.Decimal(20, 2),
}


def subscription(
    index=1,
    amount="10000.00",
    months=12,
    department="Finance",
    category="Subscription - Analytics",
    currency="INR",
    year=2025,
):

    return [

        {
            "transaction_id": (
                f"TXN-{index:03d}-{month:02d}"
            ),

            "invoice_id": (
                f"INV-{index:03d}-{month:02d}"
            ),

            "supplier_id": f"SUP-{index:03d}",

            "supplier_name": f"Vendor {index}",

            "product_id": f"PRD-{index:03d}",

            "product_name": f"Service {index}",

            "department": department,

            "category": category,

            "currency": currency,

            "payment_date": date(year, month, 15),

            "payment_status": "Paid",

            "total_amount": Decimal(amount),
        }

        for month in range(1, months + 1)

    ]


def make_df(rows):

    return pl.DataFrame(
        rows,
        schema=SCHEMA,
    )


@pytest.fixture
def detector():

    return RecurringExpenseDetector()


def test_monthly_subscription(detector):

    result = detector.detect(
        make_df(subscription())
    )

    assert result.recurring_subscriptions == 1

    assert result.recurring_payments == 12

    assert result.monthly_spend_by_currency == {
        "INR": Decimal("10000.00")
    }

    assert result.annual_spend_by_currency == {
        "INR": Decimal("120000.00")
    }


def test_minimum_payments(detector):

    result = detector.detect(
        make_df(subscription(months=6))
    )

    assert result.recurring_subscriptions == 1


def test_insufficient_payments(detector):

    result = detector.detect(
        make_df(subscription(months=5))
    )

    assert result.recurring_subscriptions == 0


def test_missing_billing_month(detector):

    rows = subscription()

    rows.pop(5)

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 0


def test_irregular_payment_dates(detector):

    rows = subscription()

    rows[4]["payment_date"] = date(
        2025, 5, 25
    )

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 0


def test_amount_within_tolerance(detector):

    rows = subscription()

    rows[0]["total_amount"] = Decimal("10500.00")

    rows[1]["total_amount"] = Decimal("9500.00")

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 1


def test_exact_amount_tolerance(detector):

    rows = subscription()

    rows[0]["total_amount"] = Decimal("11000.00")

    rows[1]["total_amount"] = Decimal("9000.00")

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 1


def test_amount_outside_tolerance(detector):

    rows = subscription()

    rows[0]["total_amount"] = Decimal("15000.00")

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 0


def test_redundancy_pair(detector):

    rows = subscription(index=1, amount="25000")

    rows += subscription(index=2, amount="18000")

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 2

    assert result.redundancy_candidates == 1

    assert result.review_exposure_by_currency == {
        "INR": Decimal("216000.00")
    }


def test_different_departments(detector):

    rows = subscription(index=1)

    rows += subscription(
        index=2,
        department="IT",
    )

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 2

    assert result.redundancy_candidates == 0


def test_different_categories(detector):

    rows = subscription(index=1)

    rows += subscription(
        index=2,
        category="Subscription - CRM",
    )

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 2

    assert result.redundancy_candidates == 0


def test_separate_currencies(detector):

    rows = subscription(
        index=1,
        amount="10000",
        currency="INR",
    )

    rows += subscription(
        index=2,
        amount="100",
        currency="USD",
    )

    result = detector.detect(make_df(rows))

    assert result.redundancy_candidates == 0

    assert result.annual_spend_by_currency == {
        "INR": Decimal("120000.00"),
        "USD": Decimal("1200.00"),
    }


def test_non_overlapping_billing_periods(detector):

    rows = subscription(index=1, year=2024)

    rows += subscription(index=2, year=2025)

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 2

    assert result.redundancy_candidates == 0


def test_non_subscription_category(detector):

    rows = subscription(
        index=1,
        category="Office Supplies",
    )

    rows += subscription(
        index=2,
        category="Office Supplies",
    )

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 2

    assert result.redundancy_candidates == 0


@pytest.mark.parametrize(
    "status",
    ["Pending", "Failed", "Cancelled"],
)
def test_unpaid_transactions(detector, status):

    rows = subscription()

    for row in rows:

        row["payment_status"] = status

    result = detector.detect(make_df(rows))

    assert result.eligible_transactions == 0

    assert result.recurring_subscriptions == 0


def test_duplicate_exclusion(detector):

    rows = subscription()

    duplicate = rows[0].copy()

    duplicate["transaction_id"] = "ZZZ-DUPLICATE"

    rows.append(duplicate)

    result = detector.detect(make_df(rows))

    assert result.total_transactions == 13

    assert result.eligible_transactions == 12

    assert result.recurring_payments == 12

    assert result.recurring_subscriptions == 1


def test_zero_amount(detector):

    result = detector.detect(
        make_df(subscription(amount="0.00"))
    )

    assert result.eligible_transactions == 0

    assert result.recurring_subscriptions == 0


def test_empty_dataset(detector):

    result = detector.detect(make_df([]))

    assert result.total_transactions == 0

    assert result.recurring_subscriptions == 0

    assert result.redundancy_candidates == 0

    assert result.monthly_spend_by_currency == {}

    assert result.review_exposure_by_currency == {}


def test_no_double_counting(detector):

    rows = subscription(
        index=1,
        amount="30000",
    )

    rows += subscription(
        index=2,
        amount="20000",
    )

    rows += subscription(
        index=3,
        amount="10000",
    )

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 3

    assert result.redundancy_candidates == 3

    # The lowest-cost subscription appears in
    # two pairs but must be counted only once.

    assert result.review_exposure_by_currency == {
        "INR": Decimal("360000.00")
    }


def test_payment_evidence(detector):

    result = detector.detect(
        make_df(subscription())
    )

    evidence = result.payment_evidence

    assert evidence.height == 12

    assert evidence["transaction_id"].n_unique() == 12

    assert evidence["series_id"].n_unique() == 1

    assert evidence["interval_days"].null_count() == 1


def test_custom_minimum_payments():

    detector = RecurringExpenseDetector(
        RecurringExpenseConfig(
            min_payments=8
        )
    )

    result = detector.detect(
        make_df(subscription(months=6))
    )

    assert result.recurring_subscriptions == 0


def test_custom_amount_tolerance():

    detector = RecurringExpenseDetector(
        RecurringExpenseConfig(
            amount_tolerance=Decimal("0.05")
        )
    )

    rows = subscription()

    rows[0]["total_amount"] = Decimal("10800.00")

    result = detector.detect(make_df(rows))

    assert result.recurring_subscriptions == 0


@pytest.mark.parametrize(
    "settings",
    [
        {"min_payments": 2},
        {"min_interval_days": 0},
        {"max_interval_days": 20},
        {"amount_tolerance": Decimal("-0.10")},
        {"amount_tolerance": Decimal("1.00")},
    ],
)
def test_invalid_configuration(settings):

    with pytest.raises(ValueError):

        RecurringExpenseConfig(**settings)


def test_shuffled_input(detector):

    rows = subscription(index=1)

    rows += subscription(index=2)

    df = make_df(rows)

    original = detector.detect(df)

    shuffled = detector.detect(
        df.sample(
            fraction=1.0,
            shuffle=True,
            seed=42,
        )
    )

    assert original.subscriptions.equals(
        shuffled.subscriptions
    )

    assert original.payment_evidence.equals(
        shuffled.payment_evidence
    )

    assert original.redundancy_findings.equals(
        shuffled.redundancy_findings
    )


def test_full_synthetic_dataset(detector):

    df = DataLoader().load(
        ROOT / "data/synthetic/recurring_transactions.csv"
    )

    result = detector.detect(df)

    truth = pl.read_csv(
        ROOT / "data/synthetic/recurring_ground_truth.csv"
    )

    pair_truth = pl.read_csv(
        ROOT / "data/synthetic/redundancy_ground_truth.csv"
    )

    keys = [
        "supplier_id",
        "product_id",
        "department",
        "category",
        "currency",
    ]

    predicted = set(
        result.subscriptions.select(keys).iter_rows()
    )

    actual = set(
        truth.select(keys).iter_rows()
    )

    assert predicted == actual

    predicted_pairs = {
        tuple(sorted([a, b]))
        for a, b in result.redundancy_findings.select([
            "product_id",
            "product_id_b",
        ]).iter_rows()
    }

    actual_pairs = {
        tuple(sorted([a, b]))
        for a, b in pair_truth.select([
            "subscription_a",
            "subscription_b",
        ]).iter_rows()
    }

    assert predicted_pairs == actual_pairs

    assert result.recurring_subscriptions == 50

    assert result.recurring_payments == 600

    assert result.redundancy_candidates == 10

    assert result.monthly_spend_by_currency == {
        "INR": Decimal("834282.00")
    }

    assert result.annual_spend_by_currency == {
        "INR": Decimal("10011384.00")
    }

    assert result.review_exposure_by_currency == {
        "INR": Decimal("1001388.00")
    }
