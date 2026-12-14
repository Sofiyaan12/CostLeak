from fastapi import APIRouter, HTTPException
from costleak.ingestion import warehouse

router=APIRouter(prefix='/warehouse',tags=['Local warehouse'])

@router.get('')
def catalog():
    return warehouse.catalog()

@router.get('/analytics/{key}')
def analytics(key:str,currency:str|None=None,supplier:str|None=None,department:str|None=None,start:str|None=None,end:str|None=None):
    try:
        return warehouse.analytics(key,currency,supplier,department,start,end)
    except (ValueError,FileNotFoundError) as exc:
        raise HTTPException(422,detail='Invalid dataset or filter') from exc

@router.post('/merge')
def merge(keys:list[str]):
    try:
        return {'id':warehouse.merge(keys)}
    except (ValueError,FileNotFoundError) as exc:
        raise HTTPException(422,detail='Invalid snapshot selection') from exc

@router.get('/drift/{left}/{right}')
def drift(left:str,right:str):
    try:
        return warehouse.drift(left,right)
    except (ValueError,FileNotFoundError) as exc:
        raise HTTPException(422,detail='Invalid snapshot selection') from exc

@router.get('/options/{key}')
def options(key: str):
    try:
        return warehouse.filter_options(key)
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
        warehouse.metadata(key)
        return FileResponse(warehouse.location(key)/'data.parquet', filename=f'{key}.parquet')
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(422, detail='Invalid snapshot') from exc
