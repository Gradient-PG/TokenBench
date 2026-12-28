from discount import apply_discount


def test_partial_discount():
    assert apply_discount(1200, 300) == 900


def test_full_discount():
    assert apply_discount(1200, 1200) == 0


def test_discount_larger_than_price():
    assert apply_discount(1200, 1500) == 0
