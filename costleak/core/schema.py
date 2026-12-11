
import polars as pl

# Standard financial transaction schema
TRANSACTION_SCHEMA = {
    "transaction_id": pl.String,
    "invoice_id": pl.String,
    "payment_date": pl.Date,
    "supplier_id": pl.String,
    "supplier_name": pl.String,
    "product_id": pl.String,
    "product_name": pl.String,
    "category": pl.String,
    "quantity": pl.Int64,
    "unit_price": pl.Decimal(precision=20, scale=2),
    "total_amount": pl.Decimal(precision=20, scale=2),
    "currency": pl.String,
    "department": pl.String,
    "payment_method": pl.String,
    "payment_status": pl.String,
}

REQUIRED_COLUMNS = list(TRANSACTION_SCHEMA.keys())

SUPPORTED_FORMATS = {
    ".csv",
    ".xlsx",
    ".parquet",
}
