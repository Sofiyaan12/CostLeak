"""Transparent baseline forecasts; no inference across missing months."""
from decimal import Decimal
from statistics import median


def next_month(month):
    y, m = map(int, month.split('-'))
    return f'{y + (m == 12):04d}-{1 if m == 12 else m + 1:02d}'


def forecast(months):
    periods = sorted((r['month'], Decimal(r['net'])) for r in months)
    if len(periods) < 6 or any(next_month(a[0]) != b[0] for a, b in zip(periods, periods[1:])):
        return {'status': 'Requires at least six consecutive observed months'}
    values = [v for _, v in periods]
    errors = [abs(values[i] - median(values[i-3:i])) for i in range(3, len(values))]
    return {'status': 'baseline', 'month': next_month(periods[-1][0]),
            'net': format(median(values[-3:]), '.2f'), 'backtest_mae': format(sum(errors)/len(errors), '.2f'),
            'backtest_points': len(errors), 'method': 'Trailing three-month median; rolling one-step backtest; not a prediction interval'}
