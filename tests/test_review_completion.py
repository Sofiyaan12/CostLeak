import pytest
from costleak.ingestion.money import amount, MoneyFormatError

@pytest.mark.parametrize("value,expected", [("(123.45)", "-123.45"), ("($123.45)", "-123.45"), ("+123.45", "123.45")])
def test_signed_review_amount(value, expected):
    assert amount(value, "USD") == expected

@pytest.mark.parametrize("value", ["(-123.45)", "(+123.45)", "(€123.45)"])
def test_conflicting_review_sign_or_currency(value):
    with pytest.raises(MoneyFormatError):
        amount(value, "USD")
