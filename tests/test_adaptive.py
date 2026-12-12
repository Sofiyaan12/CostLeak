import pytest
from fastapi.testclient import TestClient
from costleak.api.main import app
from costleak.ingestion.adaptive import hints, profile, date_kind


def test_hints_conservative():
    assert hints(["Vendor","Amount","Voucher Number","Contract number","Invoce Number"],{}) == {
        "supplier_name":["Vendor"],"total_amount":["Amount"],"invoice_id":["Invoce Number"]}


@pytest.mark.parametrize("text,kind", [("2020","year_only"),("2025-01-02","full_date"),
    ("02/03/2025","ambiguous"),("31/02/2024","other"),("12/31/2025","full_date")])
def test_date_shapes(text,kind):
    assert date_kind(text)==kind


def test_reference_patterns():
    rows=[("A","01/03/2025",1)]*3+[("B","2025-01-01",1)]*2+[("B","2025-01-01",2),
          ("C","2025-01-01",1),("C","2025-01-01",2)]+[(None,"2019",4)]*2
    result=profile(["ref","date","x"],rows,"ref","date")
    assert result["patterns"]==dict(identical_only=1,mixed=1,different_only=1)
    assert result["extra"]==4 and result["groups"]==3
    assert result["missing"][0]["sample"]==[9,10]


def test_unknown_schema():
    r=profile(["x","y"],[(0," "), (0,""),(0," ")])
    assert r["patterns"] is None and r["extra"]==1 and len(r["missing"])==1


def test_partial_flow():
    with TestClient(app) as c:
        def send(action,ref="Voucher Number"):
            return c.post("/api/v1/analysis/import/"+action,data={"reference":ref,"date_field":"Check Date"},
                files={"file":("partial.csv",b"Voucher Number,Check Date,Amount,Payee\nA,03/02/2023,5,Private\nA,03/02/2023,5,Private\n,2018,50,Other\n","text/csv")})
        p=send("preview").json()
        assert p["suggested"]=={} and p["hints"]["supplier_name"]==["Payee"]
        q=send("profile")
        assert q.status_code==200 and q.json()["patterns"]["identical_only"]==1
        assert "Private" not in q.text and "analysis_id" not in q.json()
        assert send("profile","missing").status_code==422
        assert send("analyze").status_code==422
