import pytest
from compare import includes_answer, is_correct


@pytest.mark.parametrize("gold, model", [
    # rounded decimal
    ([(3588843.0,)], [(3588843.03,)]),
    # answer is not the model's first column
    ([(3588843.0,)], [("Alberta", 3588843.0)]),
    # model leaves out a supporting column
    ([("Saskatchewan", 293353.1)], [("Saskatchewan",)]),
    # several rows in the same order
    ([("Alberta",), ("Saskatchewan",)], [(1, "Alberta"), (2, "Saskatchewan")]),
])
def test_correct(gold, model):
    assert is_correct(gold, model)


@pytest.mark.parametrize("gold, model", [
    # whole numbers get no tolerance, even when the model returns a decimal
    ([(2014,)], [(2015,)]),
    ([(2014,)], [(2015.0,)]),
    # neighbouring year must not pass
    ([(67.37,)], [(67.3246,)]),
    # decimal outside the tolerance
    ([(100.0,)], [(100.2,)]),
    # wrong text
    ([("Alberta",)], [("Saskatchewan",)]),
    # wrong order
    ([("Alberta",), ("Saskatchewan",)], [("Saskatchewan",), ("Alberta",)]),
    # too many rows, too few rows, no rows
    ([("Alberta",)], [("Alberta",), ("Saskatchewan",)]),
    ([("Alberta",), ("Saskatchewan",)], [("Alberta",)]),
    ([("Alberta",)], []),
    # the right values spread across different columns
    ([("a",), ("b",)], [("a", "x"), ("x", "b")]),
    # empty value
    ([(1.5,)], [(None,)]),
])
def test_incorrect(gold, model):
    assert not is_correct(gold, model)


def test_includes_answer():
    gold = [(-25.86,)]
    both_years = [(2011, 266373.0, 0.21), (2012, 197489.9, -25.86)]
    assert includes_answer(gold, both_years)
    # volumes alone are not enough
    assert not includes_answer(gold, [(2011, 266373.0), (2012, 197489.9)])
    assert not includes_answer(gold, [])
