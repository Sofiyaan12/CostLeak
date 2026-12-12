from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json

import polars as pl

from costleak.core.engine import AnalysisResult
from costleak.analytics.reconciliation import (
    ReconciliationResult,
)


def json_default(value):

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    raise TypeError(
        f"Unsupported evidence value: {type(value)}"
    )


def canonical_json(value):

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
        default=json_default,
    )


def fingerprint(value):

    return hashlib.sha256(
        canonical_json(value).encode("utf-8")
    ).hexdigest()


def normalize(value):

    return json.loads(
        canonical_json(value)
    )


def dataset_fingerprint(df):

    if df["transaction_id"].n_unique() != df.height:
        raise ValueError("Duplicate transaction IDs.")

    digest = hashlib.sha256()

    schema = {
        name: str(dtype)
        for name, dtype in df.schema.items()
    }

    digest.update(
        canonical_json(schema).encode("utf-8")
    )

    digest.update(b"\n")

    for row in df.sort(
        "transaction_id"
    ).iter_rows(named=True):

        digest.update(
            canonical_json(row).encode("utf-8")
        )

        digest.update(b"\n")

    return digest.hexdigest()


@dataclass(frozen=True)
class EvidenceRecord:

    finding_id: str
    dataset_id: str
    dataset_hash: str
    rule_id: str
    payload_json: str
    evidence_hash: str

    @classmethod
    def create(
        cls,
        finding_id,
        dataset_id,
        dataset_hash,
        rule_id,
        payload,
    ):

        body = {
            "finding_id": finding_id,
            "dataset_id": dataset_id,
            "dataset_hash": dataset_hash,
            "rule_id": rule_id,
            "payload": normalize(payload),
        }

        return cls(
            finding_id=finding_id,
            dataset_id=dataset_id,
            dataset_hash=dataset_hash,
            rule_id=rule_id,
            payload_json=canonical_json(
                body["payload"]
            ),
            evidence_hash=fingerprint(body),
        )

    def to_dict(self):

        return {
            "finding_id": self.finding_id,
            "dataset_id": self.dataset_id,
            "dataset_hash": self.dataset_hash,
            "rule_id": self.rule_id,
            "payload": json.loads(
                self.payload_json
            ),
            "evidence_hash": self.evidence_hash,
        }

    def verify(self):

        body = self.to_dict()

        expected = body.pop("evidence_hash")

        return fingerprint(body) == expected


@dataclass(frozen=True)
class EvidenceRegistryResult:

    dataset_id: str
    dataset_hash: str
    records: tuple[EvidenceRecord, ...]

    @property
    def registry_hash(self):

        return fingerprint({
            "dataset_id": self.dataset_id,
            "dataset_hash": self.dataset_hash,
            "records": sorted(
                record.evidence_hash
                for record in self.records
            ),
        })

    def verify(self):

        ids = [
            record.finding_id
            for record in self.records
        ]

        return (
            len(ids) == len(set(ids))
            and all(
                record.verify()
                and record.dataset_id == self.dataset_id
                and record.dataset_hash == self.dataset_hash
                for record in self.records
            )
        )

    def to_dict(self):

        return {
            "dataset_id": self.dataset_id,
            "dataset_hash": self.dataset_hash,
            "registry_hash": self.registry_hash,
            "total_records": len(self.records),
            "records": [
                record.to_dict()
                for record in self.records
            ],
        }


class EvidenceRegistry:

    SERIES_KEYS = [
        "supplier_id",
        "product_id",
        "department",
        "category",
        "currency",
    ]

    def build(
        self,
        df: pl.DataFrame,
        analysis: AnalysisResult,
        reconciliation: ReconciliationResult,
    ):

        if analysis.dataset_id != reconciliation.dataset_id:
            raise ValueError("Dataset mismatch.")

        if df.height != analysis.total_transactions:
            raise ValueError("Transaction count mismatch.")

        source_hash = dataset_fingerprint(df)

        required_ids = {
            transaction_id
            for finding in analysis.findings
            for transaction_id in finding.transaction_ids
        }

        source_rows = {
            row["transaction_id"]: row
            for row in df.filter(
                pl.col("transaction_id").is_in(
                    sorted(required_ids)
                )
            ).iter_rows(named=True)
        }

        if set(source_rows) != required_ids:
            raise ValueError("Missing source evidence.")

        detector_rows = {}

        for rule in [
            "CL-001",
            "CL-002",
            "CL-003",
        ]:

            detector_rows[rule] = {
                row["transaction_id"]: row
                for row in analysis.detector_results[
                    rule
                ].findings.iter_rows(named=True)
            }

        recurring = analysis.detector_results[
            "CL-004"
        ]

        subscriptions = {
            row["series_id"]: row
            for row in recurring.subscriptions.iter_rows(
                named=True
            )
        }

        def series_key(row):

            return canonical_json([
                row[key]
                for key in self.SERIES_KEYS
            ])

        recurring_pairs = {}

        for row in recurring.redundancy_findings.iter_rows(
            named=True
        ):

            first = subscriptions[row["series_id"]]

            second = subscriptions[row["series_id_b"]]

            key = tuple(sorted([
                series_key(first),
                series_key(second),
            ]))

            recurring_pairs[key] = {
                "redundancy": row,
                "subscriptions": [first, second],
            }

        reconciled_rows = {}

        for row in reconciliation.exposures:

            for finding_id in row.finding_ids:

                if finding_id in reconciled_rows:
                    raise ValueError(
                        "Repeated reconciliation reference."
                    )

                reconciled_rows[finding_id] = (
                    row.to_dict()
                )

        historical_ids = {
            finding.finding_id
            for finding in analysis.findings
            if finding.rule_id.value != "CL-004"
        }

        if set(reconciled_rows) != historical_ids:
            raise ValueError(
                "Reconciliation coverage mismatch."
            )

        records = []

        for finding in analysis.findings:

            if finding.dataset_id != analysis.dataset_id:
                raise ValueError("Finding dataset mismatch.")

            rule = finding.rule_id.value

            snapshots = [
                source_rows[transaction_id]
                for transaction_id in sorted(
                    finding.transaction_ids
                )
            ]

            if any(
                row["currency"] != finding.currency
                for row in snapshots
            ):
                raise ValueError(
                    "Evidence currency mismatch."
                )

            if rule == "CL-004":

                # Normalize JSON keys to match
                # the orchestrator's entity identifiers.

                key = tuple(sorted(
                    canonical_json(json.loads(entity))
                    for entity in finding.entity_ids
                ))

                detector_evidence = recurring_pairs[key]

            else:

                detector_evidence = detector_rows[
                    rule
                ][finding.entity_ids[0]]

            payload = {
                "finding": finding.to_dict(),
                "source_transactions": snapshots,
                "detector_evidence": detector_evidence,
                "reconciliation": reconciled_rows.get(
                    finding.finding_id
                ),
            }

            records.append(
                EvidenceRecord.create(
                    finding_id=finding.finding_id,
                    dataset_id=analysis.dataset_id,
                    dataset_hash=source_hash,
                    rule_id=rule,
                    payload=payload,
                )
            )

        result = EvidenceRegistryResult(
            dataset_id=analysis.dataset_id,
            dataset_hash=source_hash,
            records=tuple(sorted(
                records,
                key=lambda record: record.finding_id,
            )),
        )

        if not result.verify():
            raise ValueError(
                "Evidence registry verification failed."
            )

        return result
