"""Score independently adjudicated unusual amounts per currency, without using labels in fitting."""

from collections import defaultdict
from decimal import Decimal
import csv, json, sys, re
from costleak.enterprise.statistics import isolation_screen


def evaluate(rows):
    groups = defaultdict(list)
    ids = set()
    for r in rows:
        if len(ids) >= 100000:
            raise ValueError("Maximum 100000 labels")
        key = r["transaction_id"]
        amount = Decimal(r["amount"])
        if (
            not key.strip()
            or key in ids
            or not amount.is_finite()
            or r["unusual"] not in ("0", "1")
            or not re.fullmatch("[A-Z]{3}", r["currency"])
        ):
            raise ValueError("Invalid record or duplicate ID")
        ids.add(key)
        groups[r["currency"]].append((amount, int(r["unusual"])))
    if not ids:
        raise ValueError("No labels")
    result = {}
    for code, group in sorted(groups.items()):
        flags = {x["index"] for x in isolation_screen([v for v, _ in group])}
        actual = {i for i, (_, label) in enumerate(group) if label}
        tp = len(flags & actual)
        result[code] = dict(
            rows=len(group),
            tp=tp,
            fp=len(flags - actual),
            fn=len(actual - flags),
            tn=len(group) - len(flags | actual),
            precision=tp / len(flags) if flags else None,
            recall=tp / len(actual) if actual else None,
        )
    return result


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as f:
        print(json.dumps(evaluate(csv.DictReader(f)), indent=2))
