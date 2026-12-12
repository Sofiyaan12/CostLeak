"""Normalize monetary notation without FX conversion or implicit rounding."""
from decimal import Decimal
import re


class MoneyFormatError(ValueError):
    pass


SYMBOLS = {"₹": {"INR"}, "€": {"EUR"}, "£": {"GBP"},
           "$": {"USD", "CAD", "AUD", "NZD", "SGD", "HKD"},
           "¥": {"JPY", "CNY"}}
TOKEN = r"(?:[A-Za-z]{3}|[₹€£$¥])"
VALUE = re.compile(rf"(-?)({TOKEN})? *([0-9][0-9., ]*) *({TOKEN})?")


def amount(value, currency):
    if value is None:
        return None
    if not isinstance(value, str):
        if isinstance(value, bool) or not isinstance(value, (Decimal, int, float)):
            raise MoneyFormatError("Expected a numeric amount.")
        number = Decimal(str(value))
        if not number.is_finite() or number.copy_abs() >= Decimal("1e18"):
            raise MoneyFormatError("Non-finite or out-of-range amount.")
        if number != number.quantize(Decimal("0.01")):
            raise MoneyFormatError("Amount requires more than two decimal places.")
        return format(number, ".2f")
    text = value.strip().replace("\u00a0", " ").replace("\u202f", " ")
    if len(text) > 100:
        raise MoneyFormatError("Amount is too long.")
    # Accounting parentheses denote a negative amount, not a payment.
    if text.startswith("(") and text.endswith(")"):
        inner = text[1:-1].strip()
        if inner.startswith(("-", "+")):
            raise MoneyFormatError("Conflicting amount signs.")
        text = "-" + inner
    elif text.startswith("+"):
        text = text[1:]
    m = VALUE.fullmatch(text)
    if not m or (m[2] and m[4]):
        raise MoneyFormatError("Invalid monetary notation.")
    marker = m[2] or m[4]
    if marker and currency not in SYMBOLS.get(marker, {marker.upper()}):
        raise MoneyFormatError("Currency marker conflicts with the currency column.")
    digits = m[3].rstrip()
    fraction = ""
    sep = max(digits.rfind(","), digits.rfind("."))
    if sep >= 0:
        tail = digits[sep+1:]
        if len(tail) in (1, 2) and tail.isdigit():
            fraction = tail
            decimal_sep = digits[sep]
            digits = digits[:sep]
            if decimal_sep in digits:
                raise MoneyFormatError("Repeated decimal separator.")
        elif digits.count(".") + digits.count(",") == 1:
            raise MoneyFormatError("Ambiguous or excessive precision. Use 1234.56 or 1234.")
    groups = set(digits) - set("0123456789")
    if groups:
        if len(groups) != 1:
            raise MoneyFormatError("Mixed grouping separators.")
        parts = digits.split(groups.pop())
        western = 1 <= len(parts[0]) <= 3 and all(len(p)==3 for p in parts[1:])
        indian = (currency == "INR" and 1 <= len(parts[0]) <= 2
                  and len(parts[-1]) == 3 and all(len(p)==2 for p in parts[1:-1]))
        if not (western or indian):
            raise MoneyFormatError("Invalid digit grouping.")
        digits = "".join(parts)
    digits = digits.lstrip("0") or "0"
    if len(digits) > 18:
        raise MoneyFormatError("Amount exceeds Decimal(20,2).")
    return m[1] + digits + "." + fraction.ljust(2, "0")


def normalize_money(df):
    import polars as pl
    codes = df["currency"].cast(pl.String).str.strip_chars()
    if not codes.str.contains(r"^[A-Za-z]{3}$").all():
        raise MoneyFormatError("Provide a three-letter currency code for each amount.")
    codes = codes.str.to_uppercase()
    normalized = [codes.alias("currency")]
    for column in ("unit_price", "total_amount"):
        values = df[column]
        if values.dtype == pl.String:
            values = values.str.strip_chars()
            if values.str.contains(r"^-?[0-9]{1,18}(\.[0-9]{1,2})?$").all():
                normalized.append(values.alias(column))
                continue
        elif isinstance(values.dtype, pl.Decimal) and values.dtype.scale == 2:
            continue
        converted = []
        for i, (value, code) in enumerate(zip(values, codes), 1):
            try:
                converted.append(amount(value, code))
            except MoneyFormatError as exc:
                raise MoneyFormatError(f"{column}, data row {i}. {exc}") from exc
        normalized.append(pl.Series(column, converted, dtype=pl.String))
    return df.with_columns(normalized)
