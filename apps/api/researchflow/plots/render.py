"""Render the preview and publication files from the same figure specification."""

from io import BytesIO
from threading import Lock

from fastapi import HTTPException

from .distributions import box, categories, heatmap
from .intervals import CAPTIONS
from .models import Plot
from .statistics import Data, Trace
from .transforms import axis_title

# Matplotlib font caches and style contexts are shared across API worker threads.
LOCK = Lock()
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]


def line(ax, trace: Trace, plot: Plot, index: int, color: str):
    import numpy as np

    x = []
    y = []
    deviation = []
    for step, value, band in zip(trace.steps, trace.means, trace.intervals, strict=True):
        if x and step > x[-1] + 1:
            x.append(x[-1] + 1)
            y.append(None)
            deviation.append(None)
        x.append(step)
        y.append(value)
        deviation.append(band.half_width)
    center = np.asarray(y, dtype=float)
    spread = np.asarray(deviation, dtype=float)
    marker = MARKERS[index]
    ax.plot(
        x,
        center,
        label=trace.label,
        color=color,
        linewidth=plot.line_width,
        marker=marker if plot.markers or plot.kind == "scatter" else None,
        linestyle="none" if plot.kind == "scatter" else "-",
        markersize=4,
    )
    if not plot.markers and plot.kind != "scatter":
        present = np.isfinite(np.r_[np.nan, center, np.nan])
        isolated = present[1:-1] & ~present[:-2] & ~present[2:]
        ax.scatter(np.asarray(x)[isolated], center[isolated], color=color, marker=marker, s=15)
    if np.isfinite(spread).any():
        mask = np.isfinite(spread)
        if plot.kind == "line":
            ax.fill_between(
                x, center - spread, center + spread, color=color, alpha=0.16, linewidth=0
            )
            # fill_between cannot display the width of an isolated valid epoch.
            padded = np.r_[False, mask, False]
            mask = mask & ~padded[:-2] & ~padded[2:]
        if mask.any():
            ax.errorbar(
                np.asarray(x)[mask],
                center[mask],
                yerr=spread[mask],
                color=color,
                alpha=0.8,
                fmt="none",
                capsize=2,
            )


def draw(ax, plot: Plot, data: Data):
    from matplotlib.ticker import MaxNLocator

    if plot.kind == "heatmap":
        heatmap(ax, plot, data)
        return
    ax.set_axisbelow(True)
    if plot.grid:
        ax.grid(axis="y", color="#dadfe7", linewidth=0.65, linestyle="--")
    for i, trace in enumerate(data.traces):
        color = plot.palette[i % len(plot.palette)]
        if not plot.reduced:
            line(ax, trace, plot, i, color)
        elif plot.kind == "box":
            box(ax, plot, trace, i, color)
        elif trace.means[0] is not None:
            ax.bar(
                i,
                trace.means[0],
                width=0.64,
                yerr=trace.intervals[0].half_width,
                capsize=4,
                color=color,
            )
    if not plot.reduced:
        ax.xaxis.set_major_locator(MaxNLocator(nbins=7, integer=True))
        if plot.legend == "inside":
            ax.legend(loc="best", frameon=False)
        elif plot.legend == "top":
            ax.legend(
                loc="lower center",
                bbox_to_anchor=(0.5, 1.0),
                ncols=min(max(1, int(plot.width / 2.2)), 3, len(data.traces)),
                frameon=False,
                fontsize=max(7, plot.font_size - 1),
            )
    else:
        categories(ax, data)
    ax.set_xlabel(plot.xlabel or ("Epoch / Step" if not plot.reduced else ""))
    ax.set_ylabel(axis_title(plot))
    ax.spines[["top", "right"]].set_visible(False)


def render(plot: Plot, data: Data, fmt: str, *, scale: dict | None = None) -> bytes:
    from matplotlib import font_manager, rc_context
    from matplotlib.figure import Figure

    if fmt in ("png", "tiff") and plot.width * plot.height * plot.dpi**2 > 32_000_000:
        raise HTTPException(422, "图像超过 3200 万像素，请降低分辨率或减小尺寸")
    out = BytesIO()
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    family = next(
        (f for f in ("Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "PingFang SC") if f in fonts),
        "DejaVu Sans",
    )
    config = {
        "font.family": [family],
        "font.size": plot.font_size,
        "text.parse_math": False,
        "text.usetex": False,
        "axes.unicode_minus": False,
        "pdf.fonttype": 42,
        "svg.fonttype": "path",
    }
    with LOCK, rc_context(config):
        fig = Figure(figsize=(plot.width, plot.height), layout="constrained")
        if plot.title:
            fig.suptitle(plot.title)
        if plot.displayed_interval in CAPTIONS and any(
            band.half_width is not None for trace in data.traces for band in trace.intervals
        ):
            fig.supxlabel(
                CAPTIONS[plot.displayed_interval],
                x=0.98,
                ha="right",
                fontsize=max(7, plot.font_size - 2),
                color="#485566",
            )
        ax = fig.subplots()
        draw(ax, plot, data)
        # Vector dimensions are defined in points. Raster DPI applies only to pixel exports.
        options = {"pil_kwargs": {"compression": "tiff_lzw"}} if fmt == "tiff" else {}
        fig.savefig(out, format=fmt, dpi=plot.dpi if fmt in ("png", "tiff") else 100, **options)
        if scale is not None:
            area = ax.get_position()
            low, high = ax.get_xlim()
            scale.update(left=area.x0, right=area.x1, low=float(low), high=float(high))
            if plot.kind == "heatmap":
                scale.update(top=1 - area.y1, bottom=1 - area.y0, steps=data.traces[0].steps)
        fig.clear()
    return out.getvalue()
