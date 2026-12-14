"""Uncertainty of the arithmetic mean across independent runs, never across epochs."""

from dataclasses import dataclass
from functools import lru_cache
from math import cos, isfinite, pi, sin, sqrt, tan
from statistics import stdev

from fastapi import HTTPException

from ..schemas import Run

CAPTIONS = {"sd": "Mean ± SD", "sem": "Mean ± SEM", "ci95": "Mean · 95% CI (Student t)"}


def cosine_integral(theta: float, power: int) -> float:
    """Integral of cos(x)^power from 0 to theta by reduction in steps of two."""
    value = sin(theta) if power % 2 else theta
    for k in range(2 + power % 2, power + 1, 2):
        value = (sin(theta) * cos(theta) ** (k - 1) + (k - 1) * value) / k
    return value


@lru_cache(maxsize=8)
def t975(df: int) -> float:
    """Invert Student's t CDF after substituting t = sqrt(df) tan(theta)."""
    if not 1 <= df <= 7:
        raise ValueError("Expected 2 through 8 observations")
    low, high = 0.0, pi / 2
    target = 0.95 * cosine_integral(high, df - 1)
    for _ in range(55):
        mid = (low + high) / 2
        if cosine_integral(mid, df - 1) < target:
            low = mid
        else:
            high = mid
    return sqrt(df) * tan((low + high) / 2)


@dataclass(frozen=True, slots=True)
class Interval:
    status: str
    sd: float | None = None
    sem: float | None = None
    ci95: tuple[float, float] | None = None
    half_width: float | None = None


INSUFFICIENT = Interval("insufficient_n")


def uncertainty(mode: str, values: list[float], center: float | None, runs: list[Run]) -> Interval:
    n = len(values)
    if n < 2 or center is None:
        return INSUFFICIENT
    try:
        sd = stdev(values)
    except OverflowError as exc:
        raise HTTPException(422, "数值跨度过大，无法计算样本标准差") from exc
    width = sd if mode == "sd" else None
    seeds = [run["seed"] for run in runs if run["seed"] is not None]
    if len(set(seeds)) < len(seeds):
        return Interval("duplicate_seed", sd, half_width=width)
    if len({run["sha256"] for run in runs}) < n:
        return Interval("duplicate_file", sd, half_width=width)
    sem = sd / sqrt(n)
    margin = t975(n - 1) * sem
    bounds = (center - margin, center + margin)
    if not all(map(isfinite, bounds)):
        raise HTTPException(422, "数值跨度过大，无法计算置信区间")
    if mode == "sem":
        width = sem
    if mode == "ci95":
        width = margin
    status = "assumed_independent" if len(seeds) == n else "unverified_seed"
    return Interval(status, sd, sem, bounds, width)
