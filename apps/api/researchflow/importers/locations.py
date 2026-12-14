"""Map a metric to its physical CSV cell, JSON key, or TensorBoard scalar."""

import json
from dataclasses import dataclass

from ..parser import original_fields
from .jsonlines import json_location


@dataclass
class Location:
    line: int | None
    column: int | None
    header: str
    row: str
    token: str


def locate(kind: str, metric: str, header: str, column: int, line: int, raw: str) -> Location:
    if kind == "csv":
        return Location(line, column, header, raw, original_fields(raw)[column - 1])
    if kind == "jsonl":
        position, token = json_location(raw, metric)
        return Location(line, position, metric, raw, token)
    item = json.loads(raw).get(metric)
    if item is None:
        return Location(None, None, metric, "", "")
    return Location(
        item["event"], item["summary"], metric, json.dumps(item, ensure_ascii=False), item["value"]
    )
