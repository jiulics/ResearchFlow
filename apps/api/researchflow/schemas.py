"""JSON contracts shared by the routes and SQLite queries."""

from typing import TypedDict


class RunInput(TypedDict):
    name: str
    filename: str
    dataset: str | None
    seed: int | None
    evaluation: str | None


class Run(RunInput):
    id: int
    sha256: str
    created_at: str
    row_count: int
    metrics: list[str]


class Row(TypedDict):
    epoch: int
    line: int
    values: dict[str, float | None]


class Detail(Run):
    rows: list[Row]


class Source(TypedDict):
    filename: str
    sha256: str
    epoch: int
    line: int | None
    column: int | None
    metric: str
    value: float | None
    raw_header: str
    raw_row: str
    raw_value: str
