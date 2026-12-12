"""Dataset-independent, read-only profiling. Never constructs financial findings."""
from collections import Counter
from datetime import date, datetime
from difflib import get_close_matches
from hashlib import sha256
import json
import re

from costleak.ingestion.csv_headers import LOOKUP, _key

HINTS = {
    "payee": "supplier_name", "vendor": "supplier_name", "supplier": "supplier_name",
    "amount": "total_amount", "paid_value": "total_amount", "amount_paid": "total_amount",
    "check_date": "payment_date", "paid_on": "payment_date",
    "bill_id": "invoice_id", "invoice_ref": "invoice_id", "units": "quantity",
}


def hints(headers, suggested):
    result = {}
    for h in headers:
        key = _key(h)
        if h in suggested.values():
            continue
        field = HINTS.get(key) or LOOKUP.get(key)
        if not field and 5 <= len(key) <= 80 and not re.search(r'voucher|contract',key):
            near = get_close_matches(key, LOOKUP, n=2, cutoff=.86)
            if len(near)==1:
                field = LOOKUP[near[0]]
        if field and field not in suggested:
            result.setdefault(field, []).append(h)
    return result


def date_kind(text):
    if re.fullmatch(r"[0-9]{4}", text) and int(text):
        return "year_only"
    match = re.fullmatch(r"([0-9]{1,4})([./-])([0-9]{1,2})\2([0-9]{1,4})",text)
    if not match:
        return "other"
    a,_,b,c = match.groups()
    candidates = []
    if len(a)==4 and len(c)<=2:
        candidates.append((a,b,c))
    elif len(c)==4 and len(a)<=2:
        candidates.extend(((c,a,b),(c,b,a)))
    valid=set()
    for y,m,d in candidates:
        try:
            valid.add(date(int(y),int(m),int(d)))
        except ValueError:
            pass
    return "ambiguous" if len(valid)>1 else "full_date" if valid else "other"


def profile(columns, rows, reference=None, date_field=None):
    for name in (reference,date_field):
        if name is not None and name not in columns:
            raise ValueError("Unknown column")
    if reference and reference == date_field:
        raise ValueError("Choose distinct columns")
    ri = columns.index(reference) if reference else None
    di = columns.index(date_field) if date_field else None
    first_rows = {}
    examples = {}
    counts = Counter()
    missing = [0]*len(columns)
    samples = [[] for _ in columns]
    dates = Counter()
    refs = {}
    n = 0
    for n,row in enumerate(rows,1):
        for i,v in enumerate(row):
            if v is None or (isinstance(v,str) and not v.strip()) or (isinstance(v,float) and v!=v):
                missing[i]+=1
                if len(samples[i])<5:
                    samples[i].append(n)
        digest=sha256(json.dumps(row,default=str,separators=(",",":")).encode()).digest()
        counts[digest]+=1
        if counts[digest]==1 and len(examples)<5000:
            first_rows[digest]=n
        elif counts[digest]==2 and len(examples)<5000:
            examples[digest]=(first_rows.pop(digest),n)
            if len(examples)==5000:
                first_rows.clear()
        if di is not None:
            v=row[di]
            kind="full_date" if isinstance(v,(date,datetime)) else date_kind(str(v if v is not None else "").strip())
            dates[kind]+=1
            if kind not in ("full_date","ambiguous"):
                continue
        if ri is not None and row[ri] is not None:
            code=str(row[ri]).strip()
            if code:
                first,different,repeat=refs.get(code,(digest,False,False))
                refs[code]=(first,different or first!=digest,repeat or counts[digest]>1)
    patterns=dict(identical_only=0,mixed=0,different_only=0)
    for _,different,repeat in refs.values():
        if different or repeat:
            patterns["mixed" if different and repeat else "different_only" if different else "identical_only"]+=1
    return dict(examples=[dict(first=i,second=j,count=counts[h]) for h,(i,j) in examples.items()],rows=n,distinct=len(counts),extra=n-len(counts),
                groups=sum(x>1 for x in counts.values()),
                missing=[dict(column=c,count=missing[i],sample=samples[i]) for i,c in enumerate(columns) if missing[i]],
                dates=dict(dates),patterns=patterns if reference else None,
                reference=reference,date_field=date_field)
