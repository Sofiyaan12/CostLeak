
from dataclasses import dataclass
from decimal import Decimal

import polars as pl

from costleak.core.config import AnomalyConfig
from costleak.detectors.duplicate import (
    DuplicatePaymentDetector,
)


@dataclass
class AnomalyDetectionResult:

    total_transactions: int
    eligible_transactions: int
    benchmarked_transactions: int
    flagged_transactions: int
    findings: pl.DataFrame
    benchmarks: pl.DataFrame
    exposure_by_currency: dict[str, Decimal]


class StatisticalAnomalyDetector:

    GROUP_COLUMNS = [
        "product_id",
        "department",
        "currency",
    ]

    def __init__(
        self,
        config: AnomalyConfig | None = None,
    ):
        self.config = config or AnomalyConfig()

    def detect(
        self,
        df: pl.DataFrame,
    ) -> AnomalyDetectionResult:

        required = [
            "transaction_id",
            "invoice_id",
            "supplier_id",
            "product_id",
            "product_name",
            "department",
            "currency",
            "payment_date",
            "payment_status",
            "quantity",
            "unit_price",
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

        # Remove previously detected duplicates.
        duplicates = DuplicatePaymentDetector().detect(df)

        clean = df.join(
            duplicates.findings.select("transaction_id"),
            on="transaction_id",
            how="anti",
        )

        # Eligible completed purchases.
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
            & (pl.col("department").str.strip_chars() != "")
        )

        # Calculate robust group statistics.
        benchmarks = (
            eligible
            .group_by(self.GROUP_COLUMNS)
            .agg(

                pl.col("quantity")
                .median()
                .alias("median_quantity"),

                pl.col("quantity")
                .quantile(
                    0.25,
                    interpolation="linear",
                )
                .alias("q1"),

                pl.col("quantity")
                .quantile(
                    0.75,
                    interpolation="linear",
                )
                .alias("q3"),

                pl.len()
                .alias("reference_transactions"),
            )
        )

        benchmarks = benchmarks.filter(
            pl.col("reference_transactions")
            >= self.config.min_reference_transactions
        )

        # Calculate absolute deviations.
        deviations = eligible.join(
            benchmarks,
            on=self.GROUP_COLUMNS,
            how="inner",
        ).with_columns(
            (
                pl.col("quantity").cast(pl.Float64)
                - pl.col("median_quantity")
            ).abs().alias("absolute_deviation")
        )

        # Median absolute deviation.
        mad_stats = (
            deviations
            .group_by(self.GROUP_COLUMNS)
            .agg(
                pl.col("absolute_deviation")
                .median()
                .alias("mad")
            )
        )

        benchmarks = benchmarks.join(
            mad_stats,
            on=self.GROUP_COLUMNS,
            how="inner",
        ).with_columns(
            (
                pl.col("q3") - pl.col("q1")
            ).alias("iqr")
        ).with_columns(
            (
                pl.col("q3")
                + self.config.iqr_multiplier
                * pl.col("iqr")
            ).alias("upper_fence")
        )

        analyzed = eligible.join(
            benchmarks,
            on=self.GROUP_COLUMNS,
            how="inner",
        )

        # Safe modified Z-score calculation.
        analyzed = analyzed.with_columns(
            pl.when(pl.col("mad") > 0)
            .then(
                0.67449
                * (
                    pl.col("quantity").cast(pl.Float64)
                    - pl.col("median_quantity")
                )
                / pl.col("mad")
            )
            .otherwise(
                pl.lit(None, dtype=pl.Float64)
            )
            .alias("modified_z_score")
        )

        # Combined MAD and IQR detection.
        analyzed = analyzed.with_columns(

            (
                pl.col("quantity")
                > pl.col("upper_fence")
            ).alias("iqr_flag"),

            (
                pl.col("modified_z_score")
                > self.config.modified_z_threshold
            ).fill_null(False).alias("mad_flag"),
        )

        findings = analyzed.filter(

            (
                (pl.col("mad") > 0)
                & pl.col("mad_flag")
                & pl.col("iqr_flag")
            )

            |

            (
                (pl.col("mad") == 0)
                & (pl.col("iqr") > 0)
                & pl.col("iqr_flag")
            )

            |

            (
                (pl.col("mad") == 0)
                & (pl.col("iqr") == 0)
                & (
                    pl.col("quantity")
                    > pl.col("median_quantity")
                )
            )
        )

        # Estimate quantity above the group median.
        findings = findings.with_columns(
            (
                pl.col("quantity").cast(pl.Float64)
                - pl.col("median_quantity")
            ).alias("excess_quantity")
        )

        # Keep monetary calculations in Decimal.
        findings = findings.with_columns(

            (
                pl.col("excess_quantity")
                .cast(pl.Decimal(20, 2))
                * pl.col("unit_price")
            ).cast(
                pl.Decimal(38, 2)
            ).alias("estimated_excess_spend"),

            pl.when(
                pl.col("modified_z_score") >= 10
            )
            .then(pl.lit("Critical"))

            .when(
                pl.col("modified_z_score") >= 6
            )
            .then(pl.lit("High"))

            .when(pl.col("mad") == 0)
            .then(pl.lit("Review"))

            .otherwise(pl.lit("Medium"))
            .alias("severity"),

            pl.when(pl.col("mad") > 0)
            .then(pl.lit("MAD + IQR"))

            .when(pl.col("iqr") > 0)
            .then(pl.lit("IQR fallback"))

            .otherwise(
                pl.lit("Constant baseline deviation")
            )
            .alias("detection_method"),

            pl.lit("CL-003").alias("rule_id"),

            pl.lit("quantity_anomaly")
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
            "department",
            "payment_date",
            "currency",
            "quantity",
            "median_quantity",
            "excess_quantity",
            "unit_price",
            "total_amount",
            "mad",
            "q1",
            "q3",
            "iqr",
            "upper_fence",
            "modified_z_score",
            "reference_transactions",
            "estimated_excess_spend",
            "detection_method",
            "severity",
            "review_status",

        ]).sort(
            [
                "currency",
                "estimated_excess_spend",
                "transaction_id",
            ],
            descending=[False, True, False],
        )

        exposure = (
            findings
            .group_by("currency")
            .agg(
                pl.col("estimated_excess_spend").sum()
            )
        )

        exposure_by_currency = {
            row["currency"]: row["estimated_excess_spend"]
            for row in exposure.iter_rows(named=True)
        }

        return AnomalyDetectionResult(

            total_transactions=df.height,

            eligible_transactions=eligible.height,

            benchmarked_transactions=analyzed.height,

            flagged_transactions=findings.height,

            findings=findings,

            benchmarks=benchmarks,

            exposure_by_currency=exposure_by_currency,
        )
