from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
from time import perf_counter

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

from costleak.storage.database import (
    InvestigationDatabase,
)

from costleak.storage.review import ReviewService

from costleak.storage.recovery import RecoveryService


ROOT = Path(__file__).resolve().parents[1]

D = Decimal


def must_reject(action):

    try:

        action()

    except ValueError:

        return

    raise AssertionError(
        "Invalid recovery was accepted."
    )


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
        df, analysis, reconciliation
    )

    cases = InvestigationRegistry().build(
        reconciliation, evidence
    )

    historical = sorted(
        [
            case for case in cases
            if case.case_type == CaseType.HISTORICAL
        ],
        key=lambda case: (
            -case.estimated_exposure,
            case.case_id,
        ),
    )

    prospective = next(
        case for case in cases
        if case.case_type == CaseType.PROSPECTIVE
    )

    first, second = historical[:2]

    with TemporaryDirectory() as directory:

        path = (
            Path(directory) / "recovery.sqlite3"
        )

        db = InvestigationDatabase(path)

        db.import_cases(cases)

        review = ReviewService(db)

        recovery = RecoveryService(db)

        # Pending cases cannot receive recoveries.

        must_reject(
            lambda: recovery.record_recovery(
                second.case_id,
                D("100.00"),
                "INVALID-PENDING",
                "demo-analyst",
                "Simulated invalid recovery.",
            )
        )

        review.start_review(
            first.case_id,
            "demo-analyst",
            "Simulated investigation.",
        )

        review.confirm(
            first.case_id,
            "demo-analyst",
            "Simulated confirmation.",
            first.estimated_exposure,
        )

        start = perf_counter()

        partial = recovery.record_recovery(
            first.case_id,
            D("3000000.00"),
            "DEMO-RECOVERY-001",
            "demo-analyst",
            "Simulated supplier refund.",
        )

        assert partial["status"] == "confirmed"

        assert partial["recovered_amount"] == (
            D("3000000.00")
        )

        assert partial["outstanding_amount"] == (
            D("4612704.00")
        )

        # Duplicate recovery reference.

        must_reject(
            lambda: recovery.record_recovery(
                first.case_id,
                D("100.00"),
                "DEMO-RECOVERY-001",
                "demo-analyst",
                "Duplicate reference.",
            )
        )

        # Over-recovery.

        must_reject(
            lambda: recovery.record_recovery(
                first.case_id,
                partial["outstanding_amount"] + D("1"),
                "INVALID-EXCESS",
                "demo-analyst",
                "Excessive recovery.",
            )
        )

        # Negative and zero recoveries.

        for amount in [D("-1"), D("0")]:

            must_reject(
                lambda: recovery.record_recovery(
                    first.case_id,
                    amount,
                    "INVALID-AMOUNT",
                    "demo-analyst",
                    "Invalid amount.",
                )
            )

        # Confirm a second case to verify
        # duplicate references across cases.

        review.start_review(
            second.case_id,
            "demo-analyst",
            "Simulated investigation.",
        )

        review.confirm(
            second.case_id,
            "demo-analyst",
            "Simulated confirmation.",
            second.estimated_exposure,
        )

        must_reject(
            lambda: recovery.record_recovery(
                second.case_id,
                D("100.00"),
                "DEMO-RECOVERY-001",
                "demo-analyst",
                "Cross-case duplicate.",
            )
        )

        # Prospective savings cannot be recovered funds.

        review.start_review(
            prospective.case_id,
            "demo-analyst",
            "Simulated subscription review.",
        )

        review.confirm(
            prospective.case_id,
            "demo-analyst",
            "Simulated prospective opportunity.",
            prospective.estimated_exposure,
        )

        must_reject(
            lambda: recovery.record_recovery(
                prospective.case_id,
                D("100.00"),
                "INVALID-PROSPECTIVE",
                "demo-analyst",
                "Invalid prospective recovery.",
            )
        )

        assert len(
            recovery.history(first.case_id)
        ) == 1

        assert recovery.balance(
            first.case_id
        ) == partial

        full = recovery.record_recovery(
            first.case_id,
            partial["outstanding_amount"],
            "DEMO-RECOVERY-002",
            "demo-analyst",
            "Simulated final settlement.",
        )

        elapsed = perf_counter() - start

        assert full["status"] == "resolved"

        assert full["outstanding_amount"] == D("0.00")

        assert full["recovery_rate_pct"] == D("100.00")

        assert full["recovered_amount"] == (
            first.estimated_exposure
        )

        must_reject(
            lambda: recovery.record_recovery(
                first.case_id,
                D("1.00"),
                "INVALID-RESOLVED",
                "demo-analyst",
                "Already resolved.",
            )
        )

        # Reimport must preserve recovery records.

        imported = db.import_cases(cases)

        assert imported == {
            "inserted": 0,
            "existing": 290,
        }

        reopened = InvestigationDatabase(path)

        persisted = RecoveryService(reopened)

        assert persisted.balance(
            first.case_id
        ) == full

        assert len(
            persisted.history(first.case_id)
        ) == 2

        assert persisted.verify_balances()

        assert reopened.verify_integrity()

        history = ReviewService(reopened).history(
            first.case_id
        )

        assert len(history) == 3

        assert history[-1]["new_status"] == "resolved"

        summary = persisted.summary()

        assert len(summary) == 1

        assert summary[0]["recovered_amount"] == (
            first.estimated_exposure
        )

        assert summary[0]["confirmed_amount"] == (
            first.estimated_exposure
            + second.estimated_exposure
        )

        print("=" * 70)
        print("COSTLEAK - FINANCIAL RECOVERY ENGINE")
        print("=" * 70)

        print("SIMULATED RECOVERIES ONLY")

        print(f"Execution time: {elapsed:.6f}s")

        print("\nPARTIAL RECOVERY")

        for key, value in partial.items():

            if key != "case_id":

                print(f"{key:24}: {value}")

        print("\nFULL RECOVERY")

        for key, value in full.items():

            if key != "case_id":

                print(f"{key:24}: {value}")

        print("\nINTEGRITY CHECKS")

        print("Pending recovery blocked       : PASSED")
        print("Partial recovery               : PASSED")
        print("Duplicate reference blocked    : PASSED")
        print("Cross-case duplicate blocked   : PASSED")
        print("Excess recovery blocked        : PASSED")
        print("Invalid amount blocked         : PASSED")
        print("Prospective recovery blocked   : PASSED")
        print("Full recovery resolution       : PASSED")
        print("Resolved case protection       : PASSED")
        print("Recovery persistence           : PASSED")
        print("Reimport preserves recoveries  : PASSED")
        print("Recovery ledger reconciliation : PASSED")
        print("Review history linkage         : PASSED")
        print("Database integrity             : PASSED")

        print("\nRecovery events: 2")

        print("Actual real-world recovered funds: INR 0.00")

        print("Temporary database cleaned on exit.")

        print("=" * 70)


if __name__ == "__main__":

    main()
