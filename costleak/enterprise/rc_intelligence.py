"""Bounded, currency-separated exploratory ML and forecast dashboard data."""
from collections import defaultdict
from costleak.enterprise.forecast import forecast
from costleak.enterprise.statistics import isolation_screen


def intelligence(rows, totals, limit=10000):
    if not 1 <= limit <= 10000:
        raise ValueError('Invalid sample limit')
    groups = defaultdict(list)
    count = 0
    for index, row in enumerate(rows):
        if row['currency'] is None or row['total_amount'] is None:
            continue
        groups[row['currency']].append((index, row['total_amount']))
        count += 1
        if count >= limit:
            break
    output = []
    for currency, group in sorted(groups.items()):
        candidates = []
        status = 'Insufficient sample'
        if len(group) >= 30:
            try:
                candidates = isolation_screen([v for _, v in group])
                status = 'Screened'
            except ImportError:
                status = 'Install optional scikit-learn dependency'
        output.append({'currency': currency, 'status': status, 'rows': len(group), 'candidates': len(candidates),
                       'examples': [dict(c, index=group[c['index']][0]) for c in candidates[:20]]})
    return {'sample_rows': count, 'method': 'First eligible rows; Isolation Forest amount-only screening, not confirmed loss',
            'groups': output, 'forecasts': [{'currency': t['currency'], **forecast(t['months'])} for t in totals]}
