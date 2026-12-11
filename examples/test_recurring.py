
from pathlib import Path
from decimal import Decimal
from time import perf_counter

import polars as pl

from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator
from costleak.detectors.recurring import (
    RecurringExpenseDetector,
)


ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data/synthetic"

SERIES_KEYS = [
    "supplier_id",
    "product_id",
    "department",
    "category",
    "currency",
]


def evaluate(predicted, actual):

    tp = len(predicted & actual)

    fp = len(predicted - actual)

    fn = len(actual - predicted)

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

    print(f"True positives  : {tp}")

    print(f"False positives : {fp}")

    print(f"False negatives : {fn}")

    print(f"Precision       : {precision:.2%}")

    print(f"Recall          : {recall:.2%}")

    print(f"F1 score        : {f1:.2%}")


def main():

    df = DataLoader().load(
        DATA / "recurring_transactions.csv"
    )

    validation = DataValidator().validate(df)

    if not validation.is_valid:

        raise ValueError(
            "Dataset failed validation."
        )

    detector = RecurringExpenseDetector()

    start = perf_counter()

    result = detector.detect(df)

    elapsed = perf_counter() - start

    # Ground truth is loaded only after detection.
    recurring_truth = pl.read_csv(

        DATA / "recurring_ground_truth.csv",

        schema_overrides={

            "monthly_amount": pl.Decimal(20, 2),

            "annualized_amount": pl.Decimal(20, 2),

        },

    )

    redundancy_truth = pl.read_csv(

        DATA / "redundancy_ground_truth.csv",

        schema_overrides={

            "lower_cost_annualized": pl.Decimal(20, 2),

        },

    )

    predicted_subscriptions = set(
        result.subscriptions.select(
            SERIES_KEYS
        ).iter_rows()
    )

    actual_subscriptions = set(
        recurring_truth.select(
            SERIES_KEYS
        ).iter_rows()
    )

    predicted_pairs = {

        tuple(sorted([a, b]))

        for a, b in result.redundancy_findings.select([

            "product_id",
            "product_id_b",

        ]).iter_rows()

    }

    actual_pairs = {

        tuple(sorted([a, b]))

        for a, b in redundancy_truth.select([

            "subscription_a",
            "subscription_b",

        ]).iter_rows()

    }

    actual_monthly = sum(

        recurring_truth["monthly_amount"].to_list(),

        Decimal("0.00"),

    )

    actual_annual = sum(

        recurring_truth["annualized_amount"].to_list(),

        Decimal("0.00"),

    )

    actual_exposure = sum(

        redundancy_truth[
            "lower_cost_annualized"
        ].to_list(),

        Decimal("0.00"),

    )

    estimated_monthly = (
        result.monthly_spend_by_currency.get(
            "INR",
            Decimal("0.00"),
        )
    )

    estimated_annual = (
        result.annual_spend_by_currency.get(
            "INR",
            Decimal("0.00"),
        )
    )

    estimated_exposure = (
        result.review_exposure_by_currency.get(
            "INR",
            Decimal("0.00"),
        )
    )

    exposure_error = abs(
        estimated_exposure - actual_exposure
    )

    exposure_error_pct = (

        exposure_error / actual_exposure * 100

        if actual_exposure else Decimal("0.00")

    )

    print("=" * 70)

    print("COSTLEAK - RECURRING EXPENSE INTELLIGENCE")

    print("=" * 70)

    print(f"Transactions scanned   : {df.height:,}")

    print(
        f"Eligible transactions  : "
        f"{result.eligible_transactions:,}"
    )

    print(
        f"Recurring subscriptions: "
        f"{result.recurring_subscriptions}"
    )

    print(
        f"Recurring payments     : "
        f"{result.recurring_payments}"
    )

    print(
        f"Redundancy candidates  : "
        f"{result.redundancy_candidates}"
    )

    print(f"Detection time         : {elapsed:.6f}s")

    print(
        f"Throughput             : "
        f"{df.height / elapsed:,.0f} rows/s"
    )

    print("\nRECURRING SUBSCRIPTION DETECTION")

    evaluate(
        predicted_subscriptions,
        actual_subscriptions,
    )

    print("\nREDUNDANCY CANDIDATE DETECTION")

    evaluate(
        predicted_pairs,
        actual_pairs,
    )

    print("\nFINANCIAL INTELLIGENCE")

    print(
        f"Actual monthly spend   : "
        f"INR {actual_monthly:,.2f}"
    )

    print(
        f"Detected monthly spend : "
        f"INR {estimated_monthly:,.2f}"
    )

    print(
        f"Actual annual spend    : "
        f"INR {actual_annual:,.2f}"
    )

    print(
        f"Detected annual spend  : "
        f"INR {estimated_annual:,.2f}"
    )

    print(
        f"Actual review exposure : "
        f"INR {actual_exposure:,.2f}"
    )

    print(
        f"Detected review exposure: "
        f"INR {estimated_exposure:,.2f}"
    )

    print(
        f"Absolute exposure error: "
        f"INR {exposure_error:,.2f}"
    )

    print(
        f"Exposure error         : "
        f"{exposure_error_pct:.2f}%"
    )

    print("\nTOP 5 REDUNDANCY CANDIDATES")

    print(

        result.redundancy_findings.select([

            "department",

            "category",

            "product_name",

            "product_name_b",

            "monthly_amount",

            "monthly_amount_b",

            "annualized_review_exposure",

        ]).head(5)

    )

    output = ROOT / "reports"

    output.mkdir(
        parents=True,
        exist_ok=True,
    )

    result.subscriptions.write_csv(
        output / "recurring_subscriptions.csv"
    )

    result.payment_evidence.write_csv(
        output / "recurring_payment_evidence.csv"
    )

    result.redundancy_findings.write_csv(
        output / "redundancy_findings.csv"
    )

    print("\nReports generated successfully.")

    print(
        "Review exposure is not confirmed "
        "or recoverable savings."
    )

    print("=" * 70)


if __name__ == "__main__":

    main()
