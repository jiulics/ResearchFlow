"""Chart types with categorical axes and a shared per-run summary rule."""

from .models import Plot
from .statistics import Data, Trace, representative
from .transforms import axis_title


def categories(ax, data: Data):
    names = [t.label for t in data.traces]
    rotate = len(names) > 4 or max(map(len, names)) > 12
    ax.set_xticks(
        range(len(names)),
        names,
        rotation=28 if rotate else 0,
        ha="right" if rotate else "center",
    )
    ax.set_xlim(-0.55, len(names) - 0.45)


def summarize_box(plot: Plot, trace: Trace) -> list[float]:
    values = [representative(plot, s)[1] for s in trace.members]
    return [v for v in values if v is not None]


def quartiles(plot: Plot, trace: Trace) -> list[float | None]:
    import numpy as np

    valid = summarize_box(plot, trace)
    return np.percentile(valid, [25, 50, 75]).tolist() if valid else [None] * 3


def box(ax, plot: Plot, trace: Trace, index: int, color: str):
    import numpy as np

    values = summarize_box(plot, trace)
    if not values:
        return
    if len(values) >= 2:
        ax.boxplot(
            [values],
            positions=[index],
            manage_ticks=False,
            showfliers=False,
            widths=0.5,
            whis=1.5,
            patch_artist=True,
            boxprops={"facecolor": color, "alpha": 0.23, "edgecolor": color},
            whiskerprops={"color": color},
            capprops={"color": color},
            medianprops={"color": color, "linewidth": plot.line_width},
        )
    # Show all individual runs including fliers with deterministic horizontal offsets.
    offset = np.linspace(-0.1, 0.1, len(values)) if len(values) > 1 else np.array([0.0])
    ax.scatter(index + offset, values, color=color, edgecolor="white", linewidths=0.6, zorder=4)


def heatmap(ax, plot: Plot, data: Data):
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap

    steps = data.traces[0].steps
    matrix = np.asarray([t.means for t in data.traces], dtype=float)
    gradient = LinearSegmentedColormap.from_list("runs", ["#e9effa", plot.palette[0]])
    gradient = gradient.with_extremes(bad="#c9cdd3")
    # A cell is one observed step. Use its label rather than stretching gaps to zero.
    mesh = ax.pcolormesh(matrix, cmap=gradient, rasterized=matrix.size > 5000)
    ax.set_ylim(len(data.traces), 0)
    ticks = np.linspace(0, len(steps) - 1, min(7, len(steps)), dtype=int)
    ax.set_xticks(ticks + 0.5, [steps[i] for i in ticks])
    ax.set_yticks(np.arange(len(data.traces)) + 0.5, [t.label for t in data.traces])
    ax.set_xlabel(plot.xlabel or "Epoch / Step")
    bar = ax.figure.colorbar(mesh, ax=ax, pad=0.025)
    bar.set_label(axis_title(plot))
    ax.spines[:].set_visible(False)
    bar.outline.set_visible(False)
