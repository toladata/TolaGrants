from decimal import Decimal

import pytest

from grants.adapter import partner_rows


def test_valid_partner():
    calls = []

    def fetch(i):
        calls.append(i)
        return {"results": [dict(program_id=1, count=0, n=None, value=Decimal("3.20"))]}

    assert partner_rows(fetch, 1) == [dict(count="0", n="", value="3.20")]
    assert calls == [1]


@pytest.mark.parametrize(
    "rows",
    [
        None,
        [],
        [{}],
        [1],
        [dict(program_id=1)],
        [dict(program_id=1, n=1)] * 501,
        [dict(program_id=1, n=1), dict(program_id=1, x=1)],
        *[[dict(program_id=i, n=1)] for i in [True, 2, "1"]],
        *[[dict(program_id=1, n=x)] for x in [[], {}, True, float("nan")]],
    ],
)
def test_invalid_partner(rows):
    with pytest.raises(ValueError):
        partner_rows(lambda i: {"results": rows}, 1)
