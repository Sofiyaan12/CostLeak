from costleak.enterprise.forecast import forecast
from costleak.enterprise.rc_intelligence import intelligence


def test_forecast_backtest():
    result = forecast([{'month': f'2025-{m:02d}', 'net': str(m*10)} for m in range(1, 7)])
    assert result['net'] == '50.00'
    assert result['month'] == '2025-07'
    assert result['backtest_mae'] == '20.00'
    assert result['backtest_points'] == 3


def test_forecast_missing_period():
    assert forecast([{'month': f'2025-{m:02d}', 'net': '1'} for m in (1,2,3,4,5,7)])['status'].startswith('Requires')


def test_currency_separation_and_bound():
    rows = [{'currency':'EUR','total_amount':1}, {'currency':'INR','total_amount':2}]*10
    result = intelligence(iter(rows), [], 5)
    assert result['sample_rows'] == 5
    assert [g['rows'] for g in result['groups']] == [3,2]


def test_dbapi_export_limit(tmp_path):
    import sqlite3
    import pytest
    from costleak.enterprise.connectivity import export_dbapi
    with sqlite3.connect(':memory:') as conn:
        conn.execute('create table payments (amount text)')
        conn.executemany('insert into payments values (?)', [('1.00',), ('2.00',)])
        out = tmp_path/'out.csv'
        with pytest.raises(ValueError):
            export_dbapi(conn, 'payments', out, 1)
        assert not out.exists()
        assert export_dbapi(conn, 'payments', out, 2) == 2
        assert out.read_text() == 'amount\n1.00\n2.00\n'
