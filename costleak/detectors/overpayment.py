
from dataclasses import dataclass
from decimal import Decimal

import polars as pl

from costleak.core.config import SupplierPriceConfig
from costleak.detectors.duplicate import (
    DuplicatePaymentDetector,
)


def _as_cents(value: Decimal) -> int:
    # Canonical unit prices have two decimal places.
    numerator, denominator = value.as_integer_ratio()
    return numerator * 100 // denominator


def _from_cents(cents: int) -> Decimal:
    whole, fraction = divmod(cents, 100)
    return Decimal(f"{whole}.{fraction:02d}")


def _median_cents(lower: Decimal, upper: Decimal) -> int:
    # The API historically rounds its reference price to cents, ties to even.
    whole, half = divmod(_as_cents(lower) + _as_cents(upper), 2)
    return whole + (half and whole % 2)


@dataclass
class SupplierPriceResult:

    total_transactions: int
    eligible_transactions: int
    benchmarked_transactions: int
    flagged_transactions: int
    findings: pl.DataFrame
    benchmarks: pl.DataFrame
    savings_by_currency: dict[str, Decimal]


class SupplierOverpaymentDetector:

    GROUP_COLUMNS = [
        "product_id",
        "currency",
    ]

    def __init__(
        self,
        config: SupplierPriceConfig | None = None,
    ):
        self.config = config or SupplierPriceConfig()

    def detect(
        self,
        df: pl.DataFrame,
    ) -> SupplierPriceResult:

        required = [
            "transaction_id",
            "invoice_id",
            "supplier_id",
            "product_id",
            "product_name",
            "payment_date",
            "payment_status",
            "quantity",
            "unit_price",
            "total_amount",
            "currency",
        ]

        missing = [
            col for col in required
            if col not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Missing columns: {missing}"
            )

        # Exclude previously detected duplicate payments.
        duplicates = DuplicatePaymentDetector().detect(df)

        clean = df.join(
            duplicates.findings.select("transaction_id"),
            on="transaction_id",
            how="anti",
        )

        # Only eligible completed purchases.
        eligible = clean.filter(
            pl.all_horizontal([
                pl.col(col).is_not_null()
                for col in required
            ])
        ).filter(
            (pl.col("payment_status") == "Paid")
            & (pl.col("quantity") > 0)
            & (pl.col("unit_price") > 0)
            & (pl.col("total_amount") > 0)
            & (pl.col("product_id").str.strip_chars() != "")
            & (pl.col("supplier_id").str.strip_chars() != "")
        )

        # Calculate product-level price benchmarks.
        benchmarks = (
            eligible
            .group_by(self.GROUP_COLUMNS)
            .agg(
                pl.col("unit_price")
                .sort()
                .get((pl.len() - 1) // 2)
                .alias("_lower_middle_price"),

                pl.col("unit_price")
                .sort()
                .get(pl.len() // 2)
                .alias("_upper_middle_price"),

                pl.col("unit_price")
                .min()
                .alias("minimum_unit_price"),

                pl.col("unit_price")
                .max()
                .alias("maximum_unit_price"),

                pl.len()
                .alias("reference_transactions"),

                pl.col("supplier_id")
                .n_unique()
                .alias("reference_suppliers"),
            )
        )

        # Require sufficient reference observations.
        benchmarks = benchmarks.filter(
            (
                pl.col("reference_transactions")
                >= self.config.min_reference_transactions
            )
            & (
                pl.col("reference_suppliers")
                >= self.config.min_reference_suppliers
            )
        )

        # On cent-valued inputs, price > exact threshold is identical to price
        # > floor(threshold in cents). Compute once per group using unbounded
        # Python integers, avoiding fixed-width decimal multiplication overflow.
        numerator, denominator = self.config.deviation_threshold.as_integer_ratio()
        reference_prices = []
        cutoffs = []
        for lower, upper, maximum in benchmarks.select(
            "_lower_middle_price", "_upper_middle_price", "maximum_unit_price",
        ).iter_rows():
            reference_cents = _median_cents(lower, upper)
            threshold_cents = reference_cents * (denominator + numerator) // denominator
            # Nothing exceeds the group maximum; capping the cutoff preserves
            # classification and keeps it representable as Decimal(20, 2).
            cutoffs.append(_from_cents(min(threshold_cents, _as_cents(maximum))))
            reference_prices.append(_from_cents(reference_cents))

        benchmarks = benchmarks.with_columns(
            pl.Series("reference_unit_price", reference_prices, dtype=pl.Decimal(20, 2)),
            pl.Series("_price_cutoff", cutoffs, dtype=pl.Decimal(20, 2)),
        ).drop("_lower_middle_price", "_upper_middle_price").filter(
            pl.col("reference_unit_price") > 0
        )

        analyzed = eligible.join(
            benchmarks,
            on=self.GROUP_COLUMNS,
            how="inner",
        )

        # Calculate price difference.
        analyzed = analyzed.with_columns(
            (
                pl.col("unit_price")
                - pl.col("reference_unit_price")
            ).alias("unit_price_difference")
        )

        findings = analyzed.filter(
            pl.col("unit_price") > pl.col("_price_cutoff")
        )

        # Calculate explainable financial impact.
        findings = findings.with_columns(

            (
                (
                    pl.col("unit_price_difference")
                    .cast(pl.Float64)
                    /
                    pl.col("reference_unit_price")
                    .cast(pl.Float64)
                ) * 100
            ).round(2).alias("price_deviation_pct"),

            (
                pl.col("unit_price_difference")
                * pl.col("quantity")
            ).cast(
                pl.Decimal(38, 2)
            ).alias("potential_savings"),

            pl.lit("CL-002").alias("rule_id"),

            pl.lit("supplier_overpayment")
            .alias("leakage_type"),

            pl.lit("Requires human verification")
            .alias("review_status"),
        )

        findings = findings.select([
            "rule_id",
            "leakage_type",
            "transaction_id",
            "invoice_id",
            "supplier_id",
            "product_id",
            "product_name",
            "payment_date",
            "currency",
            "quantity",
            "unit_price",
            "reference_unit_price",
            "unit_price_difference",
            "price_deviation_pct",
            "total_amount",
            "potential_savings",
            "reference_transactions",
            "reference_suppliers",
            "review_status",
        ]).sort(
            ["currency", "potential_savings", "transaction_id"],
            descending=[False, True, False],
        )

        savings = (
            findings
            .group_by("currency")
            .agg(
                pl.col("potential_savings").sum()
            )
        )

        savings_by_currency = {
            row["currency"]: row["potential_savings"]
            for row in savings.iter_rows(named=True)
        }

        return SupplierPriceResult(
            total_transactions=df.height,
            eligible_transactions=eligible.height,
            benchmarked_transactions=analyzed.height,
            flagged_transactions=findings.height,
            findings=findings,
            benchmarks=benchmarks.select(
                *self.GROUP_COLUMNS,
                "reference_unit_price",
                "minimum_unit_price",
                "maximum_unit_price",
                "reference_transactions",
                "reference_suppliers",
            ),
            savings_by_currency=savings_by_currency,
        )
