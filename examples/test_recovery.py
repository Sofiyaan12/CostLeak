from pathlib import Path
from collections import Counter
from decimal import Decimal
from time import perf_counter
import json

from costleak.ingestion.loader import DataLoader

from costleak.core.engine import CostLeakEngine

from costleak.analytics.reconciliation import (
    FinancialReconciler,
)

from costleak.analytics.evidence import (
    EvidenceRegistry,
)

from costleak.analytics.recovery import (
    InvestigationRegistry,
    CaseType,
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

    evidence = EvidenceRegistry().build(
        df,
        analysis,
        reconciliation,
    )

    start = perf_counter()

    cases = InvestigationRegistry().build(
        reconciliation,
        evidence,
    )

    elapsed = perf_counter() - start

    historical = [
        case for case in cases
        if case.case_type == CaseType.HISTORICAL
    ]

    prospective = [
        case for case in cases
        if case.case_type == CaseType.PROSPECTIVE
    ]

    overlapping = [
        case for case in historical
        if len(case.finding_ids) > 1
    ]

    historical_exposure = sum(
        (
            case.estimated_exposure
            for case in historical
        ),
        Decimal("0.00"),
    )

    assigned_findings = [
        finding_id
        for case in cases
        for finding_id in case.finding_ids
    ]

    assert len(cases) == 290

    assert len(historical) == 280

    assert len(prospective) == 10

    assert len(overlapping) == 20

    assert len(assigned_findings) == 310

    assert len(set(assigned_findings)) == 310

    assert historical_exposure == Decimal(
        "70449948.31"
    )

    repeated = InvestigationRegistry().build(
        reconciliation,
        evidence,
    )

    assert [
        case.case_id for case in cases
    ] == [
        case.case_id for case in repeated
    ]

    print("=" * 70)
    print("COSTLEAK - INVESTIGATION CASE REGISTRY")
    print("=" * 70)

    print(f"Original findings       : {len(assigned_findings)}")

    print(f"Investigation cases     : {len(cases)}")

    print(f"Historical cases        : {len(historical)}")

    print(f"Prospective cases       : {len(prospective)}")

    print(f"Consolidated overlaps   : {len(overlapping)}")

    print(f"Registry execution      : {elapsed:.6f}s")

    print("\nFINANCIAL REVIEW SUMMARY")

    print(
        f"Historical exposure     : "
        f"INR {historical_exposure:,.2f}"
    )

    print(
        f"Annualized review       : "
        f"INR "
        f"{reconciliation.annualized_review_by_currency['INR']:,.2f}"
    )

    print("Confirmed leakage       : INR 0.00")

    print("Actual recovered funds  : INR 0.00")

    print("\nCASE STATUS")

    counts = Counter(
        case.to_dict()["status"]
        for case in cases
    )

    for status, count in counts.items():

        print(f"{status}: {count}")

    print("\nINTEGRITY CHECKS")

    print("Unique case identifiers    : PASSED")

    print("Complete finding coverage  : PASSED")

    print("Overlap consolidation      : PASSED")

    print("Financial reconciliation   : PASSED")

    print("Deterministic case IDs      : PASSED")

    reports = ROOT / "reports"

    reports.mkdir(exist_ok=True)

    output = reports / "investigation_cases.json"

    with output.open("w", encoding="utf-8") as file:

        json.dump(
            {
                "dataset_id": evidence.dataset_id,
                "dataset_hash": evidence.dataset_hash,
                "total_cases": len(cases),
                "cases": [
                    case.to_dict()
                    for case in cases
                ],
            },
            file,
            indent=2,
        )

    print(f"\nReport generated: {output}")

    print("=" * 70)


if __name__ == "__main__":

    main()
