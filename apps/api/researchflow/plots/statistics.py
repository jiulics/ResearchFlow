"""Aggregate at fixed epochs or reduce within each run before grouping."""

from collections import defaultdict
from dataclasses import dataclass
from statistics import mean

from fastapi import HTTPException

from .. import store
from ..schemas import Run
from .intervals import Interval, uncertainty
from .models import Plot, Series
from .transforms import Values, transform


@dataclass
class Sample:
    definition: Series
    run: Run
    raw: Values
    values: Values


@dataclass
class Trace:
    label: str
    steps: list[int]
    means: list[float | None]
    intervals: list[Interval]
    counts: list[int]
    members: list[Sample]


@dataclass
class Data:
    samples: list[Sample]
    traces: list[Trace]
    warnings: list[str]


def read(plot: Plot) -> list[Sample]:
    runs = []
    with store.database() as db:
        for item in plot.series:
            run = store.summary(db, item.id)
            if plot.metric not in run["metrics"]:
                raise HTTPException(422, f"{run['name']} 未记录 {plot.metric}")
            values = {
                row["epoch"]: row["values"][plot.metric] for row in store.observations(db, run)
            }
            runs.append(Sample(item, run, values, transform(plot, values)))
    return runs


def representative(plot: Plot, run: Sample) -> tuple[int | None, float | None]:
    if plot.summary == "epoch":
        return plot.epoch, run.values.get(plot.epoch)
    valid = [(k, v) for k, v in run.values.items() if v is not None]
    if not valid:
        return None, None
    if plot.summary == "last":
        return valid[-1]
    if plot.summary == "mean":
        return None, mean(v for _, v in valid)
    choose = max if plot.summary == "max" else min
    return choose(valid, key=lambda pair: pair[1])


def compute_trace(plot: Plot, label: str, group: list[Sample], steps: list[int]) -> Trace:
    trace = Trace(label, steps, [], [], [], group)
    for step in steps:
        values = [
            item.values.get(step) if not plot.reduced else representative(plot, item)[1]
            for item in group
        ]
        observed = [v for v in values if v is not None]
        trace.counts.append(len(observed))
        center = mean(observed) if observed else None
        trace.means.append(center)
        runs = [member.run for member, v in zip(group, values, strict=True) if v is not None]
        trace.intervals.append(uncertainty(plot.displayed_interval, observed, center, runs))
    return trace


def cautions(runs: list[Sample]) -> list[str]:
    if len(runs) < 2:
        return []
    result = []
    for key, title in [("dataset", "数据集"), ("evaluation", "评估设置")]:
        items = {sample.run[key] for sample in runs}
        if None in items or len(items) > 1:
            result.append(title + "未填全或不一致")
    if len({sample.run["sha256"] for sample in runs}) < len(runs):
        result.append("选中实验包含相同文件")
    return result


def aggregate(plot: Plot, samples: list[Sample]) -> Data:
    steps = sorted({step for sample in samples for step in sample.values})
    if plot.reduced:
        steps = [plot.epoch if plot.summary == "epoch" else 0]
    labels = defaultdict(list)
    for sample in samples:
        item = sample.definition
        group = item.group if plot.grouped else ""
        labels[group or item.id].append(sample)
    traces = []
    warnings = cautions(samples)
    for key, group in labels.items():
        sample = group[0]
        title = key if isinstance(key, str) else sample.definition.label or sample.run["name"]
        if any(t.label == title for t in traces):
            title = f"{title} (#{sample.run['id']})"
        seeds = {s.run["seed"] for s in group}
        if len(group) > 1 and (None in seeds or len(seeds) < len(group)):
            warnings.append(f"{title} 的训练种子重复或未填全")
        trace = compute_trace(plot, title, group, steps)
        if plot.displayed_interval in ("sem", "ci95") and any(
            band.status.startswith("duplicate_") for band in trace.intervals
        ):
            warnings.append(f"{title} 存在相同训练种子或文件，受影响的统计点不估算标准误与置信区间")
        traces.append(trace)
    if not any(any(trace.counts) for trace in traces):
        raise HTTPException(422, "所选指标或轮次没有有效数值")
    if any(not any(t.counts) for t in traces):
        warnings.append("部分实验没有有效数值")
    return Data(samples, traces, warnings)
