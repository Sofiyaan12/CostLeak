
from dataclasses import dataclass
from decimal import Decimal

import polars as pl


@dataclass
class DuplicateDetectionResult:
    total_transactions: int
    paid_transactions: int
    duplicate_groups: int
    potential_duplicates: int
    findings: pl.DataFrame
    savings_by_currency: dict[str, Decimal]


class DuplicatePaymentDetector:

    MATCH_COLUMNS = [
        "supplier_id",
        "invoice_id",
        "total_amount",
        "currency",
    ]

    def detect(
        self,
        df: pl.DataFrame,
    ) -> DuplicateDetectionResult:

        required = [
            *self.MATCH_COLUMNS,
            "transaction_id",
            "payment_date",
            "payment_status",
        ]

        missing = [
            col for col in required
            if col not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Missing columns: {missing}"
            )

        # Only completed payments are eligible.
        paid = df.filter(
            pl.col("payment_status") == "Paid"
        )

        # Exclude incomplete matching keys.
        eligible = paid.filter(
            pl.all_horizontal([
                pl.col(col).is_not_null()
                for col in required
            ])
        ).filter(
            (pl.col("total_amount") > 0)
            & (pl.col("invoice_id").str.strip_chars() != "")
            & (pl.col("supplier_id").str.strip_chars() != "")
        )

        # Deterministic reference selection.
        ordered = eligible.sort([
            "payment_date",
            "transaction_id",
        ])

        grouped = ordered.with_columns(
            pl.len()
            .over(self.MATCH_COLUMNS)
            .alias("group_size"),

            pl.col("transaction_id")
            .first()
            .over(self.MATCH_COLUMNS)
            .alias("reference_transaction_id"),

            pl.col("payment_date")
            .first()
            .over(self.MATCH_COLUMNS)
            .alias("reference_payment_date"),
        )

        # Keep additional payments only.
        findings = grouped.filter(
            (pl.col("group_size") > 1)
            & (
                pl.col("transaction_id")
                != pl.col("reference_transaction_id")
            )
        )

        findings = findings.with_columns(
            pl.lit("CL-001").alias("rule_id"),

            pl.lit("duplicate_payment")
            .alias("leakage_type"),

            pl.col("total_amount")
            .alias("potential_savings"),

            pl.lit("Requires human verification")
            .alias("review_status"),
        )

        findings = findings.select([
            "rule_id",
            "leakage_type",
            "transaction_id",
            "reference_transaction_id",
            "invoice_id",
            "supplier_id",
            "payment_date",
            "reference_payment_date",
            "currency",
            "total_amount",
            "potential_savings",
            "group_size",
            "review_status",
        ])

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

        duplicate_groups = (
            findings
            .select(self.MATCH_COLUMNS)
            .unique()
            .height
        )

        return DuplicateDetectionResult(
            total_transactions=df.height,
            paid_transactions=paid.height,
            duplicate_groups=duplicate_groups,
            potential_duplicates=findings.height,
            findings=findings,
            savings_by_currency=savings_by_currency,
        )
