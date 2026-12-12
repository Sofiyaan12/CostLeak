import pytest
from fastapi.testclient import TestClient
from costleak.api.main import app
from costleak.api.services.sessions import sessions


def test_inventory_and_persistent_pdf(tmp_path, monkeypatch):
    monkeypatch.setenv("COSTLEAK_WORKFLOW_DIR", str(tmp_path))
    sessions.clear()
    try:
        with TestClient(app) as client:
            response = client.post("/api/v1/analysis/demo")
            assert response.status_code == 200
            url = "/api/v1/analysis/" + response.json()["analysis_id"]
            inventory = client.get(url + "/recurring-inventory")
            assert inventory.status_code == 200
            assert len(inventory.json()["items"]) == 50
            cases = client.get(url + "/workflow/cases").json()["items"]
            case = next(item for item in cases if item["case_type"] == "historical")
            response = client.post(url + "/workflow/cases/" + case["case_id"] + "/review", json={"action":"start","reviewer":"Test","reason":"Simulation"}, headers={"Origin":"http://localhost:5173"})
            assert response.status_code == 200
            pdf = client.get(url + "/reports/executive?currency=INR")
            assert pdf.status_code == 200
            assert pdf.content.startswith(b"%PDF")
    finally:
        sessions.clear()
