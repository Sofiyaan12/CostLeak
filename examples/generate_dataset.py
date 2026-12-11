
import csv
import random
from pathlib import Path
from datetime import date, timedelta
from decimal import Decimal

# Reproducible dataset
SEED = 42
rng = random.Random(SEED)

NUM_TRANSACTIONS = 10_000
NUM_DUPLICATES = 100
NUM_SUPPLIERS = 50

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "data" / "synthetic"

PRODUCTS = [
    ("PRD-001", "Packaging Box", "Packaging", 20),
    ("PRD-002", "Printer Paper", "Office Supplies", 250),
    ("PRD-003", "Safety Gloves", "Safety", 150),
    ("PRD-004", "Cleaning Liquid", "Maintenance", 180),
    ("PRD-005", "USB Cable", "Electronics", 120),
    ("PRD-006", "Shipping Tape", "Packaging", 60),
    ("PRD-007", "Office Chair", "Furniture", 4500),
    ("PRD-008", "LED Light", "Electrical", 350),
]

DEPARTMENTS = [
    "Operations",
    "Finance",
    "IT",
    "Logistics",
    "Administration",
]

PAYMENT_METHODS = [
    "Bank Transfer",
    "UPI",
    "Cheque",
]

START_DATE = date(2025, 1, 1)


def generate_transactions():
    transactions = []

    for i in range(1, NUM_TRANSACTIONS + 1):

        product = rng.choice(PRODUCTS)
        supplier = rng.randint(1, NUM_SUPPLIERS)
        quantity = rng.randint(1, 100)

        price_factor = Decimal(
            rng.randint(90, 110)
        ) / Decimal(100)

        unit_price = (
            Decimal(product[3]) * price_factor
        ).quantize(Decimal("0.01"))

        total_amount = unit_price * quantity

        payment_date = START_DATE + timedelta(
            days=rng.randint(0, 364)
        )

        transaction = {
            "transaction_id": f"TXN-{i:06d}",
            "invoice_id": f"INV-{i:06d}",
            "payment_date": payment_date.isoformat(),
            "supplier_id": f"SUP-{supplier:03d}",
            "supplier_name": f"Supplier {supplier:03d}",
            "product_id": product[0],
            "product_name": product[1],
            "category": product[2],
            "quantity": quantity,
            "unit_price": str(unit_price),
            "total_amount": str(total_amount),
            "currency": "INR",
            "department": rng.choice(DEPARTMENTS),
            "payment_method": rng.choice(PAYMENT_METHODS),
            "payment_status": "Paid",
        }

        transactions.append(transaction)

    return transactions


def inject_duplicates(transactions):
    ground_truth = []

    selected = rng.sample(
        transactions, NUM_DUPLICATES
    )

    for i, original in enumerate(selected, start=1):

        duplicate = original.copy()

        duplicate["transaction_id"] = (
            f"TXN-{NUM_TRANSACTIONS + i:06d}"
        )

        transactions.append(duplicate)

        ground_truth.append({
            "transaction_id": duplicate["transaction_id"],
            "original_transaction_id": original["transaction_id"],
            "leakage_type": "duplicate_payment",
            "leakage_amount": duplicate["total_amount"],
        })

    return transactions, ground_truth


def save_csv(records, filename):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    filepath = OUTPUT_DIR / filename

    with filepath.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(records[0].keys())
        )

        writer.writeheader()
        writer.writerows(records)

    return filepath


def main():
    transactions = generate_transactions()

    transactions, ground_truth = inject_duplicates(
        transactions
    )

    rng.shuffle(transactions)

    transaction_file = save_csv(
        transactions, "transactions.csv"
    )

    truth_file = save_csv(
        ground_truth, "ground_truth.csv"
    )

    total_leakage = sum(
        Decimal(row["leakage_amount"])
        for row in ground_truth
    )

    print("=" * 50)
    print("COSTLEAK - DATASET GENERATION")
    print("=" * 50)
    print(f"Normal transactions : {NUM_TRANSACTIONS:,}")
    print(f"Injected duplicates : {NUM_DUPLICATES:,}")
    print(f"Total transactions  : {len(transactions):,}")
    print(f"Injected leakage    : INR {total_leakage:,.2f}")
    print(f"Dataset             : {transaction_file}")
    print(f"Ground truth        : {truth_file}")
    print("=" * 50)
    print("Dataset generated successfully.")


if __name__ == "__main__":
    main()
