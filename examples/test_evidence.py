from pathlib import Path
from collections import Counter
from dataclasses import replace
from time import perf_counter
import json

from costleak.ingestion.loader import DataLoader

from costleak.core.engine import CostLeakEngine

from costleak.analytics.reconciliation import (
    FinancialReconciler,
)

from costleak.analytics.evidence import (
    EvidenceRegistry,
    dataset_fingerprint,
    canonical_json,
    fingerprint,
)


ROOT = Path(__file__).resolve().parents[1]


def main():

    df = DataLoader().load(
        ROOT / "data/synthetic/integrated_transactions.csv"
    )

    analysis = CostLeakEngine().analyze(
        df,
        dataset_id="costleak-integrated-2025",
    )

    reconciliation = (
        FinancialReconciler().reconcile(analysis)
    )

    start = perf_counter()

    registry = EvidenceRegistry().build(
        df,
        analysis,
        reconciliation,
    )

    elapsed = perf_counter() - start

    print("=" * 70)
    print("COSTLEAK - EVIDENCE REGISTRY")
    print("=" * 70)

    print(f"Dataset ID      : {registry.dataset_id}")
    print(f"Evidence records: {len(registry.records)}")
    print(f"Execution time  : {elapsed:.6f}s")

    print("\nDATASET FINGERPRINT")

    print(registry.dataset_hash)

    print("\nREGISTRY FINGERPRINT")

    print(registry.registry_hash)

    counts = Counter(
        record.rule_id
        for record in registry.records
    )

    print("\nEVIDENCE COVERAGE")

    for rule, count in sorted(counts.items()):
        print(f"{rule}: {count} records")

    assert len(registry.records) == 310

    assert registry.verify()

    assert {
        record.finding_id
        for record in registry.records
    } == {
        finding.finding_id
        for finding in analysis.findings
    }

    references = sum(
        len(
            json.loads(record.payload_json)[
                "source_transactions"
            ]
        )
        for record in registry.records
    )

    assert references == 640

    print(f"Source transaction references: {references}")

    assert (
        dataset_fingerprint(df.reverse())
        == registry.dataset_hash
    )

    print("\nRow-order independent fingerprint: PASSED")

    original = registry.records[0]

    modified = json.loads(original.payload_json)

    modified["finding"]["description"] = (
        "Unauthorized modification"
    )

    tampered = replace(
        original,
        payload_json=canonical_json(modified),
    )

    assert not tampered.verify()

    print("Evidence modification detection  : PASSED")

    historical = [
        record
        for record in registry.records
        if record.rule_id != "CL-004"
    ]

    assert all(
        json.loads(record.payload_json)[
            "reconciliation"
        ] is not None
        for record in historical
    )

    print("Historical reconciliation linkage: PASSED")

    reports = ROOT / "reports"

    reports.mkdir(exist_ok=True)

    output = reports / "evidence_registry.json"

    with output.open("w", encoding="utf-8") as file:

        json.dump(
            registry.to_dict(),
            file,
            indent=2,
            ensure_ascii=False,
        )

    with output.open(encoding="utf-8") as file:

        saved = json.load(file)

    for record in saved["records"]:

        body = dict(record)

        expected = body.pop("evidence_hash")

        assert fingerprint(body) == expected

    manifest = {
        "dataset_id": saved["dataset_id"],
        "dataset_hash": saved["dataset_hash"],
        "records": sorted(
            record["evidence_hash"]
            for record in saved["records"]
        ),
    }

    assert (
        fingerprint(manifest)
        == saved["registry_hash"]
    )

    print("Persisted evidence verification  : PASSED")

    print(f"\nReport generated: {output}")

    print("=" * 70)


if __name__ == "__main__":

    main()
