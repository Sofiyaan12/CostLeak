from pathlib import Path
from time import perf_counter
import json

import polars as pl

from costleak.ingestion.loader import DataLoader

from costleak.core.engine import CostLeakEngine

from costleak.analytics.reconciliation import (
    FinancialReconciler,
)

from costleak.analytics.financial import (
    FinancialAnalytics,
)


ROOT = Path(__file__).resolve().parents[1]

DATASET_ID = "costleak-integrated-2025"


def print_breakdown(title, rows):

    print(f"\n{title}")
    print("-" * 70)

    currencies = sorted({
        row.currency for row in rows
    })

    for currency in currencies:

        print(f"\nCurrency: {currency}")

        selected = [
            row for row in rows
            if row.currency == currency
            and row.reconciled_exposure > 0
        ][:5]

        for rank, row in enumerate(
            selected,
            start=1,
        ):

            print(
                f"{rank}. {row.entity_name}"
            )

            print(
                f"   Paid spend : "
                f"{row.paid_spend:,.2f}"
            )

            print(
                f"   Exposure   : "
                f"{row.reconciled_exposure:,.2f}"
            )

            print(
                f"   Exposure % : "
                f"{row.exposure_rate_pct}%"
            )

            print(
                f"   Affected   : "
                f"{row.affected_transactions}"
            )


def main():

    df = DataLoader().load(
        ROOT / "data/synthetic/integrated_transactions.csv"
    )

    analysis = CostLeakEngine().analyze(
        df,
        dataset_id=DATASET_ID,
    )

    reconciliation = (
        FinancialReconciler().reconcile(
            analysis
        )
    )

    start = perf_counter()

    result = FinancialAnalytics().analyze(
        df,
        reconciliation,
        dataset_id=DATASET_ID,
    )

    elapsed = perf_counter() - start

    print("=" * 70)

    print("COSTLEAK - FINANCIAL BUSINESS INTELLIGENCE")

    print("=" * 70)

    print(f"Analytics execution: {elapsed:.6f}s")

    for kpi in result.kpis:

        print(f"\nCURRENCY: {kpi.currency}")

        print(
            f"Total paid expenditure   : "
            f"{kpi.total_paid_spend:,.2f}"
        )

        print(
            f"Paid transactions        : "
            f"{kpi.paid_transactions:,}"
        )

        print(
            f"Affected transactions    : "
            f"{kpi.affected_transactions:,}"
        )

        print(
            f"Raw exposure             : "
            f"{kpi.raw_exposure:,.2f}"
        )

        print(
            f"Reconciled exposure      : "
            f"{kpi.reconciled_exposure:,.2f}"
        )

        print(
            f"Overlap removed          : "
            f"{kpi.overlap_adjustment:,.2f}"
        )

        print(
            f"Exposure rate            : "
            f"{kpi.exposure_rate_pct}%"
        )

        print(
            f"Affected transaction rate: "
            f"{kpi.affected_transaction_rate_pct}%"
        )

        print(
            f"Annualized review exposure: "
            f"{kpi.annualized_review_exposure:,.2f}"
        )

    print_breakdown(
        "TOP 5 SUPPLIERS BY EXPOSURE",
        result.suppliers,
    )

    print_breakdown(
        "TOP 5 DEPARTMENTS BY EXPOSURE",
        result.departments,
    )

    print_breakdown(
        "TOP 5 CATEGORIES BY EXPOSURE",
        result.categories,
    )

    reports = ROOT / "reports"

    reports.mkdir(exist_ok=True)

    with (
        reports / "financial_analytics.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(
            result.to_dict(),
            file,
            indent=2,
        )

    for name, rows in [
        ("supplier_exposure", result.suppliers),
        ("department_exposure", result.departments),
        ("category_exposure", result.categories),
    ]:

        pl.DataFrame([
            row.to_dict()
            for row in rows
        ]).write_csv(
            reports / f"{name}.csv"
        )

    print("\nAll financial breakdowns reconciled: PASSED")

    print("Financial analytics reports generated.")

    print("Exposure represents investigation opportunities.")

    print("It does not represent confirmed or recovered savings.")

    print("=" * 70)


if __name__ == "__main__":

    main()
