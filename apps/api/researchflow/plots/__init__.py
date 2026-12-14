"""Scientific plotting API. The same aggregation drives previews, charts and data exports."""

from base64 import b64encode

from fastapi import APIRouter, HTTPException, Response

from . import fonts
from .distributions import quartiles
from .models import Export, Plot
from .render import render
from .saved import router as saved_router
from .source_conditions import source_fields
from .statistics import aggregate, read, representative
from .styles import router as styles_router
from .workbook import workbook

router = APIRouter(prefix="/api/plots", tags=["Plots"])
router.include_router(saved_router)
router.include_router(styles_router)
MEDIA = {
    "svg": "image/svg+xml",
    "pdf": "application/pdf",
    "png": "image/png",
    "tiff": "image/tiff",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@router.post("/preview")
def preview(plot: Plot) -> dict:
    data = aggregate(plot, read(plot))
    scale = {}
    image = b64encode(render(plot, data, "svg", scale=scale)).decode("ascii")
    stats = []
    for trace in data.traces:
        i = next((j for j in reversed(range(len(trace.counts))) if trace.counts[j]), -1)
        step = trace.steps[i] if i >= 0 and (not plot.reduced or plot.summary == "epoch") else None
        band = trace.intervals[i]
        stats.append(
            {
                "label": trace.label,
                "quartiles": quartiles(plot, trace) if plot.kind == "box" else None,
                "members": [
                    {
                        "id": member.run["id"],
                        **source_fields(member.run),
                        "included": member.run["id"] in band.assessment.ids,
                        "step": representative(plot, member)[0] if plot.reduced else step,
                    }
                    for member in trace.members
                ],
                "step": step,
                "n": trace.counts[i],
                "mean": trace.means[i],
                "sd": band.sd,
                "sem": band.sem,
                "ci95": band.ci95,
                "half_width": band.half_width,
                "inference": band.status,
                "reasons": band.assessment.reasons,
                "epoch_range": trace.epoch_range,
            }
        )
    stack = fonts.families(plot)
    return {
        "image": image,
        "statistics": stats,
        "warnings": [*data.warnings, *fonts.warnings(plot, data, stack)],
        "scale": scale,
        "fonts": stack,
    }


@router.post("/trace")
def trace_data(plot: Plot, run_id: int) -> list[dict]:
    series = [s for s in plot.series if s.id == run_id]
    if not series:
        raise HTTPException(422, "所选实验未参与绘图")
    (sample,) = read(plot.model_copy(update={"series": series}))
    return [{"epoch": k, "raw": v, "processed": sample.values[k]} for k, v in sample.raw.items()]


@router.post("/export", response_class=Response)
def export_plot(plot: Export) -> Response:
    data = aggregate(plot, read(plot))
    fmt = plot.format
    body = workbook(plot, data) if fmt == "xlsx" else render(plot, data, fmt)
    return Response(
        body,
        media_type=MEDIA[fmt],
        headers={"Content-Disposition": f'attachment; filename="researchflow.{fmt}"'},
    )
