"""Optional single-workspace API access control. Not tenant isolation."""
from contextlib import closing
import os, hmac, sqlite3, base64, binascii
from datetime import datetime, timezone
from pathlib import Path
from fastapi.responses import JSONResponse

def audit(role, method, path, status):
    root=Path(os.environ.get('COSTLEAK_AUDIT_DIR',Path.home()/'.costleak'))
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    with closing(sqlite3.connect(root/'access.sqlite3')) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS access (time TEXT, role TEXT, method TEXT, path TEXT, status INTEGER)')
        db.execute('INSERT INTO access VALUES (?,?,?,?,?)',(datetime.now(timezone.utc).isoformat(),role,method,path,status))

async def guard(request, call_next):
    admin=os.environ.get('COSTLEAK_ADMIN_TOKEN','')
    reader=os.environ.get('COSTLEAK_READER_TOKEN','')
    if not (admin or reader) or not request.url.path.startswith('/api/') or request.url.path=='/api/v1/health':
        return await call_next(request)
    header=request.headers.get('authorization','')
    supplied=header[7:] if header.startswith('Bearer ') else ''
    if header.startswith('Basic '):
        try:
            user, supplied = base64.b64decode(header[6:], validate=True).decode().split(':', 1)
            if user != 'costleak': supplied = ''
        except (ValueError, UnicodeError, binascii.Error):
            supplied = ''
    role='admin' if admin and hmac.compare_digest(supplied.encode(),admin.encode()) else 'reader' if reader and hmac.compare_digest(supplied.encode(),reader.encode()) else 'anonymous'
    if role=='anonymous': response=JSONResponse({'detail':'Authentication required'},401,headers={'WWW-Authenticate':'Basic realm="CostLeak local"'})
    elif role=='reader' and request.method not in ('GET','HEAD'): response=JSONResponse({'detail':'Administrator required'},403)
    elif request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('origin') not in (None, 'http://127.0.0.1:5173', 'http://localhost:5173', 'http://127.0.0.1:8000', 'http://localhost:8000'):
        response=JSONResponse({'detail':'Origin not permitted'},403)
    else: response=await call_next(request)
    audit(role,request.method,request.url.path,response.status_code)
    return response

def encrypt_backup(source, destination, key):
    """Authenticated encryption for small offline backups only (32 MiB cap)."""
    from cryptography.fernet import Fernet
    with open(source,'rb') as f: data=f.read(32*1024*1024+1)
    if len(data)>32*1024*1024: raise ValueError('Backup exceeds 32 MiB limit')
    with open(destination,'xb') as f: f.write(Fernet(key).encrypt(data))
