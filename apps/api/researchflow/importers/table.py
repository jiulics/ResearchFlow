"""Preserve each observed step while aligning sparse metric names across a run."""

from ..parser import Observation, ParsedCSV

type SparseRow = tuple[int, int, str, dict[str, float | None]]


def table(records: list[SparseRow]) -> ParsedCSV:
    keys: dict[str, None] = {}
    for _, _, _, values in records:
        keys.update(dict.fromkeys(values))
    if not any(value is not None for *_, values in records for value in values.values()):
        raise ValueError("日志没有可用的数值指标")
    if len(keys) * len(records) > 2_000_000:
        raise ValueError("指标与轮次组合超过 200 万个，请按实验拆分文件")
    metrics = list(keys)
    rows = [
        Observation(step, line, raw, [values.get(key) for key in metrics])
        for step, line, raw, values in records
    ]
    return ParsedCSV("", metrics, rows)
