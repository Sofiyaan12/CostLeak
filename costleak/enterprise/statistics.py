"""Exploratory per-currency amount screening, never loss estimates."""

from statistics import median
from decimal import Decimal


def robust_scores(values):
    if len(values) > 100_000:
        raise ValueError("Sample limit exceeded")
    values = [Decimal(str(v)) for v in values]
    if any(not v.is_finite() for v in values):
        raise ValueError("Nonfinite value")
    if len(values) < 30:
        return {"status": "insufficient sample", "candidates": []}
    center = median(values)
    mad = median(abs(v - center) for v in values)
    if not mad:
        return {"status": "zero MAD", "candidates": []}
    return {
        "status": "screened",
        "candidates": [
            {
                "index": i,
                "amount": str(v),
                "median": str(center),
                "modified_z": str(Decimal("0.6745") * (v - center) / mad),
            }
            for i, v in enumerate(values)
            if abs(Decimal("0.6745") * (v - center) / mad) > Decimal("3.5")
        ],
    }


def isolation_screen(values):
    """Optional exploratory ML on one currency, bounded input, deterministic seed."""
    from sklearn.ensemble import IsolationForest
    import numpy as np

    if not 30 <= len(values) <= 10_000:
        raise ValueError("ML requires 30–10,000 observations")
    x = np.asarray(values, dtype=float).reshape(-1, 1)
    if not np.isfinite(x).all():
        raise ValueError("Nonfinite amount")
    model = IsolationForest(
        random_state=42, n_estimators=100, contamination="auto", n_jobs=1
    ).fit(x)
    scores = model.decision_function(x)
    exact = [Decimal(str(v)) for v in values]
    center = median(exact)
    return [
        {
            "index": i,
            "amount": str(exact[i]),
            "median": str(center),
            "score": float(score),
            "reason": f"Amount {exact[i] - center:+f} from the sample median. Negative Isolation Forest score indicates an unusual amount.",
        }
        for i, score in enumerate(scores)
        if score < 0
    ]
