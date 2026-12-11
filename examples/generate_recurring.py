
from pathlib import Path
from datetime import date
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

SEED = 45

NUM_SUBSCRIPTIONS = 50

NUM_REDUNDANT_PAIRS = 10


def main():

    rng = random.Random(SEED)

    df = DataLoader().load(SOURCE)

    duplicates = DuplicatePaymentDetector().detect(df)

    clean = df.join(
        duplicates.findings.select("transaction_id"),
        on="transaction_id",
        how="anti",
    )

    records = clean.to_dicts()

    ground_truth = []

    redundancy_truth = []

    departments = [
        "Finance",
        "Sales",
        "Operations",
        "IT",
        "HR",
    ]

    service_types = [
        "Analytics",
        "CRM",
        "Cloud Storage",
        "Project Management",
        "Communication",
        "Accounting",
        "Cybersecurity",
        "HR Management",
        "Document Management",
        "Customer Support",
    ]

    subscriptions = []

    # Create 10 potentially redundant pairs.
    for pair in range(NUM_REDUNDANT_PAIRS):

        department = departments[
            pair % len(departments)
        ]

        service = service_types[pair]

        category = f"Subscription - {service}"

        pair_id = f"PAIR-{pair + 1:03d}"

        primary_price = Decimal(
            rng.randint(15000, 50000)
        )

        secondary_price = Decimal(
            rng.randint(5000, 14000)
        )

        for member, price in enumerate(
            [primary_price, secondary_price]
        ):

            subscription_id = (
                f"SUB-{len(subscriptions) + 1:03d}"
            )

            subscriptions.append({

                "subscription_id": subscription_id,

                "department": department,

                "category": category,

                "product_name": (
                    f"{service} Platform "
                    f"{'A' if member == 0 else 'B'}"
                ),

                "monthly_amount": price,

                "pair_id": pair_id,

            })

        redundancy_truth.append({

            "pair_id": pair_id,

            "department": department,

            "category": category,

            "subscription_a": (
                subscriptions[-2]["subscription_id"]
            ),

            "subscription_b": (
                subscriptions[-1]["subscription_id"]
            ),

            "currency": "INR",

            "combined_monthly_cost": (
                primary_price + secondary_price
            ),

            "lower_cost_annualized": (
                secondary_price * 12
            ),

        })

    # Create standalone subscriptions.
    while len(subscriptions) < NUM_SUBSCRIPTIONS:

        index = len(subscriptions) + 1

        subscriptions.append({

            "subscription_id": f"SUB-{index:03d}",

            "department": rng.choice(departments),

            "category": (
                f"Subscription - Unique Service {index}"
            ),

            "product_name": (
                f"Business Service {index}"
            ),

            "monthly_amount": Decimal(
                rng.randint(1000, 30000)
            ),

            "pair_id": None,

        })

    # Generate monthly billing transactions.
    for index, subscription in enumerate(
        subscriptions,
        start=1,
    ):

        subscription_id = subscription[
            "subscription_id"
        ]

        supplier_id = f"REC-SUP-{index:03d}"

        billing_day = rng.randint(1, 25)

        monthly_amount = subscription[
            "monthly_amount"
        ]

        for month in range(1, 13):

            transaction_id = (
                f"REC-TXN-{index:03d}-{month:02d}"
            )

            invoice_id = (
                f"REC-INV-{index:03d}-{month:02d}"
            )

            records.append({

                "transaction_id": transaction_id,

                "invoice_id": invoice_id,

                "supplier_id": supplier_id,

                "supplier_name": (
                    f"Subscription Vendor {index:03d}"
                ),

                "product_id": subscription_id,

                "product_name": subscription[
                    "product_name"
                ],

                "category": subscription["category"],

                "currency": "INR",

                "department": subscription["department"],

                "payment_method": "Bank Transfer",

                "payment_status": "Paid",

                "payment_date": date(
                    2025,
                    month,
                    billing_day,
                ),

                "quantity": 1,

                "unit_price": monthly_amount,

                "total_amount": monthly_amount,

            })

        ground_truth.append({

            "product_id": subscription_id,

            "supplier_id": supplier_id,

            "department": subscription["department"],

            "category": subscription["category"],

            "currency": "INR",

            "payment_count": 12,

            "monthly_amount": monthly_amount,

            "annualized_amount": monthly_amount * 12,

            "pair_id": subscription["pair_id"],

        })

    rng.shuffle(records)

    final_df = pl.DataFrame(
        records,
        schema=clean.schema,
    )

    recurring_truth = pl.DataFrame(
        ground_truth
    )

    redundant_truth = pl.DataFrame(
        redundancy_truth
    )

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True,
    )

    final_df.write_csv(
        OUTPUT / "recurring_transactions.csv"
    )

    recurring_truth.write_csv(
        OUTPUT / "recurring_ground_truth.csv"
    )

    redundant_truth.write_csv(
        OUTPUT / "redundancy_ground_truth.csv"
    )

    monthly_cost = sum(
        recurring_truth["monthly_amount"].to_list(),
        Decimal("0.00"),
    )

    annual_cost = monthly_cost * 12

    review_exposure = sum(
        redundant_truth[
            "lower_cost_annualized"
        ].to_list(),
        Decimal("0.00"),
    )

    print("=" * 70)

    print("COSTLEAK - RECURRING EXPENSE DATASET")

    print("=" * 70)

    print(
        f"Source transactions       : {df.height:,}"
    )

    print(
        f"Duplicates removed        : "
        f"{duplicates.potential_duplicates}"
    )

    print(
        f"Background transactions   : {clean.height:,}"
    )

    print(
        f"Recurring subscriptions   : "
        f"{len(subscriptions)}"
    )

    print(
        f"Recurring payments        : "
        f"{len(subscriptions) * 12:,}"
    )

    print(
        f"Final transactions        : {final_df.height:,}"
    )

    print(
        f"Redundancy candidate pairs: "
        f"{redundant_truth.height}"
    )

    print(
        f"Monthly recurring spend   : "
        f"INR {monthly_cost:,.2f}"
    )

    print(
        f"Annual recurring spend    : "
        f"INR {annual_cost:,.2f}"
    )

    print(
        f"Annualized review exposure: "
        f"INR {review_exposure:,.2f}"
    )

    print("\nGenerated files:")

    print(OUTPUT / "recurring_transactions.csv")

    print(OUTPUT / "recurring_ground_truth.csv")

    print(OUTPUT / "redundancy_ground_truth.csv")

    print("\nReview exposure is not confirmed savings.")

    print("=" * 70)


if __name__ == "__main__":
    main()
