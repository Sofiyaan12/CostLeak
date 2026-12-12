from dataclasses import replace
from decimal import Decimal

import pytest

from costleak.analytics.recovery import (
    InvestigationCase,
    CaseType,
)

from costleak.storage.database import (
    InvestigationDatabase,
    to_minor_units,
    from_minor_units,
)

from costleak.storage.review import ReviewService
from costleak.storage.recovery import RecoveryService
from costleak.storage.audit import AuditService


D = Decimal


@pytest.fixture
def case():

    return InvestigationCase(
        dataset_id="test-dataset",
        dataset_hash="a" * 64,
        case_type=CaseType.HISTORICAL,
        entity_ids=("TXN-001",),
        finding_ids=("FINDING-001",),
        evidence_hashes=("b" * 64,),
        currency="INR",
        estimated_exposure=D("1000.00"),
    )


@pytest.fixture
def db(tmp_path, case):

    database = InvestigationDatabase(
        tmp_path / "test.sqlite3"
    )

    database.import_cases([case])

    return database


@pytest.fixture
def review(db):

    return ReviewService(db)


@pytest.fixture
def recovery(db):

    return RecoveryService(db)


@pytest.fixture
def audit(db):

    return AuditService(db)


@pytest.fixture
def confirmed(db, case, review):

    review.start_review(
        case.case_id,
        "test-analyst",
        "Investigation started",
    )

    review.confirm(
        case.case_id,
        "test-analyst",
        "Verified test exposure",
        D("1000.00"),
    )

    return case.case_id


def record(recovery, case_id, amount, ref="REF-001"):

    return recovery.record_recovery(
        case_id,
        D(amount),
        ref,
        "test-analyst",
        "Synthetic refund",
    )


# INVESTIGATION CASE TESTS


def test_case_id_deterministic(case):

    assert case.case_id == replace(case).case_id


@pytest.mark.parametrize(
    "changes",
    [
        {"dataset_id": "another-dataset"},
        {"dataset_hash": "c" * 64},
        {"entity_ids": ("TXN-002",)},
        {"currency": "USD"},
        {"case_type": CaseType.PROSPECTIVE},
    ],
)
def test_case_identity_changes(case, changes):

    assert replace(
        case, **changes
    ).case_id != case.case_id


def test_case_initial_status(case):

    result = case.to_dict()

    assert result["status"] == "pending"
    assert result["confirmed_amount"] == "0.00"
    assert result["recovered_amount"] == "0.00"


# FINANCIAL PRECISION TESTS


@pytest.mark.parametrize(
    "amount,expected",
    [
        ("0.00", 0),
        ("0.01", 1),
        ("100.25", 10025),
        ("1000000.99", 100000099),
    ],
)
def test_minor_units(amount, expected):

    assert to_minor_units(D(amount)) == expected

    assert from_minor_units(expected) == D(amount)


@pytest.mark.parametrize(
    "amount",
    ["-1", "NaN", "Infinity", "0.001"],
)
def test_invalid_minor_units(amount):

    with pytest.raises(ValueError):

        to_minor_units(D(amount))


def test_minor_units_float_rejected():

    with pytest.raises(TypeError):

        to_minor_units(100.25)


def test_minor_units_overflow():

    with pytest.raises(OverflowError):

        to_minor_units(D("1000000000000000000"))


# DATABASE TESTS


def test_database_counts(db):

    assert db.counts() == {
        "datasets": 1,
        "investigation_cases": 1,
        "case_findings": 1,
        "case_evidence": 1,
    }


def test_database_integrity(db):

    assert db.verify_integrity()


def test_database_duplicate_import(db, case):

    assert db.import_cases([case]) == {
        "inserted": 0,
        "existing": 1,
    }


def test_database_persistence(db, case):

    reopened = InvestigationDatabase(db.path)

    assert reopened.get_case(
        case.case_id
    )["estimated_amount"] == D("1000.00")


def test_unknown_case(db):

    assert db.get_case("UNKNOWN") is None


def test_conflicting_case_amount(db, case):

    modified = replace(
        case,
        estimated_exposure=D("2000.00"),
    )

    with pytest.raises(ValueError):

        db.import_cases([modified])

    assert db.get_case(
        case.case_id
    )["estimated_amount"] == D("1000.00")


