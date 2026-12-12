"""Parse civil payment dates without silently switching month and day."""
from datetime import date
import re


class PaymentDateError(ValueError):
    pass


def parse_dates(values, order="auto"):
    if order not in ("auto", "DMY", "MDY"):
        raise PaymentDateError("Choose auto, DMY or MDY.")
    result = {}
    detected = set()
    for text in values:
        if text is None:
            continue
        match = re.fullmatch(r"([0-9]{4}|[0-9]{1,2})([-./])([0-9]{1,2})\2([0-9]{4}|[0-9]{1,2})", text)
        if not match:
            raise PaymentDateError("Invalid payment date. Use YYYY-MM-DD with a four-digit year.")
        left, _, middle, right = match.groups()
        a, b, c = int(left), int(middle), int(right)
        try:
            if len(left) == 4 and len(right) <= 2:
                result[text] = date(a, b, c)
                continue
            if len(left) == 4 or len(right) != 4:
                raise ValueError
            if a > 12 and b > 12:
                raise ValueError
            direction = order
            if order == "auto":
                if a != b and 1 <= a <= 12 and 1 <= b <= 12:
                    raise PaymentDateError("Ambiguous payment date. Use YYYY-MM-DD or specify date_order=DMY or MDY.")
                direction = "MDY" if b > 12 else "DMY"
                if a != b:
                    detected.add(direction)
            result[text] = date(c, b, a) if direction == "DMY" else date(c, a, b)
        except PaymentDateError:
            raise
        except ValueError:
            raise PaymentDateError("Invalid calendar date or date order. Check payment dates.") from None
    if len(detected) > 1:
        raise PaymentDateError("Mixed day-first and month-first dates. Convert to YYYY-MM-DD.")
    return result


def payment_expr(df, column, order):
    import polars as pl
    expr = pl.col(column).str.strip_chars()
    unique = df.select(expr.unique()).to_series().drop_nulls().to_list()
    mapping = parse_dates(unique, order)
    if unique and all(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) for value in unique):
        return expr.str.to_date(format="%Y-%m-%d", strict=True)
    if not mapping:
        return expr.cast(pl.Date, strict=True)
    return expr.replace_strict(mapping, return_dtype=pl.Date)
