
from pathlib import Path

import polars as pl

from costleak.core.schema import (
    TRANSACTION_SCHEMA,
    REQUIRED_COLUMNS,
    SUPPORTED_FORMATS,
)



from costleak.ingestion.csv_headers import LOOKUP, _key


def _column_map(fields):
    mapping = {}
    taken = set()
    for original in fields:
        name = LOOKUP.get(_key(original), original.strip().lower().replace(" ", "_"))
        if name in taken:
            raise ValueError(f"Ambiguous transaction column: {name}")
        taken.add(name)
        mapping[original] = name
    return mapping


def _excel_overrides(path):
    # Reject duplicate headings before Calamine can disambiguate them.
    from openpyxl import load_workbook
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = book.worksheets[0]
        for row in sheet.iter_rows(values_only=True):
            if any(value is not None for value in row):
                headers = [str(value) for value in row if value is not None]
                mapping = _column_map(headers)
                return {key: pl.String for key, name in mapping.items()
                        if name in REQUIRED_COLUMNS}
        raise ValueError("Empty first worksheet.")
    finally:
        book.close()


class DataLoader:

    def load(self, filepath: str | Path, *, date_order="auto") -> pl.DataFrame:

        path = Path(filepath)

        if not path.is_file():
            raise FileNotFoundError(
                f"Dataset not found: {path}"
            )

        extension = path.suffix.lower()

        if extension not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported file format: {extension}"
            )

        if extension == ".csv":
            df = pl.read_csv(
                path,
                infer_schema=False,
            )

        elif extension == ".xlsx":
            df = pl.read_excel(
                path,
                engine="calamine",
                schema_overrides=_excel_overrides(path),
            )

        else:
            df = pl.read_parquet(path)

        df = self.standardize_columns(df)
        from costleak.ingestion.diagnostics import check_required_data
        check_required_data(df)
        df = self.apply_schema(df, date_order=date_order)

        return df

    @staticmethod
    def standardize_columns(
        df: pl.DataFrame,
    ) -> pl.DataFrame:

        return df.rename(_column_map(df.columns))

    @staticmethod
    def apply_schema(
        df: pl.DataFrame, *, date_order="auto",
    ) -> pl.DataFrame:

        missing = [
            col for col in REQUIRED_COLUMNS
            if col not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Missing required columns: {missing}"
            )

        from costleak.ingestion.money import normalize_money
        df = normalize_money(df)
        expressions = []

        for column, dtype in TRANSACTION_SCHEMA.items():

            expr = pl.col(column)

            if df.schema[column] == pl.String:
                expr = expr.str.strip_chars()

            if (
                dtype == pl.Date
                and df.schema[column] == pl.String
            ):
                from costleak.ingestion.dates import payment_expr
                expr = payment_expr(df, column, date_order)
            else:
                expr = expr.cast(dtype, strict=True)

            expressions.append(expr.alias(column))

        return df.with_columns(expressions)
