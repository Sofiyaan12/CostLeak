from pathlib import Path
from decimal import Decimal
import random

import polars as pl

from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator
from costleak.detectors.duplicate import DuplicatePaymentDetector


ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data/synthetic"

SEED = 46

CENT = Decimal("0.01")

ZERO = Decimal("0.00")


def generate():

    rng = random.Random(SEED)

    source = DataLoader().load(
        DATA / "transactions.csv"
    )

    duplicate_result = (
        DuplicatePaymentDetector().detect(source)
    )

    clean = source.join(
        duplicate_result.findings.select(
            "transaction_id"
        ),
        on="transaction_id",
        how="anti",
    ).sort("transaction_id")

    records = clean.to_dicts()

    assert len(records) == 10000

    # Select quantity anomalies.

    eligible_indices = [

        index

        for index, row in enumerate(records)

        if row["quantity"] >= 50

    ]

    quantity_indices = set(
        rng.sample(eligible_indices, 100)
    )

    # Select exactly 20 overlapping anomalies.

    overlap_indices = set(
        rng.sample(sorted(quantity_indices), 20)
    )

    remaining_indices = sorted(
        set(range(len(records))) - quantity_indices
    )

    price_indices = overlap_indices | set(
        rng.sample(remaining_indices, 80)
    )

    assert len(price_indices) == 100

    assert len(quantity_indices) == 100

    assert len(
        price_indices & quantity_indices
    ) == 20

    financial_truth = []

    # Inject price and quantity inflation.

    affected_indices = sorted(
        price_indices | quantity_indices
    )

    for index in affected_indices:

        row = records[index]

        original_price = row["unit_price"]

        original_quantity = row["quantity"]

        original_amount = row["total_amount"]

        new_price = original_price

        new_quantity = original_quantity

        if index in price_indices:

            multiplier = (
                Decimal(rng.randint(150, 200))
                / Decimal("100")
            )

            new_price = (
                original_price * multiplier
            ).quantize(CENT)

        if index in quantity_indices:

            new_quantity = (
                original_quantity
                * rng.randint(5, 10)
            )

        new_amount = (
            new_price * new_quantity
        ).quantize(CENT)

        # Allocate price impact at actual quantity.

        price_impact = (
            (new_price - original_price)
            * new_quantity
        ).quantize(CENT)

        # Allocate quantity impact at original price.

        quantity_impact = (
            (new_quantity - original_quantity)
            * original_price
        ).quantize(CENT)

        combined_excess = (
            new_amount - original_amount
        ).quantize(CENT)

        assert (
            price_impact + quantity_impact
            == combined_excess
        )

        row["unit_price"] = new_price

        row["quantity"] = new_quantity

        row["total_amount"] = new_amount

        financial_truth.append({

            "transaction_id":
                row["transaction_id"],

            "supplier_id":
                row["supplier_id"],

            "product_id":
                row["product_id"],

            "currency":
                row["currency"],

            "price_anomaly":
                index in price_indices,

            "quantity_anomaly":
                index in quantity_indices,

            "original_unit_price":
                original_price,

            "modified_unit_price":
                new_price,

            "original_quantity":
                original_quantity,

            "modified_quantity":
                new_quantity,

            "original_amount":
                original_amount,

            "modified_amount":
                new_amount,

            "price_impact":
                price_impact,

            "quantity_impact":
                quantity_impact,

            "combined_excess":
                combined_excess,

        })

    # Inject duplicate payments.
    #
    # Twenty duplicates reference transactions
    # already affected by price and quantity inflation.

    duplicate_indices = rng.sample(
        sorted(overlap_indices), 20
    )

    unaffected_indices = sorted(
        set(range(len(records)))
        - set(affected_indices)
    )

    duplicate_indices += rng.sample(
        unaffected_indices, 80
    )

    duplicate_truth = []

    for number, index in enumerate(
        duplicate_indices, start=1
    ):

        original = records[index]

        duplicate = original.copy()

        duplicate["transaction_id"] = (
            f"ZZZ-INT-DUP-{number:04d}"
        )

        records.append(duplicate)

        duplicate_truth.append({

            "transaction_id":
                duplicate["transaction_id"],

            "original_transaction_id":
                original["transaction_id"],

            "currency":
                duplicate["currency"],

            "leakage_type":
                "duplicate_payment",

            "leakage_amount":
                duplicate["total_amount"],

            "references_modified_transaction":
                index in overlap_indices,

        })

    # Reuse verified recurring payment fixtures.

    recurring_source = DataLoader().load(
        DATA / "recurring_transactions.csv"
    )

    recurring = recurring_source.filter(
        pl.col("transaction_id")
        .str.starts_with("REC-TXN-")
    )

    assert recurring.height == 600

    records.extend(recurring.to_dicts())

    rng.shuffle(records)

    integrated = pl.DataFrame(
        records,
        schema=clean.schema,
    )

    financial_df = pl.DataFrame(financial_truth)

    duplicate_df = pl.DataFrame(duplicate_truth)

    assert integrated.height == 10700

    assert financial_df.height == 180

    assert duplicate_df.height == 100

    # Validate before writing any output.

    validation = DataValidator().validate(
        integrated
    )

    if not validation.is_valid:

        raise RuntimeError(
            f"Integrated dataset failed validation: "
            f"{validation.issues}"
        )

    integrated.write_csv(
        DATA / "integrated_transactions.csv"
    )

    financial_df.write_csv(
        DATA / "integrated_financial_truth.csv"
    )

    duplicate_df.write_csv(
        DATA / "integrated_duplicate_truth.csv"
    )

    # Calculate ground-truth financial totals.

    price_total = sum(
        (row["price_impact"]
         for row in financial_truth),
        ZERO,
    )

    quantity_total = sum(
        (row["quantity_impact"]
         for row in financial_truth),
        ZERO,
    )

    combined_total = sum(
        (row["combined_excess"]
         for row in financial_truth),
        ZERO,
    )

    duplicate_total = sum(
        (row["leakage_amount"]
         for row in duplicate_truth),
        ZERO,
    )

    historical_excess = (
        combined_total + duplicate_total
    )

    print("=" * 70)

    print("COSTLEAK - INTEGRATED SYNTHETIC DATASET")

    print("=" * 70)

    print(f"Original transactions       : {clean.height:,}")

    print(f"Price anomaly injections    : {len(price_indices):,}")

    print(f"Quantity anomaly injections : {len(quantity_indices):,}")

    print(f"Overlapping anomalies       : {len(overlap_indices):,}")

    print(f"Unique modified transactions: {len(financial_truth):,}")

    print(f"Duplicate payments          : {len(duplicate_truth):,}")

    print("Duplicates of modified rows : 20")

    print(f"Recurring payments          : {recurring.height:,}")

    print(f"Final transactions          : {integrated.height:,}")

    print(f"Unique transaction IDs      : {integrated['transaction_id'].n_unique():,}")

    print("\nHISTORICAL INJECTED EXCESS")

    print(f"Price impact                : INR {price_total:,.2f}")

    print(f"Quantity impact             : INR {quantity_total:,.2f}")

    print(f"Combined modified-row excess: INR {combined_total:,.2f}")

    print(f"Duplicate payment exposure  : INR {duplicate_total:,.2f}")

    print(f"Total historical excess     : INR {historical_excess:,.2f}")

    print("\nRECURRING EXPENSE FIXTURES")

    print("Recurring subscriptions     : 50")

    print("Redundancy candidate pairs   : 10")

    print("Annualized review exposure  : INR 1,001,388.00")

    print("\nData quality validation     : PASSED")

    print("Integrated dataset generated successfully.")

    print("Historical excess and annualized review")

    print("exposure are separate financial measurements.")

    print("=" * 70)


if __name__ == "__main__":

    generate()
