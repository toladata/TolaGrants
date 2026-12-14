import math
from collections.abc import Callable
from decimal import Decimal


def partner_rows(fetch: Callable[[int], dict], program_id: int) -> list[dict[str, str]]:
    payload = fetch(program_id)
    rows = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= 500:
        raise ValueError("Invalid results")
    output = []
    for row in rows:
        if (
            not isinstance(row, dict)
            or type(row.get("program_id")) is not int
            or row["program_id"] != program_id
        ):
            raise ValueError("Wrong program")
        values = {}
        for key, value in row.items():
            if key == "program_id":
                continue
            if (
                not isinstance(key, str)
                or not key.strip()
                or key != key.strip()
                or type(value) not in (str, int, float, Decimal, type(None))
            ):
                raise ValueError("Invalid field")
            if (isinstance(value, float) and not math.isfinite(value)) or (
                isinstance(value, Decimal) and not value.is_finite()
            ):
                raise ValueError("Expected a finite number")
            values[key] = "" if value is None else str(value)
        if not values or output and values.keys() != output[0].keys():
            raise ValueError("Inconsistent headers")
        output.append(values)
    return output
