
from pathlib import Path
from time import perf_counter

import polars as pl

from costleak.ingestion.loader import DataLoader


ROOT = Path(__file__).resolve().parents[1]

DATASET = (
    ROOT / "data" / "synthetic" / "transactions.csv"
)


def main():

    loader = DataLoader()

    start = perf_counter()

    df = loader.load(DATASET)

    elapsed = perf_counter() - start

    print("=" * 55)
    print("COSTLEAK - DATA INGESTION")
    print("=" * 55)

    print(f"Records loaded : {df.height:,}")
    print(f"Columns        : {df.width}")
    print(f"Loading time   : {elapsed:.4f} seconds")
    print(f"Dataframe size : {df.estimated_size('mb'):.4f} MB")

    print("\nDATA SCHEMA")
    print(df.schema)

    print("\nFINANCIAL SUMMARY")

    summary = df.select(
        pl.col("total_amount").sum().alias("total_spend"),
        pl.col("supplier_id").n_unique().alias("suppliers"),
        pl.col("transaction_id").n_unique().alias(
            "unique_transactions"
        ),
        pl.col("payment_date").min().alias("start_date"),
        pl.col("payment_date").max().alias("end_date"),
    )

    print(summary)

    assert df.height == 10_100
    assert df.width == 15

    assert df["transaction_id"].n_unique() == df.height

    print("\nIngestion checks passed.")


if __name__ == "__main__":
    main()
