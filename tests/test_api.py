from costleak.version import VERSION
import pytest

from fastapi.testclient import TestClient

from costleak.api.main import app


@pytest.fixture
def client():

    with TestClient(app) as test_client:
        yield test_client


def test_root_status(client):

    response = client.get("/")

    assert response.status_code == 200


def test_root_identity(client):

    data = client.get("/").json()

    assert data["application"] == "CostLeak"
    assert data["version"] == VERSION


def test_health_status(client):

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_identity(client):

    data = client.get("/api/v1/health").json()

    assert data["application"] == "CostLeak"
    assert data["api_version"] == "v1"


def test_local_execution_mode(client):

    data = client.get("/api/v1/health").json()

    assert data["execution_mode"] == "local"


def test_dependency_information(client):

    data = client.get("/api/v1/health").json()

    expected = {
        "fastapi",
        "polars",
        "duckdb",
        "pydantic",
    }

    assert set(data["dependencies"]) == expected

    assert all(data["dependencies"].values())


def test_python_version(client):

    data = client.get("/api/v1/health").json()

    assert data["python_version"]


def test_openapi_schema(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    assert "/api/v1/health" in response.json()["paths"]


def test_documentation(client):

    assert client.get("/docs").status_code == 200


def test_unknown_endpoint(client):

    response = client.get("/api/v1/nonexistent")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
)
def test_allowed_frontend_origin(client, origin):

    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200

    assert (
        response.headers["access-control-allow-origin"]
        == origin
    )


def test_untrusted_origin(client):

    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert "access-control-allow-origin" not in response.headers


def test_unsupported_method(client):

    response = client.post("/api/v1/health")

    assert response.status_code == 405
