from dataclasses import replace
from decimal import Decimal

import polars as pl
import pytest

from costleak.analytics.financial import (
    FinancialAnalytics,
    percentage,
)

from costleak.analytics.reconciliation import (
    ReconciliationResult,
    ReconciledExposure,
)


D = Decimal


@pytest.fixture
def transactions():

    return pl.DataFrame({
        "transaction_id": ["T1", "T2", "T3", "T4"],
        "currency": ["INR", "INR", "USD", "INR"],
        "payment_status": ["Paid", "Paid", "Paid", "Pending"],
        "total_amount": [
            D("1000.00"),
            D("500.00"),
            D("200.00"),
            D("900.00"),
        ],
        "supplier_id": ["S1", "S2", "S1", "S2"],
        "supplier_name": ["Supplier A", "Supplier B",
                          "Supplier A", "Supplier B"],
        "department": ["IT", "Finance", "IT", "Finance"],
        "category": ["Hardware", "Services",
                     "Hardware", "Services"],
    })


@pytest.fixture
def reconciliation():

    exposure = ReconciledExposure(
        transaction_id="T1",
        currency="INR",
        rule_ids=("CL-002",),
        finding_ids=("F1",),
        raw_exposure=D("200.00"),
        reconciled_exposure=D("200.00"),
        adjustment=D("0.00"),
        method="single_detector",
    )

    return ReconciliationResult(
        dataset_id="test-dataset",
        exposures=(exposure,),
        raw_by_currency={"INR": D("200.00")},
        reconciled_by_currency={"INR": D("200.00")},
        adjustment_by_currency={"INR": D("0.00")},
        overlapping_transactions=0,
        annualized_review_by_currency={
            "INR": D("120.00")
        },
    )


@pytest.fixture
def result(transactions, reconciliation):

    return FinancialAnalytics().analyze(
        transactions,
        reconciliation,
        "test-dataset",
    )


@pytest.mark.parametrize(
    "numerator,denominator,expected",
    [
        ("20", "100", "20.00"),
        ("1", "3", "33.33"),
        ("0", "100", "0.00"),
        ("100", "100", "100.00"),
        ("1", "8", "12.50"),
    ],
)
def test_percentage(numerator, denominator, expected):

    assert percentage(
        D(numerator), D(denominator)
    ) == D(expected)


def test_zero_denominator():

    assert percentage(D("10"), D("0")) is None


def test_paid_spend_excludes_pending(result):

    kpi = next(k for k in result.kpis if k.currency == "INR")

    assert kpi.total_paid_spend == D("1500.00")


def test_currency_separation(result):

    kpis = {k.currency: k for k in result.kpis}

    assert len(kpis) == 2

    assert kpis["USD"].total_paid_spend == D("200.00")

    assert kpis["USD"].reconciled_exposure == D("0.00")


def test_exposure_rate(result):

    kpi = next(k for k in result.kpis if k.currency == "INR")

    assert kpi.exposure_rate_pct == D("13.33")


def test_affected_transaction_rate(result):

    kpi = next(k for k in result.kpis if k.currency == "INR")

    assert kpi.affected_transaction_rate_pct == D("50.00")


def test_annualized_exposure_separate(result):

    kpi = next(k for k in result.kpis if k.currency == "INR")

    assert kpi.reconciled_exposure == D("200.00")

    assert kpi.annualized_review_exposure == D("120.00")


@pytest.mark.parametrize(
    "dimension",
    ["suppliers", "departments", "categories"],
)
def test_breakdown_totals(result, dimension):

    rows = getattr(result, dimension)

    total = sum(
        row.reconciled_exposure
        for row in rows
        if row.currency == "INR"
    )

    assert total == D("200.00")


def test_supplier_ranking(result):

    suppliers = [
        row for row in result.suppliers
        if row.currency == "INR"
    ]

    assert suppliers[0].entity_id == "S1"

    assert suppliers[0].reconciled_exposure == D("200.00")


def test_dataset_mismatch(transactions, reconciliation):

    with pytest.raises(ValueError):

        FinancialAnalytics().analyze(
            transactions,
            reconciliation,
            "wrong-dataset",
        )


def test_duplicate_transaction_ids(
    transactions, reconciliation
):

    invalid = pl.concat([
        transactions,
        transactions.head(1),
    ])

    with pytest.raises(ValueError):

        FinancialAnalytics().analyze(
            invalid,
            reconciliation,
            "test-dataset",
        )


@pytest.mark.parametrize(
    "transaction_id",
    ["MISSING", "T4"],
)
def test_invalid_transaction_reference(
    transactions, reconciliation, transaction_id
):

    exposure = replace(
        reconciliation.exposures[0],
        transaction_id=transaction_id,
    )

    invalid = replace(
        reconciliation,
        exposures=(exposure,),
    )

    with pytest.raises(ValueError):

        FinancialAnalytics().analyze(
            transactions,
            invalid,
            "test-dataset",
        )


@pytest.mark.parametrize(
    "amount",
    ["-1.00", "1001.00", "NaN", "Infinity"],
)
def test_invalid_exposure(
    transactions, reconciliation, amount
):

    exposure = replace(
        reconciliation.exposures[0],
        reconciled_exposure=D(amount),
    )

    invalid = replace(
        reconciliation,
        exposures=(exposure,),
    )

    with pytest.raises(ValueError):

        FinancialAnalytics().analyze(
            transactions,
            invalid,
            "test-dataset",
        )


def test_repeated_exposure(transactions, reconciliation):

    invalid = replace(
        reconciliation,
        exposures=reconciliation.exposures * 2,
    )

    with pytest.raises(ValueError):

        FinancialAnalytics().analyze(
            transactions,
            invalid,
            "test-dataset",
        )


def test_inconsistent_financial_total(
    transactions, reconciliation
):

    invalid = replace(
        reconciliation,
        reconciled_by_currency={
            "INR": D("999.00")
        },
    )

    with pytest.raises(ValueError):

        FinancialAnalytics().analyze(
            transactions,
            invalid,
            "test-dataset",
        )


def test_json_serialization(result):

    import json

    serialized = json.dumps(result.to_dict())

    assert isinstance(serialized, str)
