"""Keep source measurements alongside group statistics and chart metadata."""

from io import BytesIO

from ..export import _safe_cell
from .distributions import quartiles
from .fonts import families
from .models import Plot
from .statistics import Data


def workbook(plot: Plot, data: Data) -> bytes:
    from openpyxl import Workbook

    book = Workbook(write_only=True)
    stats = book.create_sheet("Statistics")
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
        ]
    )
    for trace in data.traces:
        for i, step in enumerate(trace.steps):
            band = trace.intervals[i]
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
                ]
            )
    if plot.kind == "box":
        summary = book.create_sheet("Quartiles")
        summary.append(["series", "q1", "median", "q3"])
        for trace in data.traces:
            summary.append([_safe_cell(trace.label), *quartiles(plot, trace)])
    raw = book.create_sheet("Observations")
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
        ]
    )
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
        for epoch, value in sample.raw.items():
            raw.append([*fields, epoch, value, sample.values[epoch]])
    settings = book.create_sheet("Settings")
    for key, value in plot.model_dump().items():
        settings.append([key, _safe_cell(str(value))])
    settings.append(["displayed_interval", plot.displayed_interval])
    settings.append(["resolved_fonts", " / ".join(families(plot))])
    output = BytesIO()
    book.save(output)
    return output.getvalue()
