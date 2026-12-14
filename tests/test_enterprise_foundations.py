import sqlite3
from costleak.enterprise.connectivity import export_sqlite
from costleak.enterprise.statistics import robust_scores

def test_readonly_export(tmp_path):
    db=tmp_path/'source.db'
    with sqlite3.connect(db) as conn:
        conn.execute('create table payments (amount text)')
        conn.execute("insert into payments values ('10.50')")
    out=tmp_path/'out.csv'
    assert export_sqlite(db,'payments',out)==1
    assert out.read_text()=='amount\n10.50\n'

def test_robust_scores():
    result=robust_scores(list(range(30))+[1000])
    assert result['status']=='screened'
    assert result['candidates'][-1]['index']==30
    assert robust_scores([1]*30)['status']=='zero MAD'
