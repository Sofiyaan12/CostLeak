from decimal import Decimal
import io
import csv
from fastapi.testclient import TestClient
from costleak.api.main import app

def test_financial_api_for_price_exactly_at_twenty_percent():
    out=io.StringIO(newline='')
    w=csv.writer(out)
    w.writerow('transaction_id,invoice_id,payment_date,supplier_id,supplier_name,product_id,product_name,category,quantity,unit_price,total_amount,currency,department,payment_method,payment_status'.split(','))
    median=Decimal('100000000000000000.05')
    price=Decimal('120000000000000000.06')
    assert price == median*Decimal('1.20')
    for i in range(30):
        paid = str(median if i<29 else price)
        w.writerow([f'T{i}',f'I{i}','2025-02-01',f'S{i%3}',f'Supplier {i%3}','P1','Box','Hardware',1,paid,paid,'USD','Ops','Card','Paid'])
    response=TestClient(app,raise_server_exceptions=False).post(
        '/api/v1/analysis/upload',files={'file':('synthetic.csv',out.getvalue(),'text/csv')})
    assert response.status_code == 200, response.text
    body=response.json()
    usd=next(x for x in body['financial_kpis'] if x['currency']=='USD')
    assert body['findings'] == 0
    assert (usd['raw_exposure'], usd['reconciled_exposure']) == ('0.00','0.00')
