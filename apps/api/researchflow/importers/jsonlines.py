"""Read newline-separated JSON metrics without reserializing the original rows."""

import json
from io import StringIO

from ..parser import MISSING, NUMBER, ParsedCSV, _metric_value, integer
from .table import SparseRow, table


class Number(str):
    """Keep the exact numeric token, e.g. 1.20e-5."""


def unique(pairs: list[tuple[str, object]]) -> dict:
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"重复字段 {key}")
        data[key] = value
    return data


def fields(data: dict, prefix: str = "") -> dict:
    result = {}
    for key, value in data.items():
        name = prefix + key
        if not key.strip() or "\0" in key:
            raise ValueError("字段名无效")
        nested = fields(value, name + ".") if isinstance(value, dict) else {name: value}
        if result.keys() & nested.keys():
            raise ValueError("嵌套字段名称冲突")
        result.update(nested)
    return result


def read_fields(raw: str) -> dict:
    data = json.loads(
        raw, parse_int=Number, parse_float=Number, parse_constant=Number, object_pairs_hook=unique
    )
    if not isinstance(data, dict):
        raise ValueError("每行须为 JSON 对象")
    return fields(data)


def json_location(raw: str, key: str) -> tuple[int | None, str]:
    row = read_fields(raw)
    if key not in row:
        return None, ""
    value = row[key]
    return list(row).index(key) + 1, "null" if value is None else str(value)


def values_in(row: dict, line: int, ignored: set[str]) -> dict:
    values = {}
    for key, value in row.items():
        if key in ("epoch", "step"):
            continue
        text = str(value).strip()
        if value is None or text.lower() in MISSING:
            values[key] = None
        elif isinstance(value, Number) or NUMBER.fullmatch(text):
            values[key] = _metric_value(text, line, key)
        else:
            ignored.add(key)
    return values


def parse_jsonl(content: bytes) -> ParsedCSV:
    try:
        stream = StringIO(content.decode("utf-8-sig"), newline="")
    except UnicodeDecodeError as exc:
        raise ValueError("请使用 UTF-8 JSONL 文件") from exc
    seen = set()
    ignored: set[str] = set()
    entries: list[SparseRow] = []
    for line, text in enumerate(stream, 1):
        raw = text.rstrip("\r\n")
        if not raw.strip():
            continue
        try:
            row = read_fields(raw)
            step = integer(str(row.get("epoch", row.get("step", ""))), "epoch 或 step")
            values = values_in(row, line, ignored)
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"第 {line} 行 JSONL 无效：{exc}") from exc
        if step in seen:
            raise ValueError(f"第 {line} 行 epoch {step} 重复")
        seen.add(step)
        entries.append((step, line, raw, values))
    if any(
        key in ignored and value is not None
        for *_, values in entries
        for key, value in values.items()
    ):
        raise ValueError("同一指标同时包含数值和非数值记录")
    for *_, values in entries:
        for key in values.keys() & ignored:
            del values[key]
    return table(entries)