def test_conflicting_evidence(db, case):

    modified = replace(
        case,
        evidence_hashes=("c" * 64,),
    )

    with pytest.raises(ValueError):

        db.import_cases([modified])


def test_import_transaction_rollback(db, case):

    valid = replace(
        case,
        entity_ids=("TXN-002",),
        finding_ids=("FINDING-002",),
    )

    invalid = replace(
        case,
        entity_ids=("TXN-003",),
    )

    with pytest.raises(ValueError):

        db.import_cases([valid, invalid])

    assert db.counts()["investigation_cases"] == 1

    assert db.get_case(valid.case_id) is None


def test_database_foreign_key(db):

    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):

        with db.connection() as conn:

            conn.execute("""
                INSERT INTO case_findings (
                    case_id, finding_id
                )
                VALUES ('UNKNOWN', 'F-INVALID')
            """)


# HUMAN REVIEW TESTS


def test_start_review(review, case):

    result = review.start_review(
        case.case_id,
        "analyst",
        "Investigation started",
    )

    assert result["status"] == "under_review"

    assert len(review.history(case.case_id)) == 1


def test_confirm_case(db, confirmed):

    result = db.get_case(confirmed)

    assert result["status"] == "confirmed"

    assert result["confirmed_amount"] == D("1000.00")


def test_reject_case(review, case):

    review.start_review(
        case.case_id, "analyst", "Review"
    )

    result = review.reject(
        case.case_id, "analyst", "Legitimate expense"
    )

    assert result["status"] == "rejected"

    assert result["confirmed_amount"] == D("0.00")


def test_pending_confirmation_blocked(review, case):

    with pytest.raises(ValueError):

        review.confirm(
            case.case_id,
            "analyst",
            "Invalid transition",
            D("100.00"),
        )


def test_pending_rejection_blocked(review, case):

    with pytest.raises(ValueError):

        review.reject(
            case.case_id, "analyst", "Invalid"
        )


@pytest.mark.parametrize(
    "amount",
    ["0", "-1", "1000.01", "0.001", "NaN"],
)
def test_invalid_confirmation(
    review, case, amount
):

    review.start_review(
        case.case_id, "analyst", "Review"
    )

    with pytest.raises(ValueError):

        review.confirm(
            case.case_id,
            "analyst",
            "Invalid amount",
            D(amount),
        )

    assert len(review.history(case.case_id)) == 1


@pytest.mark.parametrize(
    "reviewer,reason",
    [
        ("", "Reason"),
        ("   ", "Reason"),
        ("analyst", ""),
        ("analyst", "   "),
    ],
)
def test_required_review_metadata(
    review, case, reviewer, reason
):

    with pytest.raises(ValueError):

        review.start_review(
            case.case_id, reviewer, reason
        )


def test_confirmed_transition_blocked(
    review, confirmed
):

    with pytest.raises(ValueError):

        review.start_review(
            confirmed, "analyst", "Restart"
        )


def test_reimport_preserves_confirmation(
    db, case, confirmed
):

    db.import_cases([case])

    assert db.get_case(
        confirmed
    )["status"] == "confirmed"


def test_review_history_order(review, confirmed):

    events = review.history(confirmed)

    assert [
        event["new_status"]
        for event in events
    ] == ["under_review", "confirmed"]


def test_review_unknown_case(review):

    with pytest.raises(KeyError):

        review.start_review(
            "UNKNOWN", "analyst", "Review"
        )


# FINANCIAL RECOVERY TESTS


def test_partial_recovery(recovery, confirmed):

    result = record(
        recovery, confirmed, "400.00"
    )

    assert result["status"] == "confirmed"

    assert result["recovered_amount"] == D("400.00")

    assert result["outstanding_amount"] == D("600.00")

    assert result["recovery_rate_pct"] == D("40.00")


def test_full_recovery(recovery, confirmed):

    result = record(
        recovery, confirmed, "1000.00"
    )

    assert result["status"] == "resolved"

    assert result["outstanding_amount"] == D("0.00")

    assert result["recovery_rate_pct"] == D("100.00")


