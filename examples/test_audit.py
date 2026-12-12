from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
from time import perf_counter
import json

from costleak.analytics.recovery import (
    InvestigationCase,
    CaseType,
)

from costleak.storage.database import (
    InvestigationDatabase,
)

from costleak.storage.review import ReviewService
from costleak.storage.recovery import RecoveryService
from costleak.storage.audit import AuditService


def main():

    case = InvestigationCase(
        dataset_id="audit-demo",
        dataset_hash="a" * 64,
        case_type=CaseType.HISTORICAL,
        entity_ids=("DEMO-TXN-001",),
        finding_ids=("DEMO-FINDING-001",),
        evidence_hashes=("b" * 64,),
        currency="INR",
        estimated_exposure=Decimal("1000.00"),
    )

    with TemporaryDirectory() as directory:

        path = Path(directory) / "audit.sqlite3"

        db = InvestigationDatabase(path)

        db.import_cases([case])

        review = ReviewService(db)
        recovery = RecoveryService(db)
        audit = AuditService(db)

        assert audit.verify()

        start = perf_counter()

        review.start_review(
            case.case_id,
            "demo-analyst",
            "Simulated investigation.",
        )

        review.confirm(
            case.case_id,
            "demo-analyst",
            "Simulated confirmation.",
            Decimal("1000.00"),
        )

        initial_checkpoint = audit.checkpoint()

        recovery.record_recovery(
            case.case_id,
            Decimal("400.00"),
            "DEMO-REF-001",
            "demo-analyst",
            "Simulated partial refund.",
        )

        recovery.record_recovery(
            case.case_id,
            Decimal("600.00"),
            "DEMO-REF-002",
            "demo-analyst",
            "Simulated final refund.",
        )

        elapsed = perf_counter() - start

        events = audit.history()

        assert len(events) == 5

        assert [
            event["event_type"]
            for event in events
        ] == [
            "review",
            "review",
            "recovery",
            "recovery",
            "review",
        ]

        assert audit.verify()

        assert audit.verify(initial_checkpoint)

        checkpoint = audit.checkpoint()

        assert checkpoint["event_count"] == 5

        print("=" * 70)
        print("COSTLEAK - HASH-LINKED AUDIT HISTORY")
        print("=" * 70)

        print("SIMULATED EVENTS ONLY")

        print(f"Execution time: {elapsed:.6f}s")

        print("\nAUDIT CHAIN")

        for event in events:

            print(
                f"Event {event['sequence']:02d} | "
                f"{event['event_type']} | "
                f"{event['event_hash'][:20]}..."
            )

        print("\nTRUSTED CHECKPOINT")

        print(json.dumps(checkpoint, indent=2))

        # Verify persistence after reopening.

        reopened = InvestigationDatabase(path)

        persisted = AuditService(reopened)

        assert persisted.verify(checkpoint)

        print("\nINTEGRITY CHECKS")

        print("Complete audit chain       : PASSED")
        print("Historical checkpoint      : PASSED")
        print("Persistent audit history   : PASSED")

        # Failed recovery must not create an audit event.

        try:

            recovery.record_recovery(
                case.case_id,
                Decimal("1.00"),
                "INVALID-REF",
                "demo-analyst",
                "Already resolved.",
            )

        except ValueError:

            pass

        else:

            raise AssertionError(
                "Invalid recovery was accepted."
            )

        assert persisted.checkpoint() == checkpoint

        print("Failed operation isolation : PASSED")

        # Modify an audit payload.

        with reopened.connection() as conn:

            original = conn.execute("""
                SELECT payload_json
                FROM audit_events
                WHERE sequence = 2
            """).fetchone()[0]

            modified = json.loads(original)

            modified["reason"] = "Modified audit reason"

            conn.execute("""
                UPDATE audit_events
                SET payload_json = ?
                WHERE sequence = 2
            """, (json.dumps(modified),))

        assert not persisted.verify(checkpoint)

        print("Audit modification detected: PASSED")

        # Restore original payload.

        with reopened.connection() as conn:

            conn.execute("""
                UPDATE audit_events
                SET payload_json = ?
                WHERE sequence = 2
            """, (original,))

        assert persisted.verify(checkpoint)

        # Modify an original review event.

        with reopened.connection() as conn:

            original_reason = conn.execute("""
                SELECT reason
                FROM review_events
                WHERE event_id = 1
            """).fetchone()[0]

            conn.execute("""
                UPDATE review_events
                SET reason = 'Modified source record'
                WHERE event_id = 1
            """)

        assert not persisted.verify(checkpoint)

        print("Source modification detected: PASSED")

        with reopened.connection() as conn:

            conn.execute("""
                UPDATE review_events
                SET reason = ?
                WHERE event_id = 1
            """, (original_reason,))

        assert persisted.verify(checkpoint)

        # Verify detection of a missing audit event.

        with reopened.connection() as conn:

            conn.execute("BEGIN IMMEDIATE")

            conn.execute("""
                DELETE FROM audit_events
                WHERE sequence = 5
            """)

        assert not persisted.verify(checkpoint)

        print("Missing audit event detected: PASSED")

        # Restore the deleted event.

        last = events[-1]

        from costleak.analytics.evidence import (
            canonical_json,
        )

        with reopened.connection() as conn:

            conn.execute("""
                INSERT INTO audit_events (
                    sequence,
                    event_type,
                    source_id,
                    case_id,
                    payload_json,
                    previous_hash,
                    event_hash
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                last["sequence"],
                last["event_type"],
                last["source_id"],
                last["case_id"],
                canonical_json(last["payload"]),
                last["previous_hash"],
                last["event_hash"],
            ))

        assert persisted.verify(checkpoint)

        assert reopened.verify_integrity()

        assert RecoveryService(
            reopened
        ).verify_balances()

        print("Restored chain verification : PASSED")
        print("Recovery ledger integrity   : PASSED")
        print("SQLite integrity            : PASSED")

        print("\nTotal audit events: 5")

        print("All audit assertions: PASSED")

        print("Temporary database cleaned on exit.")

        print("=" * 70)


if __name__ == "__main__":

    main()
