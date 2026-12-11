
from pathlib import Path

import polars as pl

from costleak.core.schema import (
    TRANSACTION_SCHEMA,
    REQUIRED_COLUMNS,
    SUPPORTED_FORMATS,
)


class DataLoader:

    def load(self, filepath: str | Path) -> pl.DataFrame:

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
                schema_overrides={
                    col: pl.String
                    for col in REQUIRED_COLUMNS
                },
            )

        else:
            df = pl.read_parquet(path)

        df = self.standardize_columns(df)
        df = self.apply_schema(df)

        return df

    @staticmethod
    def standardize_columns(
        df: pl.DataFrame,
    ) -> pl.DataFrame:

        return df.rename({
            col: col.strip().lower().replace(" ", "_")
            for col in df.columns
        })

    @staticmethod
    def apply_schema(
        df: pl.DataFrame,
    ) -> pl.DataFrame:

        missing = [
            col for col in REQUIRED_COLUMNS
            if col not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Missing required columns: {missing}"
            )

        expressions = []

        for column, dtype in TRANSACTION_SCHEMA.items():

            expr = pl.col(column)

            if df.schema[column] == pl.String:
                expr = expr.str.strip_chars()

            if (
                dtype == pl.Date
                and df.schema[column] == pl.String
            ):
                expr = expr.str.to_date(
                    format="%Y-%m-%d",
                    strict=True,
                )
            else:
                expr = expr.cast(dtype, strict=True)

            expressions.append(expr.alias(column))

        return df.with_columns(expressions)
