from fastapi import APIRouter, HTTPException, Query, Response

from costleak.api.routes.analysis import get_session
from costleak.reporting.executive import generate_executive_pdf

router = APIRouter(
    prefix="/analysis",
    tags=["Reporting"],
)


@router.get(
    "/{analysis_id}/reports/executive",
    response_class=Response,
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Executive financial PDF report",
        }
    },
)
def executive_report(
    analysis_id: str,
    currency: str = Query(
        ...,
        min_length=3,
        max_length=3,
        pattern=r"^[A-Z]{3}$",
    ),
):
    session = get_session(analysis_id)

    available = {
        item.currency
        for item in session["result"].financial.kpis
    }

    if currency not in available:
        raise HTTPException(
            status_code=422,
            detail="Currency not available in this analysis.",
        )

    content = generate_executive_pdf(
        session,
        analysis_id,
        currency,
    )

    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="costleak-executive-{currency}.pdf"'
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
