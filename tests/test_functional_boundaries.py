from decimal import Decimal
from statistics import median

import polars as pl
import pytest
from fastapi.testclient import TestClient

from costleak.api.main import app
from costleak.enterprise.forecast import forecast
from costleak.ingestion import warehouse
from costleak.ingestion.canonical import normalize


def records(values):
    return [{'month': month, 'net': net} for month, net in values]


def snapshot(raw, monkeypatch, tmp_path):
    monkeypatch.setenv('COSTLEAK_WAREHOUSE', str(tmp_path))
    frame, _ = normalize(
        pl.DataFrame(raw, schema={'date': pl.String, 'value': pl.String, 'currency': pl.String}, orient='row'),
        {'payment_date': 'date', 'total_amount': 'value', 'currency': 'currency'},
    )
    return warehouse.save(frame, {'name': 'synthetic', 'rows': frame.height})


def test_forecast_uses_latest_streak_with_gap_and_year_rollover():
    chronological = [24, 3, 18, 52, -2, 31]
    recent = list(zip([f'2025-{i:02}' for i in range(7, 13)], chronological))
    # Unsorted input and disconnected history must not change the latest forecast.
    data = records([recent[2], ('2024-01', '999'), *recent[3:], *recent[:2]])
    result = forecast(data)
    distances = [abs(Decimal(chronological[i]) - median(map(Decimal, chronological[i-3:i]))) for i in range(3, 6)]
    assert (result['status'], result['month'], result['net']) == ('baseline', '2026-01', '31.00')
    assert (result['backtest_mae'], result['backtest_points']) == (f'{sum(distances)/3:.2f}', 3)


def test_forecast_does_not_use_older_streak_if_latest_streak_is_too_short():
    data = records([(f'2025-{i:02}', '1') for i in range(1, 7)] + [('2025-09', '20')])
    assert forecast(data)['status'].startswith('Requires')


def test_warehouse_forecast_keeps_streak_per_currency(monkeypatch, tmp_path):
    values = [
        ('2024-01-01', '999', 'USD'),
        *((f'2025-{m:02}-01', str(amount), 'USD')
          for m, amount in enumerate([24, 3, 18, 52, -2, 31], 7)),
        *((f'2025-{m:02}-01', '25', 'EUR') for m in range(1, 7)),
        ('2025-12-01', '2', 'EUR'),
    ]
    key = snapshot(values, monkeypatch, tmp_path)
    with TestClient(app) as client:
        response = client.get(f'/api/v1/warehouse/intelligence/{key}')
    assert response.status_code == 200
    results = {i['currency']: i for i in response.json()['forecasts']}
    assert results['USD']['net'] == '31.00'
    assert results['USD']['backtest_mae'] == '22.33'
    assert results['EUR']['status'].startswith('Requires')
    assert 'net' not in results['EUR']


@pytest.mark.parametrize('field,invalid', [('start', 'not-a-date'), ('end', '2025-02-30')])
@pytest.mark.parametrize('case', ['supported-currency', 'no-match', 'empty'])
def test_invalid_one_sided_date_is_rejected_without_data_dependency(field, invalid, case, monkeypatch, tmp_path):
    values = [] if case == 'empty' else [('2025-03-03', '10.25', 'USD')]
    key = snapshot(values, monkeypatch, tmp_path)
    currency = 'EUR' if case == 'no-match' else 'USD'
    with TestClient(app) as client:
        result = client.get(f'/api/v1/warehouse/analytics/{key}', params={field: invalid, 'currency': currency})
    assert result.status_code == 422
    assert result.json() == {'detail': 'Invalid dataset or filter'}


@pytest.mark.parametrize('bounds,rows,net', [
    ({}, 4, '120.00'),
    ({'start': '2025-03-02'}, 2, '25.00'),
    ({'end': '2025-03-02'}, 2, '15.00'),
    ({'start': '2025-03-02', 'end': '2025-03-02'}, 1, '10.00'),
    ({'start': '2025-03-04'}, 0, None),
    ({'start': '', 'end': ''}, 4, '120.00'),
])
def test_valid_warehouse_range_is_inclusive_and_preserves_undated_rule(bounds, rows, net, monkeypatch, tmp_path):
    key = snapshot([
        ('2025-03-01', '5.00', 'USD'), ('2025-03-02', '10.00', 'USD'),
        ('2025-03-03', '15.00', 'USD'), (None, '90.00', 'USD'),
    ], monkeypatch, tmp_path)
    with TestClient(app) as client:
        result = client.get(f'/api/v1/warehouse/analytics/{key}', params=bounds)
    assert result.status_code == 200
    assert result.json()['rows'] == rows
    assert (result.json()['totals'][0]['net'] if rows else None) == net


def test_reverse_warehouse_range_rejected_even_when_empty(monkeypatch, tmp_path):
    key = snapshot([], monkeypatch, tmp_path)
    with TestClient(app) as client:
        result = client.get(f'/api/v1/warehouse/analytics/{key}', params={'start': '2025-04-01', 'end': '2025-03-01'})
    assert result.status_code == 422
