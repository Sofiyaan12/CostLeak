"""Defensive fault-injection tests. No corrupting or bypassing a snapshot."""
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from costleak.api.main import app
from costleak.enterprise import validation
from costleak.ingestion import warehouse
from costleak.ingestion.loader import DataLoader

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def pair(monkeypatch, tmp_path):
    monkeypatch.setenv('COSTLEAK_WAREHOUSE', str(tmp_path))
    table = DataLoader().load(ROOT / 'data/synthetic/integrated_transactions.csv')
    one = warehouse.save(table.head(3), {'name': 'One', 'rows': 3})
    two = warehouse.save(table.slice(3, 3), {'name': 'Two', 'rows': 3})
    return one, two


@pytest.mark.parametrize('route,method', [
    ('analytics/{one}', 'GET'), ('options/{one}', 'GET'),
    ('drift/{one}/{two}', 'GET'), ('export/{one}', 'GET'),
    ('analyze/{one}', 'POST'), ('review/{one}', 'GET'),
    ('validation/{one}', 'GET'), ('intelligence/{one}', 'GET'),
    ('merge', 'POST'),
])
def test_failed_integrity_signal_rejects_business_reads(pair, monkeypatch, route, method):
    one, two = pair
    real = validation.verify_files
    # Simulate an integrity service reporting failure on the first object;
    # the healthy control and all bytes of both synthetic snapshots stay intact.
    monkeypatch.setattr(validation, 'verify_files', lambda folder, key: False if key==one else real(folder,key))
    kwargs = {'json':[one,two]} if route == 'merge' else {}
    with TestClient(app) as client:
        r = client.request(method, '/api/v1/warehouse/'+route.format(one=one,two=two), **kwargs)
        assert r.status_code == 409, r.text
        assert 'Snapshot integrity check failed' in r.json()['detail']
        healthy = client.get('/api/v1/warehouse/analytics/'+two)
        assert healthy.status_code == 200 and healthy.json()['rows'] == 3
        assert len(client.get('/api/v1/warehouse').json()) == 2


def test_verified_snapshot_survives_rename_and_valid_operations(pair):
    one,two=pair
    with TestClient(app) as client:
        assert client.post('/api/v1/warehouse/rename/'+one,params={'name':'Renamed'}).status_code == 200
        assert client.get('/api/v1/warehouse/validation/'+one).json()['integrity'] is True
        exported=client.get('/api/v1/warehouse/export/'+one)
        assert exported.status_code == 200 and exported.content[:4] == b'PAR1'
        merged=client.post('/api/v1/warehouse/merge',json=[one,two])
        assert merged.status_code == 200
        assert client.get('/api/v1/warehouse/analytics/'+merged.json()['id']).json()['rows'] == 6


def test_unknown_snapshot_keeps_422(pair):
    with TestClient(app) as client:
        assert client.get('/api/v1/warehouse/analytics/' + '0'*64).status_code == 422
