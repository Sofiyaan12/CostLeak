"""Partial canonical projection; missing or invalid values remain null."""
from decimal import Decimal
from datetime import date
import re
import polars as pl
from costleak.core.schema import TRANSACTION_SCHEMA
from costleak.ingestion.money import amount
from costleak.ingestion.dates import parse_dates


def normalize(frame, mapping, order='auto', unit=''):
    if any(k not in TRANSACTION_SCHEMA or v not in frame.columns for k,v in mapping.items()):
        raise ValueError('Invalid canonical mapping')
    if len(set(mapping.values())) != len(mapping):
        raise ValueError('Duplicate source mapping')
    columns = {k: [] for k in TRANSACTION_SCHEMA}
    invalid = dict.fromkeys(columns, 0)
    indices = {k: frame.columns.index(v) for k,v in mapping.items()}
    for row in frame.iter_rows():
        raw = {k: row[i] for k,i in indices.items()}
        cur = str(raw.get('currency') or (unit if 'currency' not in indices else '')).strip().upper()
        for k in columns:
            value = raw.get(k)
            if k == 'currency' and k not in indices:
                value = unit or None
            text = str(value).strip() if value is not None else ''
            out = None
            if text:
                try:
                    if k == 'currency':
                        if not re.fullmatch('[A-Z]{3}', cur): raise ValueError()
                        out = cur
                    elif k in ('total_amount','unit_price'):
                        if not re.fullmatch('[A-Z]{3}', cur): raise ValueError()
                        out = Decimal(amount(value,cur))
                    elif k == 'payment_date':
                        out = value if type(value) is date else parse_dates([text],order)[text]
                    elif k == 'quantity':
                        if not re.fullmatch(r'[+-]?[0-9]+',text): raise ValueError()
                        out = int(text)
                        if not -(2**63) <= out < 2**63: raise ValueError()
                    else:
                        out = text
                except (ValueError, ArithmeticError, TypeError):
                    invalid[k] += 1
                    out = None
            columns[k].append(out)
    result = pl.DataFrame(columns, schema=TRANSACTION_SCHEMA)
    return result, {'rows':frame.height,'mapped':mapping,'missing':[k for k in columns if k not in mapping and not (k=='currency' and unit)],'invalid':invalid,'nulls':{k:result[k].null_count() for k in columns}}
