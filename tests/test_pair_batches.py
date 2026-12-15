"""Compare a cross-slice workload with an independent interval-pair oracle."""
import polars as pl
from costleak.detectors.recurring import RecurringExpenseDetector


def series(n):
    return pl.DataFrame([
        dict(department="Finance", category="Subscription - A", currency="USD",
             series_id=i, supplier_id=i % 17, product_id=i % 29,
             first_payment_date=i % 47, last_payment_date=i % 47 + 1,
             supplier_name=f"Vendor {i}") for i in range(n)
    ])


def test_batched_pairs_exact_including_boundaries():
    detector = RecurringExpenseDetector()
    frame = series(540)
    expected = {(a, b) for a in range(540) for b in range(a + 1, 540)
                if abs(a % 47 - b % 47) <= 1 and a % 17 != b % 17 and a % 29 != b % 29}
    for ordered in (frame, frame.reverse()):
        pairs = detector._overlaps(ordered)
        assert pairs.height == len(expected)
        assert set(pairs.select("series_id", "series_id_b").iter_rows()) == expected
        assert all(name == f"Vendor {i}" for i, name in
                   pairs.select("series_id_b", "supplier_name_b").iter_rows())


def test_no_cross_currency_pairs_and_empty_schema():
    detector = RecurringExpenseDetector()
    frame = series(2).with_columns(pl.Series("currency", ["INR", "USD"]))
    for small in (frame, frame.head(1), frame.head(0)):
        pairs = detector._overlaps(small)
        assert not pairs.height
        assert "supplier_name_b" in pairs.columns
