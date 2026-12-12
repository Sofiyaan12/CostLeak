from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from time import perf_counter
import json

import polars as pl

from costleak.core.findings import (
    Finding,
    RuleID,
    ExposureType,
)

from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator

from costleak.detectors.duplicate import (
    DuplicatePaymentDetector,
)

from costleak.detectors.overpayment import (
    SupplierOverpaymentDetector,
)

from costleak.detectors.anomaly import (
    StatisticalAnomalyDetector,
)

from costleak.detectors.recurring import (
    RecurringExpenseDetector,
)


@dataclass
class AnalysisResult:

    dataset_id: str

    total_transactions: int

    total_spend_by_currency: dict[str, Decimal]

    findings: tuple[Finding, ...]

    detector_timings: dict[str, float]

    execution_time: float

    detector_results: dict

    @property
    def total_findings(self) -> int:

        return len(self.findings)

    @property
    def findings_by_rule(self) -> dict[str, int]:

        counts = {
            rule.value: 0
            for rule in RuleID
        }

        for finding in self.findings:

            counts[finding.rule_id.value] += 1

        return counts

    @property
    def raw_exposure_by_rule(self) -> dict:

        summary = {
            rule.value: {}
            for rule in RuleID
        }

        for finding in self.findings:

            amounts = summary[finding.rule_id.value]

            amounts[finding.currency] = (
                amounts.get(
                    finding.currency,
                    Decimal("0.00"),
                )
                + finding.estimated_exposure
            )

        return summary

    def to_dict(self) -> dict:

        return {
            "dataset_id": self.dataset_id,
            "total_transactions": self.total_transactions,
            "total_findings": self.total_findings,
            "findings_by_rule": self.findings_by_rule,
            "total_spend_by_currency": {
                currency: str(amount)
                for currency, amount
                in self.total_spend_by_currency.items()
            },
            "raw_exposure_by_rule": {
                rule: {
                    currency: str(amount)
                    for currency, amount
                    in amounts.items()
                }
                for rule, amounts
                in self.raw_exposure_by_rule.items()
            },
            "detector_timings": self.detector_timings,
            "execution_time": self.execution_time,
            "findings": [
                finding.to_dict()
                for finding in self.findings
            ],
        }


