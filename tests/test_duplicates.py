
from datetime import date
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from costleak.ingestion.loader import DataLoader
from costleak.detectors.duplicate import (
    DuplicatePaymentDetector,
)


ROOT = Path(__file__).resolve().parents[1]

TEST_SCHEMA = {
    "transaction_id": pl.String,
    "invoice_id": pl.String,
    "supplier_id": pl.String,
    "total_amount": pl.Decimal(20, 2),
    "currency": pl.String,
    "payment_date": pl.Date,
    "payment_status": pl.String,
}


def payment(transaction_id, **overrides):

    row = {
        "transaction_id": transaction_id,
        "invoice_id": "INV-001",
        "supplier_id": "SUP-001",
        "total_amount": Decimal("1000.00"),
        "currency": "INR",
        "payment_date": date(2025, 1, 1),
        "payment_status": "Paid",
    }

    row.update(overrides)

    return row


def make_df(*rows):
    return pl.DataFrame(
        list(rows),
        schema=TEST_SCHEMA,
    )


@pytest.fixture
def detector():
    return DuplicatePaymentDetector()


def test_exact_duplicate(detector):

    df = make_df(
        payment("TXN-001"),
        payment("TXN-002"),
    )

    result = detector.detect(df)

    assert result.potential_duplicates == 1
    assert result.duplicate_groups == 1

    assert result.savings_by_currency == {
        "INR": Decimal("1000.00")
    }

    assert result.findings[
        "transaction_id"
    ].to_list() == ["TXN-002"]


def test_different_invoice(detector):

    df = make_df(
        payment("TXN-001"),
        payment(
            "TXN-002",
            invoice_id="INV-002",
        ),
    )

    assert detector.detect(
        df
    ).potential_duplicates == 0


def test_different_supplier(detector):

    df = make_df(
        payment("TXN-001"),
        payment(
            "TXN-002",
            supplier_id="SUP-002",
        ),
    )

    assert detector.detect(
        df
    ).potential_duplicates == 0


def test_different_currency(detector):

    df = make_df(
        payment("TXN-001"),
        payment("TXN-002", currency="USD"),
    )

    assert detector.detect(
        df
    ).potential_duplicates == 0


@pytest.mark.parametrize(
    "status",
    ["Pending", "Failed", "Cancelled"],
)
def test_unpaid_transactions(detector, status):

    df = make_df(
        payment("TXN-001"),
        payment(
            "TXN-002",
            payment_status=status,
        ),
    )

    assert detector.detect(
        df
    ).potential_duplicates == 0


def test_three_duplicate_payments(detector):

    df = make_df(
        payment("TXN-001"),
        payment("TXN-002"),
        payment("TXN-003"),
    )

    result = detector.detect(df)

    assert result.potential_duplicates == 2
    assert result.duplicate_groups == 1

    assert result.savings_by_currency[
        "INR"
    ] == Decimal("2000.00")


def test_different_payment_dates(detector):

    df = make_df(
        payment(
            "TXN-002",
            payment_date=date(2025, 2, 1),
        ),
        payment("TXN-001"),
    )

    result = detector.detect(df)

    assert result.potential_duplicates == 1

    assert result.findings[
        "reference_transaction_id"
    ].to_list() == ["TXN-001"]


@pytest.mark.parametrize(
    "invoice",
    [None, "", " "],
)
def test_missing_invoice(detector, invoice):

    df = make_df(
        payment("TXN-001", invoice_id=invoice),
        payment("TXN-002", invoice_id=invoice),
    )

    assert detector.detect(
        df
    ).potential_duplicates == 0


def test_zero_amount(detector):

    df = make_df(
        payment(
            "TXN-001",
            total_amount=Decimal("0.00"),
        ),
        payment(
            "TXN-002",
            total_amount=Decimal("0.00"),
        ),
    )

    assert detector.detect(
        df
    ).potential_duplicates == 0


def test_empty_dataset(detector):

    df = make_df()

    result = detector.detect(df)

    assert result.total_transactions == 0
    assert result.potential_duplicates == 0
    assert result.savings_by_currency == {}


def test_shuffled_input(detector):

    df = make_df(
        payment("TXN-001"),
        payment("TXN-002"),
        payment("TXN-003"),
    )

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


def test_multiple_currency_savings(detector):

    df = make_df(
        payment("TXN-001"),
        payment("TXN-002"),
        payment(
            "TXN-003",
            currency="USD",
            total_amount=Decimal("50.00"),
        ),
        payment(
            "TXN-004",
            currency="USD",
            total_amount=Decimal("50.00"),
        ),
    )

    result = detector.detect(df)

    assert result.potential_duplicates == 2

    assert result.savings_by_currency == {
        "INR": Decimal("1000.00"),
        "USD": Decimal("50.00"),
    }


def test_different_amount(detector):

    df = make_df(
        payment("TXN-001"),
        payment(
            "TXN-002",
            total_amount=Decimal("1200.00"),
        ),
    )

    assert detector.detect(
        df
    ).potential_duplicates == 0


def test_full_synthetic_dataset(detector):

    df = DataLoader().load(
        ROOT / "data/synthetic/transactions.csv"
    )

    result = detector.detect(df)

    truth = pl.read_csv(
        ROOT / "data/synthetic/ground_truth.csv",
        schema_overrides={
            "leakage_amount": pl.Decimal(20, 2)
        },
    )

    predicted = set(
        result.findings[
            "transaction_id"
        ].to_list()
    )

    actual = set(
        truth["transaction_id"].to_list()
    )

    assert predicted == actual

    assert result.potential_duplicates == 100

    assert result.savings_by_currency["INR"] == sum(
        truth["leakage_amount"].to_list(),
        Decimal("0.00"),
    )
