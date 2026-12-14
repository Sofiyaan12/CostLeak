from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from costleak.api.main import app
from costleak.ingestion import warehouse
from costleak.ingestion.loader import DataLoader
from costleak.ingestion.validator import DataValidator

HEADER='transaction_id,invoice_id,payment_date,supplier_id,supplier_name,product_id,product_name,category,quantity,unit_price,total_amount,currency,department,payment_method,payment_status\n'
def fixture(path,qty,unit,total):
    path.write_text(HEADER+f'T1,I1,2025-01-01,S1,Supplier,P1,Box,Hardware,{qty},{unit},{total},USD,Ops,Card,Paid\n')
    return DataLoader().load(path)

def test_valid_columns_with_impossible_product_return_data_quality_error(tmp_path, monkeypatch):
    df=fixture(tmp_path/'CL-QA-005-synthetic.csv', 9223372036854775807, '999999999999999999.99', '999999999999999999.99')
    monkeypatch.setenv('COSTLEAK_WAREHOUSE',str(tmp_path/'warehouse'))
    key=warehouse.save(df,{'name':'overflow input','rows':1})
    r=TestClient(app,raise_server_exceptions=False).post('/api/v1/warehouse/analyze/'+key)
    assert r.status_code==422,r.text
    assert 'Incorrect amount calculation' in r.json()['detail']
    assert 'DQ-006' in [x.rule_id for x in DataValidator().validate(df).issues]

@pytest.mark.parametrize('q,u,t,valid',[(1,'0.00','0.00',True),(1,'0.01','0.00',True),
 (1,'0.02','0.00',False),(1,'0.00','0.01',True),
 (9223372036854775807,'0.01','92233720368547758.07',True),
 (2,'500000000000000000.00','999999999999999999.99',True)])
def test_data_quality_amount_difference_cutoff(tmp_path,q,u,t,valid):
    assert DataValidator().validate(fixture(tmp_path/'row.csv',q,u,t)).is_valid==valid
