
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class SupplierPriceConfig:

    deviation_threshold: Decimal = Decimal("0.20")

    min_reference_transactions: int = 10

    min_reference_suppliers: int = 3

    def __post_init__(self):

        if self.deviation_threshold <= 0:
            raise ValueError(
                "Deviation threshold must be positive."
            )

        if self.min_reference_transactions < 1:
            raise ValueError(
                "Minimum transactions must be positive."
            )

        if self.min_reference_suppliers < 1:
            raise ValueError(
                "Minimum suppliers must be positive."
            )


@dataclass(frozen=True)
class AnomalyConfig:

    modified_z_threshold: float = 3.5

    iqr_multiplier: float = 1.5

    min_reference_transactions: int = 30

    def __post_init__(self):

        if self.modified_z_threshold <= 0:
            raise ValueError(
                "Z-score threshold must be positive."
            )

        if self.iqr_multiplier <= 0:
            raise ValueError(
                "IQR multiplier must be positive."
            )

        if self.min_reference_transactions < 4:
            raise ValueError(
                "At least four reference records required."
            )


@dataclass(frozen=True)
class RecurringExpenseConfig:

    min_payments: int = 6

    min_interval_days: int = 26

    max_interval_days: int = 35

    amount_tolerance: Decimal = Decimal("0.10")

    def __post_init__(self):

        if self.min_payments < 3:
            raise ValueError(
                "At least three payments required."
            )

        if self.min_interval_days < 1:
            raise ValueError(
                "Minimum interval must be positive."
            )

        if self.max_interval_days < self.min_interval_days:
            raise ValueError(
                "Invalid billing interval range."
            )

        if not Decimal("0") <= self.amount_tolerance < Decimal("1"):
            raise ValueError(
                "Invalid amount tolerance."
            )

