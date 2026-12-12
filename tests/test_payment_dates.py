from datetime import date
import pytest
from costleak.ingestion.dates import parse_dates, PaymentDateError


@pytest.mark.parametrize("value", ["2024-02-29", "2024/2/29", "29.02.2024", "2/29/2024", "29-2-2024"])
def test_world_dates(value):
    assert parse_dates([value])[value] == date(2024, 2, 29)


@pytest.mark.parametrize("value", ["03/04/2025", "2023-02-29", "31/04/2025", "01/01/25", "13/03-2025", ""])
def test_unsafe_dates(value):
    with pytest.raises(PaymentDateError):
        parse_dates([value])


def test_mixed_dates():
    with pytest.raises(PaymentDateError, match="Mixed"):
        parse_dates(["30/11/2025", "11/30/2025"])


@pytest.mark.parametrize("order,expected", [("DMY",date(2025,4,3)),("MDY",date(2025,3,4))])
def test_date_selection(order, expected):
    import polars as pl
    from costleak.ingestion.dates import payment_expr
    df = pl.DataFrame({"d":[" 03/04/2025 ",None,"2025-01-01"]})
    assert df.select(payment_expr(df,"d",order)).to_series().to_list() == [expected,None,date(2025,1,1)]


def test_date_upload():
    from fastapi.testclient import TestClient
    from costleak.api.main import app
    from pathlib import Path
    import re
    data = Path("data/synthetic/integrated_transactions.csv").read_bytes()
    data,n = re.subn(rb"(?<=,)2025-01-02(?=,)",b"02/01/2025",data)
    assert n
    with TestClient(app) as client:
        def send(order):
            return client.post("/api/v1/analysis/upload", params={"date_order": order},
                               files={"file":("dates.csv",data,"text/csv")})
        assert send("auto").status_code == 422
        assert send("DMY").status_code == 200
        assert send("bad").status_code == 422
