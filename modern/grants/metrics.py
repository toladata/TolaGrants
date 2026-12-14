"""Pure KPI calculations."""

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal


def aggregate(values: Iterable[Decimal], method: str) -> Decimal | None:
    """Aggregate values using sum, latest, or average.

    Args:
        values: Chronologically ordered iterable of Decimal values. Consumed once.
        method: One of "sum", "latest", or "average". Invalid method raises ValueError.

    Returns:
        Decimal result or None if input is empty.

    Raises:
        ValueError: If method is not "sum", "latest", or "average".
    """
    # Validate method first, before consuming iterable
    valid_methods = {"sum", "latest", "average"}
    if method not in valid_methods:
        raise ValueError(f"Invalid method: {method!r}. Must be 'sum', 'latest', or 'average'.")

    total: Decimal = Decimal(0)
    count: int = 0
    last_value: Decimal | None = None

    for value in values:
        total += value
        count += 1
        last_value = value

    if count == 0:
        return None

    if method == "sum":
        return total
    elif method == "latest":
        return last_value
    else:  # method == "average"
        return total / count


def progress(actual: Decimal | None, baseline: Decimal, target: Decimal) -> Decimal | None:
    """Calculate percent progress from baseline to target.

    Args:
        actual: The current actual value (can be None).
        baseline: The starting baseline value.
        target: The target value (progress calculated relative to this).

    Returns:
        None if actual is None or target equals baseline.
        Otherwise returns percentage of progress, clamped at 0 from below.
        Can exceed 100 if actual exceeds target.
        Result rounded to one decimal place using ROUND_HALF_UP.

    Formula: (actual - baseline) / (target - baseline) * 100
    """
    # Return None for no data or unchanged state
    if actual is None:
        return None

    if baseline == target:
        return None

    # Calculate progress percentage
    numerator = actual - baseline
    denominator = target - baseline
    progress_value = (numerator / denominator) * 100

    # Clamp at zero from below, allow over 100
    if progress_value < 0:
        progress_value = Decimal(0)

    # Round to one decimal place using ROUND_HALF_UP
    return progress_value.quantize(Decimal("0.0"), rounding=ROUND_HALF_UP)
