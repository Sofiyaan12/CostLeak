from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict

import polars as pl

from costleak.analytics.reconciliation import (
    ReconciliationResult,
)


ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def percentage(numerator, denominator):

    if denominator == ZERO:
        return None

    return (
        numerator / denominator * 100
    ).quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )


@dataclass(frozen=True)
class FinancialKPI:

    currency: str
    total_paid_spend: Decimal
    paid_transactions: int
    affected_transactions: int
    raw_exposure: Decimal
    reconciled_exposure: Decimal
    overlap_adjustment: Decimal
    annualized_review_exposure: Decimal
    exposure_rate_pct: Decimal | None
    affected_transaction_rate_pct: Decimal | None

    def to_dict(self):

        return {
            key: str(value)
            if isinstance(value, Decimal)
            else value
            for key, value in vars(self).items()
        }


@dataclass(frozen=True)
class ExposureBreakdown:

    entity_id: str
    entity_name: str
    currency: str
    paid_spend: Decimal
    paid_transactions: int
    affected_transactions: int
    reconciled_exposure: Decimal
    exposure_rate_pct: Decimal | None

    def to_dict(self):

        return {
            key: str(value)
            if isinstance(value, Decimal)
            else value
            for key, value in vars(self).items()
        }


@dataclass
class FinancialAnalyticsResult:

    dataset_id: str
    kpis: tuple[FinancialKPI, ...]
    suppliers: tuple[ExposureBreakdown, ...]
    departments: tuple[ExposureBreakdown, ...]
    categories: tuple[ExposureBreakdown, ...]

    def to_dict(self):

        return {
            "dataset_id": self.dataset_id,

            "kpis": [
                row.to_dict()
                for row in self.kpis
            ],

            "suppliers": [
                row.to_dict()
                for row in self.suppliers
            ],

            "departments": [
                row.to_dict()
                for row in self.departments
            ],

            "categories": [
                row.to_dict()
                for row in self.categories
            ],
        }


class FinancialAnalytics:

    @staticmethod
    def _breakdown(
        paid,
        exposure_map,
        entity_column,
        name_column,
    ):

        grouped = defaultdict(
            lambda: {
                "paid_spend": ZERO,
                "paid_transactions": 0,
                "affected_transactions": 0,
                "exposure": ZERO,
                "names": set(),
            }
        )

        for row in paid.iter_rows(named=True):

            key = (
                row["currency"],
                row[entity_column],
            )

            group = grouped[key]

            group["names"].add(
                row[name_column]
            )

            group["paid_spend"] += (
                row["total_amount"]
            )

            group["paid_transactions"] += 1

            exposure_key = (
                row["currency"],
                row["transaction_id"],
            )

            if exposure_key in exposure_map:

                group["affected_transactions"] += 1

                group["exposure"] += (
                    exposure_map[exposure_key]
                )

        results = []

        for key, group in grouped.items():

            currency, entity_id = key

            results.append(
                ExposureBreakdown(
                    entity_id=entity_id,

                    entity_name=sorted(
                        group["names"]
                    )[0],

                    currency=currency,

                    paid_spend=group["paid_spend"],

                    paid_transactions=group[
                        "paid_transactions"
                    ],

                    affected_transactions=group[
                        "affected_transactions"
                    ],

                    reconciled_exposure=group[
                        "exposure"
                    ],

                    exposure_rate_pct=percentage(
                        group["exposure"],
                        group["paid_spend"],
                    ),
                )
            )

        return tuple(sorted(
            results,
            key=lambda row: (
                row.currency,
                -row.reconciled_exposure,
                row.entity_id,
            ),
        ))

    def analyze(
        self,
        df: pl.DataFrame,
        reconciliation: ReconciliationResult,
        dataset_id: str,
    ):

        if dataset_id != reconciliation.dataset_id:

            raise ValueError(
                "Dataset identifier mismatch."
            )

        if df["transaction_id"].n_unique() != df.height:

            raise ValueError(
                "Transaction IDs must be unique."
            )

        paid = df.filter(
            pl.col("payment_status") == "Paid"
        )

        paid_lookup = {
            (
                row["currency"],
                row["transaction_id"],
            ): row["total_amount"]

            for row in paid.select([
                "currency",
                "transaction_id",
                "total_amount",
            ]).iter_rows(named=True)
        }

        exposure_map = {}

        for row in reconciliation.exposures:

            key = (
                row.currency,
                row.transaction_id,
            )

            if key not in paid_lookup:

                raise ValueError(
                    f"Missing paid transaction: {key}"
                )

            if key in exposure_map:

                raise ValueError(
                    f"Repeated reconciled exposure: {key}"
                )

            if not row.reconciled_exposure.is_finite():

                raise ValueError(
                    "Non-finite exposure."
                )

            if (
                row.reconciled_exposure < ZERO
                or row.reconciled_exposure > paid_lookup[key]
            ):

                raise ValueError(
                    "Exposure exceeds valid transaction bounds."
                )

            exposure_map[key] = (
                row.reconciled_exposure
            )

        kpis = []

        currencies = sorted(
            paid["currency"].unique().to_list()
        )

        for currency in currencies:

            subset = paid.filter(
                pl.col("currency") == currency
            )

            spend = subset["total_amount"].sum()

            affected = sum(
                1
                for key in exposure_map
                if key[0] == currency
            )

            exposure = sum(
                (
                    amount
                    for key, amount in exposure_map.items()
                    if key[0] == currency
                ),
                ZERO,
            )

            expected = (
                reconciliation.reconciled_by_currency.get(
                    currency,
                    ZERO,
                )
            )

            if exposure != expected:

                raise ValueError(
                    "Reconciled exposure total mismatch."
                )

            raw = reconciliation.raw_by_currency.get(
                currency,
                ZERO,
            )

            adjustment = (
                reconciliation.adjustment_by_currency.get(
                    currency,
                    ZERO,
                )
            )

            if raw - adjustment != exposure:

                raise ValueError(
                    "Financial reconciliation mismatch."
                )

            kpis.append(
                FinancialKPI(
                    currency=currency,

                    total_paid_spend=spend,

                    paid_transactions=subset.height,

                    affected_transactions=affected,

                    raw_exposure=raw,

                    reconciled_exposure=exposure,

                    overlap_adjustment=adjustment,

                    annualized_review_exposure=(
                        reconciliation
                        .annualized_review_by_currency
                        .get(currency, ZERO)
                    ),

                    exposure_rate_pct=percentage(
                        exposure,
                        spend,
                    ),

                    affected_transaction_rate_pct=percentage(
                        Decimal(affected),
                        Decimal(subset.height),
                    ),
                )
            )

        suppliers = self._breakdown(
            paid,
            exposure_map,
            "supplier_id",
            "supplier_name",
        )

        departments = self._breakdown(
            paid,
            exposure_map,
            "department",
            "department",
        )

        categories = self._breakdown(
            paid,
            exposure_map,
            "category",
            "category",
        )

        for kpi in kpis:

            for breakdown in (
                suppliers,
                departments,
                categories,
            ):

                total = sum(
                    (
                        row.reconciled_exposure
                        for row in breakdown
                        if row.currency == kpi.currency
                    ),
                    ZERO,
                )

                if total != kpi.reconciled_exposure:

                    raise ValueError(
                        "Breakdown reconciliation failed."
                    )

        return FinancialAnalyticsResult(
            dataset_id=dataset_id,
            kpis=tuple(kpis),
            suppliers=suppliers,
            departments=departments,
            categories=categories,
        )
