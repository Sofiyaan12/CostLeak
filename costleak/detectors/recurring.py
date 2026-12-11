
from dataclasses import dataclass
from decimal import Decimal

import polars as pl

from costleak.core.config import RecurringExpenseConfig
from costleak.detectors.duplicate import (
    DuplicatePaymentDetector,
)


@dataclass
class RecurringExpenseResult:

    total_transactions: int
    eligible_transactions: int
    recurring_subscriptions: int
    recurring_payments: int
    redundancy_candidates: int

    subscriptions: pl.DataFrame
    payment_evidence: pl.DataFrame
    redundancy_findings: pl.DataFrame

    monthly_spend_by_currency: dict[str, Decimal]
    annual_spend_by_currency: dict[str, Decimal]
    review_exposure_by_currency: dict[str, Decimal]


class RecurringExpenseDetector:

    GROUP_COLUMNS = [
        "supplier_id",
        "product_id",
        "department",
        "category",
        "currency",
    ]

    REDUNDANCY_COLUMNS = [
        "department",
        "category",
        "currency",
    ]

    def __init__(
        self,
        config: RecurringExpenseConfig | None = None,
    ):

        self.config = config or RecurringExpenseConfig()

    @staticmethod
    def summarize_currency(df, amount_column):

        summary = df.group_by("currency").agg(
            pl.col(amount_column).sum()
        )

        return {
            row["currency"]: row[amount_column]
            for row in summary.iter_rows(named=True)
        }

    def detect(
        self,
        df: pl.DataFrame,
    ) -> RecurringExpenseResult:

        required = [
            "transaction_id",
            "invoice_id",
            "supplier_id",
            "supplier_name",
            "product_id",
            "product_name",
            "department",
            "category",
            "currency",
            "payment_date",
            "payment_status",
            "total_amount",
        ]

        missing = [
            col for col in required
            if col not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Missing columns: {missing}"
            )

        # Exclude duplicate payment candidates.
        duplicates = DuplicatePaymentDetector().detect(df)

        clean = df.join(
            duplicates.findings.select("transaction_id"),
            on="transaction_id",
            how="anti",
        )

        # Restrict analysis to eligible paid expenses.
        eligible = clean.filter(
            pl.all_horizontal([
                pl.col(col).is_not_null()
                for col in required
            ])
        ).filter(
            (pl.col("payment_status") == "Paid")
            & (pl.col("total_amount") > 0)
            & pl.all_horizontal([
                pl.col(col).str.strip_chars() != ""
                for col in self.GROUP_COLUMNS
            ])
        )

        # Sort transactions chronologically.
        ordered = eligible.sort(
            self.GROUP_COLUMNS
            + ["payment_date", "transaction_id"]
        )

        # Calculate billing intervals.
        ordered = ordered.with_columns(

            pl.col("payment_date")
            .diff()
            .over(self.GROUP_COLUMNS)
            .dt.total_days()
            .alias("interval_days")

        )

        # Calculate recurring series statistics.
        series = ordered.group_by(
            self.GROUP_COLUMNS
        ).agg(

            pl.col("supplier_name")
            .first(),

            pl.col("product_name")
            .first(),

            pl.len()
            .alias("payment_count"),

            pl.col("payment_date")
            .min()
            .alias("first_payment_date"),

            pl.col("payment_date")
            .max()
            .alias("last_payment_date"),

            pl.col("interval_days")
            .min()
            .alias("minimum_interval"),

            pl.col("interval_days")
            .max()
            .alias("maximum_interval"),

            pl.col("interval_days")
            .median()
            .alias("median_interval"),

            pl.col("total_amount")
            .median()
            .round(2)
            .cast(pl.Decimal(20, 2))
            .alias("monthly_amount"),

            pl.col("total_amount")
            .min()
            .alias("minimum_amount"),

            pl.col("total_amount")
            .max()
            .alias("maximum_amount"),

            pl.col("total_amount")
            .sum()
            .alias("observed_spend"),

        )

        # Require consistent monthly intervals.
        series = series.filter(

            (
                pl.col("payment_count")
                >= self.config.min_payments
            )

            & (
                pl.col("minimum_interval")
                >= self.config.min_interval_days
            )

            & (
                pl.col("maximum_interval")
                <= self.config.max_interval_days
            )

            & (pl.col("monthly_amount") > 0)

        )

        # Require billing amount consistency.
        lower_multiplier = (
            Decimal("1.00")
            - self.config.amount_tolerance
        )

        upper_multiplier = (
            Decimal("1.00")
            + self.config.amount_tolerance
        )

        subscriptions = series.filter(

            (
                pl.col("minimum_amount")
                >= pl.col("monthly_amount")
                * lower_multiplier
            )

            & (
                pl.col("maximum_amount")
                <= pl.col("monthly_amount")
                * upper_multiplier
            )

        )

        # Annualized run-rate expenditure.
        subscriptions = subscriptions.with_columns(

            (
                pl.col("monthly_amount") * 12
            ).cast(
                pl.Decimal(38, 2)
            ).alias("annualized_amount"),

            pl.lit("Monthly")
            .alias("billing_frequency"),

            pl.lit("CL-004")
            .alias("rule_id"),

            pl.lit("Recurring expense identified")
            .alias("review_status"),

        ).sort(self.GROUP_COLUMNS)

        # Stable series identifier within this result.
        subscriptions = subscriptions.with_row_index(
            "series_id",
            offset=1,
        )

        # Preserve transaction-level evidence.
        payment_evidence = ordered.join(

            subscriptions.select(
                self.GROUP_COLUMNS
                + ["series_id", "monthly_amount"]
            ),

            on=self.GROUP_COLUMNS,

            how="inner",

        ).select([

            "series_id",
            "transaction_id",
            "invoice_id",
            "supplier_id",
            "product_id",
            "department",
            "category",
            "currency",
            "payment_date",
            "total_amount",
            "monthly_amount",
            "interval_days",

        ]).sort([
            "series_id",
            "payment_date",
            "transaction_id",
        ])

        # Compare subscriptions within explicitly
        # classified subscription service categories.
        comparable = subscriptions.filter(
            pl.col("category")
            .str.starts_with("Subscription - ")
        )

        pairs = comparable.join(

            comparable,

            on=self.REDUNDANCY_COLUMNS,

            how="inner",

            suffix="_b",

        )

        # Avoid self-comparisons and mirrored pairs.
        # Require different suppliers and products.
        pairs = pairs.filter(

            (
                pl.col("series_id")
                < pl.col("series_id_b")
            )

            & (
                pl.col("supplier_id")
                != pl.col("supplier_id_b")
            )

            & (
                pl.col("product_id")
                != pl.col("product_id_b")
            )

            & (
                pl.col("first_payment_date")
                <= pl.col("last_payment_date_b")
            )

            & (
                pl.col("first_payment_date_b")
                <= pl.col("last_payment_date")
            )

        )

        pairs = pairs.with_columns(

            (
                pl.col("monthly_amount")
                + pl.col("monthly_amount_b")
            ).alias("combined_monthly_cost"),

            pl.min_horizontal(

                pl.col("annualized_amount"),

                pl.col("annualized_amount_b"),

            ).alias("annualized_review_exposure"),

            pl.lit("CL-004")
            .alias("rule_id"),

            pl.lit("Potential subscription redundancy")
            .alias("finding_type"),

            pl.lit(
                "Overlapping subscription category "
                "and billing periods"
            ).alias("reason"),

            pl.lit("Requires human verification")
            .alias("review_status"),

        )

        redundancy_findings = pairs.select([

            "rule_id",
            "finding_type",
            "department",
            "category",
            "currency",
            "series_id",
            "series_id_b",
            "supplier_id",
            "supplier_id_b",
            "supplier_name",
            "supplier_name_b",
            "product_id",
            "product_id_b",
            "product_name",
            "product_name_b",
            "payment_count",
            "payment_count_b",
            "first_payment_date",
            "first_payment_date_b",
            "last_payment_date",
            "last_payment_date_b",
            "monthly_amount",
            "monthly_amount_b",
            "combined_monthly_cost",
            "annualized_review_exposure",
            "reason",
            "review_status",

        ]).sort(

            [
                "currency",
                "annualized_review_exposure",
                "series_id",
                "series_id_b",
            ],

            descending=[False, True, False, False],

        )

        # Aggregate review exposure conservatively.
        # Count each selected subscription only once.
        selected_exposure = redundancy_findings.with_columns(

            pl.when(
                pl.col("monthly_amount")
                <= pl.col("monthly_amount_b")
            )
            .then(pl.col("series_id"))
            .otherwise(pl.col("series_id_b"))
            .alias("review_series_id")

        ).select([

            "currency",
            "review_series_id",
            "annualized_review_exposure",

        ]).unique(
            subset=["currency", "review_series_id"]
        )

        return RecurringExpenseResult(

            total_transactions=df.height,

            eligible_transactions=eligible.height,

            recurring_subscriptions=subscriptions.height,

            recurring_payments=payment_evidence.height,

            redundancy_candidates=redundancy_findings.height,

            subscriptions=subscriptions,

            payment_evidence=payment_evidence,

            redundancy_findings=redundancy_findings,

            monthly_spend_by_currency=(
                self.summarize_currency(
                    subscriptions,
                    "monthly_amount",
                )
            ),

            annual_spend_by_currency=(
                self.summarize_currency(
                    subscriptions,
                    "annualized_amount",
                )
            ),

            review_exposure_by_currency=(
                self.summarize_currency(
                    selected_exposure,
                    "annualized_review_exposure",
                )
            ),

        )
