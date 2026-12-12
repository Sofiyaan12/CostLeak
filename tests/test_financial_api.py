from pathlib import Path
from decimal import Decimal

import pytest

from fastapi.testclient import TestClient

from costleak.api.main import app
from costleak.api.services.sessions import (
    sessions,
    AnalysisSessionStore,
)

from costleak.api.routes.analysis import analysis_lock


ROOT = Path(__file__).resolve().parents[1]

DATASET = (
    ROOT / "data" / "synthetic"
    / "integrated_transactions.csv"
)

BASE = "/api/v1/analysis"


@pytest.fixture(scope="module")
def client():

    sessions.clear()

    with TestClient(app) as test_client:
        yield test_client

    sessions.clear()


@pytest.fixture(scope="module")
def demo(client):

    response = client.post(f"{BASE}/demo")

    assert response.status_code == 200, response.text

    return response.json()


def test_demo_transactions(demo):
    assert demo["transactions"] == 10700


def test_demo_findings(demo):
    assert demo["findings"] == 310


def test_demo_cases(demo):
    assert demo["investigation_cases"] == 290


def test_demo_evidence(demo):
    assert demo["evidence_records"] == 310
    assert demo["evidence_verified"] is True


def test_demo_identity(demo):
    assert demo["is_demo"] is True
    assert demo["analysis_id"]


def test_financial_precision(demo):

    kpi = demo["financial_kpis"][0]

    assert kpi["currency"] == "INR"

    assert isinstance(kpi["total_paid_spend"], str)

    assert Decimal(kpi["total_paid_spend"]) == Decimal(
        "450315777.26"
    )

    assert Decimal(kpi["reconciled_exposure"]) == Decimal(
        "70449948.31"
    )


@pytest.mark.parametrize(
    "endpoint",
    [
        "overview",
        "findings",
        "suppliers",
        "departments",
        "categories",
        "cases",
        "evidence",
    ],
)
def test_analysis_endpoints(client, demo, endpoint):

    analysis_id = demo["analysis_id"]

    response = client.get(
        f"{BASE}/{analysis_id}/{endpoint}"
    )

    assert response.status_code == 200


def test_findings_pagination(client, demo):

    analysis_id = demo["analysis_id"]

    response = client.get(
        f"{BASE}/{analysis_id}/findings",
        params={"offset": 0, "limit": 10},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 310
    assert len(data["items"]) == 10


def test_pagination_offset(client, demo):

    analysis_id = demo["analysis_id"]

    first = client.get(
        f"{BASE}/{analysis_id}/findings?limit=10"
    ).json()

    second = client.get(
        f"{BASE}/{analysis_id}/findings?offset=10&limit=10"
    ).json()

    assert first["items"] != second["items"]


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=201",
        "offset=-1",
    ],
)
def test_invalid_pagination(client, demo, query):

    analysis_id = demo["analysis_id"]

    response = client.get(
        f"{BASE}/{analysis_id}/findings?{query}"
    )

    assert response.status_code == 422


def test_unknown_session(client):

    response = client.get(
        f"{BASE}/unknown/overview"
    )

    assert response.status_code == 404


def test_upload_valid_csv(client, demo):

    with DATASET.open("rb") as file:

        response = client.post(
            f"{BASE}/upload",
            files={
                "file": (
                    DATASET.name,
                    file,
                    "text/csv",
                )
            },
        )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["is_demo"] is False
    assert data["transactions"] == 10700
    assert data["findings"] == 310
    assert data["investigation_cases"] == 290
    assert data["evidence_verified"] is True

    assert (
        data["financial_kpis"]
        == demo["financial_kpis"]
    )


def test_upload_empty_file(client):

    response = client.post(
        f"{BASE}/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )

    assert response.status_code == 400


def test_upload_unsupported_format(client):

    response = client.post(
        f"{BASE}/upload",
        files={
            "file": ("sample.txt", b"sample", "text/plain")
        },
    )

    assert response.status_code == 415


def test_upload_invalid_schema(client):

    response = client.post(
        f"{BASE}/upload",
        files={
            "file": (
                "invalid.csv",
                b"name,age\nExample,25\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 422


def test_upload_missing_file(client):

    response = client.post(f"{BASE}/upload")

    assert response.status_code == 422


def test_upload_size_limit(client, monkeypatch):

    monkeypatch.setattr(
        "costleak.dashboard.services.uploads.MAX_UPLOAD_BYTES",
        10,
    )

    response = client.post(
        f"{BASE}/upload",
        files={
            "file": (
                "large.csv",
                b"x" * 11,
                "text/csv",
            )
        },
    )

    assert response.status_code == 413


def test_concurrent_analysis_rejected(client):

    assert analysis_lock.acquire(blocking=False)

    try:

        response = client.post(f"{BASE}/demo")

        assert response.status_code == 409

    finally:

        analysis_lock.release()


def test_session_eviction():

    store = AnalysisSessionStore(max_sessions=2)

    first = store.add("first", "first.csv", False)
    second = store.add("second", "second.csv", False)

    store.get(first)

    third = store.add("third", "third.csv", False)

    with pytest.raises(KeyError):
        store.get(second)

    assert store.get(first)["result"] == "first"
    assert store.get(third)["result"] == "third"


def test_session_clear():

    store = AnalysisSessionStore(max_sessions=2)

    analysis_id = store.add(
        "result", "sample.csv", False
    )

    store.clear()

    with pytest.raises(KeyError):
        store.get(analysis_id)
