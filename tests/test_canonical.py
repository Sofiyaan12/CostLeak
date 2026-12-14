import polars as pl
from decimal import Decimal
from costleak.ingestion.canonical import normalize
from costleak.core.schema import TRANSACTION_SCHEMA


def test_partial_projection():
    frame = pl.DataFrame({'Paid':['€12.50','bad'],'Date':['2026-01-01','01/02/2026'],'Code':['EUR','EUR']})
    result, report = normalize(frame,{'total_amount':'Paid','payment_date':'Date','currency':'Code'})
    assert result.schema == TRANSACTION_SCHEMA
    assert result['total_amount'].to_list() == [Decimal('12.50'),None]
    assert report['invalid']['payment_date'] == 1
    assert report['invalid']['total_amount'] == 1
    assert result['supplier_id'].null_count() == 2
