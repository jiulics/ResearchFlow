"""Apply per-run transforms to a separate, epoch-indexed series."""

from collections import deque
from math import isfinite
from statistics import fmean

from fastapi import HTTPException

from .models import Plot

Values = dict[int, float | None]


def normalize(raw: Values) -> Values:
    valid = [v for v in raw.values() if v is not None]
    if not valid:
        return raw
    low = min(valid)
    span = max(valid) - low
    if span == 0:
        raise HTTPException(422, "常数序列无法进行 Min–Max 归一化")
    if not isfinite(span):
        raise HTTPException(422, "数值跨度超过归一化范围")
    return {k: None if v is None else (v - low) / span for k, v in raw.items()}


def transform(plot: Plot, raw: Values) -> Values:
    series = normalize(raw) if plot.normalize else raw
    if plot.smoothing == 1:
        return series
    window = deque(maxlen=plot.smoothing)
    result = {}
    for epoch, value in series.items():
        if value is None or epoch - 1 not in result:
            window.clear()
        if value is not None:
            window.append(value)
        result[epoch] = fmean(window) if window else None
    return result


def axis_title(plot: Plot) -> str:
    steps = []
    if plot.normalize:
        steps.append("min-max")
    if plot.smoothing > 1:
        steps.append(f"MA({plot.smoothing})")
    label = plot.ylabel or plot.metric
    return f"{label} [{', '.join(steps)}]" if steps else label
