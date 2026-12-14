import polars as pl
from costleak.ingestion.canonical import normalize
from costleak.ingestion import warehouse


def test_snapshot_merge_and_analytics(tmp_path,monkeypatch):
    monkeypatch.setenv('COSTLEAK_WAREHOUSE',str(tmp_path))
    frame,_=normalize(pl.DataFrame({'a':['10.50','20.00'],'c':['EUR','USD'],'d':['2026-01-01','2026-02-01']}),{'total_amount':'a','currency':'c','payment_date':'d'})
    a=warehouse.save(frame,{'name':'a','headers':['a','c','d']})
    b=warehouse.save(frame,{'name':'b','headers':['a','c','d','extra']})
    assert len(warehouse.catalog())==2
    assert warehouse.analytics(a,currency='EUR')['totals'][0]['net']=='10.50'
    assert warehouse.drift(a,b)['added']==['extra']
    merged=warehouse.merge([a,b])
    assert warehouse.analytics(merged,currency='EUR')['totals'][0]['net']=='21.00'


def test_snapshot_management(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setenv('COSTLEAK_WAREHOUSE', str(tmp_path))
    frame,_ = normalize(pl.DataFrame({'a':['10.50'],'c':['EUR']}), {'total_amount':'a','currency':'c'})
    a = warehouse.save(frame, {'name':'a'})
    b = warehouse.save(frame, {'name':'b'})
    warehouse.rename(a, 'Renamed')
    assert warehouse.metadata(a)['name'] == 'Renamed'
    assert warehouse.filter_options(a)['currency'] == ['EUR']
    merged = warehouse.merge([a,b])
    with pytest.raises(ValueError):
        warehouse.delete(a)
    warehouse.delete(merged)
    warehouse.delete(a)
    assert [s['id'] for s in warehouse.catalog()] == [b]


def test_partial_snapshot_full_analysis_rejected(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from costleak.api.main import app
    monkeypatch.setenv('COSTLEAK_WAREHOUSE', str(tmp_path))
    frame, _ = normalize(pl.DataFrame({'a':['10.50'],'c':['EUR']}), {'total_amount':'a','currency':'c'})
    key = warehouse.save(frame, {'name':'partial','rows':1})
    with TestClient(app) as client:
        assert client.post('/api/v1/warehouse/analyze/'+key).status_code == 422
        assert client.get('/api/v1/warehouse/analytics/'+key).json()['totals'][0]['net'] == '10.50'


def test_adaptive_warehouse_review(tmp_path, monkeypatch):
    from costleak.enterprise.universal import review
    monkeypatch.setenv('COSTLEAK_WAREHOUSE',str(tmp_path))
    frame,_=normalize(pl.DataFrame({'a':['10.50'],'c':['EUR']}),{'total_amount':'a','currency':'c'})
    a=warehouse.save(frame,{'name':'partial','rows':1})
    b=warehouse.save(frame,{'name':'other','rows':1})
    result=review(warehouse.merge([a,b]))['report']
    assert result['rows']==2
    assert result['insights']['totals'][0]['net']=='21.00'
    assert 'supplier_id' in result['canonical']['missing']
