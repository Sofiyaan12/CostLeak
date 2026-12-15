from fastapi import APIRouter, HTTPException
from costleak.ingestion import warehouse

router=APIRouter(prefix='/warehouse',tags=['Local warehouse'])


def integrity_conflict(error):
    return HTTPException(409, detail=str(error))

@router.get('')
def catalog():
    return warehouse.catalog()

@router.get('/analytics/{key}')
def analytics(key:str,currency:str|None=None,supplier:str|None=None,department:str|None=None,start:str|None=None,end:str|None=None):
    try:
        return warehouse.analytics(key,currency,supplier,department,start,end)
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError,FileNotFoundError) as exc:
        raise HTTPException(422,detail='Invalid dataset or filter') from exc

@router.post('/merge')
def merge(keys:list[str]):
    try:
        return {'id':warehouse.merge(keys)}
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError,FileNotFoundError) as exc:
        raise HTTPException(422,detail='Invalid snapshot selection') from exc

@router.get('/drift/{left}/{right}')
def drift(left:str,right:str):
    try:
        return warehouse.drift(left,right)
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError,FileNotFoundError) as exc:
        raise HTTPException(422,detail='Invalid snapshot selection') from exc

@router.get('/options/{key}')
def options(key: str):
    try:
        return warehouse.filter_options(key)
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(422, detail='Invalid snapshot') from exc

@router.post('/rename/{key}')
def rename(key: str, name: str):
    try:
        warehouse.rename(key, name)
        return {'id': key}
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(422, detail=str(exc)) from exc

@router.post('/delete/{key}')
def delete(key: str):
    try:
        warehouse.delete(key)
        return {'id': key}
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(422, detail=str(exc)) from exc

@router.get('/export/{key}')
def export(key: str):
    from fastapi.responses import FileResponse
    try:
        return FileResponse(warehouse.verified_location(key)/'data.parquet', filename=f'{key}.parquet')
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(422, detail='Invalid snapshot') from exc

@router.post('/analyze/{key}')
def analyze_snapshot(key: str):
    import polars as pl
    from costleak.api.routes.analysis import analysis_lock, build_overview, sessions
    from costleak.dashboard.services.analysis import DashboardAnalysisService
    from costleak.ingestion.validator import DataValidator
    if not analysis_lock.acquire(blocking=False):
        raise HTTPException(409, detail='Another analysis is running.')
    try:
        folder = warehouse.verified_location(key)
        info = warehouse.metadata(key)
        if pl.scan_parquet(folder/'data.parquet').select(pl.len()).collect().item() > 2_000_000:
            raise HTTPException(422, detail='Full detection requires a snapshot within the 2,000,000 row interactive limit. Use aggregate analytics for larger snapshots.')
        frame = pl.read_parquet(folder/'data.parquet')
        validation = DataValidator().validate(frame)
        if not validation.is_valid:
            raise HTTPException(422, detail='Full detection requires valid complete transactions. Use Warehouse analytics for partial snapshots. ' + ' '.join(f'{i.description} ({i.affected_rows} rows).' for i in validation.issues))
        result = DashboardAnalysisService().analyze_frame(frame, 'warehouse-'+key)
        sid = sessions.add(result=result, dataset_name=info['name'], is_demo=False)
        return build_overview(sid, sessions.get(sid))
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(422, detail='Snapshot unavailable or invalid for full detection.') from exc
    finally:
        analysis_lock.release()

@router.get('/review/{key}')
def adaptive_review(key: str):
    from costleak.enterprise.universal import review
    try:
        return review(key)
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(422, detail=str(exc)) from exc

@router.get('/validation/{key}')
def validate_snapshot(key: str):
    from costleak.enterprise.validation import screen_rows
    import pyarrow.parquet as pq
    try:
        folder = warehouse.verified_location(key)
        info = warehouse.metadata(key)
        source = pq.ParquetFile(folder / 'data.parquet')
        rows = source.metadata.num_rows
        def records():
            for batch in source.iter_batches(batch_size=8192, columns=['currency', 'total_amount']):
                yield from batch.to_pylist()
        return {'integrity': True, 'rows': rows, 'row_count_matches': rows == info['rows'], 'screening': screen_rows(records())}
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError, FileNotFoundError, OSError) as exc:
        raise HTTPException(422, detail='Snapshot validation unavailable') from exc

@router.get('/intelligence/{key}')
def intelligence_snapshot(key: str):
    from costleak.enterprise.rc_intelligence import intelligence
    import pyarrow.parquet as pq
    try:
        analytics = warehouse.analytics(key)
        source = pq.ParquetFile(warehouse.location(key)/'data.parquet')
        def records():
            for batch in source.iter_batches(batch_size=8192, columns=['currency', 'total_amount']):
                yield from batch.to_pylist()
        return intelligence(records(), analytics['totals'])
    except warehouse.SnapshotIntegrityError as exc:
        raise integrity_conflict(exc) from exc
    except (ValueError, FileNotFoundError, OSError) as exc:
        raise HTTPException(422, detail='Intelligence unavailable') from exc
