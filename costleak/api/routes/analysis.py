from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException, Query, UploadFile, File

from costleak.dashboard.services.analysis import (
    DashboardAnalysisService,
)

from costleak.api.services.sessions import sessions
from costleak.api.services.serialization import serialize


router = APIRouter(
    prefix="/analysis",
    tags=["Financial Intelligence"],
)

ROOT = Path(__file__).resolve().parents[3]

DEMO_DATASET = (
    ROOT
    / "data"
    / "synthetic"
    / "integrated_transactions.csv"
)

analysis_lock = Lock()


def get_session(analysis_id):

    try:
        return sessions.get(analysis_id)

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="Analysis session not found or expired.",
        )


def build_overview(analysis_id, session):

    result = session["result"]

    return {
        "analysis_id": analysis_id,
        "dataset_name": session["dataset_name"],
        "is_demo": session["is_demo"],
        "transactions": result.transactions.height,
        "findings": len(result.analysis.findings),
        "investigation_cases": len(result.cases),
        "evidence_records": len(result.evidence.records),
        "evidence_verified": result.evidence.verify(),
        "execution_time": result.execution_time,
        "financial_kpis": serialize(result.financial.kpis),
    }


@router.post("/demo")
def analyze_demo():

    if not DEMO_DATASET.is_file():

        raise HTTPException(
            status_code=503,
            detail="Demonstration dataset unavailable.",
        )

    if not analysis_lock.acquire(blocking=False):

        raise HTTPException(
            status_code=409,
            detail="Another analysis is running.",
        )

    try:

        result = DashboardAnalysisService().analyze_file(
            DEMO_DATASET,
            "costleak-integrated-2025",
        )

        analysis_id = sessions.add(
            result=result,
            dataset_name=DEMO_DATASET.name,
            is_demo=True,
        )

        return build_overview(
            analysis_id,
            sessions.get(analysis_id),
        )

    finally:

        analysis_lock.release()


@router.get("/{analysis_id}/overview")
def overview(analysis_id: str):

    return build_overview(
        analysis_id,
        get_session(analysis_id),
    )


@router.get("/{analysis_id}/findings")
def findings(
    analysis_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):

    result = get_session(analysis_id)["result"]

    records = result.analysis.findings

    return {
        "total": len(records),
        "offset": offset,
        "limit": limit,
        "items": serialize(
            records[offset:offset + limit]
        ),
    }


@router.get("/{analysis_id}/suppliers")
def suppliers(
    analysis_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):

    result = get_session(analysis_id)["result"]

    records = result.financial.suppliers

    return {
        "total": len(records),
        "offset": offset,
        "limit": limit,
        "items": serialize(
            records[offset:offset + limit]
        ),
    }


@router.get("/{analysis_id}/departments")
def departments(analysis_id: str):

    result = get_session(analysis_id)["result"]

    return {
        "items": serialize(result.financial.departments),
    }


@router.get("/{analysis_id}/categories")
def categories(analysis_id: str):

    result = get_session(analysis_id)["result"]

    return {
        "items": serialize(result.financial.categories),
    }


@router.get("/{analysis_id}/cases")
def cases(
    analysis_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):

    result = get_session(analysis_id)["result"]

    return {
        "total": len(result.cases),
        "offset": offset,
        "limit": limit,
        "items": serialize(
            result.cases[offset:offset + limit]
        ),
    }


@router.get("/{analysis_id}/evidence")
def evidence(
    analysis_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
):

    result = get_session(analysis_id)["result"]

    registry = result.evidence

    return {
        "dataset_hash": registry.dataset_hash,
        "registry_hash": registry.registry_hash,
        "verified": registry.verify(),
        "total": len(registry.records),
        "offset": offset,
        "limit": limit,
        "items": serialize(
            registry.records[offset:offset + limit]
        ),
    }


from typing import Literal
from costleak.ingestion.dates import PaymentDateError
from costleak.ingestion.money import MoneyFormatError
from costleak.ingestion.diagnostics import MissingDataError
from fastapi.responses import JSONResponse

@router.post("/upload")
def upload_transactions(file: UploadFile = File(...), date_order: Literal["auto", "DMY", "MDY"] = "auto"):

    from costleak.dashboard.services.uploads import (
        analyze_upload,
        ALLOWED_EXTENSIONS,
        MAX_UPLOAD_BYTES,
    )

    filename = Path(file.filename or "").name

    try:

        if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=415,
                detail="Supported formats: CSV, XLSX, Parquet.",
            )

        if not analysis_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=409,
                detail="Another analysis is running.",
            )

        try:

            content = file.file.read(MAX_UPLOAD_BYTES + 1)

            if not content:
                raise HTTPException(
                    status_code=400,
                    detail="Uploaded file is empty.",
                )

            if len(content) > MAX_UPLOAD_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail="File exceeds the 25 MB upload limit.",
                )

            try:
                if Path(filename).suffix.lower() == ".csv":
                    from costleak.ingestion.csv_headers import normalize_csv_headers
                    content = normalize_csv_headers(content)
                result = analyze_upload(filename, content, date_order=date_order)
            except MissingDataError as exc:
                return JSONResponse(status_code=422, content={
                    "detail": str(exc), "diagnostics": exc.diagnostics,
                })
            except (PaymentDateError, MoneyFormatError) as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

            except (ValueError, TypeError, KeyError):
                raise HTTPException(
                    status_code=422,
                    detail="Invalid transaction data or schema.",
                )

            except Exception:
                raise HTTPException(
                    status_code=422,
                    detail="Unable to process the transaction file.",
                )

            analysis_id = sessions.add(
                result=result,
                dataset_name=filename,
                is_demo=False,
            )

            return build_overview(
                analysis_id,
                sessions.get(analysis_id),
            )

        finally:
            analysis_lock.release()

    finally:
        file.file.close()

from costleak.api.routes.wizard import install as install_wizard
install_wizard(router, analysis_lock, sessions, build_overview)
