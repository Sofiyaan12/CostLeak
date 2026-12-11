from pathlib import Path
from decimal import Decimal
import random

import polars as pl

from costleak.ingestion.loader import DataLoader
from costleak.detectors.duplicate import DuplicatePaymentDetector


ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "data/synthetic/transactions.csv"

OUTPUT = ROOT / "data/synthetic/supplier_transactions.csv"

GROUND_TRUTH = ROOT / "data/synthetic/supplier_ground_truth.csv"

SEED = 43

INJECTED_COUNT = 100

CENT = Decimal("0.01")


def generate():

    rng = random.Random(SEED)

    df = DataLoader().load(SOURCE)

    duplicates = DuplicatePaymentDetector().detect(df)

    clean = df.join(
        duplicates.findings.select("transaction_id"),
        on="transaction_id",
        how="anti",
    )

    records = clean.to_dicts()

    selected_indices = rng.sample(
        range(len(records)),
        INJECTED_COUNT,
    )

    ground_truth = []

    total_leakage = Decimal("0.00")

    for index in selected_indices:

        row = records[index]

        original_unit_price = row["unit_price"]

        original_total_amount = row["total_amount"]

        multiplier = (
            Decimal(rng.randint(150, 200))
            / Decimal("100")
        )

        inflated_unit_price = (
            original_unit_price * multiplier
        ).quantize(CENT)

        inflated_total_amount = (
            inflated_unit_price * row["quantity"]
        ).quantize(CENT)

        leakage_amount = (
            inflated_total_amount - original_total_amount
        ).quantize(CENT)

        ground_truth.append({

            "transaction_id": row["transaction_id"],

            "supplier_id": row["supplier_id"],

            "product_id": row["product_id"],

            "currency": row["currency"],

            "original_unit_price": original_unit_price,

            "inflated_unit_price": inflated_unit_price,

            "leakage_type": "supplier_overpayment",

            "leakage_amount": leakage_amount,

        })

        row["unit_price"] = inflated_unit_price

        row["total_amount"] = inflated_total_amount

        total_leakage += leakage_amount

    generated = pl.DataFrame(
        records,
        schema=clean.schema,
    )

    truth = pl.DataFrame(ground_truth)

    generated.write_csv(OUTPUT)

    truth.write_csv(GROUND_TRUTH)

    print("=" * 65)

    print("COSTLEAK - SUPPLIER OVERPAYMENT DATASET")

    print("=" * 65)

    print(f"Source transactions     : {df.height:,}")

    print(
        f"Duplicates removed      : "
        f"{duplicates.potential_duplicates:,}"
    )

    print(f"Final transactions      : {generated.height:,}")

    print(f"Injected overpayments   : {len(ground_truth):,}")

    print(f"Injected leakage        : INR {total_leakage:,.2f}")

    print(f"Dataset                 : {OUTPUT}")

    print(f"Ground truth            : {GROUND_TRUTH}")

    print("=" * 65)


if __name__ == "__main__":

    generate()
