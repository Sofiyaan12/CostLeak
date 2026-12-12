"""Local repeat-pattern review. No changes to source data or application."""
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime
from decimal import Decimal
import csv, json, hashlib, re

SHA = 'd8e515b0fdf46d247c358241484deb09341439462fe92a7c3feaeb7fa11158f3'
def inspect(path, expected):
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=expected:
            raise ValueError('File differs from audited snapshot. Stopping.')
    groups=defaultdict(list)
    years=0
    with path.open(encoding='utf-8-sig',newline='') as f:
        for i,row in enumerate(csv.reader(f),0):
            if i==0:
                if row!=['VOUCHER NUMBER','AMOUNT','CHECK DATE','DEPARTMENT NAME','CONTRACT NUMBER','VENDOR NAME']:
                    raise ValueError('Unexpected schema')
                continue
            v,a,d,dept,contract,name=row
            if re.fullmatch('[0-9]{4}',d.strip()) and not v.strip():
                years+=1
                continue
            datetime.strptime(d.strip(),'%m/%d/%Y')
            if not v.strip(): raise ValueError(f'Missing voucher at data row {i}')
            groups[v.strip()].append((tuple(row),i))
    counts=Counter(year_rows_excluded=years,dated_rows=sum(map(len,groups.values())))
    queue=[]
    for v,records in groups.items():
        if len(records)<2:continue
        variants=defaultdict(list)
        for row,i in records:variants[row].append(i)
        repeated=[(row,ids) for row,ids in variants.items() if len(ids)>1]
        kind='identical_only' if len(variants)==1 else 'mixed' if repeated else 'different_only'
        counts[kind+'_vouchers']+=1
        for row,ids in repeated:
            text=row[1].strip()
            if not re.fullmatch(r'\$?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?',text):
                raise ValueError('Unexpected repeated amount format')
            amount=Decimal(text.replace('$','').replace(',',''))
            if not amount.is_finite():raise ValueError('Nonfinite amount')
            counts[kind+'_repeat_groups']+=1
            counts[kind+'_extra_rows']+=len(ids)-1
            bucket='positive' if amount>0 else 'negative' if amount<0 else 'zero'
            counts[kind+'_'+bucket+'_groups']+=1
            key=hashlib.sha256(json.dumps(row,separators=(',',':')).encode()).hexdigest()
            queue.append((kind,bucket,len(ids),len(variants),ids[0],' '.join(map(str,ids)),key))
    return counts,queue


EXPECTED = {
    "dated_rows":374207, "year_rows_excluded":120120,
    "different_only_vouchers":18271, "identical_only_vouchers":780,
    "identical_only_repeat_groups":780, "identical_only_positive_groups":780,
    "identical_only_extra_rows":949, "mixed_vouchers":938,
    "mixed_repeat_groups":1210, "mixed_positive_groups":1210,
    "mixed_extra_rows":1588,
}
HEADER = ['pattern','amount_sign','copies','distinct_rows_on_voucher',
          'first_data_row','all_data_rows','record_sha256']


def run():
    source=Path('data/raw/chicago/Payments_20261212.csv')
    counts,queue=inspect(source,SHA)
    if dict(counts)!=EXPECTED or len(queue)!=1990:
        raise ValueError('Snapshot counts differ from the reference audit.')
    out=Path('reports/chicago')/SHA[:16]
    out.mkdir(parents=True,exist_ok=True)
    prior=out/'voucher_review.csv'
    ordered=sorted(queue,key=lambda r:(r[0],r[1]!='positive',-r[2],r[4]))
    if prior.exists():
        with prior.open(newline='') as f:
            rows=csv.reader(f)
            if next(rows,None)!=HEADER or list(rows)!=[list(map(str,r)) for r in ordered]:
                raise ValueError('Previous review index differs from reconstructed evidence.')
        print('Previous index matched all 1,990 groups.')
    for kind in ['identical_only','mixed']:
        with (out/(kind+'.csv')).open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(HEADER)
            w.writerows(r for r in ordered if r[0]==kind)
    result=dict(source_sha256=SHA,counts=dict(counts),scope='Repeated published records only',
        assessment='Payment duplication and loss unverified',previous_index_checked=prior.exists())
    (out/'snapshot_check.json').write_text(json.dumps(result,indent=2))
    print('PASS: all snapshot counts match. Reports in',out)


if __name__=='__main__':
    run()
