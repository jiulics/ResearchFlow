"""Selection at equal elapsed-time budgets. Preserve all original rows and source cells."""

import math
from collections.abc import Iterable, Iterator
from decimal import Decimal
from itertools import chain, pairwise
from typing import Literal

from .schemas import Row

TimeUnit = Literal["s", "ms", "min", "h"]
FACTORS = {"ms": Decimal("0.001"), "min": Decimal(60), "h": Decimal(3600)}
TIME_COLUMNS = (
    "time",
    "time_unit",
    "time_seconds",
    "budget_seconds",
    "selected_at_budget",
    "time_line",
    "time_column",
)


class InvalidTimeline(ValueError):
    pass


def seconds(row: Row, unit: TimeUnit) -> float:
    value = row["values"].get("time")
    if value is None or value < 0:
        raise InvalidTimeline("按耗时比较需要每轮都记录非负的 time")
    # Scale the shortest decimal first, rounding once to the same seconds as the UI.
    converted = value if unit == "s" else float(Decimal(str(value)) * FACTORS[unit])
    if not math.isfinite(converted) or (converted == 0 and value > 0):
        raise InvalidTimeline("日志耗时超出可转换范围")
    return converted


def observations(
    rows: Iterable[Row], unit: TimeUnit | None, budget: float | None
) -> Iterator[tuple[Row, tuple]]:
    if unit is None or budget is None:
        for row in rows:
            yield row, ()
        return
    previous = None
    timed = ((row, seconds(row, unit)) for row in rows)
    for current, following in pairwise(chain(timed, [None])):
        assert current is not None
        row, elapsed = current
        if previous is not None and elapsed < previous:
            raise InvalidTimeline("time 随轮次回退，无法按耗时比较")
        if (previous is None and elapsed > budget) or (following is None and elapsed < budget):
            raise InvalidTimeline("耗时预算必须位于所有实验共同记录的范围内")
        # Last row at a tied time wins, including if its metric cell is empty.
        chosen = elapsed <= budget and (following is None or following[1] > budget)
        yield row, (row["values"]["time"], unit, elapsed, budget, int(chosen))
        previous = elapsed