def test_multiple_recoveries(recovery, confirmed):

    record(recovery, confirmed, "400.00", "REF-001")

    result = record(
        recovery, confirmed, "600.00", "REF-002"
    )

    assert result["status"] == "resolved"

    assert len(recovery.history(confirmed)) == 2


@pytest.mark.parametrize(
    "amount",
    ["0", "-1", "1000.01", "0.001", "Infinity"],
)
def test_invalid_recovery_amount(
    recovery, confirmed, amount
):

    with pytest.raises(ValueError):

        record(recovery, confirmed, amount)

    assert recovery.history(confirmed) == []


def test_duplicate_recovery(recovery, confirmed):

    record(recovery, confirmed, "100.00")

    with pytest.raises(ValueError):

        record(recovery, confirmed, "100.00")

    assert len(recovery.history(confirmed)) == 1


def test_pending_recovery_blocked(recovery, case):

    with pytest.raises(ValueError):

        record(recovery, case.case_id, "100.00")


def test_resolved_recovery_blocked(
    recovery, confirmed
):

    record(recovery, confirmed, "1000.00")

    with pytest.raises(ValueError):

        record(
            recovery, confirmed, "1.00", "REF-002"
        )


def test_outstanding_limit(recovery, confirmed):

    record(recovery, confirmed, "900.00")

    with pytest.raises(ValueError):

        record(
            recovery, confirmed, "100.01", "REF-002"
        )

    assert recovery.balance(
        confirmed
    )["outstanding_amount"] == D("100.00")


def test_cross_case_duplicate(
    db, case, review, recovery, confirmed
):

    second = replace(
        case,
        entity_ids=("TXN-002",),
        finding_ids=("FINDING-002",),
    )

    db.import_cases([second])

    review.start_review(
        second.case_id, "analyst", "Review"
    )

    review.confirm(
        second.case_id,
        "analyst",
        "Confirmation",
        D("1000.00"),
    )

    record(recovery, confirmed, "100.00")

    with pytest.raises(ValueError):

        record(recovery, second.case_id, "100.00")


def test_prospective_recovery_blocked(
    db, case, review, recovery
):

    prospective = replace(
        case,
        case_type=CaseType.PROSPECTIVE,
        entity_ids=("SUB-001", "SUB-002"),
        finding_ids=("FINDING-002",),
    )

    db.import_cases([prospective])

    review.start_review(
        prospective.case_id, "analyst", "Review"
    )

    review.confirm(
        prospective.case_id,
        "analyst",
        "Prospective opportunity",
        D("500.00"),
    )

    with pytest.raises(ValueError):

        record(
            recovery, prospective.case_id, "100.00"
        )

    assert recovery.summary()[0][
        "confirmed_amount"
    ] == D("0.00")


def test_recovery_ledger_integrity(
    recovery, confirmed
):

    record(recovery, confirmed, "100.00")

    assert recovery.verify_balances()


def test_recovery_persistence(
    db, recovery, confirmed
):

    record(recovery, confirmed, "400.00")

    reopened = InvestigationDatabase(db.path)

    persisted = RecoveryService(reopened)

    assert persisted.balance(
        confirmed
    )["recovered_amount"] == D("400.00")


def test_recovery_summary(recovery, confirmed):

    record(recovery, confirmed, "400.00")

    summary = recovery.summary()[0]

    assert summary["confirmed_amount"] == D("1000.00")

    assert summary["recovered_amount"] == D("400.00")

    assert summary["outstanding_amount"] == D("600.00")


def test_recovery_ledger_modification(
    db, recovery, confirmed
):

    record(recovery, confirmed, "400.00")

    with db.connection() as conn:

        conn.execute("""
            UPDATE recovery_events
            SET amount_minor = 1
        """)

    assert not recovery.verify_balances()


# AUDIT ENGINE TESTS


def test_empty_audit_chain(audit):

    assert audit.verify()

    assert audit.checkpoint() == {
        "event_count": 0,
        "head_hash": "0" * 64,
    }


def test_review_audit_events(audit, confirmed):

    assert audit.verify()

    assert audit.checkpoint()["event_count"] == 2


