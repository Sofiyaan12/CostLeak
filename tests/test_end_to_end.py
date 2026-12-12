from pathlib import Path
from decimal import Decimal
from dataclasses import replace

import pytest

from costleak.ingestion.loader import DataLoader
from costleak.core.engine import CostLeakEngine

from costleak.analytics.reconciliation import (
    FinancialReconciler,
)

from costleak.analytics.financial import (
    FinancialAnalytics,
)

from costleak.analytics.evidence import (
    EvidenceRegistry,
    dataset_fingerprint,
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
from costleak.storage.audit import AuditService


ROOT = Path(__file__).resolve().parents[1]

DATASET = (
    ROOT
    / "data"
    / "synthetic"
    / "integrated_transactions.csv"
)

D = Decimal


@pytest.fixture(scope="module")
def pipeline():

    df = DataLoader().load(DATASET)

    analysis = CostLeakEngine().analyze(
        df,
        dataset_id="costleak-integrated-2025",
    )

    reconciliation = (
        FinancialReconciler().reconcile(analysis)
    )

    financial = FinancialAnalytics().analyze(
        df,
        reconciliation,
        dataset_id="costleak-integrated-2025",
    )

    evidence = EvidenceRegistry().build(
        df,
        analysis,
        reconciliation,
    )

    cases = InvestigationRegistry().build(
        reconciliation,
        evidence,
    )

    return {
        "df": df,
        "analysis": analysis,
        "reconciliation": reconciliation,
        "financial": financial,
        "evidence": evidence,
        "cases": cases,
    }


@pytest.fixture
def database(tmp_path, pipeline):

    db = InvestigationDatabase(
        tmp_path / "integration.sqlite3"
    )

    db.import_cases(pipeline["cases"])

    return db


def historical_cases(pipeline):

    return sorted(
        [
            case for case in pipeline["cases"]
            if case.case_type == CaseType.HISTORICAL
        ],
        key=lambda case: (
            -case.estimated_exposure,
            case.case_id,
        ),
    )


# INGESTION AND DETECTION


def test_transaction_count(pipeline):

    assert pipeline["df"].height == 10700


def test_unique_transaction_ids(pipeline):

    df = pipeline["df"]

    assert df["transaction_id"].n_unique() == 10700


def test_total_spend(pipeline):

    analysis = pipeline["analysis"]

    assert analysis.total_spend_by_currency[
        "INR"
    ] == D("450315777.26")


def test_total_findings(pipeline):

    assert len(
        pipeline["analysis"].findings
    ) == 310


def test_unique_finding_ids(pipeline):

    findings = pipeline["analysis"].findings

    assert len({
        finding.finding_id
        for finding in findings
    }) == 310


def test_detector_distribution(pipeline):

    counts = {}

    for finding in pipeline["analysis"].findings:

        rule = finding.rule_id.value

        counts[rule] = counts.get(rule, 0) + 1

    assert sorted(counts.values()) == [
        10, 100, 100, 100
    ]

    assert len(counts) == 4


# FINANCIAL RECONCILIATION


def test_raw_historical_exposure(pipeline):

    result = pipeline["reconciliation"]

    assert result.raw_by_currency[
        "INR"
    ] == D("81267087.35")


def test_reconciled_historical_exposure(pipeline):

    result = pipeline["reconciliation"]

    assert result.reconciled_by_currency[
        "INR"
    ] == D("70449948.31")


def test_overlap_adjustment(pipeline):

    result = pipeline["reconciliation"]

    assert result.adjustment_by_currency[
        "INR"
    ] == D("10817139.04")


def test_reconciliation_identity(pipeline):

    result = pipeline["reconciliation"]

    assert (
        result.raw_by_currency["INR"]
        - result.adjustment_by_currency["INR"]
        == result.reconciled_by_currency["INR"]
    )


def test_unique_historical_exposures(pipeline):

    exposures = pipeline[
        "reconciliation"
    ].exposures

    assert len(exposures) == 280

    assert len({
        (row.transaction_id, row.currency)
        for row in exposures
    }) == 280


def test_prospective_exposure(pipeline):

    result = pipeline["reconciliation"]

    assert result.annualized_review_by_currency[
        "INR"
    ] == D("1001388.00")


# BUSINESS FINANCIAL ANALYTICS


def test_financial_kpi(pipeline):

    kpi = next(
        item
        for item in pipeline["financial"].kpis
        if item.currency == "INR"
    )

    assert kpi.total_paid_spend == D(
        "450315777.26"
    )

    assert kpi.reconciled_exposure == D(
        "70449948.31"
    )

    assert kpi.affected_transactions == 280

    assert kpi.exposure_rate_pct == D("15.64")


@pytest.mark.parametrize(
    "dimension",
    ["suppliers", "departments", "categories"],
)
def test_breakdown_reconciliation(
    pipeline, dimension
):

    rows = getattr(
        pipeline["financial"],
        dimension,
    )

    total = sum(
        row.reconciled_exposure
        for row in rows
        if row.currency == "INR"
    )

    assert total == D("70449948.31")


# EVIDENCE VERIFICATION


def test_evidence_registry(pipeline):

    evidence = pipeline["evidence"]

    assert len(evidence.records) == 310

    assert evidence.verify()


def test_evidence_finding_coverage(pipeline):

    findings = {
        finding.finding_id
        for finding in pipeline[
            "analysis"
        ].findings
    }

    evidence_ids = {
        record.finding_id
        for record in pipeline[
            "evidence"
        ].records
    }

    assert findings == evidence_ids


def test_dataset_hash_order_independent(pipeline):

    df = pipeline["df"]

    assert dataset_fingerprint(
        df
    ) == dataset_fingerprint(
        df.reverse()
    )


def test_evidence_modification_detected(pipeline):

    record = pipeline["evidence"].records[0]

    modified = replace(
        record,
        payload_json="{}",
    )

    assert not modified.verify()


# INVESTIGATION REGISTRY


def test_investigation_case_count(pipeline):

    assert len(pipeline["cases"]) == 290


def test_investigation_type_distribution(pipeline):

    historical = historical_cases(pipeline)

    prospective = [
        case
        for case in pipeline["cases"]
        if case.case_type == CaseType.PROSPECTIVE
    ]

    assert len(historical) == 280

    assert len(prospective) == 10


def test_case_finding_coverage(pipeline):

    linked = [
        finding_id
        for case in pipeline["cases"]
        for finding_id in case.finding_ids
    ]

    expected = {
        finding.finding_id
        for finding in pipeline[
            "analysis"
        ].findings
    }

    assert len(linked) == 310

    assert set(linked) == expected


def test_case_evidence_coverage(pipeline):

    linked = {
        evidence_hash
        for case in pipeline["cases"]
        for evidence_hash in case.evidence_hashes
    }

    expected = {
        record.evidence_hash
        for record in pipeline[
            "evidence"
        ].records
    }

    assert linked == expected


def test_historical_case_exposure(pipeline):

    total = sum(
        case.estimated_exposure
        for case in historical_cases(pipeline)
    )

    assert total == D("70449948.31")


# DATABASE INTEGRATION


def test_database_import(database):

    assert database.counts() == {
        "datasets": 1,
        "investigation_cases": 290,
        "case_findings": 310,
        "case_evidence": 310,
    }

    assert database.verify_integrity()


def test_database_reimport(database, pipeline):

    assert database.import_cases(
        pipeline["cases"]
    ) == {
        "inserted": 0,
        "existing": 290,
    }


def test_database_initial_financial_state(
    database, pipeline
):

    for case in pipeline["cases"]:

        row = database.get_case(case.case_id)

        assert row["status"] == "pending"

        assert row["confirmed_amount"] == D("0")

        assert row["recovered_amount"] == D("0")


# COMPLETE FINANCIAL INVESTIGATION LIFECYCLE


def test_complete_investigation_lifecycle(
    database, pipeline
):

    case = historical_cases(pipeline)[0]

    review = ReviewService(database)

    recovery = RecoveryService(database)

    audit = AuditService(database)

    assert audit.verify()

    review.start_review(
        case.case_id,
        "integration-analyst",
        "Synthetic investigation",
    )

    review.confirm(
        case.case_id,
        "integration-analyst",
        "Synthetic confirmation",
        case.estimated_exposure,
    )

    checkpoint = audit.checkpoint()

    assert checkpoint["event_count"] == 2

    partial = recovery.record_recovery(
        case.case_id,
        D("3000000.00"),
        "INTEGRATION-REF-001",
        "integration-analyst",
        "Synthetic partial refund",
    )

    assert partial["status"] == "confirmed"

    assert partial["outstanding_amount"] == D(
        "4612704.00"
    )

    resolved = recovery.record_recovery(
        case.case_id,
        partial["outstanding_amount"],
        "INTEGRATION-REF-002",
        "integration-analyst",
        "Synthetic final refund",
    )

    assert resolved["status"] == "resolved"

    assert resolved["recovered_amount"] == D(
        "7612704.00"
    )

    assert resolved["outstanding_amount"] == D("0")

    assert resolved["recovery_rate_pct"] == D("100")

    assert audit.verify(checkpoint)

    assert audit.checkpoint()["event_count"] == 5

    assert recovery.verify_balances()

    database.import_cases(pipeline["cases"])

    reopened = InvestigationDatabase(
        database.path
    )

    assert RecoveryService(
        reopened
    ).balance(case.case_id) == resolved

    assert AuditService(
        reopened
    ).verify(audit.checkpoint())

    assert reopened.verify_integrity()


def test_rejected_case_has_no_recovery(
    database, pipeline
):

    case = historical_cases(pipeline)[0]

    review = ReviewService(database)

    recovery = RecoveryService(database)

    review.start_review(
        case.case_id,
        "integration-analyst",
        "Synthetic investigation",
    )

    review.reject(
        case.case_id,
        "integration-analyst",
        "Legitimate business expense",
    )

    with pytest.raises(ValueError):

        recovery.record_recovery(
            case.case_id,
            D("100.00"),
            "INVALID-REF",
            "integration-analyst",
            "Invalid recovery",
        )

    assert recovery.balance(
        case.case_id
    )["recovered_amount"] == D("0")

    assert AuditService(database).verify()


def test_pipeline_determinism(pipeline):

    df = pipeline["df"]

    repeated = CostLeakEngine().analyze(
        df,
        dataset_id="costleak-integrated-2025",
    )

    original = pipeline["analysis"]

    assert [
        finding.to_dict()
        for finding in original.findings
    ] == [
        finding.to_dict()
        for finding in repeated.findings
    ]

    reconciliation = (
        FinancialReconciler().reconcile(repeated)
    )

    evidence = EvidenceRegistry().build(
        df,
        repeated,
        reconciliation,
    )

    assert evidence.registry_hash == (
        pipeline["evidence"].registry_hash
    )

    cases = InvestigationRegistry().build(
        reconciliation,
        evidence,
    )

    assert sorted(
        case.case_id for case in cases
    ) == sorted(
        case.case_id
        for case in pipeline["cases"]
    )
