"""Run with CostLeak's Python from any directory. No remote access."""
from pathlib import Path
import sys, hashlib, csv, tempfile
HERE=Path(__file__).resolve().parent
SHA='d8e515b0fdf46d247c358241484deb09341439462fe92a7c3feaeb7fa11158f3'
EXPECTED=[374207,120120,780,938,18271,1990,2537]
def analyze(path):
    import duckdb
    with duckdb.connect(config={'threads':2,'memory_limit':'512MB'}) as db:
        db.read_csv(str(path),header=True,all_varchar=True).create_view('source_rows')
        db.execute((HERE/'review.sql').read_text())
        dated=db.sql('select sum(copies) from variants').fetchall()[0][0]
        years=db.sql('''select count(*) from source_rows where coalesce(trim("VOUCHER NUMBER"),'')='' and regexp_full_match(trim("CHECK DATE"),'[0-9]{4}')''').fetchall()[0][0]
        counts=dict(db.sql('select pattern,count(*) from review group by pattern').fetchall())
        groups,extra=db.sql('select sum(repeated_groups),sum(extra) from review').fetchall()[0]
        return [dated,years,*[counts.get(k,0) for k in ['identical_only','mixed','different_only']],groups,extra]
def test():
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'fixture.csv'
        with path.open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['VOUCHER NUMBER','AMOUNT','CHECK DATE','DEPARTMENT NAME','CONTRACT NUMBER','VENDOR NAME'])
            for v,a in [('A',1),('A',1),('B',2),('B',2),('B',3),('C',4),('C',5),('D',6),('',7)]:
                w.writerow([v,a,'01/02/2025' if v else '2020','Finance','DV','Synthetic'])
        assert analyze(path)==[8,1,1,1,1,2,2]
if __name__=='__main__':
    test()
    print('Synthetic SQL fixture passed.')
    if '--test' in sys.argv:sys.exit()
    path=Path(sys.argv[1]).expanduser() if len(sys.argv)>1 else Path.home()/'Projects/CostLeak/data/raw/chicago/Payments_20261212.csv'
    if not path.is_file():sys.exit('Pass the path to the original Payments_20261212.csv as the first argument.')
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:sys.exit('Different snapshot. No historical results overwritten.')
    result=analyze(path)
    if result!=EXPECTED:sys.exit(f'Check failed. Observed {result}, expected {EXPECTED}')
    print('Verified original SHA-256 and all seven historical counts.',result)
