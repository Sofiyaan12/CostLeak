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

from costleak.storage.review import (
    ReviewService,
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

    with TemporaryDirectory() as directory:

        path = (
            Path(directory) / "review.sqlite3"
        )

        database = InvestigationDatabase(path)

        database.import_cases(cases)

        review = ReviewService(database)

        first, second, third = historical[:3]

        start = perf_counter()

        # Simulated human review decisions.

        review.start_review(
            first.case_id,
            "demo-analyst",
            "Simulated evidence investigation.",
        )

        confirmed = review.confirm(
            first.case_id,
            "demo-analyst",
            "Simulated financial confirmation.",
            first.estimated_exposure,
        )

        review.start_review(
            second.case_id,
            "demo-analyst",
            "Simulated supplier investigation.",
        )

        rejected = review.reject(
            second.case_id,
            "demo-analyst",
            "Simulated legitimate expenditure.",
        )

        pending_review = review.start_review(
            third.case_id,
            "demo-analyst",
            "Awaiting simulated supporting documents.",
        )

        elapsed = perf_counter() - start

        assert confirmed["status"] == "confirmed"

        assert rejected["status"] == "rejected"

        assert pending_review["status"] == "under_review"

        assert confirmed["confirmed_amount"] == (
            first.estimated_exposure
        )

        assert confirmed["recovered_amount"] == (
            Decimal("0.00")
        )

        assert rejected["confirmed_amount"] == (
            Decimal("0.00")
        )

        # Invalid transition must fail.

        try:

            review.confirm(
                third.case_id,
                "demo-analyst",
                "Invalid excessive amount.",
                third.estimated_exposure + Decimal("1.00"),
            )

        except ValueError:

            pass

        else:

            raise AssertionError(
                "Excessive confirmation was accepted."
            )

        assert database.get_case(
            third.case_id
        )["status"] == "under_review"

        # Reimport must preserve review decisions.

        imported = database.import_cases(cases)

        assert imported["inserted"] == 0

        assert imported["existing"] == 290

        reopened = InvestigationDatabase(path)

        persisted = ReviewService(reopened)

        assert reopened.get_case(
            first.case_id
        )["status"] == "confirmed"

        assert reopened.get_case(
            second.case_id
        )["status"] == "rejected"

        assert len(
            persisted.history(first.case_id)
        ) == 2

        assert len(
            persisted.history(second.case_id)
        ) == 2

        assert len(
            persisted.history(third.case_id)
        ) == 1

        summary = persisted.summary()

        statuses = {}

        for row in summary:

            status = row["status"]

            statuses[status] = (
                statuses.get(status, 0)
                + row["cases"]
            )

        assert statuses == {
            "confirmed": 1,
            "pending": 287,
            "rejected": 1,
            "under_review": 1,
        }

        assert reopened.verify_integrity()

        with reopened.connection() as conn:

            event_count = conn.execute(
                "SELECT COUNT(*) FROM review_events"
            ).fetchone()[0]

        assert event_count == 5

        print("=" * 70)
        print("COSTLEAK - HUMAN REVIEW LIFECYCLE")
        print("=" * 70)

        print("SIMULATED REVIEW DECISIONS ONLY")

        print(f"Review execution: {elapsed:.6f}s")

        print("\nINVESTIGATION STATUS")

        for status, count in sorted(
            statuses.items()
        ):

            print(f"{status}: {count}")

        print("\nFINANCIAL REVIEW")

        print(
            "Simulated confirmed amount: INR "
            f"{confirmed['confirmed_amount']:,.2f}"
        )

        print("Actual recovered funds: INR 0.00")

        print(f"Review history events: {event_count}")

        print("\nINTEGRITY CHECKS")

        print("Controlled transitions    : PASSED")
        print("Confirmation validation   : PASSED")
        print("Rejection handling        : PASSED")
        print("Review persistence        : PASSED")
        print("Reimport preserves status : PASSED")
        print("Review event history      : PASSED")
        print("Database integrity        : PASSED")

        print("\nTemporary database cleaned on exit.")

        print("=" * 70)


if __name__ == "__main__":

    main()
