import pytest

from costleak.ingestion.value_intelligence import (
    classify,
    profile_values,
    assess_compatibility,
)


@pytest.mark.parametrize("value,expected", [
    ("2026-12-14", "full_date"),
    ("01/02/2026", "ambiguous"),
    ("31/12/2026", "full_date"),
    ("100", "integer"),
    ("10.50", "decimal"),
    ("-150", "integer"),
    ("EUR", "currency_code_pattern"),
    ("INR", "currency_code_pattern"),
    ("€1,500.00", "monetary"),
    ("₹1,00,000.00", "monetary"),
    ("(500.00)", "monetary"),
    ("INV-001", "identifier_pattern"),
    ("Example Supplier", "text"),
    ("2026", "integer"),
])
def test_classification(value, expected):
    assert classify(value) == expected


def test_missing_values():
    result = profile_values(["100", None, "", " ", "200"])
    assert result["sampled"] == 5
    assert result["missing"] == 3
    assert result["completeness"] == 0.4


def test_uniqueness():
    result = profile_values(["A", "A", "B", "C"])
    assert result["uniqueness"] == 0.75


def test_sample_limit():
    result = profile_values(str(i) for i in range(1000000))
    assert result["sampled"] == 1000


def test_invalid_limit():
    with pytest.raises(ValueError):
        profile_values(["100"], limit=1001)


def test_date_conflict():
    result = assess_compatibility(
        "payment_date",
        profile_values(["100", "200", "300"]),
    )
    assert result["status"] == "conflict"


def test_amount_compatible():
    result = assess_compatibility(
        "total_amount",
        profile_values(["100", "200.50", "€300.00"]),
    )
    assert result["status"] == "compatible"


def test_currency_compatible():
    result = assess_compatibility(
        "currency",
        profile_values(["EUR", "USD", "INR"]),
    )
    assert result["status"] == "compatible"


def test_insufficient_evidence():
    result = assess_compatibility(
        "total_amount",
        profile_values([None, ""]),
    )
    assert result["status"] == "insufficient_evidence"


def test_mixed_values():
    result = assess_compatibility(
        "quantity",
        profile_values(["1", "2", "3", "4", "unknown"]),
    )
    assert result["status"] == "review"


def test_unassessed_field():
    result = assess_compatibility(
        "supplier_name",
        profile_values(["Supplier A"]),
    )
    assert result["status"] == "not_assessed"


def test_empty_sample():
    result = profile_values([])
    assert result["sampled"] == 0
    assert result["completeness"] is None
