
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

import polars as pl

from costleak.core.config import AnomalyConfig
from costleak.detectors.duplicate import (
    DuplicatePaymentDetector,
)


def _quarter_quantile(
    sorted_values: list[int], rank: int,
) -> int:
    """Linear quantile at rank/4, returned in exact quarter units."""
    index, remainder = divmod((len(sorted_values) - 1) * rank, 4)
    lower = sorted_values[index]
    upper = sorted_values[index + (remainder > 0)]
    return (4 - remainder) * lower + remainder * upper


def _from_hundredths(value: int) -> Decimal:
    whole, fractional = divmod(value, 100)
    return Decimal(f"{whole}.{fractional:02d}")


def _as_scaled_int(value: Decimal, scale: int) -> int:
    numerator, denominator = value.as_integer_ratio()
    return numerator * scale // denominator


def _quantity_stats(
    quantities: list[int], z_threshold: Fraction, iqr_multiplier: Fraction,
) -> tuple:
    quantities.sort()
    median4 = _quarter_quantile(quantities, 2)
    q1_4 = _quarter_quantile(quantities, 1)
    q3_4 = _quarter_quantile(quantities, 3)
    iqr4 = q3_4 - q1_4

    # The absolute deviations are in half units; their median is in quarters.
    absolute2 = sorted(abs(2 * quantity - median4 // 2) for quantity in quantities)
    mad4 = _quarter_quantile(absolute2, 2) // 2
    fence = (q3_4 + iqr_multiplier * iqr4) / 4
    cutoff = fence
    if mad4 > 0:
        # Z = (67449 / 100000) * ((4 * quantity - median4) / mad4).
        z_cutoff = (median4 + z_threshold * 100000 * mad4 / 67449) / 4
        cutoff = max(fence, z_cutoff)
    elif iqr4 == 0:
        cutoff = Fraction(median4, 4)

    # Quantity is Int64. For q > cutoff, q > floor(cutoff) is identical.
    floor = min(cutoff.numerator // cutoff.denominator, quantities[-1])
    exact = tuple(_from_hundredths(value * 25)
                  for value in (median4, q1_4, q3_4, mad4, iqr4))
    return (*exact, float(fence), floor)


def _finding_metrics(quantity: int, median: Decimal, mad: Decimal, unit_price: Decimal):
    excess2 = 2 * quantity - _as_scaled_int(median, 2)
    half_cents = excess2 * _as_scaled_int(unit_price, 100)
    # Exposure is positive. Half up at the single conversion to currency cents.
    exposure = _from_hundredths((half_cents + 1) // 2)

    mad4 = _as_scaled_int(mad, 4)
    if mad4:
        z_numerator = 134898 * excess2
        z_denominator = 100000 * mad4
        severity = ("Critical" if z_numerator >= 10 * z_denominator else
                    "High" if z_numerator >= 6 * z_denominator else "Medium")
        z_score = z_numerator / z_denominator
    else:
        severity = "Review"
        z_score = None
    return _from_hundredths(excess2 * 50), exposure, z_score, severity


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

        # Retain Decimal-backed exact quantities for financial reconciliation.
        # Floats for displaying a fence/score do not drive any decision.
        exact_quantity = pl.Decimal(21, 2)
        z_threshold = Fraction(str(self.config.modified_z_threshold))
        iqr_multiplier = Fraction(str(self.config.iqr_multiplier))
        grouped = eligible.group_by(self.GROUP_COLUMNS).agg(
            pl.col("quantity").alias("_quantities"),
            pl.len().alias("reference_transactions"),
        ).filter(
            pl.col("reference_transactions") >= self.config.min_reference_transactions
        )
        statistics = [
            (*group, count, *_quantity_stats(quantities, z_threshold, iqr_multiplier))
            for *group, quantities, count in grouped.iter_rows()
        ]
        benchmarks = pl.DataFrame(
            statistics,
            schema={
                **{key: eligible.schema[key] for key in self.GROUP_COLUMNS},
                "reference_transactions": pl.UInt32,
                "median_quantity": exact_quantity,
                "q1": exact_quantity,
                "q3": exact_quantity,
                "mad": exact_quantity,
                "iqr": exact_quantity,
                "upper_fence": pl.Float64,
                "_quantity_cutoff": pl.Int64,
            },
            orient="row",
        )
        analyzed = eligible.join(benchmarks, on=self.GROUP_COLUMNS, how="inner")
        findings = analyzed.filter(pl.col("quantity") > pl.col("_quantity_cutoff"))

        metrics = [
            _finding_metrics(quantity, median, mad, price)
            for quantity, median, mad, price in findings.select(
                "quantity", "median_quantity", "mad", "unit_price"
            ).iter_rows()
        ]
        metric_frame = pl.DataFrame(
            metrics,
            schema={
                "excess_quantity": exact_quantity,
                "estimated_excess_spend": pl.Decimal(38, 2),
                "modified_z_score": pl.Float64,
                "severity": pl.String,
            },
            orient="row",
        )
        findings = findings.hstack(metric_frame).with_columns(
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

            benchmarks=benchmarks.select(
                *self.GROUP_COLUMNS,
                "median_quantity", "q1", "q3", "reference_transactions",
                "mad", "iqr", "upper_fence",
            ),

            exposure_by_currency=exposure_by_currency,
        )
