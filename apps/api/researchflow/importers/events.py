"""Validate TFRecord checksums, retaining each scalar's event and summary position."""

import json
import math
import struct
from collections.abc import Iterator

from ..parser import MAX_SAFE_INT, ParsedCSV
from .table import table


def records(content: bytes) -> Iterator[tuple[int, int, bytes]]:
    from tensorboard.compat.tensorflow_stub.pywrap_tensorflow import masked_crc32c

    offset = 0
    line = 0
    while offset < len(content):
        line += 1
        if len(content) - offset < 16:
            raise ValueError(f"事件记录 {line} 不完整")
        length, crc = struct.unpack_from("<QI", content, offset)
        end = offset + 12 + length
        if end + 4 > len(content) or masked_crc32c(content[offset : offset + 8]) != crc:
            raise ValueError(f"事件记录 {line} 长度校验失败")
        payload = content[offset + 12 : end]
        if masked_crc32c(payload) != struct.unpack_from("<I", content, end)[0]:
            raise ValueError(f"事件记录 {line} 内容校验失败")
        yield line, offset, payload
        offset = end + 4


def scalar(item) -> float | None:
    if item.HasField("simple_value"):
        return float(item.simple_value)
    if not item.HasField("tensor"):
        return None
    tensor = item.tensor
    if tensor.tensor_shape.unknown_rank or any(dim.size != 1 for dim in tensor.tensor_shape.dim):
        return None
    # Fixed-width scalar types only. Never allocate arrays from uploaded shape metadata.
    types = {
        1: ("f", "float_val"),
        2: ("d", "double_val"),
        3: ("i", "int_val"),
        9: ("q", "int64_val"),
    }
    if tensor.dtype not in types:
        return None
    code, field = types[tensor.dtype]
    if tensor.tensor_content:
        if len(tensor.tensor_content) != struct.calcsize("<" + code):
            raise ValueError(f"指标 {item.tag} 的标量字节数无效")
        return float(struct.unpack("<" + code, tensor.tensor_content)[0])
    values = getattr(tensor, field)
    return float(values[0]) if len(values) == 1 else None


def merged(content: bytes) -> dict:
    from google.protobuf.message import DecodeError
    from tensorboard.compat.proto.event_pb2 import Event

    rows = {}
    for line, offset, payload in records(content):
        try:
            event = Event.FromString(payload)
        except DecodeError as exc:
            raise ValueError(f"事件记录 {line} 无法解码") from exc
        for position, item in enumerate(event.summary.value, 1):
            value = scalar(item)
            if value is None:
                continue
            if not item.tag.strip() or not 0 <= event.step <= MAX_SAFE_INT:
                raise ValueError(f"事件记录 {line} 的 tag 或 step 无效")
            row = rows.setdefault(event.step, {})
            if item.tag in row:
                raise ValueError(f"step {event.step} 的指标 {item.tag} 重复")
            row[item.tag] = {
                "event": line,
                "offset": offset,
                "summary": position,
                "step": event.step,
                "tag": item.tag,
                "value": str(value),
            }
    return rows


def parse_events(content: bytes) -> ParsedCSV:
    rows = []
    for step, entries in merged(content).items():
        first = next(iter(entries.values()))
        values = {key: float(item["value"]) for key, item in entries.items()}
        readings = {k: v if math.isfinite(v) else None for k, v in values.items()}
        rows.append((step, first["event"], json.dumps(entries), readings))
    return table(rows)
