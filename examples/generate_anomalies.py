
from pathlib import Path
from decimal import Decimal
import random

import polars as pl

from costleak.ingestion.loader import DataLoader
from costleak.detectors.duplicate import (
    DuplicatePaymentDetector,
)


ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "data/synthetic/transactions.csv"

OUTPUT = ROOT / "data/synthetic"

SEED = 44

NUM_ANOMALIES = 100


def main():

    rng = random.Random(SEED)

    df = DataLoader().load(SOURCE)

    duplicates = DuplicatePaymentDetector().detect(df)

    clean = df.join(
        duplicates.findings.select("transaction_id"),
        on="transaction_id",
        how="anti",
    )

    # Stable ordering for reproducible sampling.
    clean = clean.sort("transaction_id")

    records = clean.to_dicts()

    # Select larger baseline purchases so that
    # injected anomalies are clearly distinguishable
    # in our initial controlled benchmark.
    candidates = [
        row for row in records
        if row["quantity"] >= 50
    ]

    selected = rng.sample(
        candidates,
        NUM_ANOMALIES,
    )

    ground_truth = []

    for row in selected:

        original_quantity = row["quantity"]

        original_amount = row["total_amount"]

        multiplier = rng.randint(5, 10)

        inflated_quantity = (
            original_quantity * multiplier
        )

        inflated_amount = (
            row["unit_price"] * inflated_quantity
        )

        row["quantity"] = inflated_quantity

        row["total_amount"] = inflated_amount

        ground_truth.append({

            "transaction_id": row["transaction_id"],

            "product_id": row["product_id"],

            "department": row["department"],

            "currency": row["currency"],

            "original_quantity": original_quantity,

            "inflated_quantity": inflated_quantity,

            "unit_price": row["unit_price"],

            "original_amount": original_amount,

            "inflated_amount": inflated_amount,

            "leakage_type": "quantity_anomaly",

            "injected_excess_amount": (
                inflated_amount - original_amount
            ),
        })

    modified = pl.DataFrame(
        records,
        schema=clean.schema,
    )

    truth = pl.DataFrame(ground_truth)

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True,
    )

    modified.write_csv(
        OUTPUT / "anomaly_transactions.csv"
    )

    truth.write_csv(
        OUTPUT / "anomaly_ground_truth.csv"
    )

    total_excess = sum(
        truth["injected_excess_amount"].to_list(),
        Decimal("0.00"),
    )

    print("=" * 65)

    print("COSTLEAK - ANOMALY DATASET GENERATION")

    print("=" * 65)

    print(
        f"Source transactions   : {df.height:,}"
    )

    print(
        f"Duplicates removed    : "
        f"{duplicates.potential_duplicates}"
    )

    print(
        f"Final transactions    : {modified.height:,}"
    )

    print(
        f"Normal transactions   : "
        f"{modified.height - NUM_ANOMALIES:,}"
    )

    print(
        f"Injected anomalies    : {NUM_ANOMALIES}"
    )

    print(
        f"Injected excess spend : "
        f"INR {total_excess:,.2f}"
    )

    print("\nGenerated files:")

    print(OUTPUT / "anomaly_transactions.csv")

    print(OUTPUT / "anomaly_ground_truth.csv")

    print("=" * 65)


if __name__ == "__main__":
    main()
