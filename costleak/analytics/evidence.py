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

        payload_json = canonical_json(normalize(payload))
        return cls._from_canonical_payload(
            finding_id, dataset_id, dataset_hash, rule_id, payload_json
        )

    @classmethod
    def _from_canonical_payload(cls, finding_id, dataset_id, dataset_hash,
                                rule_id, payload_json):
        # Sorted outer keys, identical to canonical_json(body).
        body = ('{"dataset_hash":' + canonical_json(dataset_hash)
                + ',"dataset_id":' + canonical_json(dataset_id)
                + ',"finding_id":' + canonical_json(finding_id)
                + ',"payload":' + payload_json
                + ',"rule_id":' + canonical_json(rule_id) + '}')
        return cls(finding_id, dataset_id, dataset_hash, rule_id,
                   payload_json, hashlib.sha256(body.encode('utf-8')).hexdigest())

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

    def verified_finding(self):
        return self.verified_payload()["finding"]

    def verified_payload(self):
        body = self.to_dict()
        expected = body.pop("evidence_hash")
        if fingerprint(body) != expected:
            raise ValueError("Invalid evidence record.")
        return body["payload"]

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



@dataclass(frozen=True, init=False)
class _SharedRecord(EvidenceRecord):
    """Keep shared immutable UTF-8 fragments. Expose standard JSON on demand."""
    @property
    def payload_json(self):
        parts = self._parts
        return parts if isinstance(parts, str) else b''.join(parts).decode()

    @payload_json.setter
    def payload_json(self, parts):
        object.__setattr__(self, '_parts', parts)

    @staticmethod
    def digest(fid, dataset, source, rule, parts):
        quote = json.encoder.encode_basestring
        prefix = ('{"dataset_hash":' + quote(source) + ',"dataset_id":' +
                  quote(dataset) + ',"finding_id":' + quote(fid) + ',"payload":').encode()
        suffix = (',"rule_id":' + quote(rule) + '}').encode()
        return hashlib.sha256(b''.join((prefix, *parts, suffix))).hexdigest()

    def verify(self):
        if isinstance(self._parts, str):
            return super().verify()
        return self.digest(self.finding_id, self.dataset_id, self.dataset_hash,
                           self.rule_id, self._parts) == self.evidence_hash

    def verified_finding(self):
        if isinstance(self._parts, str):
            return self.verified_payload()["finding"]
        if not self.verify():
            raise ValueError("Invalid evidence record.")
        return json.loads(self._parts[7])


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


        from functools import lru_cache
        @lru_cache(maxsize=32768)
        def normalize_key(entity):
            return canonical_json(json.loads(entity))

        series_keys = {sid: series_key(row) for sid, row in subscriptions.items()}
        pairs = recurring.redundancy_findings
        recurring = {}
        for finding in analysis.findings:
            if finding.rule_id.value == "CL-004":
                key = tuple(sorted(map(normalize_key, finding.entity_ids)))
                if key in recurring:
                    raise ValueError("Duplicate recurring evidence key.")
                recurring[key] = finding

        def ordered_evidence():
            # Sequential Polars reads avoid a random row lookup per pair.
            for f in analysis.findings:
                if f.rule_id.value != "CL-004":
                    yield f, None
            for pair in pairs.iter_rows(named=True):
                key = tuple(sorted((series_keys[pair["series_id"]], series_keys[pair["series_id_b"]])))
                yield recurring.pop(key), pair
            if recurring:
                raise ValueError("Missing recurring evidence.")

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

        source_json = {key: canonical_json(row) for key, row in source_rows.items()}
        sub_bytes = {sid: canonical_json(row).encode() for sid,row in subscriptions.items()}
        source_last = {tid: s.encode() for tid,s in source_json.items()}
        source_bytes = {tid: s + b',' for tid,s in source_last.items()}
        records = []

        for finding, pair in ordered_evidence():

            if finding.dataset_id != analysis.dataset_id:
                raise ValueError("Finding dataset mismatch.")

            rule = finding.rule_id.value

            tids = sorted(finding.transaction_ids)
            if any(source_rows[t]["currency"] != finding.currency for t in tids):
                raise ValueError("Evidence currency mismatch.")

            if rule == "CL-004":
                parts = (
                    b'{"detector_evidence":{"redundancy":', canonical_json(pair).encode(),
                    b',"subscriptions":[', sub_bytes[pair["series_id"]],
                    b',', sub_bytes[pair["series_id_b"]],
                    b']},"finding":', canonical_json(finding.to_dict()).encode(),
                    b',"reconciliation":null,"source_transactions":[',
                    *[source_bytes[t] for t in tids[:-1]],
                    source_last[tids[-1]], b']}'
                )
                args = (finding.finding_id, analysis.dataset_id, source_hash, rule, parts)
                records.append(_SharedRecord(*args, _SharedRecord.digest(*args)))
                continue
            detector_evidence = detector_rows[rule][finding.entity_ids[0]]
            detector_json = canonical_json(detector_evidence)
            payload_json = ('{"detector_evidence":' + detector_json
                + ',"finding":' + canonical_json(finding.to_dict())
                + ',"reconciliation":' + canonical_json(reconciled_rows.get(finding.finding_id))
                + ',"source_transactions":[' + ','.join(source_json[tid]
                    for tid in sorted(finding.transaction_ids)) + ']}')
            records.append(EvidenceRecord._from_canonical_payload(
                finding.finding_id, analysis.dataset_id, source_hash, rule, payload_json
            ))

        # Release construction-only indexes before the verification pass.
        del source_rows, source_json, sub_bytes, subscriptions, source_bytes, source_last
        del recurring, detector_rows, reconciled_rows, required_ids, historical_ids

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
