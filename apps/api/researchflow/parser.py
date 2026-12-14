"""Parse YOLO CSV records without losing their physical positions."""

import csv
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from io import StringIO

MAX_SAFE_INT = (1 << 53) - 1
MISSING = {"", "nan", "n/a", "null"}
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


@dataclass(slots=True)
class Observation:
    epoch: int
    line: int
    raw_row: str
    values: list[float | None]


@dataclass(slots=True)
class ParsedCSV:
    raw_header: str
    metrics: list[str]
    rows: list[Observation]


def integer(text: str, field: str) -> int:
    digits = text.strip().lstrip("0") or "0"
    if not re.fullmatch(r"[0-9]+", text.strip()) or len(digits) > 16 or int(digits) > MAX_SAFE_INT:
        raise ValueError(f"{field} 须为 0 至 {MAX_SAFE_INT} 的整数")
    return int(digits)


def _records(content: bytes) -> Iterator[tuple[int, str, list[str]]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("文件编码错误，请使用 UTF-8 CSV") from exc
    if "\x00" in text:
        raise ValueError("CSV 中含有无效字符")
    stream = StringIO(text, newline="")
    reader = csv.reader(stream, strict=True)
    while True:
        start = stream.tell()
        line = reader.line_num + 1
        try:
            fields = next(reader)
        except StopIteration:
            return
        except csv.Error as exc:
            raise ValueError(f"第 {line} 行 CSV 格式错误") from exc
        # One record may span multiple physical lines when fields are quoted.
        raw = text[start : stream.tell()].rstrip("\r\n")
        if raw.strip():
            yield line, raw, fields


def _metric_value(text: str, line: int, metric: str) -> float | None:
    token = text.strip()
    if token.lower() in MISSING:
        return None
    if NUMBER.fullmatch(token) and math.isfinite(number := float(token)):
        # Tiny nonzero scientific values must not silently appear as measured zeros.
        if number == 0 and any(c in "123456789" for c in token.lower().split("e", 1)[0]):
            raise ValueError(f"第 {line} 行的 {metric} 超出浮点数精度范围")
        return number
    raise ValueError(f"第 {line} 行的 {metric} 不是有效的有限数值")


def parse_csv(content: bytes) -> ParsedCSV:
    records = _records(content)
    header = next(records, None)
    if header is None:
        raise ValueError("文件为空，请选择包含表头的 CSV")
    _, raw_header, fields = header
    columns = [field.strip() for field in fields]
    if "" in columns or len(set(columns)) != len(columns):
        raise ValueError("表头有空列名或重复列名")
    if "epoch" not in columns or len(columns) < 2:
        raise ValueError("表头须包含 epoch 和至少一个指标列")
    epoch_index = columns.index("epoch")
    metrics = [name for name in columns if name != "epoch"]
    rows = []
    seen = set()
    has_value = False
    for line, raw, fields in records:
        if len(fields) != len(columns):
            raise ValueError(f"第 {line} 行有 {len(fields)} 列，表头为 {len(columns)} 列")
        epoch = integer(fields.pop(epoch_index), f"第 {line} 行的 epoch")
        if epoch in seen:
            raise ValueError(f"第 {line} 行的 epoch {epoch} 重复")
        seen.add(epoch)
        values = [
            _metric_value(value, line, name) for name, value in zip(metrics, fields, strict=True)
        ]
        has_value |= any(value is not None for value in values)
        rows.append(Observation(epoch, line, raw, values))
    if not rows or not has_value:
        raise ValueError("CSV 至少需要一条有数值指标的实验记录")
    return ParsedCSV(raw_header, metrics, rows)


def original_fields(raw: str) -> list[str]:
    return next(csv.reader(StringIO(raw, newline=""), strict=True))
