from decimal import Decimal as D

import pytest

from grants.metrics import aggregate, progress


@pytest.mark.parametrize(
    "method,expected", [("sum", D("9")), ("latest", D("6")), ("average", D("4.5"))]
)
def test_aggregation(method, expected):
    assert aggregate(iter([D("3"), D("6")]), method) == expected


@pytest.mark.parametrize("method", ["sum", "latest", "average"])
def test_no_results(method):
    assert aggregate([], method) is None


def test_bad_method():
    with pytest.raises(ValueError):
        aggregate([], "median")


@pytest.mark.parametrize(
    "actual,baseline,target,expected",
    [
        (D("30"), D("10"), D("50"), D("50.0")),
        (D("30"), D("50"), D("10"), D("50.0")),
        (D("60"), D("50"), D("10"), D("0.0")),
        (D("60"), D("10"), D("50"), D("125.0")),
        (None, D("0"), D("10"), None),
        (D("1"), D("1"), D("1"), None),
        (D("1"), D("0"), D("3"), D("33.3")),
    ],
)
def test_progress(actual, baseline, target, expected):
    assert progress(actual, baseline, target) == expected


def test_average_keeps_decimal_precision():
    assert aggregate([D("1.01"), D("1.02")], "average") == D("1.015")
