from decimal import Decimal
import pytest
from costleak.ingestion.money import amount, MoneyFormatError, normalize_money


@pytest.mark.parametrize("value,code,expected", [('₹1,23,456.78', 'INR', '123456.78'), ('1.234,56 €', 'EUR', '1234.56'), ('$1,234.50', 'USD', '1234.50'), ('1\u202f234,5', 'EUR', '1234.50'), ('gbp 12', 'GBP', '12.00'), ('0,01', 'EUR', '0.01'), ('-₹10.25', 'INR', '-10.25'), ('1,234,567', 'USD', '1234567.00'), ('999999999999999999.99', 'INR', '999999999999999999.99')])
def test_money(value,code,expected):
    assert amount(value,code) == expected


@pytest.mark.parametrize("value,code", [('1,234', 'INR'), ('1.234', 'EUR'), ('1,23,456.78', 'USD'), ('€12', 'INR'), ('USD 10', 'EUR'), ('12.3456', 'USD'), ('1..20', 'USD'), ('10,00,00', 'INR'), ('NaN', 'INR'), ('1000000000000000000', 'USD'), ('1 23.45', 'USD'), ('₹10 INR', 'INR')])
def test_invalid_money(value,code):
    with pytest.raises(MoneyFormatError):
        amount(value,code)


def test_numeric_precision():
    assert amount(Decimal("1.2300"),"USD") == "1.23"
    with pytest.raises(MoneyFormatError):
        amount(Decimal("1.231"),"USD")


def test_mixed_currency_frame():
    import polars as pl
    frame = pl.DataFrame({"currency":[" inr ","eur","USD"], "unit_price":["₹12.30","12,30 €",None],
                          "total_amount":["24.60","24.60",None]})
    result = normalize_money(frame)
    assert result["currency"].to_list() == ["INR","EUR","USD"]
    assert result["unit_price"].to_list() == ["12.30","12.30",None]


@pytest.mark.parametrize("ext", ["csv","xlsx","parquet"])
def test_localized_loader(tmp_path, ext):
    import polars as pl
    from openpyxl import Workbook
    from costleak.ingestion.loader import DataLoader
    from costleak.core.schema import REQUIRED_COLUMNS
    path = tmp_path / ("localized." + ext)
    row = ["001","002","2025-02-28","003","Vendor","004","Item","Office",
           "2","1.234,56 €","2.469,12 €","eur","IT","Card","Paid"]
    if ext == "xlsx":
        book = Workbook()
        book.active.append(list(REQUIRED_COLUMNS))
        book.active.append(row)
        book.save(path)
        book.close()
    else:
        df = pl.DataFrame([dict(zip(REQUIRED_COLUMNS,row))])
        if ext == "csv":
            df.write_csv(path)
        else:
            df.write_parquet(path)
    result = DataLoader().load(path).row(0,named=True)
    assert result["currency"] == "EUR"
    assert result["unit_price"] == Decimal("1234.56")
    assert result["total_amount"] == Decimal("2469.12")
