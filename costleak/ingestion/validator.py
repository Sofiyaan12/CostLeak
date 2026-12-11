
from dataclasses import dataclass
from decimal import Decimal

import polars as pl

from costleak.core.schema import REQUIRED_COLUMNS


@dataclass(frozen=True)
class ValidationIssue:
    rule_id: str
    description: str
    severity: str
    affected_rows: int


@dataclass
class ValidationResult:
    total_rows: int
    issues: list[ValidationIssue]

    @property
    def is_valid(self) -> bool:
        return len(self.issues) == 0


class DataValidator:

    VALID_PAYMENT_STATUSES = {
        "Paid",
        "Pending",
        "Failed",
        "Cancelled",
    }

    def validate(
        self, df: pl.DataFrame
    ) -> ValidationResult:

        issues = []

        missing_columns = [
            col for col in REQUIRED_COLUMNS
            if col not in df.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing columns: {missing_columns}"
            )

        def add_issue(
            rule_id,
            description,
            severity,
            count,
        ):
            if count > 0:
                issues.append(
                    ValidationIssue(
                        rule_id=rule_id,
                        description=description,
                        severity=severity,
                        affected_rows=count,
                    )
                )

        # Define validation expressions
        rules = [
            (
                "DQ-001",
                "Missing required values",
                "Critical",
                pl.any_horizontal([
                    pl.col(col).is_null()
                    for col in REQUIRED_COLUMNS
                ]),
            ),
            (
                "DQ-002",
                "Duplicate transaction IDs",
                "Critical",
                pl.col("transaction_id").is_duplicated(),
            ),
            (
                "DQ-003",
                "Invalid quantity",
                "High",
                pl.col("quantity") <= 0,
            ),
            (
                "DQ-004",
                "Negative unit price",
                "High",
                pl.col("unit_price") < 0,
            ),
            (
                "DQ-005",
                "Negative transaction amount",
                "High",
                pl.col("total_amount") < 0,
            ),
            (
                "DQ-006",
                "Incorrect amount calculation",
                "High",
                (
                    (
                        pl.col("quantity")
                        * pl.col("unit_price")
                    )
                    - pl.col("total_amount")
                ).abs() > Decimal("0.01"),
            ),
            (
                "DQ-007",
                "Invalid currency format",
                "High",
                ~pl.col("currency").str.contains(
                    r"^[A-Z]{3}$"
                ),
            ),
            (
                "DQ-008",
                "Invalid payment status",
                "High",
                ~pl.col("payment_status").is_in(
                    list(self.VALID_PAYMENT_STATUSES)
                ),
            ),
            (
                "DQ-009",
                "Empty required text fields",
                "High",
                pl.any_horizontal([
                    pl.col(col).str.strip_chars() == ""
                    for col in REQUIRED_COLUMNS
                    if df.schema[col] == pl.String
                ]),
            ),
        ]

        # Evaluate validation rules together
        counts = df.select([
            expression
            .fill_null(False)
            .cast(pl.UInt64)
            .sum()
            .alias(rule_id)
            for rule_id, _, _, expression in rules
        ]).row(0, named=True)

        for rule_id, description, severity, _ in rules:
            add_issue(
                rule_id,
                description,
                severity,
                counts[rule_id],
            )

        return ValidationResult(
            total_rows=df.height,
            issues=issues,
        )
