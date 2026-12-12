from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from costleak.core.engine import AnalysisResult
from costleak.core.findings import RuleID


ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def money(value):

    return Decimal(str(value)).quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )


@dataclass(frozen=True)
class ReconciledExposure:

    transaction_id: str
    currency: str
    rule_ids: tuple[str, ...]
    finding_ids: tuple[str, ...]
    raw_exposure: Decimal
    reconciled_exposure: Decimal
    adjustment: Decimal
    method: str

    def to_dict(self):

        return {
            "transaction_id": self.transaction_id,
            "currency": self.currency,
            "rule_ids": list(self.rule_ids),
            "finding_ids": list(self.finding_ids),
            "raw_exposure": str(self.raw_exposure),
            "reconciled_exposure": str(
                self.reconciled_exposure
            ),
            "adjustment": str(self.adjustment),
            "method": self.method,
        }


@dataclass
class ReconciliationResult:

    dataset_id: str

    exposures: tuple[ReconciledExposure, ...]

    raw_by_currency: dict[str, Decimal]

    reconciled_by_currency: dict[str, Decimal]

    adjustment_by_currency: dict[str, Decimal]

    overlapping_transactions: int

    annualized_review_by_currency: dict[str, Decimal]

    def to_dict(self):

        return {
            "dataset_id": self.dataset_id,

            "historical_transactions":
                len(self.exposures),

            "overlapping_transactions":
                self.overlapping_transactions,

            "raw_by_currency": {
                k: str(v)
                for k, v in self.raw_by_currency.items()
            },

            "reconciled_by_currency": {
                k: str(v)
                for k, v
                in self.reconciled_by_currency.items()
            },

            "adjustment_by_currency": {
                k: str(v)
                for k, v
                in self.adjustment_by_currency.items()
            },

            "annualized_review_by_currency": {
                k: str(v)
                for k, v
                in self.annualized_review_by_currency.items()
            },

            "exposures": [
                row.to_dict()
                for row in self.exposures
            ],
        }


class FinancialReconciler:

    @staticmethod
    def reconcile_price_quantity(
        actual_quantity,
        actual_price,
        reference_quantity,
        reference_price,
    ):

        qa = Decimal(str(actual_quantity))
        pa = Decimal(str(actual_price))
        qr = Decimal(str(reference_quantity))
        pr = Decimal(str(reference_price))

        values = (qa, pa, qr, pr)

        if any(
            not value.is_finite()
            for value in values
        ):

            raise ValueError(
                "Non-finite financial reference."
            )

        if any(value <= ZERO for value in values):

            raise ValueError(
                "Financial references must be positive."
            )

        if qr > qa or pr > pa:

            raise ValueError(
                "Expected upward price and quantity anomalies."
            )

        actual_amount = qa * pa

        reference_amount = qr * pr

        return money(
            actual_amount - reference_amount
        )

    def reconcile(
        self,
        analysis: AnalysisResult,
    ) -> ReconciliationResult:

        grouped = {}

        price_evidence = {
            row["transaction_id"]: row
            for row in analysis.detector_results[
                "CL-002"
            ].findings.iter_rows(named=True)
        }

        quantity_evidence = {
            row["transaction_id"]: row
            for row in analysis.detector_results[
                "CL-003"
            ].findings.iter_rows(named=True)
        }

        for finding in analysis.findings:

            if (
                finding.rule_id
                == RuleID.RECURRING_REDUNDANCY
            ):

                continue

            if finding.dataset_id != analysis.dataset_id:

                raise ValueError(
                    "Finding dataset mismatch."
                )

            if len(finding.entity_ids) != 1:

                raise ValueError(
                    "Historical finding requires one entity."
                )

            key = (
                finding.currency,
                finding.entity_ids[0],
            )

            grouped.setdefault(
                key, []
            ).append(finding)

        exposures = []

        raw_totals = {}

        reconciled_totals = {}

        adjustment_totals = {}

        overlapping = 0

        for key, findings in sorted(grouped.items()):

            currency, transaction_id = key

            by_rule = {
                finding.rule_id: finding
                for finding in findings
            }

            if len(by_rule) != len(findings):

                raise ValueError(
                    "Repeated rule for the same transaction."
                )

            raw = money(sum(
                (
                    finding.estimated_exposure
                    for finding in findings
                ),
                ZERO,
            ))

            if len(findings) > 1:

                overlapping += 1

            if RuleID.DUPLICATE_PAYMENT in by_rule:

                reconciled = money(
                    by_rule[
                        RuleID.DUPLICATE_PAYMENT
                    ].estimated_exposure
                )

                method = "duplicate_payment_priority"

            elif (
                RuleID.SUPPLIER_OVERPAYMENT in by_rule
                and RuleID.QUANTITY_ANOMALY in by_rule
            ):

                price = price_evidence[transaction_id]

                quantity = quantity_evidence[
                    transaction_id
                ]

                if (
                    price["currency"] != currency
                    or quantity["currency"] != currency
                    or price["quantity"] != quantity["quantity"]
                    or price["unit_price"] != quantity["unit_price"]
                ):

                    raise ValueError(
                        "Inconsistent detector evidence."
                    )

                reconciled = (
                    self.reconcile_price_quantity(
                        actual_quantity=price["quantity"],
                        actual_price=price["unit_price"],
                        reference_quantity=quantity[
                            "median_quantity"
                        ],
                        reference_price=price[
                            "reference_unit_price"
                        ],
                    )
                )

                method = "price_quantity_decomposition"

            else:

                reconciled = raw

                method = "single_detector"

            adjustment = money(
                raw - reconciled
            )

            exposures.append(
                ReconciledExposure(
                    transaction_id=transaction_id,
                    currency=currency,
                    rule_ids=tuple(sorted(
                        rule.value
                        for rule in by_rule
                    )),
                    finding_ids=tuple(sorted(
                        finding.finding_id
                        for finding in findings
                    )),
                    raw_exposure=raw,
                    reconciled_exposure=reconciled,
                    adjustment=adjustment,
                    method=method,
                )
            )

            raw_totals[currency] = (
                raw_totals.get(currency, ZERO)
                + raw
            )

            reconciled_totals[currency] = (
                reconciled_totals.get(currency, ZERO)
                + reconciled
            )

            adjustment_totals[currency] = (
                adjustment_totals.get(currency, ZERO)
                + adjustment
            )

        for currency in raw_totals:

            assert (
                raw_totals[currency]
                - adjustment_totals[currency]
                == reconciled_totals[currency]
            )

        recurring = analysis.detector_results[
            "CL-004"
        ]

        return ReconciliationResult(
            dataset_id=analysis.dataset_id,
            exposures=tuple(exposures),
            raw_by_currency=raw_totals,
            reconciled_by_currency=reconciled_totals,
            adjustment_by_currency=adjustment_totals,
            overlapping_transactions=overlapping,
            annualized_review_by_currency=dict(
                recurring.review_exposure_by_currency
            ),
        )
