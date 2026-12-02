import pytest
from services import calc


def test_user_example():
    assert calc.gari_milega(61000, 3000) == 58000
    assert calc.party_baqaya(61000, 51000) == 10000
    assert calc.gari_baqaya(61000, 3000) == 58000


def test_zero_advance():
    assert calc.party_baqaya(50000, 0) == 50000


def test_advance_equals_kiraya_party_clear():
    assert calc.party_baqaya(40000, 40000) == 0


def test_payments_reduce_balances():
    assert calc.party_baqaya(61000, 51000, 10000) == 0
    assert calc.gari_baqaya(61000, 3000, 58000) == 0
    assert calc.gari_baqaya(61000, 3000, 60000) == -2000  # overpaid


def test_adda_cash():
    assert calc.adda_cash(51000) == 51000
    assert calc.adda_cash(51000, 10000, 58000) == 3000
    assert calc.adda_cash(0, 0, 5000) == -5000


def test_status():
    assert calc.status(0, 0) == "Clear"
    assert calc.status(100, 0) == "Gari baqi"
    assert calc.status(100, 100) == "Gari baqi"
    assert calc.status(0, 100) == "Party baqi"


@pytest.mark.parametrize("k,a,c", [(-1, 0, 0), (100, -1, 0), (100, 0, -1),
                                   (100, 0, 101), (100, 101, 0)])
def test_validation_rejects(k, a, c):
    with pytest.raises(ValueError):
        calc.validate_amounts(k, a, c)


def test_validation_rejects_float():
    with pytest.raises(ValueError):
        calc.validate_amounts(100.5, 0, 0)


def test_validation_ok():
    calc.validate_amounts(61000, 51000, 3000)
    calc.validate_amounts(0, 0, 0)
