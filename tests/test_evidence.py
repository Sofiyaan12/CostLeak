from dataclasses import replace
from decimal import Decimal
from datetime import date
import json

import polars as pl
import pytest

from costleak.analytics.evidence import (
    EvidenceRecord,
    EvidenceRegistryResult,
    canonical_json,
    fingerprint,
    dataset_fingerprint,
)


@pytest.fixture
def record():

    return EvidenceRecord.create(
        finding_id="F1",
        dataset_id="D1",
        dataset_hash="source-hash",
        rule_id="CL-001",
        payload={
            "amount": Decimal("100.25"),
            "transaction_id": "T1",
            "date": date(2025, 1, 1),
        },
    )


@pytest.fixture
def transactions():

    return pl.DataFrame({
        "transaction_id": ["T1", "T2"],
        "total_amount": [
            Decimal("100.00"),
            Decimal("200.00"),
        ],
    })


def test_fingerprint_deterministic():

    assert fingerprint({"a": 1}) == fingerprint({"a": 1})


def test_dictionary_order_independent():

    assert fingerprint({
        "a": 1, "b": 2
    }) == fingerprint({
        "b": 2, "a": 1
    })


def test_fingerprint_length():

    assert len(fingerprint({"a": 1})) == 64


def test_modified_value_changes_hash():

    assert fingerprint({"a": 1}) != fingerprint({"a": 2})


def test_decimal_serialization():

    assert json.loads(
        canonical_json({"amount": Decimal("10.25")})
    )["amount"] == "10.25"


def test_date_serialization():

    assert json.loads(
        canonical_json({"date": date(2025, 1, 1)})
    )["date"] == "2025-01-01"


def test_valid_record(record):

    assert record.verify()


def test_modified_payload(record):

    modified = replace(
        record,
        payload_json='{"amount":"999.00"}',
    )

    assert not modified.verify()


@pytest.mark.parametrize(
    "field,value",
    [
        ("finding_id", "F2"),
        ("dataset_id", "D2"),
        ("dataset_hash", "changed"),
        ("rule_id", "CL-002"),
        ("evidence_hash", "changed"),
    ],
)
def test_modified_metadata(record, field, value):

    modified = replace(
        record,
        **{field: value},
    )

    assert not modified.verify()


def test_dataset_order_independence(transactions):

    assert (
        dataset_fingerprint(transactions)
        == dataset_fingerprint(transactions.reverse())
    )


def test_dataset_modification(transactions):

    modified = transactions.with_columns(
        (
            pl.col("total_amount")
            + Decimal("1.00")
        ).alias("total_amount")
    )

    assert (
        dataset_fingerprint(transactions)
        != dataset_fingerprint(modified)
    )


def test_duplicate_transaction_ids(transactions):

    invalid = pl.concat([
        transactions,
        transactions.head(1),
    ])

    with pytest.raises(ValueError):
        dataset_fingerprint(invalid)


def test_registry_verification(record):

    registry = EvidenceRegistryResult(
        dataset_id="D1",
        dataset_hash="source-hash",
        records=(record,),
    )

    assert registry.verify()


def test_duplicate_evidence_records(record):

    registry = EvidenceRegistryResult(
        dataset_id="D1",
        dataset_hash="source-hash",
        records=(record, record),
    )

    assert not registry.verify()


def test_registry_dataset_mismatch(record):

    registry = EvidenceRegistryResult(
        dataset_id="D2",
        dataset_hash="source-hash",
        records=(record,),
    )

    assert not registry.verify()


def test_registry_source_hash_mismatch(record):

    registry = EvidenceRegistryResult(
        dataset_id="D1",
        dataset_hash="different-hash",
        records=(record,),
    )

    assert not registry.verify()


def test_registry_serialization(record):

    registry = EvidenceRegistryResult(
        dataset_id="D1",
        dataset_hash="source-hash",
        records=(record,),
    )

    saved = json.loads(
        json.dumps(registry.to_dict())
    )

    assert saved["total_records"] == 1

    assert len(saved["registry_hash"]) == 64


def test_nonfinite_float_rejected():

    with pytest.raises(ValueError):

        canonical_json({
            "amount": float("nan")
        })
