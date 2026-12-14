"""Transparent baseline forecasts; no inference across missing months."""
from decimal import Decimal
from statistics import median


def next_month(month):
    y, m = map(int, month.split('-'))
    return f'{y + (m == 12):04d}-{1 if m == 12 else m + 1:02d}'


def forecast(months):
    periods = sorted((r['month'], Decimal(r['net'])) for r in months)
    # Use only the latest observed streak; never train or backtest across a gap.
    start = max(0, len(periods) - 1)
    while start > 0 and next_month(periods[start - 1][0]) == periods[start][0]:
        start -= 1
    if len(periods) - start < 6:
        return {'status': 'Requires at least six consecutive observed months ending at the latest observed month'}
    values = [v for _, v in periods[start:]]
    errors = [abs(values[i] - median(values[i-3:i])) for i in range(3, len(values))]
    return {'status': 'baseline', 'month': next_month(periods[-1][0]),
            'net': format(median(values[-3:]), '.2f'), 'backtest_mae': format(sum(errors)/len(errors), '.2f'),
            'backtest_points': len(errors), 'method': 'Trailing three-month median; rolling one-step backtest on the latest consecutive observed period; not a prediction interval'}
