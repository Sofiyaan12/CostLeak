
from pathlib import Path
from decimal import Decimal
from time import perf_counter

import polars as pl

from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator
from costleak.detectors.overpayment import (
    SupplierOverpaymentDetector,
)


ROOT = Path(__file__).resolve().parents[1]

DATASET = (
    ROOT / "data/synthetic/supplier_transactions.csv"
)

GROUND_TRUTH = (
    ROOT / "data/synthetic/supplier_ground_truth.csv"
)


def main():

    df = DataLoader().load(DATASET)

    validation = DataValidator().validate(df)

    if not validation.is_valid:
        raise ValueError("Dataset failed validation.")

    detector = SupplierOverpaymentDetector()

    start = perf_counter()

    result = detector.detect(df)

    elapsed = perf_counter() - start

    # Ground truth is loaded after detection.
    truth = pl.read_csv(
        GROUND_TRUTH,
        schema_overrides={
            "leakage_amount": pl.Decimal(20, 2),
        },
    )

    predicted_ids = set(
        result.findings["transaction_id"].to_list()
    )

    actual_ids = set(
        truth["transaction_id"].to_list()
    )

    tp = len(predicted_ids & actual_ids)
    fp = len(predicted_ids - actual_ids)
    fn = len(actual_ids - predicted_ids)

    precision = (
        tp / (tp + fp)
        if tp + fp else 0
    )

    recall = (
        tp / (tp + fn)
        if tp + fn else 0
    )

    f1 = (
        2 * precision * recall
        / (precision + recall)
        if precision + recall else 0
    )

    actual_leakage = sum(
        truth["leakage_amount"].to_list(),
        Decimal("0.00"),
    )

    estimated_leakage = result.savings_by_currency.get(
        "INR",
        Decimal("0.00"),
    )

    absolute_error = abs(
        estimated_leakage - actual_leakage
    )

    percentage_error = (
        absolute_error / actual_leakage * 100
        if actual_leakage else Decimal("0.00")
    )

    # Evaluate estimation errors per injected transaction.
    comparison = truth.select([
        "transaction_id",
        "leakage_amount",
    ]).join(
        result.findings.select([
            "transaction_id",
            "potential_savings",
        ]),
        on="transaction_id",
        how="left",
    ).with_columns(
        pl.col("potential_savings")
        .fill_null(Decimal("0.00"))
    ).with_columns(
        (
            pl.col("potential_savings")
            - pl.col("leakage_amount")
        ).abs().alias("absolute_error")
    )

    mae = sum(
        comparison["absolute_error"].to_list(),
        Decimal("0.00"),
    ) / max(comparison.height, 1)

    print("=" * 65)
    print("COSTLEAK - SUPPLIER PRICE INTELLIGENCE")
    print("=" * 65)

    print(f"Transactions scanned   : {df.height:,}")

    print(
        f"Eligible transactions  : "
        f"{result.eligible_transactions:,}"
    )

    print(
        f"Benchmarked records    : "
        f"{result.benchmarked_transactions:,}"
    )

    print(
        f"Flagged transactions   : "
        f"{result.flagged_transactions:,}"
    )

    print(f"Detection time         : {elapsed:.6f}s")

    print(
        f"Throughput             : "
        f"{df.height / elapsed:,.0f} rows/s"
    )

    print("\nFINANCIAL IMPACT")

    print(
        f"Actual injected leakage: "
        f"INR {actual_leakage:,.2f}"
    )

    print(
        f"Estimated leakage      : "
        f"INR {estimated_leakage:,.2f}"
    )

    print(
        f"Absolute total error   : "
        f"INR {absolute_error:,.2f}"
    )

    print(
        f"Total estimation error : "
        f"{percentage_error:.2f}%"
    )

    print(
        f"MAE per injected record: "
        f"INR {mae:,.2f}"
    )

    print("\nDETECTION PERFORMANCE")

    print(f"True positives         : {tp}")
    print(f"False positives        : {fp}")
    print(f"False negatives        : {fn}")
    print(f"Precision              : {precision:.2%}")
    print(f"Recall                 : {recall:.2%}")
    print(f"F1 score               : {f1:.2%}")

    output = ROOT / "reports"
    output.mkdir(parents=True, exist_ok=True)

    result.findings.write_csv(
        output / "supplier_findings.csv"
    )

    result.benchmarks.write_csv(
        output / "supplier_benchmarks.csv"
    )

    comparison.write_csv(
        output / "supplier_evaluation.csv"
    )

    print("\nPRODUCT PRICE BENCHMARKS")
    print(result.benchmarks)

    print("\nTOP 5 SAVINGS OPPORTUNITIES")

    print(
        result.findings.select([
            "transaction_id",
            "product_name",
            "unit_price",
            "reference_unit_price",
            "price_deviation_pct",
            "potential_savings",
        ]).head(5)
    )

    print("\nReports generated successfully.")
    print("=" * 65)


if __name__ == "__main__":
    main()
