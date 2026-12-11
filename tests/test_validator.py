
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def valid_data():
    return DataLoader().load(
        ROOT / "data/synthetic/transactions.csv"
    )


@pytest.fixture
def validator():
    return DataValidator()


def test_valid_dataset(valid_data, validator):
    result = validator.validate(valid_data)

    assert result.is_valid
    assert result.total_rows == 10_100
    assert len(result.issues) == 0


def test_missing_value(valid_data, validator):
    df = valid_data.with_columns(
        pl.when(pl.int_range(pl.len()) == 0)
        .then(pl.lit(None))
        .otherwise(pl.col("supplier_name"))
        .alias("supplier_name")
    )

    result = validator.validate(df)

    assert not result.is_valid
    assert any(
        i.rule_id == "DQ-001"
        for i in result.issues
    )


def test_duplicate_transaction_id(
    valid_data, validator
):
    df = pl.concat([
        valid_data,
        valid_data.head(1),
    ])

    result = validator.validate(df)

    assert any(
        i.rule_id == "DQ-002"
        and i.affected_rows == 2
        for i in result.issues
    )


def test_invalid_quantity(valid_data, validator):
    df = valid_data.with_columns(
        pl.lit(-5).cast(pl.Int64).alias("quantity")
    )

    result = validator.validate(df)

    assert any(
        i.rule_id == "DQ-003"
        for i in result.issues
    )


def test_amount_mismatch(valid_data, validator):
    df = valid_data.with_columns(
        (
            pl.col("total_amount") + Decimal("100.00")
        ).alias("total_amount")
    )

    result = validator.validate(df)

    assert any(
        i.rule_id == "DQ-006"
        for i in result.issues
    )


def test_invalid_currency(valid_data, validator):
    df = valid_data.with_columns(
        pl.lit("INVALID").alias("currency")
    )

    result = validator.validate(df)

    assert any(
        i.rule_id == "DQ-007"
        for i in result.issues
    )


def test_invalid_payment_status(
    valid_data, validator
):
    df = valid_data.with_columns(
        pl.lit("Unknown").alias("payment_status")
    )

    result = validator.validate(df)

    assert any(
        i.rule_id == "DQ-008"
        for i in result.issues
    )


def test_empty_supplier_name(valid_data, validator):
    df = valid_data.with_columns(
        pl.lit(" ").alias("supplier_name")
    )

    result = validator.validate(df)

    assert any(
        i.rule_id == "DQ-009"
        for i in result.issues
    )


def test_negative_unit_price(valid_data, validator):
    df = valid_data.with_columns(
        pl.lit(Decimal("-10.00"))
        .cast(pl.Decimal(20, 2))
        .alias("unit_price")
    )

    result = validator.validate(df)

    assert any(
        i.rule_id == "DQ-004"
        for i in result.issues
    )


def test_negative_amount(valid_data, validator):
    df = valid_data.with_columns(
        pl.lit(Decimal("-100.00"))
        .cast(pl.Decimal(20, 2))
        .alias("total_amount")
    )

    result = validator.validate(df)

    assert any(
        i.rule_id == "DQ-005"
        for i in result.issues
    )