def test_complete_audit_chain(
    audit, recovery, confirmed
):

    record(recovery, confirmed, "400.00", "REF-001")

    record(recovery, confirmed, "600.00", "REF-002")

    assert audit.verify()

    assert audit.checkpoint()["event_count"] == 5


def test_audit_hash_length(audit, confirmed):

    assert all(
        len(event["event_hash"]) == 64
        for event in audit.history()
    )


def test_historical_checkpoint(
    audit, recovery, confirmed
):

    checkpoint = audit.checkpoint()

    record(recovery, confirmed, "400.00")

    assert audit.verify(checkpoint)


def test_invalid_checkpoint(audit, confirmed):

    checkpoint = audit.checkpoint()

    checkpoint["head_hash"] = "f" * 64

    assert not audit.verify(checkpoint)


def test_audit_payload_modification(
    db, audit, confirmed
):

    with db.connection() as conn:

        conn.execute("""
            UPDATE audit_events
            SET payload_json = '{}'
            WHERE sequence = 1
        """)

    assert not audit.verify()


def test_audit_source_modification(
    db, audit, confirmed
):

    with db.connection() as conn:

        conn.execute("""
            UPDATE review_events
            SET reason = 'Modified'
            WHERE event_id = 1
        """)

    assert not audit.verify()


def test_audit_event_deletion(
    db, audit, confirmed
):

    with db.connection() as conn:

        conn.execute("""
            DELETE FROM audit_events
            WHERE sequence = 2
        """)

    assert not audit.verify()


def test_audit_previous_hash_modification(
    db, audit, confirmed
):

    with db.connection() as conn:

        conn.execute("""
            UPDATE audit_events
            SET previous_hash = 'invalid'
            WHERE sequence = 2
        """)

    assert not audit.verify()


def test_audit_failed_operation(
    audit, recovery, confirmed
):

    checkpoint = audit.checkpoint()

    with pytest.raises(ValueError):

        record(recovery, confirmed, "2000.00")

    assert audit.checkpoint() == checkpoint


def test_audit_persistence(db, audit, confirmed):

    checkpoint = audit.checkpoint()

    reopened = InvestigationDatabase(db.path)

    assert AuditService(reopened).verify(checkpoint)


# ATOMIC TRANSACTION SAFETY TESTS


def test_review_audit_failure_rolls_back(
    monkeypatch, db, case, review, audit
):

    def fail(*args, **kwargs):

        raise RuntimeError("Simulated audit failure")

    monkeypatch.setattr(
        "costleak.storage.review.append_event",
        fail,
    )

    with pytest.raises(RuntimeError):

        review.start_review(
            case.case_id, "analyst", "Review"
        )

    assert db.get_case(
        case.case_id
    )["status"] == "pending"

    assert review.history(case.case_id) == []

    assert audit.checkpoint()["event_count"] == 0


def test_recovery_audit_failure_rolls_back(
    monkeypatch, recovery, confirmed, audit
):

    checkpoint = audit.checkpoint()

    def fail(*args, **kwargs):

        raise RuntimeError("Simulated audit failure")

    monkeypatch.setattr(
        "costleak.storage.recovery.append_event",
        fail,
    )

    with pytest.raises(RuntimeError):

        record(recovery, confirmed, "400.00")

    assert recovery.balance(
        confirmed
    )["recovered_amount"] == D("0.00")

    assert recovery.history(confirmed) == []

    assert audit.checkpoint() == checkpoint

    assert audit.verify()


def test_resolution_audit_failure_rolls_back(
    monkeypatch, recovery, confirmed, audit
):

    from costleak.storage.audit import append_event

    checkpoint = audit.checkpoint()

    def fail_on_resolution(
        conn, event_type, source_id
    ):

        if event_type == "review":

            raise RuntimeError(
                "Simulated resolution audit failure"
            )

        return append_event(
            conn, event_type, source_id
        )

    monkeypatch.setattr(
        "costleak.storage.recovery.append_event",
        fail_on_resolution,
    )

    with pytest.raises(RuntimeError):

        record(recovery, confirmed, "1000.00")

    result = recovery.balance(confirmed)

    assert result["status"] == "confirmed"

    assert result["recovered_amount"] == D("0.00")

    assert recovery.history(confirmed) == []

    assert audit.checkpoint() == checkpoint

    assert audit.verify()
