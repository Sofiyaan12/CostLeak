
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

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

        # Store exact minor units; standard transaction amounts have scale two.
        minor = pl.col("total_amount").cast(pl.Decimal(20, 2)).to_physical()
        ordered = ordered.with_columns(minor.alias("_amount_minor"))
        ordered_minor = pl.col("_amount_minor").sort()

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

            (
                ordered_minor.get((pl.len() - 1) // 2)
                + ordered_minor.get(pl.len() // 2)
            ).alias("_monthly_twice_minor"),

            pl.col("total_amount").min().alias("minimum_amount"),
            pl.col("total_amount").max().alias("maximum_amount"),
            pl.col("_amount_minor").min().alias("_minimum_minor"),
            pl.col("_amount_minor").max().alias("_maximum_minor"),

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

            & (pl.col("_monthly_twice_minor") > 0)

        )

        # Preserve half cents through comparison and annualization.
        # Integer cross-multiplication avoids rounding the tolerance boundary.
        tolerance = Fraction(self.config.amount_tolerance)
        denominator, numerator = tolerance.denominator, tolerance.numerator
        eligible_amounts = []
        monthly_amounts = []
        annual_amounts = []

        def from_minor(value):
            units, cents = divmod(value, 100)
            return Decimal(f"{units}.{cents:02d}")

        stats = series.select("_monthly_twice_minor", "_minimum_minor", "_maximum_minor")
        for twice, minimum, maximum in stats.iter_rows():
            amount_eligible = (
                2 * minimum * denominator >= twice * (denominator - numerator)
                and 2 * maximum * denominator <= twice * (denominator + numerator)
            )
            eligible_amounts.append(amount_eligible)
            if amount_eligible:
                # Monthly display remains two decimals (nearest cent, ties to even).
                cents, half_cent = divmod(twice, 2)
                monthly_amounts.append(from_minor(cents + (half_cent and cents % 2)))
                annual_amounts.append(from_minor(twice * 6))

        subscriptions = series.filter(pl.Series(eligible_amounts, dtype=pl.Boolean)).drop(
            "_monthly_twice_minor", "_minimum_minor", "_maximum_minor"
        ).with_columns(
            pl.Series("monthly_amount", monthly_amounts, dtype=pl.Decimal(20, 2)),
            pl.Series("annualized_amount", annual_amounts, dtype=pl.Decimal(38, 2)),

            pl.lit("Monthly")
            .alias("billing_frequency"),

            pl.lit("CL-004")
            .alias("rule_id"),

            pl.lit("Recurring expense identified")
            .alias("review_status"),

        ).select(
            self.GROUP_COLUMNS + [
                "supplier_name", "product_name", "payment_count", "first_payment_date",
                "last_payment_date", "minimum_interval", "maximum_interval", "median_interval",
                "monthly_amount", "minimum_amount", "maximum_amount", "observed_spend",
                "annualized_amount", "billing_frequency", "rule_id", "review_status",
            ]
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

        pairs = self._overlaps(comparable)

        pairs = pairs.with_columns(

            (
                pl.col("monthly_amount")
                + pl.col("monthly_amount_b")
            ).alias("combined_monthly_cost"),

            pl.min_horizontal(

                pl.col("annualized_amount"),

                pl.col("annualized_amount_b"),

            ).alias("annualized_review_exposure"),

            pl.when(pl.col("annualized_amount") <= pl.col("annualized_amount_b"))
            .then(pl.col("series_id"))
            .otherwise(pl.col("series_id_b"))
            .alias("_review_series_id"),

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
            "_review_series_id",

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
        selected_exposure = redundancy_findings.select(
            "currency", "_review_series_id", "annualized_review_exposure",
        ).unique(subset=["currency", "_review_series_id"])
        redundancy_findings = redundancy_findings.drop("_review_series_id")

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

    def _overlaps(self, frame: pl.DataFrame) -> pl.DataFrame:
        """Bound the transient join by slicing left rows. Retain every eligible pair."""
        by = self.REDUNDANCY_COLUMNS
        index = frame.select(*by, "series_id", "supplier_id", "product_id",
                             "first_payment_date", "last_payment_date").with_row_index("_pos")
        largest = index.group_by(by).len()["len"].max() or 1
        batch = max(1, 262144 // largest)

        def matches(left):
            return (left.join(index, on=by, how="inner", suffix="_b")
                    .filter(
                        (pl.col("series_id") < pl.col("series_id_b"))
                        & (pl.col("supplier_id") != pl.col("supplier_id_b"))
                        & (pl.col("product_id") != pl.col("product_id_b"))
                        & (pl.col("first_payment_date") <= pl.col("last_payment_date_b"))
                        & (pl.col("first_payment_date_b") <= pl.col("last_payment_date"))
                    ).select("_pos", "_pos_b"))

        ids = (matches(index) if index.height <= batch else
               pl.concat([matches(part) for part in index.iter_slices(batch)]))
        right = frame.drop(by)
        return frame[ids["_pos"]].hstack(
            right[ids["_pos_b"]].rename({c: c + "_b" for c in right.columns})
        )
