"""Allocate a readable width to narrow metric columns and longer prose."""

from unicodedata import east_asian_width

from .structure import Cell


def column_widths(rows: tuple[list[Cell], ...], available: float) -> list[float]:
    def length(cell: Cell) -> int:
        value = "".join(item.text for item in cell.spans)
        units = sum(2 if east_asian_width(c) in "WF" else 1 for c in value[:72])
        return min(38, max(10, units + 2))

    weights = [max(map(length, column)) for column in zip(*rows, strict=True)]
    total = sum(weights)
    return [available * width / total for width in weights]
