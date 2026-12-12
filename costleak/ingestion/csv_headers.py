"""Normalize recognized CSV headings without rewriting transaction values."""
import csv
import re


def _key(label):
    return re.sub(r"[ _.-]+", "_", label.strip().casefold())


ALIASES = {
    "transaction_id": ("txn_id", "transaction_number"),
    "invoice_id": ("invoice_number", "invoice_no"),
    "payment_date": ("date_paid",),
    "supplier_id": ("vendor_id", "vendor_code", "supplier_code"),
    "supplier_name": ("vendor_name",),
    "product_id": ("item_id", "product_code", "item_code"),
    "product_name": ("item_name",),
    "category": ("product_category",),
    "quantity": ("qty",),
    "unit_price": ("price_per_unit",),
    "total_amount": ("invoice_line_total", "line_total"),
    "currency": ("currency_code",),
    "department": ("department_name",),
    "payment_method": ("payment_mode",),
    "payment_status": ("payment_state",),
}
LOOKUP = {label: name for name, aliases in ALIASES.items()
          for label in (name, *aliases)}


def normalize_csv_headers(content: bytes) -> bytes:
    header, newline, body = content.partition(b"\n")
    if not newline or len(header) > 65536:
        raise ValueError("Expected a single CSV header line and transaction rows.")
    try:
        fields = next(csv.reader([header.decode("utf-8-sig")], strict=True))
    except (csv.Error, UnicodeError, StopIteration) as exc:
        raise ValueError("Invalid CSV header.") from exc
    names = [LOOKUP.get(_key(field), field) for field in fields]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate or ambiguous CSV headers.")
    if names == fields and not header.startswith(b"\xef\xbb\xbf"):
        return content
    import io
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator="\r\n" if header.endswith(b"\r") else "\n").writerow(names)
    return buffer.getvalue().encode() + body
