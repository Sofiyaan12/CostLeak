"""Bounded, read-only profiling of financial column values."""

from collections import Counter
from decimal import Decimal, InvalidOperation
from itertools import islice
import re

from costleak.ingestion.adaptive import date_kind
from costleak.ingestion.money import amount, MoneyFormatError, SYMBOLS


MAX_SAMPLE = 1000


def is_missing(value):
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    return isinstance(value, float) and value != value


def classify(value):
    text = str(value).strip()

    if len(text) > 200:
        return "text"

    kind = date_kind(text)

    if kind in ("full_date", "ambiguous"):
        return kind

    if re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", text):
        try:
            number = Decimal(text)
            if number.is_finite():
                return (
                    "integer"
                    if number == number.to_integral_value()
                    else "decimal"
                )
        except InvalidOperation:
            pass

    if re.fullmatch(r"[A-Z]{3}", text):
        return "currency_code_pattern"

    currencies = {"USD", "EUR", "INR", "GBP"}

    for symbol, codes in SYMBOLS.items():
        if symbol in text:
            currencies.update(codes)

    currencies.update(
        code.upper()
        for code in re.findall(r"[A-Za-z]{3}", text)
    )

    for currency in sorted(currencies):
        try:
            amount(text, currency)
            return "monetary"
        except MoneyFormatError:
            continue

    if (
        re.search(r"[A-Za-z]", text)
        and re.search(r"[0-9]", text)
        and re.fullmatch(r"[A-Za-z0-9_.\-/]+", text)
    ):
        return "identifier_pattern"

    return "text"


def profile_values(values, limit=MAX_SAMPLE):
    if not 1 <= limit <= MAX_SAMPLE:
        raise ValueError("Sample limit must be between 1 and 1000.")

    counts = Counter()
    unique = set()
    sampled = 0
    missing = 0

    for value in islice(values, limit):
        sampled += 1

        if is_missing(value):
            missing += 1
            continue

        text = str(value).strip()
        unique.add(text)
        counts[classify(value)] += 1

    valid = sampled - missing

    return {
        "sampled": sampled,
        "missing": missing,
        "non_missing": valid,
        "completeness": round(valid / sampled, 4) if sampled else None,
        "uniqueness": round(len(unique) / valid, 4) if valid else None,
        "types": dict(counts),
        "dominant_type": (
            counts.most_common(1)[0][0] if counts else None
        ),
    }


EXPECTED_TYPES = {
    "payment_date": {"full_date", "ambiguous"},
    "quantity": {"integer"},
    "unit_price": {"integer", "decimal", "monetary"},
    "total_amount": {"integer", "decimal", "monetary"},
    "currency": {"currency_code_pattern"},
}


def assess_compatibility(field, profile):
    expected = EXPECTED_TYPES.get(field)
    valid = profile["non_missing"]

    if not valid:
        return {
            "status": "insufficient_evidence",
            "compatible_ratio": None,
        }

    if expected is None:
        return {
            "status": "not_assessed",
            "compatible_ratio": None,
        }

    compatible = sum(
        count for kind, count in profile["types"].items()
        if kind in expected
    )

    ratio = compatible / valid

    if ratio == 1:
        status = "compatible"
    elif ratio >= 0.8:
        status = "review"
    else:
        status = "conflict"

    return {
        "status": status,
        "compatible_ratio": round(ratio, 4),
    }
