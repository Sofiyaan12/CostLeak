"""Local canonical Parquet snapshots and exact, currency-separated analytics."""
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from collections import Counter, defaultdict
import polars as pl
from costleak.core.schema import TRANSACTION_SCHEMA
from costleak.enterprise.private_storage import private_directory


def root():
    return Path(os.environ.get('COSTLEAK_WAREHOUSE', Path.home()/'.costleak'/'warehouse'))


def location(key):
    if not re.fullmatch('[0-9a-f]{64}', key):
        raise ValueError('Invalid dataset identifier')
    return root()/key


class SnapshotIntegrityError(RuntimeError):
    """Snapshot files failed the local content check."""


def verified_location(key):
    """Check the immutable local snapshot before any business read."""
    from costleak.enterprise.validation import verify_files

    folder = location(key)
    if not folder.is_dir():
        raise FileNotFoundError("Snapshot not found.")
    try:
        valid = verify_files(folder, key)
    except OSError as exc:
        raise SnapshotIntegrityError(
            "Snapshot integrity check unavailable. Reimport from the original source."
        ) from exc
    if not valid:
        raise SnapshotIntegrityError(
            "Snapshot integrity check failed. Reimport from the original source."
        )
    return folder


def save(frame, metadata):
    base = root()
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=base) as tmp:
        # The rename retains the staged directory's ACL on Windows.
        stage = private_directory(Path(tmp) / 'snapshot')
        if isinstance(frame, pl.LazyFrame):
            frame.sink_parquet(stage/'data.parquet', row_group_size=65536, engine='streaming')
        else:
            frame.write_parquet(stage/'data.parquet')
        payload = json.dumps(metadata, sort_keys=True, ensure_ascii=False)
        digest = sha256(payload.encode())
        with (stage/'data.parquet').open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024), b''):
                digest.update(chunk)
        key = digest.hexdigest()
        (stage/'metadata.json').write_text(payload, encoding='utf-8')
        try:
            stage.rename(location(key))
        except OSError:
            if not (location(key)/'metadata.json').is_file():
                raise
    return key


def metadata(key):
    info = json.loads((location(key)/'metadata.json').read_text(encoding='utf-8'))
    label = location(key)/'display_name.json'
    if label.is_file():
        info['name'] = json.loads(label.read_text(encoding='utf-8'))
    return info


def catalog():
    return [{'id':p.name, **metadata(p.name)} for p in sorted(root().glob('*'))
            if re.fullmatch('[0-9a-f]{64}',p.name) and (p/'metadata.json').is_file()]


def merge(keys):
    if not 2 <= len(keys) <= 20 or len(set(keys)) != len(keys):
        raise ValueError('Choose 2–20 distinct snapshots')
    frames = []
    for key in keys:
        folder = verified_location(key)
        info = metadata(key)
        if info.get('parents'):
            raise ValueError('Merge original snapshots only')
        frames.append(pl.scan_parquet(folder/'data.parquet'))
    combined = pl.concat(frames)
    return save(combined, {'name':'Combined dataset','parents':keys,'rows':combined.select(pl.len()).collect().item()})


def drift(left,right):
    verified_location(left)
    verified_location(right)
    a,b = metadata(left),metadata(right)
    x,y = set(a.get('headers',[])),set(b.get('headers',[]))
    return {'added':sorted(y-x),'removed':sorted(x-y),
            'mapping_changed':sorted(k for k in set(a.get('mapped',{}))|set(b.get('mapped',{})) if a.get('mapped',{}).get(k)!=b.get('mapped',{}).get(k))}


def analytics(key, currency=None, supplier=None, department=None, start=None, end=None):
    from datetime import date
    start_date = date.fromisoformat(start) if start else None
    end_date = date.fromisoformat(end) if end else None
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ValueError('Invalid date range')
    # Python integer cents avoid overflow in aggregate decimal sums.
    totals,counts,months = Counter(),Counter(),defaultdict(Counter)
    import pyarrow.parquet as pq
    undated=Counter()
    excluded=0
    row_count=0
    for batch in pq.ParquetFile(verified_location(key)/'data.parquet').iter_batches(batch_size=8192, columns=['currency','total_amount','payment_date','supplier_name','department']):
        for row in batch.to_pylist():
            cur,amount,day=row['currency'],row['total_amount'],row['payment_date']
            if currency is not None and cur!=currency: continue
            if supplier is not None and row['supplier_name']!=supplier: continue
            if department is not None and row['department']!=department: continue
            if start_date is not None and (day is None or day < start_date): continue
            if end_date is not None and (day is None or day > end_date): continue
            row_count+=1
            if cur is None or amount is None:
                excluded+=1
                continue
            cents=int(amount*100)
            totals[cur]+=cents; counts[cur]+=1
            if not day: undated[cur]+=1
            if day: months[cur][day.isoformat()[:7]]+=cents
    def money(n): return ('-' if n<0 else '')+f'{abs(n)//100}.{abs(n)%100:02}'
    result=[]
    for cur in sorted(totals):
        periods=months[cur]
        comparisons=[]
        for month,n in sorted(periods.items()):
            y,m=map(int,month.split('-'))
            prior=f'{y-1 if m==1 else y:04d}-{12 if m==1 else m-1:02d}'
            year=f'{y-1:04d}-{m:02d}'
            comparisons.append({'month':month,'net':money(n),'mom_delta':money(n-periods[prior]) if prior in periods else None,'yoy_delta':money(n-periods[year]) if year in periods else None})
        result.append({'currency':cur,'net':money(totals[cur]),'rows':counts[cur],'undated':undated[cur],'months':comparisons})
    return {'rows':row_count,'excluded':excluded,'totals':result}


def filter_options(key):
    scan = pl.scan_parquet(verified_location(key)/'data.parquet')
    return {field: scan.select(pl.col(field).drop_nulls().unique().sort().head(1000)).collect().to_series().to_list()
            for field in ('currency','supplier_name','department')}


def rename(key, name):
    name = name.strip()
    if not name or len(name) > 200:
        raise ValueError('Name must contain 1–200 characters')
    metadata(key)
    # Display name is separate from immutable snapshot identity.
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=location(key), delete=False) as f:
        json.dump(name, f)
        temp = f.name
    os.replace(temp, location(key)/'display_name.json')


def delete(key):
    import shutil
    metadata(key)
    if any(key in item.get('parents', []) for item in catalog()):
        raise ValueError('Delete dependent merged snapshots first')
    shutil.rmtree(location(key))
