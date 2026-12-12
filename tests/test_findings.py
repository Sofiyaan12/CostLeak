from dataclasses import FrozenInstanceError
from decimal import Decimal
import json

import pytest

from costleak.core.findings import (
    Finding,
    RuleID,
    ExposureType,
    ReviewStatus,
    generate_finding_id,
)


def make_finding(**overrides):

    values = {
        "dataset_id": "company-2025",
        "rule_id": RuleID.DUPLICATE_PAYMENT,
        "exposure_type": ExposureType.POTENTIAL_RECOVERY,
        "entity_ids": ("TXN-001",),
        "transaction_ids": ("TXN-001", "TXN-002"),
        "currency": "INR",
        "estimated_exposure": Decimal("10000.00"),
        "description": "Potential duplicate payment",
        "evidence_reference": "duplicate_findings.csv",
    }

    values.update(overrides)

    return Finding(**values)


def test_valid_finding():

    finding = make_finding()

    assert finding.estimated_exposure == Decimal("10000.00")

    assert finding.review_status == ReviewStatus.PENDING

    assert finding.finding_id.startswith("CL-001-")


@pytest.mark.parametrize(
    "rule,exposure",
    [
        (
            RuleID.DUPLICATE_PAYMENT,
            ExposureType.POTENTIAL_RECOVERY,
        ),
        (
            RuleID.SUPPLIER_OVERPAYMENT,
            ExposureType.ESTIMATED_OVERPAYMENT,
        ),
        (
            RuleID.QUANTITY_ANOMALY,
            ExposureType.ANOMALY_EXPOSURE,
        ),
        (
            RuleID.RECURRING_REDUNDANCY,
            ExposureType.ANNUALIZED_REVIEW,
        ),
    ],
)
def test_supported_rules(rule, exposure):

    finding = make_finding(
        rule_id=rule,
        exposure_type=exposure,
    )

    assert finding.rule_id == rule

    assert finding.exposure_type == exposure


def test_deterministic_id():

    first = make_finding()

    second = make_finding()

    assert first.finding_id == second.finding_id


def test_entity_order_independence():

    first = make_finding(
        entity_ids=("SUB-001", "SUB-002"),
    )

    second = make_finding(
        entity_ids=("SUB-002", "SUB-001"),
    )

    assert first.finding_id == second.finding_id


def test_dataset_isolation():

    first = make_finding(
        dataset_id="company-a",
    )

    second = make_finding(
        dataset_id="company-b",
    )

    assert first.finding_id != second.finding_id


def test_currency_isolation():

    first = make_finding(currency="INR")

    second = make_finding(currency="USD")

    assert first.finding_id != second.finding_id


def test_rule_isolation():

    first = make_finding()

    second = make_finding(
        rule_id=RuleID.SUPPLIER_OVERPAYMENT,
        exposure_type=ExposureType.ESTIMATED_OVERPAYMENT,
    )

    assert first.finding_id != second.finding_id


def test_entity_isolation():

    first = make_finding(
        entity_ids=("TXN-001",),
    )

    second = make_finding(
        entity_ids=("TXN-003",),
    )

    assert first.finding_id != second.finding_id


def test_id_stable_after_estimate_change():

    first = make_finding(
        estimated_exposure=Decimal("10000.00"),
    )

    second = make_finding(
        estimated_exposure=Decimal("12000.00"),
    )

    assert first.finding_id == second.finding_id


def test_id_stable_after_review_change():

    first = make_finding()

    second = make_finding(
        review_status=ReviewStatus.CONFIRMED,
    )

    assert first.finding_id == second.finding_id


def test_mismatched_exposure_type():

    with pytest.raises(ValueError):

        make_finding(
            exposure_type=ExposureType.ANOMALY_EXPOSURE,
        )


def test_invalid_rule():

    with pytest.raises(ValueError):

        make_finding(rule_id="CL-999")


def test_empty_dataset_id():

    with pytest.raises(ValueError):

        make_finding(dataset_id=" ")


def test_missing_entity_ids():

    with pytest.raises(ValueError):

        make_finding(entity_ids=())


def test_missing_transaction_evidence():

    with pytest.raises(ValueError):

        make_finding(transaction_ids=())


def test_duplicate_entity_ids():

    with pytest.raises(ValueError):

        make_finding(
            entity_ids=("TXN-001", "TXN-001"),
        )


def test_duplicate_transaction_ids():

    with pytest.raises(ValueError):

        make_finding(
            transaction_ids=("TXN-001", "TXN-001"),
        )


def test_blank_identifier():

    with pytest.raises(ValueError):

        make_finding(entity_ids=(" ",))


def test_invalid_identifier_type():

    with pytest.raises(ValueError):

        make_finding(entity_ids=(123,))


def test_mutable_identifier_collection():

    with pytest.raises(TypeError):

        make_finding(entity_ids=["TXN-001"])


@pytest.mark.parametrize(
    "currency",
    ["inr", "IN", "INRR", "123", "€UR", ""],
)
def test_invalid_currency(currency):

    with pytest.raises(ValueError):

        make_finding(currency=currency)


def test_negative_exposure():

    with pytest.raises(ValueError):

        make_finding(
            estimated_exposure=Decimal("-100.00"),
        )


def test_zero_exposure():

    finding = make_finding(
        estimated_exposure=Decimal("0.00"),
    )

    assert finding.estimated_exposure == Decimal("0.00")


def test_float_exposure_rejected():

    with pytest.raises(TypeError):

        make_finding(estimated_exposure=10000.00)


@pytest.mark.parametrize(
    "amount",
    ["NaN", "Infinity", "-Infinity"],
)
def test_non_finite_exposure(amount):

    with pytest.raises(ValueError):

        make_finding(
            estimated_exposure=Decimal(amount),
        )


def test_missing_description():

    with pytest.raises(ValueError):

        make_finding(description=" ")


def test_missing_evidence_reference():

    with pytest.raises(ValueError):

        make_finding(evidence_reference="")


def test_invalid_review_status():

    with pytest.raises(ValueError):

        make_finding(review_status="unknown")


def test_finding_immutability():

    finding = make_finding()

    with pytest.raises(FrozenInstanceError):

        finding.estimated_exposure = Decimal("1.00")


def test_decimal_precision():

    finding = make_finding(
        estimated_exposure=Decimal("123456789.99"),
    )

    assert finding.to_dict()["estimated_exposure"] == (
        "123456789.99"
    )


def test_json_serialization():

    finding = make_finding()

    serialized = json.dumps(finding.to_dict())

    restored = json.loads(serialized)

    assert restored["finding_id"] == finding.finding_id

    assert restored["estimated_exposure"] == "10000.00"

    assert restored["review_status"] == "pending"

    assert restored["transaction_ids"] == [
        "TXN-001",
        "TXN-002",
    ]


def test_sha256_identifier():

    identifier = generate_finding_id(
        dataset_id="company-2025",
        rule_id=RuleID.DUPLICATE_PAYMENT,
        entity_ids=("TXN-001",),
        currency="INR",
    )

    digest = identifier.removeprefix("CL-001-")

    assert len(digest) == 64

    assert all(
        char in "0123456789abcdef"
        for char in digest
    )