class CostLeakEngine:

    SERIES_KEYS = [
        "supplier_id",
        "product_id",
        "department",
        "category",
        "currency",
    ]

    def __init__(self):

        self.loader = DataLoader()

        self.validator = DataValidator()

        self.detectors = {
            RuleID.DUPLICATE_PAYMENT:
                DuplicatePaymentDetector(),

            RuleID.SUPPLIER_OVERPAYMENT:
                SupplierOverpaymentDetector(),

            RuleID.QUANTITY_ANOMALY:
                StatisticalAnomalyDetector(),

            RuleID.RECURRING_REDUNDANCY:
                RecurringExpenseDetector(),
        }

    def analyze_file(
        self,
        path: str | Path,
        dataset_id: str,
    ) -> AnalysisResult:

        df = self.loader.load(path)

        return self.analyze(
            df=df,
            dataset_id=dataset_id,
        )

    def analyze(
        self,
        df: pl.DataFrame,
        dataset_id: str,
    ) -> AnalysisResult:

        start = perf_counter()

        if not isinstance(dataset_id, str):

            raise TypeError(
                "Dataset ID must be a string."
            )

        if not dataset_id.strip():

            raise ValueError(
                "Dataset ID is required."
            )

        validation = self.validator.validate(df)

        if not validation.is_valid:

            raise ValueError(
                f"Data quality validation failed: "
                f"{validation.issues}"
            )

        results = {}

        timings = {}

        for rule, detector in self.detectors.items():

            detector_start = perf_counter()

            results[rule.value] = detector.detect(df)

            timings[rule.value] = (
                perf_counter() - detector_start
            )

        findings = []

        findings.extend(
            self._duplicate_findings(
                dataset_id,
                results["CL-001"],
            )
        )

        findings.extend(
            self._overpayment_findings(
                dataset_id,
                results["CL-002"],
            )
        )

        findings.extend(
            self._anomaly_findings(
                dataset_id,
                results["CL-003"],
            )
        )

        findings.extend(
            self._recurring_findings(
                dataset_id,
                results["CL-004"],
            )
        )

        findings.sort(
            key=lambda finding: finding.finding_id
        )

        identifiers = [
            finding.finding_id
            for finding in findings
        ]

        if len(identifiers) != len(set(identifiers)):

            raise RuntimeError(
                "Duplicate finding identifiers detected."
            )

        spend = df.group_by("currency").agg(
            pl.col("total_amount").sum()
        )

        spend_by_currency = {
            row["currency"]: row["total_amount"]
            for row in spend.iter_rows(named=True)
        }

        return AnalysisResult(
            dataset_id=dataset_id,
            total_transactions=df.height,
            total_spend_by_currency=spend_by_currency,
            findings=tuple(findings),
            detector_timings=timings,
            execution_time=perf_counter() - start,
            detector_results=results,
        )

    @staticmethod
    def _duplicate_findings(dataset_id, result):

        findings = []

        for row in result.findings.iter_rows(named=True):

            findings.append(
                Finding(
                    dataset_id=dataset_id,
                    rule_id=RuleID.DUPLICATE_PAYMENT,
                    exposure_type=ExposureType.POTENTIAL_RECOVERY,
                    entity_ids=(
                        row["transaction_id"],
                    ),
                    transaction_ids=(
                        row["transaction_id"],
                        row["reference_transaction_id"],
                    ),
                    currency=row["currency"],
                    estimated_exposure=row["potential_savings"],
                    description=(
                        f"Potential duplicate payment "
                        f"for invoice {row['invoice_id']}"
                    ),
                    evidence_reference="CL-001",
                )
            )

        return findings

    @staticmethod
    def _overpayment_findings(dataset_id, result):

        findings = []

        for row in result.findings.iter_rows(named=True):

            findings.append(
                Finding(
                    dataset_id=dataset_id,
                    rule_id=RuleID.SUPPLIER_OVERPAYMENT,
                    exposure_type=ExposureType.ESTIMATED_OVERPAYMENT,
                    entity_ids=(
                        row["transaction_id"],
                    ),
                    transaction_ids=(
                        row["transaction_id"],
                    ),
                    currency=row["currency"],
                    estimated_exposure=row["potential_savings"],
                    description=(
                        f"Unit price exceeds reference "
                        f"price for {row['product_name']}"
                    ),
                    evidence_reference="CL-002",
                )
            )

        return findings

    @staticmethod
    def _anomaly_findings(dataset_id, result):

        findings = []

        for row in result.findings.iter_rows(named=True):

            findings.append(
                Finding(
                    dataset_id=dataset_id,
                    rule_id=RuleID.QUANTITY_ANOMALY,
                    exposure_type=ExposureType.ANOMALY_EXPOSURE,
                    entity_ids=(
                        row["transaction_id"],
                    ),
                    transaction_ids=(
                        row["transaction_id"],
                    ),
                    currency=row["currency"],
                    estimated_exposure=row["estimated_excess_spend"],
                    description=(
                        f"Unusual purchase quantity "
                        f"for {row['product_name']}"
                    ),
                    evidence_reference="CL-003",
                )
            )

        return findings

    def _recurring_findings(self, dataset_id, result):

        findings = []

        series = {
            row["series_id"]: row
            for row in result.subscriptions.iter_rows(
                named=True
            )
        }

        payment_ids = {}

        for row in result.payment_evidence.iter_rows(
            named=True
        ):

            payment_ids.setdefault(
                row["series_id"],
                [],
            ).append(row["transaction_id"])

        for row in result.redundancy_findings.iter_rows(
            named=True
        ):

            first_id = row["series_id"]

            second_id = row["series_id_b"]

            first = series[first_id]

            second = series[second_id]

            first_key = json.dumps(
                [
                    first[key]
                    for key in self.SERIES_KEYS
                ],
                separators=(",", ":"),
            )

            second_key = json.dumps(
                [
                    second[key]
                    for key in self.SERIES_KEYS
                ],
                separators=(",", ":"),
            )

            transactions = tuple(
                sorted(
                    set(
                        payment_ids[first_id]
                        + payment_ids[second_id]
                    )
                )
            )

            findings.append(
                Finding(
                    dataset_id=dataset_id,
                    rule_id=RuleID.RECURRING_REDUNDANCY,
                    exposure_type=ExposureType.ANNUALIZED_REVIEW,
                    entity_ids=(
                        first_key,
                        second_key,
                    ),
                    transaction_ids=transactions,
                    currency=row["currency"],
                    estimated_exposure=row[
                        "annualized_review_exposure"
                    ],
                    description=(
                        f"Potential subscription overlap: "
                        f"{row['category']} "
                        f"in {row['department']}"
                    ),
                    evidence_reference="CL-004",
                )
            )

        return findings
