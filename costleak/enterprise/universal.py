"""Bounded adaptive review; strict analysis remains the existing engine."""
from costleak.ingestion import warehouse
from costleak.ingestion.adaptive import profile
from costleak.ingestion.insights import summarize
from costleak.core.schema import REQUIRED_COLUMNS
import polars as pl

MAX_REVIEW_ROWS = 100_000

def review(key):
    folder = warehouse.verified_location(key)
    info = warehouse.metadata(key)
    scan = pl.scan_parquet(folder/'data.parquet')
    rows = scan.select(pl.len()).collect().item()
    if rows > MAX_REVIEW_ROWS:
        raise ValueError('Adaptive review limit is 100,000 rows; use warehouse aggregate analytics for larger snapshots.')
    frame = scan.collect()
    nulls = {k:frame[k].null_count() for k in REQUIRED_COLUMNS}
    mapping = {k:k for k in REQUIRED_COLUMNS if nulls[k] < rows}
    fields = {a:mapping.get(b,'') for a,b in [('amount','total_amount'),('currency','currency'),('vendor','supplier_name'),('reference','invoice_id')]}
    # Include undated amounts in mixed datasets; dated trends are supplied separately.
    fields['date'] = mapping.get('payment_date','') if nulls['payment_date']==0 else ''
    report = profile(frame.columns,frame.iter_rows(),fields['reference'] or None,fields['date'] or None)
    report['insights'] = summarize(frame,fields,'','auto',mapping,REQUIRED_COLUMNS,False)
    report['canonical'] = {'rows':rows,'mapped':mapping,'missing':[k for k in REQUIRED_COLUMNS if k not in mapping],'invalid':{},'nulls':nulls}
    report['warehouse_id'] = key
    return {'name':info['name'],'report':report}
