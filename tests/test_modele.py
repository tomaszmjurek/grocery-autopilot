import pytest

from zakupy.modele import ShoppingItem


def item(**kw) -> ShoppingItem:
    return ShoppingItem(original="x", name="x", **kw)


@pytest.mark.parametrize(("raw", "expected"), [(3, 3), ("2", 2), (0, 1), (-4, 1), (None, 1), ("abc", 1)])
def test_quantity_is_at_least_one(raw, expected):
    assert item(quantity=raw).quantity == expected


@pytest.mark.parametrize(("raw", "expected"), [(250, 250), ("1.5", 1.5), (0, None), (-10, None), (None, None)])
def test_target_weight_must_be_positive(raw, expected):
    assert item(target_weight_g=raw).target_weight_g == expected
