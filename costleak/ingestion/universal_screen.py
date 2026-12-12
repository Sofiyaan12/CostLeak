"""Independent screening rules; candidates are not confirmed losses."""
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from statistics import median
from costleak.ingestion.money import amount, MoneyFormatError

def screen(frame, mapping, fields, code):
    columns=frame.columns
    def index(*keys):
        for key in keys:
            value=mapping.get(key) or fields.get(key)
            if value in columns: return columns.index(value)
        return None
    p=index('product_id','product_name'); s=index('supplier_id','supplier_name','vendor')
    q=index('quantity'); u=index('unit_price'); c=index('currency'); a=index('total_amount','amount')
    ref=index('invoice_id','reference'); status=index('payment_status')
    buckets=defaultdict(list); quantities=defaultdict(list); duplicates=defaultdict(list)
    def value(row,i): return str(row[i]).strip() if i is not None and row[i] is not None else ''
    def number(text):
        try:
            n=Decimal(text)
            return n if n.is_finite() and n>0 else None
        except (InvalidOperation,ValueError): return None
    def money(text,cur):
        try: return number(amount(text,cur) or '')
        except (MoneyFormatError,ValueError,ArithmeticError): return None
    for i,row in enumerate(frame.iter_rows(),1):
        product=value(row,p); supplier=value(row,s); cur=value(row,c).upper() if c is not None else code.strip().upper()
        valid=len(cur)==3 and cur.isascii() and cur.isalpha()
        qty=number(value(row,q)); price=money(value(row,u),cur) if valid and u is not None else None
        if product and qty is not None: quantities[product].append((i,qty,supplier))
        if product and supplier and price is not None: buckets[(product,cur)].append((i,price,supplier))
        reference=value(row,ref); total=money(value(row,a),cur) if valid and a is not None else None
        if reference and supplier and total is not None and (status is None or value(row,status).lower()=='paid'):
            duplicates[(supplier,reference,cur,total)].append(i)
    results=[]
    def add(title,eligible,groups,rule):
        examples=[]; count=0
        for group,rows in groups.items():
            for row,observed,baseline in rule(rows):
                count+=1
                if len(examples)<500: examples.append(dict(row=row,group=str(group),observed=str(observed),baseline=str(baseline)))
        results.append(dict(title=title,eligible=eligible,count=count,examples=examples))
    def price_rule(rows):
        if len(rows)<10 or len({r[2] for r in rows})<3:return
        m=median(r[1] for r in rows)
        for i,v,_ in rows:
            if v>m*Decimal('1.20'):yield i,v,m
    def qty_rule(rows):
        if len(rows)<30:return
        m=median(r[1] for r in rows); mad=median(abs(r[1]-m) for r in rows)
        for i,v,_ in rows:
            if mad>0 and Decimal('0.6745')*(v-m)>Decimal('3.5')*mad:yield i,v,m
    def duplicate_rule(rows):
        for i in rows[1:]:yield i,'Repeated reference and amount',rows[0]
    add('Supplier price screening',p is not None and s is not None and u is not None,buckets,price_rule)
    add('Quantity screening',p is not None and q is not None,quantities,qty_rule)
    add('Repeated payment reference screening',ref is not None and s is not None and a is not None,duplicates,duplicate_rule)
    return results
