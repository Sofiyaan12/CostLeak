import pytest
from costleak.ingestion.insights import summarize


class Frame:
    columns=["When","Value","Name","Code"]
    def iter_rows(self):
        return iter([("03/02/2022","$17,104.23","A","USD"),("2018","40","B","USD"),
                     ("2022-03-02","-1.05","A","USD"),("2022-03-02","2",None,"EUR"),
                     ("2022-03-02","$2","A","EUR")])


def run(order="MDY",**kwargs):
    return summarize(Frame(),dict(date="When",amount="Value",vendor="Name",**kwargs),
                     "",order,{},["invoice_id"],False)


def test_currency_separation():
    r=run(currency="Code")
    assert r["included"]==3
    assert r["excluded"]=={"Year only":1,"Invalid or conflicting amount":1}
    usd,eur=r["totals"]
    assert usd["net"]=="17,103.18" and usd["nonpositive"]==1
    assert usd["vendors"]==[["A","17,103.18"]]
    assert eur["blank"]==1 and eur["net"]=="2.00"


def test_no_implicit_currency():
    assert run()["needs"]==["confirmed currency"]


def test_order():
    assert run("auto",currency="Code")["excluded"]["Unresolved date"]==1
    assert run("DMY",currency="Code")["totals"][0]["months"][0][0]=="2022-02"


def test_conflicting_fields():
    with pytest.raises(ValueError):
        run(currency="Value")


def test_review_only():
    assert len(run()["rules"])==4
    assert "invoice" in run()["rules"][0]["reason"]


def test_summary_endpoint():
    from fastapi.testclient import TestClient
    from costleak.api.main import app
    data={"date_field":"Posted","value_field":"Net","vendor_field":"Merchant","unit":"USD"}
    files={"file":("ledger.csv",b"Posted,Net,Merchant\n03/02/2023,5,A\n2018,90,B\n","text/csv")}
    with TestClient(app) as client:
        r=client.post("/api/v1/analysis/import/profile?date_order=MDY",data=data,files=files)
        assert r.status_code==200
        assert "analysis_id" not in r.json()
        assert r.json()["insights"]["totals"][0]["months"]==[["2023-03","5.00"]]
