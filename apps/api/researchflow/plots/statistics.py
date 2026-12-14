"""Aggregate at fixed epochs or reduce within each run before grouping."""

from collections import defaultdict
from dataclasses import dataclass
from statistics import mean

from fastapi import HTTPException

from .. import store
from .intervals import Interval, uncertainty
from .models import Plot, Series
from .source_conditions import Assessment, EpochRange, PlotRun, assess, load_run
from .transforms import Values, transform


@dataclass
class Sample:
    definition: Series
    run: PlotRun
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
    epoch_range: EpochRange = None
    reasons: tuple[str, ...] = ()


@dataclass
class Data:
    samples: list[Sample]
    traces: list[Trace]
    warnings: list[str]


def read(plot: Plot) -> list[Sample]:
    runs = []
    with store.database() as db:
        for item in plot.series:
            run = load_run(db, item.id)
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
    reduced = [representative(plot, member) for member in group] if plot.reduced else []
    if reduced and plot.summary == "last":
        epochs = [step for step, value in reduced if value is not None and step is not None]
        if epochs:
            trace.epoch_range = (min(epochs), max(epochs))
    # A long curve repeats the same few subsets of available runs.
    checks: dict[tuple[int, ...], Assessment] = {}
    for step in steps:
        values = [v for _, v in reduced] if reduced else [s.values.get(step) for s in group]
        observed = [v for v in values if v is not None]
        trace.counts.append(len(observed))
        center = mean(observed) if observed else None
        trace.means.append(center)
        runs = [member.run for member, v in zip(group, values, strict=True) if v is not None]
        ids = tuple(run["id"] for run in runs)
        if ids not in checks:
            checks[ids] = assess(runs, trace.epoch_range)
        trace.intervals.append(uncertainty(plot.displayed_interval, observed, center, checks[ids]))
    trace.reasons = tuple(dict.fromkeys(r for check in checks.values() for r in check.reasons))
    return trace


def cautions(runs: list[Sample]) -> list[str]:
    if len(runs) < 2:
        return []
    result = []
    for key, title in [("dataset", "数据集"), ("evaluation", "评估设置")]:
        items = {sample.run[key] for sample in runs}
        if None in items or len(items) > 1:
            result.append(
                "所选实验的" + title + ("未记录" if items == {None} else "未填全或不一致")
            )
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
    warnings = cautions(samples) if len(labels) > 1 else []
    for key, group in labels.items():
        sample = group[0]
        title = key if isinstance(key, str) else sample.definition.label or sample.run["name"]
        if any(t.label == title for t in traces):
            title = f"{title} (#{sample.run['id']})"
        trace = compute_trace(plot, title, group, steps)
        if trace.reasons:
            message = "、".join(trace.reasons)
            if any(band.assessment.blocked for band in trace.intervals):
                message += "。受影响的统计点不估算标准误与置信区间"
            warnings.append(f"{title} 的统计点中，{message}")
        traces.append(trace)
    if not any(any(trace.counts) for trace in traces):
        raise HTTPException(422, "所选指标或轮次没有有效数值")
    if any(not any(t.counts) for t in traces):
        warnings.append("部分实验没有有效数值")
    return Data(samples, traces, warnings)
