from dataclasses import dataclass
from functools import cached_property
from decimal import Decimal
from enum import Enum

from costleak.analytics.evidence import (
    EvidenceRegistryResult,
    fingerprint,
)

from costleak.analytics.reconciliation import (
    ReconciliationResult,
)


ZERO = Decimal("0.00")


class CaseType(str, Enum):

    HISTORICAL = "historical"

    PROSPECTIVE = "prospective"


class CaseStatus(str, Enum):

    PENDING = "pending"

    UNDER_REVIEW = "under_review"

    CONFIRMED = "confirmed"

    REJECTED = "rejected"

    RESOLVED = "resolved"


@dataclass(frozen=True)
class InvestigationCase:

    dataset_id: str

    dataset_hash: str

    case_type: CaseType

    entity_ids: tuple[str, ...]

    finding_ids: tuple[str, ...]

    evidence_hashes: tuple[str, ...]

    currency: str

    estimated_exposure: Decimal

    @cached_property
    def case_id(self):

        return "CASE-" + fingerprint({
            "dataset_id": self.dataset_id,
            "dataset_hash": self.dataset_hash,
            "case_type": self.case_type.value,
            "entity_ids": sorted(self.entity_ids),
            "currency": self.currency,
        })

    def to_dict(self):

        return {
            "case_id": self.case_id,
            "dataset_id": self.dataset_id,
            "dataset_hash": self.dataset_hash,
            "case_type": self.case_type.value,
            "entity_ids": list(self.entity_ids),
            "finding_ids": list(self.finding_ids),
            "evidence_hashes": list(
                self.evidence_hashes
            ),
            "currency": self.currency,
            "estimated_exposure": str(
                self.estimated_exposure
            ),
            "status": CaseStatus.PENDING.value,
            "confirmed_amount": "0.00",
            "recovered_amount": "0.00",
        }


class InvestigationRegistry:

    def build(
        self,
        reconciliation: ReconciliationResult,
        evidence: EvidenceRegistryResult,
    ):

        if reconciliation.dataset_id != evidence.dataset_id:

            raise ValueError("Dataset mismatch.")

        # Check registry identity here; verify each payload when consumed.
        # Coverage checks below ensure every record is consumed exactly once.
        seen = set()
        for record in evidence.records:
            if (record.finding_id in seen
                    or record.dataset_id != evidence.dataset_id
                    or record.dataset_hash != evidence.dataset_hash):
                raise ValueError("Invalid evidence registry.")
            seen.add(record.finding_id)
        del seen

        evidence_lookup = {
            record.finding_id: record
            for record in evidence.records
        }

        cases = []

        historical_ids = set()

        historical_totals = {}

        for row in reconciliation.exposures:

            amount = row.reconciled_exposure

            if not amount.is_finite() or amount < ZERO:

                raise ValueError(
                    "Invalid historical exposure."
                )

            records = []

            for finding_id in row.finding_ids:

                if finding_id in historical_ids:

                    raise ValueError(
                        "Finding assigned to multiple cases."
                    )

                if finding_id not in evidence_lookup:

                    raise ValueError(
                        "Missing finding evidence."
                    )

                record = evidence_lookup[finding_id]

                if record.rule_id == "CL-004":

                    raise ValueError(
                        "Prospective finding in historical case."
                    )

                payload = record.verified_payload()

                finding = payload["finding"]

                if (
                    finding["currency"] != row.currency
                    or finding["entity_ids"] != [
                        row.transaction_id
                    ]
                ):

                    raise ValueError(
                        "Finding identity mismatch."
                    )

                if payload["reconciliation"] != row.to_dict():

                    raise ValueError(
                        "Reconciliation evidence mismatch."
                    )

                historical_ids.add(finding_id)

                records.append(record)

            if not records:

                raise ValueError(
                    "Historical case requires evidence."
                )

            cases.append(
                InvestigationCase(
                    dataset_id=evidence.dataset_id,

                    dataset_hash=evidence.dataset_hash,

                    case_type=CaseType.HISTORICAL,

                    entity_ids=(row.transaction_id,),

                    finding_ids=tuple(sorted(
                        row.finding_ids
                    )),

                    evidence_hashes=tuple(sorted(
                        record.evidence_hash
                        for record in records
                    )),

                    currency=row.currency,

                    estimated_exposure=amount,
                )
            )

            historical_totals[row.currency] = (
                historical_totals.get(
                    row.currency, ZERO
                ) + amount
            )

        expected_historical = {
            record.finding_id
            for record in evidence.records
            if record.rule_id != "CL-004"
        }

        if historical_ids != expected_historical:

            raise ValueError(
                "Historical finding coverage mismatch."
            )

        if (
            historical_totals
            != reconciliation.reconciled_by_currency
        ):

            raise ValueError(
                "Historical financial totals mismatch."
            )

        for record in evidence.records:

            if record.rule_id != "CL-004":

                continue

            finding = record.verified_finding()

            amount = Decimal(
                finding["estimated_exposure"]
            )

            if not amount.is_finite() or amount < ZERO:

                raise ValueError(
                    "Invalid prospective exposure."
                )

            cases.append(
                InvestigationCase(
                    dataset_id=evidence.dataset_id,

                    dataset_hash=evidence.dataset_hash,

                    case_type=CaseType.PROSPECTIVE,

                    entity_ids=tuple(sorted(
                        finding["entity_ids"]
                    )),

                    finding_ids=(record.finding_id,),

                    evidence_hashes=(
                        record.evidence_hash,
                    ),

                    currency=finding["currency"],

                    estimated_exposure=amount,
                )
            )

        case_ids = [
            case.case_id
            for case in cases
        ]

        if len(case_ids) != len(set(case_ids)):

            raise ValueError(
                "Duplicate investigation cases."
            )

        assigned_findings = set()
        for case in cases:
            for finding_id in case.finding_ids:
                if finding_id in assigned_findings:
                    raise ValueError("Investigation finding coverage mismatch.")
                assigned_findings.add(finding_id)
        if assigned_findings != evidence_lookup.keys():

            raise ValueError(
                "Investigation finding coverage mismatch."
            )

        del assigned_findings, evidence_lookup, historical_ids, expected_historical, case_ids
        cases.sort(key=lambda case: case.case_id)
        return tuple(cases)
