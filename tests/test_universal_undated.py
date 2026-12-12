from costleak.ingestion.insights import summarize

class Frame:
    columns = ["amount", "vendor", "currency"]
    def iter_rows(self):
        return iter([("12.50", "A", "USD"), ("-2.50", "A", "USD"), ("3", "B", "EUR")])

def test_undated_summary():
    r = summarize(Frame(), dict(amount="amount", vendor="vendor", currency="currency"), "", "auto", {}, [], False)
    assert r["undated"] and r["included"] == 3
    assert r["totals"][0]["net"] == "10.00"
    assert r["totals"][0]["months"] == []
    assert r["totals"][0]["vendors"] == [["A", "10.00"]]


def test_amount_sign_distribution():
    r = summarize(Frame(), dict(amount="amount", vendor="vendor", currency="currency"), "", "auto", {}, [], False)
    assert r["totals"][0]["bands"] == [["Negative", "1"], ["Zero", "0"], ["Positive", "1"]]
