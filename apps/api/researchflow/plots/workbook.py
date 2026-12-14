"""Keep source measurements alongside group statistics and chart metadata."""

import json
from io import BytesIO

from ..export import _safe_cell
from .distributions import quartiles
from .fonts import families
from .models import Plot
from .source_conditions import EXTRA_FIELDS, SOURCE_FIELDS, PlotRun
from .statistics import Data, Trace, representative


def source_column(runs: dict[int, PlotRun], ids: tuple[int, ...], field: str) -> str:
    values = json.dumps([runs[key][field] for key in ids], ensure_ascii=False)
    # Eight long evaluation settings can exceed Excel's 32,767-character cell limit.
    if len(values.encode("utf-16-le")) > 32767 * 2:
        return json.dumps({"column": f"Observations.{field}", "run_ids": ids})
    return values


def append_statistics(stats, plot: Plot, data: Data):
    stats.append(
        [
            "series",
            "metric",
            "epoch",
            "n",
            "mean",
            "sample_sd",
            "standard_error",
            "ci95_lower",
            "ci95_upper",
            "display_half_width",
            "inference",
            "reasons",
            "epoch_min",
            "epoch_max",
            "run_ids",
            *SOURCE_FIELDS,
        ]
    )
    runs = {s.run["id"]: s.run for s in data.samples}
    columns = {}
    for trace in data.traces:
        for i, step in enumerate(trace.steps):
            band = trace.intervals[i]
            ids = band.assessment.ids
            # Each JSON array follows run_ids, including nulls and numeric zero.
            if ids not in columns:
                columns[ids] = [source_column(runs, ids, field) for field in ("id", *SOURCE_FIELDS)]
            if plot.reduced and plot.summary != "epoch":
                step = None
            stats.append(
                [
                    _safe_cell(trace.label),
                    _safe_cell(plot.metric),
                    step,
                    trace.counts[i],
                    trace.means[i],
                    band.sd,
                    band.sem,
                    *(band.ci95 or (None, None)),
                    band.half_width,
                    band.status,
                    "、".join(band.assessment.reasons),
                    *(trace.epoch_range or (None, None)),
                    *columns[ids],
                ]
            )


def append_observations(raw, plot: Plot, data: Data):
    raw.append(
        [
            "run_id",
            "run_name",
            "group",
            "dataset",
            "seed",
            "evaluation",
            "filename",
            "sha256",
            "metric",
            "epoch",
            "value",
            "processed",
            *EXTRA_FIELDS,
            "included",
            "inference",
            "reasons",
        ]
    )
    traces: dict[int, Trace] = {m.run["id"]: t for t in data.traces for m in t.members}
    indexes = {step: i for i, step in enumerate(data.traces[0].steps)}
    for sample in data.samples:
        run = sample.run
        metadata = [
            run["id"],
            run["name"],
            sample.definition.group,
            run["dataset"],
            run["seed"],
            run["evaluation"],
            run["filename"],
            run["sha256"],
            plot.metric,
        ]
        fields = list(map(_safe_cell, metadata))
        extra = [_safe_cell(run[field]) for field in EXTRA_FIELDS]
        trace = traces[run["id"]]
        selected = representative(plot, sample)[0] if plot.reduced else None
        for epoch, value in sample.raw.items():
            processed = sample.values[epoch]
            included = processed is not None and (selected is None or selected == epoch)
            band = trace.intervals[0 if plot.reduced else indexes[epoch]]
            raw.append(
                [
                    *fields,
                    epoch,
                    value,
                    processed,
                    *extra,
                    included,
                    band.status if included else None,
                    "、".join(band.assessment.reasons) if included else None,
                ]
            )


def workbook(plot: Plot, data: Data) -> bytes:
    from openpyxl import Workbook

    book = Workbook(write_only=True)
    append_statistics(book.create_sheet("Statistics"), plot, data)
    if plot.kind == "box":
        summary = book.create_sheet("Quartiles")
        summary.append(["series", "q1", "median", "q3"])
        for trace in data.traces:
            summary.append([_safe_cell(trace.label), *quartiles(plot, trace)])
    append_observations(book.create_sheet("Observations"), plot, data)
    settings = book.create_sheet("Settings")
    for key, value in plot.model_dump().items():
        settings.append([key, _safe_cell(str(value))])
    settings.append(["displayed_interval", plot.displayed_interval])
    settings.append(["resolved_fonts", " / ".join(families(plot))])
    output = BytesIO()
    book.save(output)
    return output.getvalue()
