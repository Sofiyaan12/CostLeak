from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from costleak.api.main import app
from costleak.api.services.sessions import sessions


BASE = "/api/v1/analysis"

HEADERS = {
    "Origin": "http://localhost:5173",
}


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "COSTLEAK_WORKFLOW_DIR",
        str(tmp_path),
    )

    sessions.clear()

    with TestClient(app) as client:
        response = client.post(f"{BASE}/demo")
        assert response.status_code == 200

        analysis_id = response.json()["analysis_id"]
        url = f"{BASE}/{analysis_id}/workflow"

        response = client.get(f"{url}/cases")
        assert response.status_code == 200

        cases = response.json()["items"]

        yield client, url, cases

    sessions.clear()


def historical_case(cases):
    return next(
        case for case in cases
        if case["case_type"] == "historical"
        and Decimal(case["estimated_exposure"]) >= Decimal("100")
    )


def review(client, url, case_id, action, amount=None):
    body = {
        "action": action,
        "reviewer": "Test Analyst",
        "reason": "Synthetic verification",
    }

    if amount is not None:
        body["confirmed_amount"] = amount

    return client.post(
        f"{url}/cases/{case_id}/review",
        json=body,
        headers=HEADERS,
    )


def recover(client, url, case_id, amount, reference):
    return client.post(
        f"{url}/cases/{case_id}/recovery",
        json={
            "amount": amount,
            "recovery_reference": reference,
            "reviewer": "Test Analyst",
            "reason": "Simulated recovery",
        },
        headers=HEADERS,
    )


def test_case_import(workspace):
    client, url, cases = workspace

    assert len(cases) == 290
    assert all(case["status"] == "pending" for case in cases)

    response = client.get(f"{url}/cases")

    assert response.json()["total"] == 290


def test_complete_workflow(workspace):
    client, url, cases = workspace

    case_id = historical_case(cases)["case_id"]

    response = review(client, url, case_id, "start")
    assert response.status_code == 200
    assert response.json()["status"] == "under_review"

    response = review(client, url, case_id, "confirm", "100.00")
    assert response.status_code == 200

    response = recover(client, url, case_id, "40.00", "REF-001")
    assert response.status_code == 200
    assert response.json()["outstanding_amount"] == "60.00"

    response = recover(client, url, case_id, "60.00", "REF-002")
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"
    assert response.json()["recovered_amount"] == "100.00"

    response = client.get(f"{url}/audit")
    assert response.status_code == 200
    assert response.json()["verified"] is True
    assert response.json()["total"] == 5

    response = client.get(f"{url}/cases/{case_id}/history")
    assert len(response.json()["recoveries"]) == 2


def test_invalid_transition(workspace):
    client, url, cases = workspace
    case_id = historical_case(cases)["case_id"]

    response = review(client, url, case_id, "confirm", "100.00")

    assert response.status_code == 422


def test_duplicate_recovery(workspace):
    client, url, cases = workspace
    case_id = historical_case(cases)["case_id"]

    assert review(client, url, case_id, "start").status_code == 200
    assert review(
        client, url, case_id, "confirm", "100.00"
    ).status_code == 200

    assert recover(
        client, url, case_id, "20.00", "REF-001"
    ).status_code == 200

    assert recover(
        client, url, case_id, "20.00", "REF-001"
    ).status_code == 422


def test_excess_recovery(workspace):
    client, url, cases = workspace
    case_id = historical_case(cases)["case_id"]

    assert review(client, url, case_id, "start").status_code == 200
    assert review(
        client, url, case_id, "confirm", "100.00"
    ).status_code == 200

    assert recover(
        client, url, case_id, "101.00", "REF-001"
    ).status_code == 422


def test_unknown_case(workspace):
    client, url, _ = workspace

    assert review(
        client, url, "unknown", "start"
    ).status_code == 404


def test_unapproved_origin(workspace):
    client, url, cases = workspace
    case_id = historical_case(cases)["case_id"]

    response = client.post(
        f"{url}/cases/{case_id}/review",
        json={
            "action": "start",
            "reviewer": "Analyst",
            "reason": "Test",
        },
        headers={"Origin": "https://unapproved.example"},
    )

    assert response.status_code == 403


def test_persistence_after_session_reset(workspace):
    client, url, cases = workspace
    case_id = historical_case(cases)["case_id"]

    assert review(client, url, case_id, "start").status_code == 200

    sessions.clear()

    response = client.post(f"{BASE}/demo")
    assert response.status_code == 200

    new_id = response.json()["analysis_id"]

    response = client.get(f"{BASE}/{new_id}/workflow/cases")

    stored = next(
        case for case in response.json()["items"]
        if case["case_id"] == case_id
    )

    assert stored["status"] == "under_review"
