from decimal import Decimal

import pytest

from costleak.analytics.reconciliation import (
    FinancialReconciler,
)


@pytest.mark.parametrize(
    "qa,pa,qr,pr,expected",
    [
        (50, 150, 10, 100, "6500.00"),
        (10, 150, 10, 100, "500.00"),
        (50, 100, 10, 100, "4000.00"),
        (10, 100, 10, 100, "0.00"),
        (100, 200, 50, 100, "15000.00"),
        (10, "10.55", 5, "5.25", "79.25"),
        (100, 10, "50.5", 5, "747.50"),
        (1, "10.01", "0.5", "10.01", "5.01"),
    ],
)
def test_financial_decomposition(
    qa, pa, qr, pr, expected
):

    result = (
        FinancialReconciler.reconcile_price_quantity(
            qa, pa, qr, pr
        )
    )

    assert result == Decimal(expected)


@pytest.mark.parametrize(
    "qa,pa,qr,pr",
    [
        (0, 100, 10, 100),
        (10, 0, 10, 100),
        (10, 100, 0, 100),
        (10, 100, 10, 0),
        (-10, 100, 10, 100),
        (10, 100, 20, 100),
        (10, 100, 10, 200),
        ("NaN", 100, 10, 100),
        (10, "Infinity", 10, 100),
    ],
)
def test_invalid_financial_references(
    qa, pa, qr, pr
):

    with pytest.raises(ValueError):

        FinancialReconciler.reconcile_price_quantity(
            qa, pa, qr, pr
        )


def test_interaction_removed():

    qa = Decimal("50")
    pa = Decimal("150")
    qr = Decimal("10")
    pr = Decimal("100")

    raw_price = qa * (pa - pr)

    raw_quantity = (qa - qr) * pa

    interaction = (qa - qr) * (pa - pr)

    reconciled = (
        FinancialReconciler.reconcile_price_quantity(
            qa, pa, qr, pr
        )
    )

    assert (
        raw_price + raw_quantity - interaction
        == reconciled
    )

    assert interaction == Decimal("2000.00")
