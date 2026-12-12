import pytest

from fastapi.testclient import TestClient

from costleak.api.main import app
from costleak.api.services.sessions import sessions
from costleak.reporting.executive import (
    generate_executive_pdf,
    money,
    percentage,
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
    assert response.status_code == 200
    return response.json()


@pytest.fixture(scope="module")
def report(client, demo):
    return client.get(
        f"{BASE}/{demo['analysis_id']}/reports/executive",
        params={"currency": "INR"},
    )


def test_pdf_status(report):
    assert report.status_code == 200


def test_pdf_content_type(report):
    assert report.headers["content-type"] == "application/pdf"


def test_pdf_signature(report):
    assert report.content.startswith(b"%PDF-")
    assert report.content.rstrip().endswith(b"%%EOF")


def test_pdf_not_empty(report):
    assert len(report.content) > 1000


def test_pdf_filename(report):
    assert (
        'filename="costleak-executive-INR.pdf"'
        in report.headers["content-disposition"]
    )


def test_pdf_cache_control(report):
    assert report.headers["cache-control"] == "no-store"


def test_unknown_analysis(client):
    response = client.get(
        f"{BASE}/unknown/reports/executive",
        params={"currency": "INR"},
    )

    assert response.status_code == 404


def test_unavailable_currency(client, demo):
    response = client.get(
        f"{BASE}/{demo['analysis_id']}/reports/executive",
        params={"currency": "USD"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize("currency", [
    "inr",
    "IN",
    "INRR",
    "123",
    "",
])
def test_invalid_currency(client, demo, currency):
    response = client.get(
        f"{BASE}/{demo['analysis_id']}/reports/executive",
        params={"currency": currency},
    )

    assert response.status_code == 422


def test_missing_currency(client, demo):
    response = client.get(
        f"{BASE}/{demo['analysis_id']}/reports/executive"
    )

    assert response.status_code == 422


def test_direct_generation(demo):
    session = sessions.get(demo["analysis_id"])

    content = generate_executive_pdf(
        session,
        demo["analysis_id"],
        "INR",
    )

    assert isinstance(content, bytes)
    assert content.startswith(b"%PDF-")


def test_direct_invalid_currency(demo):
    session = sessions.get(demo["analysis_id"])

    with pytest.raises(ValueError):
        generate_executive_pdf(
            session,
            demo["analysis_id"],
            "USD",
        )


def test_money_precision():
    assert money("70449948.31", "INR") == "INR 70,449,948.31"


def test_missing_money():
    assert money(None, "INR") == "Unavailable"


def test_percentage():
    assert percentage("15.64") == "15.64%"


def test_missing_percentage():
    assert percentage(None) == "Unavailable"
