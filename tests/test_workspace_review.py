from costleak.ingestion.adaptive import profile


def test_group_indices():
    r=profile(["x"],[(1,),(2,),(1,),(1,),(2,)])
    assert r["examples"]==[{"first":1,"second":3,"count":3},{"first":2,"second":5,"count":2}]


def test_limit_preserves_total():
    r=profile(["x"],((i,) for i in list(range(5001))*2))
    assert len(r["examples"])==5000 and r["groups"]==5001 and r["extra"]==5001

def test_vendor_frequency():
    from costleak.ingestion.insights import summarize
    class Rows:
        columns=["d","v","a"]
        def iter_rows(self):
            return iter([("2024-01-01","A","12"),("2024-02-01","A","13"),
                         ("2024-03-01","A","15"),("2024-03-01","B","25")])
    result=summarize(Rows(),dict(date="d",vendor="v",amount="a"),"USD","auto",{},[],False)
    assert result["totals"][0]["frequent"]==[["A","40.00"]]
