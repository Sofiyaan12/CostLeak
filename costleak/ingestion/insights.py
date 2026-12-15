"""Read-only summaries. Keep input rows and financial case state unchanged."""
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache
import re
from costleak.ingestion.dates import parse_dates, PaymentDateError
from costleak.ingestion.money import amount, MoneyFormatError

RULES = {
    "Duplicate payments": "transaction_id invoice_id supplier_id payment_date total_amount currency payment_status",
    "Supplier price comparisons": "supplier_id product_id unit_price currency",
    "Quantity anomalies": "product_id quantity",
    "Recurring expenses": "supplier_id product_id payment_date total_amount currency payment_status",
}


def display(cents):
    return ("-" if cents < 0 else "") + f"{abs(cents)//100:,}.{abs(cents)%100:02}"


def summarize(frame, fields, code, order, mapping, required, large, *, keep_null_dates=False):
    columns = frame.columns
    if not isinstance(mapping, dict) or any(k not in required or not isinstance(v,str)
            or (v and v not in columns) for k,v in mapping.items()):
        raise ValueError("Invalid mapping")
    used = [v for v in mapping.values() if v]
    chosen = [v for v in fields.values() if v]
    if len(used)!=len(set(used)) or len(chosen)!=len(set(chosen)) or not set(chosen)<=set(columns):
        raise ValueError("Use each column once per mapping.")
    missing = sorted(k for k in required if not mapping.get(k))
    rules = []
    for title,keys in RULES.items():
        absent = [k.replace("_"," ") for k in keys.split() if not mapping.get(k)]
        reason = "Missing " + ", ".join(absent) if absent else (
            "Complete the remaining transaction fields" if missing else "Ready for full validation")
        if large:
            reason += " · Full analysis limit is 25 MiB"
        rules.append(dict(title=title,reason=reason))
    result = dict(rules=rules, excluded={}, totals=[], included=0, other_codes=0)
    from costleak.ingestion.universal_screen import screen
    result["screening"] = screen(frame, mapping, fields, code)
    code = code.strip().upper()
    needs = [key for key in ("amount",) if not fields.get(key)]
    if not fields.get("currency") and not re.fullmatch("[A-Z]{3}", code):
        needs.append("confirmed currency")
    if needs:
        return dict(result, needs=needs)
    idx = {k:columns.index(v) for k,v in fields.items() if v}
    excluded = Counter()
    totals, counts, nonpositive = Counter(), Counter(), Counter()
    vendors, months = defaultdict(Counter), defaultdict(Counter)
    products, bands = defaultdict(Counter), defaultdict(Counter)
    product_col = mapping.get("product_id") or mapping.get("product_name")
    pi = columns.index(product_col) if product_col else None
    activity = {}
    dimensions = {k: defaultdict(Counter) for k in ("department", "category", "payment_method", "payment_status")}
    dimension_indices = {k: columns.index(mapping[k]) for k in dimensions if mapping.get(k)}
    yearly = defaultdict(Counter)
    blank = Counter()
    undated_rows = Counter()

    @lru_cache(maxsize=4096)
    def month_of(text):
        if re.fullmatch("[0-9]{4}",text):
            return "Year only"
        try:
            return parse_dates([text],order)[text].isoformat()[:7]
        except PaymentDateError:
            return "Unresolved date"

    for row in frame.iter_rows():
        d = row[idx["date"]] if "date" in idx else None
        month = (d.isoformat()[:7] if isinstance(d,date) else month_of(str(d).strip())) if "date" in idx else None
        if keep_null_dates and d is None:
            month = None
        if month in ("Year only","Unresolved date"):
            excluded[month]+=1
            continue
        cur = code
        if "currency" in idx:
            raw = row[idx["currency"]]
            cur = str(raw).strip().upper() if raw is not None else ""
        if not re.fullmatch("[A-Z]{3}",cur):
            excluded["Invalid currency"]+=1
            continue
        try:
            text = amount(row[idx["amount"]],cur)
            if text is None:
                raise ValueError
            cents = int(text.replace(".",""))
        except (MoneyFormatError,ValueError,ArithmeticError):
            excluded["Invalid or conflicting amount"]+=1
            continue
        bands[cur]["Negative" if cents<0 else "Zero" if cents==0 else "Positive"]+=1
        if pi is not None and row[pi] is not None and str(row[pi]).strip():
            products[cur][str(row[pi]).strip()]+=cents
        for key, index in dimension_indices.items():
            label = str(row[index]).strip() if row[index] is not None else ""
            if label:
                dimensions[key][cur][label] += cents
        if month is not None:
            yearly[cur][month[:4]] += cents
        if month is None:
            undated_rows[cur]+=1
        totals[cur]+=cents
        counts[cur]+=1
        nonpositive[cur]+=int(cents<=0)
        if month is not None:
            months[cur][month]+=cents
        if "vendor" in idx:
            raw = row[idx["vendor"]]
            name = str(raw).strip() if raw is not None else ""
            if name:
                vendors[cur][name]+=cents
                if cents>0 and month is not None:
                    key=(cur,name)
                    months_seen=activity.setdefault(key,set())
                    if len(months_seen)<3:
                        months_seen.add(month)
            else:
                blank[cur]+=1
    result.update(undated="date" not in idx, included=sum(counts.values()),excluded=dict(excluded),other_codes=max(0,len(counts)-20))
    for cur,_ in counts.most_common(20):
        result["totals"].append(dict(code=cur,rows=counts[cur],undated_rows=undated_rows[cur],net=display(totals[cur]),
            nonpositive=nonpositive[cur],blank=blank[cur],
            dimensions={key:[[k[:160],display(v)] for k,v in groups[cur].most_common(10)] for key,groups in dimensions.items()},
            years=[[k,display(v)] for k,v in sorted(yearly[cur].items())],
            products=[[k[:160],display(v)] for k,v in products[cur].most_common(10)],
            bands=[[k,str(bands[cur][k])] for k in ("Negative","Zero","Positive")],
            frequent=[[name[:160],display(value)] for name,value in
                Counter({name:value for name,value in vendors[cur].items()
                         if len(activity.get((cur,name),()))>=3}).most_common(10)],
            vendors=[[k[:160],display(v)] for k,v in vendors[cur].most_common(10)],
            months=[[k,display(months[cur][k])] for k in sorted(months[cur])[-12:]]))
    return result
