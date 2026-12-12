from pathlib import Path
from decimal import Decimal
from time import perf_counter
import json

import polars as pl

from costleak.core.engine import CostLeakEngine

from costleak.analytics.reconciliation import (
    FinancialReconciler,
)


ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data/synthetic"

REPORTS = ROOT / "reports"


def main():

    analysis = CostLeakEngine().analyze_file(
        DATA / "integrated_transactions.csv",
        dataset_id="costleak-integrated-2025",
    )

    start = perf_counter()

    result = FinancialReconciler().reconcile(
        analysis
    )

    elapsed = perf_counter() - start

    # Ground truth is loaded only after reconciliation.

    financial = pl.read_csv(
        DATA / "integrated_financial_truth.csv",
        schema_overrides={
            "combined_excess": pl.Decimal(38, 2),
        },
    )

    duplicates = pl.read_csv(
        DATA / "integrated_duplicate_truth.csv",
        schema_overrides={
            "leakage_amount": pl.Decimal(38, 2),
        },
    )

    actual = (
        financial["combined_excess"].sum()
        + duplicates["leakage_amount"].sum()
    )

    raw = result.raw_by_currency["INR"]

    reconciled = result.reconciled_by_currency["INR"]

    adjustment = result.adjustment_by_currency["INR"]

    raw_error = abs(raw - actual)

    reconciled_error = abs(reconciled - actual)

    raw_error_pct = raw_error / actual * 100

    reconciled_error_pct = (
        reconciled_error / actual * 100
    )

    error_reduction = (
        (raw_error - reconciled_error)
        / raw_error * 100
        if raw_error else Decimal("0")
    )

    print("=" * 70)
    print("COSTLEAK - FINANCIAL RECONCILIATION")
    print("=" * 70)

    print(f"Original findings       : {analysis.total_findings:,}")

    print(f"Historical transactions : {len(result.exposures):,}")

    print(f"Overlapping transactions: {result.overlapping_transactions:,}")

    print(f"Reconciliation time     : {elapsed:.6f}s")

    print("\nFINANCIAL RECONCILIATION")
    print("-" * 60)

    print(f"Raw historical exposure : INR {raw:,.2f}")

    print(f"Overlap adjustment      : INR {adjustment:,.2f}")

    print(f"Reconciled exposure     : INR {reconciled:,.2f}")

    print(f"Actual injected excess  : INR {actual:,.2f}")

    print("\nFINANCIAL ESTIMATION ACCURACY")
    print("-" * 60)

    print(f"Raw absolute error       : INR {raw_error:,.2f}")

    print(f"Reconciled absolute error: INR {reconciled_error:,.2f}")

    print(f"Raw error percentage     : {raw_error_pct:.2f}%")

    print(f"Reconciled error percent : {reconciled_error_pct:.2f}%")

    print(f"Error reduction          : {error_reduction:.2f}%")

    print("\nSEPARATE ANNUALIZED REVIEW EXPOSURE")

    for currency, amount in (
        result.annualized_review_by_currency.items()
    ):

        print(f"{currency}: {amount:,.2f}")

    print("\nRECONCILIATION METHODS")

    methods = {}

    for row in result.exposures:

        methods[row.method] = (
            methods.get(row.method, 0) + 1
        )

    for method, count in sorted(methods.items()):

        print(f"{method}: {count}")

    assert raw - adjustment == reconciled

    assert result.overlapping_transactions == 20

    assert len(result.exposures) == 280

    historical_finding_ids = {
        finding.finding_id
        for finding in analysis.findings
        if finding.rule_id.value != "CL-004"
    }

    preserved_finding_ids = {
        finding_id
        for row in result.exposures
        for finding_id in row.finding_ids
    }

    assert (
        historical_finding_ids
        == preserved_finding_ids
    )

    print("\nFinancial reconciliation identity: PASSED")

    print("Historical finding preservation : PASSED")

    REPORTS.mkdir(exist_ok=True)

    output = REPORTS / "reconciled_exposure.json"

    with output.open("w", encoding="utf-8") as file:

        json.dump(
            result.to_dict(),
            file,
            indent=2,
        )

    print(f"\nReport generated: {output}")

    print("All amounts remain estimates requiring review.")

    print("=" * 70)


if __name__ == "__main__":

    main()
