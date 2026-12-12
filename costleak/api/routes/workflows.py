import os
from decimal import Decimal
from pathlib import Path
from threading import RLock
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from costleak.api.routes.analysis import get_session
from costleak.api.services.serialization import serialize
from costleak.storage.database import InvestigationDatabase
from costleak.storage.review import ReviewService
from costleak.storage.recovery import RecoveryService
from costleak.storage.audit import AuditService


router = APIRouter(
    prefix="/analysis",
    tags=["Persistent Workflows"],
)

ROOT = Path(__file__).resolve().parents[3]
workflow_lock = RLock()


class ReviewRequest(BaseModel):
    action: Literal["start", "confirm", "reject"]
    reviewer: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=2000)
    confirmed_amount: Decimal | None = None


class RecoveryRequest(BaseModel):
    amount: Decimal
    recovery_reference: str = Field(
        min_length=1,
        max_length=200,
    )
    reviewer: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=2000)


def get_workflow(analysis_id):
    session = get_session(analysis_id)

    if not session["is_demo"]:
        raise HTTPException(
            status_code=403,
            detail="Persistent workflows are currently demo-only.",
        )

    root = Path(os.environ.get(
        "COSTLEAK_WORKFLOW_DIR",
        str(ROOT / "data" / "processed" / "workflows"),
    ))

    database = InvestigationDatabase(root / "demo.sqlite3")

    review = ReviewService(database)
    recovery = RecoveryService(database)
    audit = AuditService(database)

    if not audit.verify() or not recovery.verify_balances():
        raise HTTPException(
            status_code=409,
            detail="Workflow integrity verification failed.",
        )

    database.import_cases(session["result"].cases)

    return session, database, review, recovery, audit


def require_case(session, case_id):
    if not any(
        case.case_id == case_id
        for case in session["result"].cases
    ):
        raise HTTPException(
            status_code=404,
            detail="Case not found in active dataset.",
        )


def require_local_write(request):
    allowed = {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    }

    if request.headers.get("origin") not in allowed:
        raise HTTPException(
            status_code=403,
            detail="Unapproved workflow request origin.",
        )

    content_type = request.headers.get("content-type", "")

    if content_type.split(";")[0].strip() != "application/json":
        raise HTTPException(
            status_code=415,
            detail="JSON request required.",
        )


@router.get("/{analysis_id}/workflow/cases")
def workflow_cases(analysis_id: str):
    with workflow_lock:
        session, database, _, _, _ = get_workflow(analysis_id)

        items = []

        for case in session["result"].cases:
            item = case.to_dict()
            stored = database.get_case(case.case_id)

            for key in (
                "status",
                "confirmed_amount",
                "recovered_amount",
                "updated_at",
            ):
                item[key] = stored[key]

            items.append(item)

        return {
            "is_demo": True,
            "total": len(items),
            "items": serialize(items),
        }


@router.post("/{analysis_id}/workflow/cases/{case_id}/review")
def review_case(
    analysis_id: str,
    case_id: str,
    body: ReviewRequest,
    request: Request,
):
    require_local_write(request)

    with workflow_lock:
        session, database, review, _, _ = get_workflow(analysis_id)
        require_case(session, case_id)

        try:
            if body.action == "confirm":
                if body.confirmed_amount is None:
                    raise ValueError("Confirmed amount is required.")

                review.confirm(
                    case_id,
                    body.reviewer,
                    body.reason,
                    body.confirmed_amount,
                )

            elif body.confirmed_amount is not None:
                raise ValueError(
                    "Amount is only permitted for confirmation."
                )

            elif body.action == "start":
                review.start_review(
                    case_id,
                    body.reviewer,
                    body.reason,
                )

            else:
                review.reject(
                    case_id,
                    body.reviewer,
                    body.reason,
                )

        except (ValueError, TypeError, OverflowError) as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            )

        return serialize(database.get_case(case_id))


@router.post("/{analysis_id}/workflow/cases/{case_id}/recovery")
def record_recovery(
    analysis_id: str,
    case_id: str,
    body: RecoveryRequest,
    request: Request,
):
    require_local_write(request)

    with workflow_lock:
        session, _, _, recovery, _ = get_workflow(analysis_id)
        require_case(session, case_id)

        try:
            result = recovery.record_recovery(
                case_id,
                body.amount,
                body.recovery_reference,
                body.reviewer,
                body.reason,
            )

        except (ValueError, TypeError, OverflowError) as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            )

        return serialize(result)


@router.get("/{analysis_id}/workflow/cases/{case_id}/history")
def case_history(analysis_id: str, case_id: str):
    with workflow_lock:
        session, _, review, recovery, audit = get_workflow(
            analysis_id
        )

        require_case(session, case_id)

        return serialize({
            "reviews": review.history(case_id),
            "recoveries": recovery.history(case_id),
            "audit": audit.history(case_id),
        })


@router.get("/{analysis_id}/workflow/recovery")
def recovery_summary(analysis_id: str):
    with workflow_lock:
        session, _, _, recovery, _ = get_workflow(analysis_id)

        dataset_hash = session["result"].evidence.dataset_hash

        items = [
            item
            for item in recovery.summary()
            if item["dataset_hash"] == dataset_hash
        ]

        return {
            "is_demo": True,
            "items": serialize(items),
        }


@router.get("/{analysis_id}/workflow/audit")
def workflow_audit(analysis_id: str):
    with workflow_lock:
        session, _, _, _, audit = get_workflow(analysis_id)

        case_ids = {
            case.case_id
            for case in session["result"].cases
        }

        events = [
            event
            for event in audit.history()
            if event["case_id"] in case_ids
        ]

        return serialize({
            "is_demo": True,
            "verified": audit.verify(),
            "verification_scope": "demo_database",
            "checkpoint": audit.checkpoint(),
            "total": len(events),
            "items": events,
        })


@router.get("/{analysis_id}/recurring-inventory")
def recurring_inventory(analysis_id: str):
    session = get_session(analysis_id)
    result = session["result"].analysis.detector_results["CL-004"]
    return {"items": serialize(result.subscriptions.to_dicts())}
