"""Local read-only SQLite extraction; ERP exports use the existing import wizard."""
import csv, sqlite3, re
from pathlib import Path

def export_sqlite(database, table, destination, max_rows=100_000):
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',table): raise ValueError('Invalid table identifier')
    if not 1<=max_rows<=1_000_000: raise ValueError('Invalid row limit')
    path=Path(destination)
    created=False
    try:
        with sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True) as db:
            db.execute('PRAGMA query_only=ON')
            cursor=db.execute(f'SELECT * FROM "{table}" LIMIT ?', (max_rows+1,))
            with path.open('x',newline='',encoding='utf-8') as f:
                created=True
                writer=csv.writer(f); writer.writerow([c[0] for c in cursor.description]); count=0
                while batch:=cursor.fetchmany(1000):
                    count+=len(batch)
                    if count>max_rows: raise ValueError('Row limit exceeded; extract a smaller source view')
                    writer.writerows(batch)
        return count
    except Exception:
        if created: path.unlink(missing_ok=True)
        raise
