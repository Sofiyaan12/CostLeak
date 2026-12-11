
from pathlib import Path
from decimal import Decimal
from time import perf_counter

import polars as pl

from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator
from costleak.detectors.duplicate import (
    DuplicatePaymentDetector,
)


ROOT = Path(__file__).resolve().parents[1]

DATASET = ROOT / "data/synthetic/transactions.csv"
GROUND_TRUTH = ROOT / "data/synthetic/ground_truth.csv"


def main():

    df = DataLoader().load(DATASET)

    validation = DataValidator().validate(df)

    if not validation.is_valid:
        raise ValueError("Dataset failed validation.")

    detector = DuplicatePaymentDetector()

    start = perf_counter()
    result = detector.detect(df)
    elapsed = perf_counter() - start

    # Ground truth is loaded only after detection.
    truth = pl.read_csv(
        GROUND_TRUTH,
        schema_overrides={
            "leakage_amount": pl.Decimal(20, 2)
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

    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    actual_leakage = sum(
        truth["leakage_amount"].to_list(),
        Decimal("0.00"),
    )

    detected_leakage = result.savings_by_currency.get(
        "INR", Decimal("0.00")
    )

    print("=" * 60)
    print("COSTLEAK - DUPLICATE PAYMENT DETECTION")
    print("=" * 60)

    print(f"Transactions scanned : {df.height:,}")
    print(f"Duplicate groups     : {result.duplicate_groups}")
    print(f"Duplicates detected  : {result.potential_duplicates}")
    print(f"Detection time       : {elapsed:.6f}s")
    print(f"Throughput           : {df.height / elapsed:,.0f} rows/s")

    print("\nFINANCIAL IMPACT")
    print(f"Actual leakage       : INR {actual_leakage:,.2f}")
    print(f"Detected leakage     : INR {detected_leakage:,.2f}")
    print(f"Difference           : INR {abs(actual_leakage - detected_leakage):,.2f}")

    print("\nDETECTION PERFORMANCE")
    print(f"True positives       : {tp}")
    print(f"False positives      : {fp}")
    print(f"False negatives      : {fn}")
    print(f"Precision            : {precision:.2%}")
    print(f"Recall               : {recall:.2%}")
    print(f"F1 score             : {f1:.2%}")

    output = ROOT / "reports/duplicate_findings.csv"
    output.parent.mkdir(parents=True, exist_ok=True)

    result.findings.write_csv(output)

    print(f"\nEvidence report: {output}")

    print("\nSAMPLE FINDINGS")
    print(result.findings.head(5))

    print("=" * 60)


if __name__ == "__main__":
    main()
