import csv
import hashlib
import pytest
from costleak.analytics.chicago_snapshot import inspect


def fixture(tmp_path):
    p=tmp_path/'sample.csv'
    with p.open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['VOUCHER NUMBER','AMOUNT','CHECK DATE','DEPARTMENT NAME','CONTRACT NUMBER','VENDOR NAME'])
        for v,a in [('A','$1,000.00')]*3+[('B','0')]*2+[('B','1'),('C','2'),('C','3'),('','9')]:
            w.writerow([v,a,'03/22/2023' if v else '2020','','DV','test'])
    return p,hashlib.sha256(p.read_bytes()).hexdigest()


def test_classification(tmp_path):
    counts,rows=inspect(*fixture(tmp_path))
    assert counts['mixed_zero_groups']==1 and counts['different_only_vouchers']==1
    assert counts['year_rows_excluded']==1 and counts['identical_only_extra_rows']==2
    assert len(rows)==2 and rows[0][5]=='1 2 3' and rows[1][5]=='4 5'


def test_changed_snapshot(tmp_path):
    p,digest=fixture(tmp_path)
    p.write_bytes(p.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='differs'):
        inspect(p,digest)
