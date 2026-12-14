"""Build the demonstration figure and tasks through the same public product operations."""

from ..plots import saved
from ..plots.models import Plot, Series
from ..services import figures, planning
from ..workspace.project_resources import Link, link_resource


def project_tasks(project_id: int):
    entries = [
        ("核对两次训练的评估条件", "调研", True),
        ("复查第 100 轮指标来源", "分析", True),
        ("补充不同训练种子的对照实验", "实验", False),
    ]
    for title, stage, done in entries:
        planning.write(planning.Task(title=title, project_id=project_id, stage=stage, done=done))


def comparison_plot(project: int, runs: list[int], metric: str):
    config = Plot(
        series=[Series(id=key) for key in runs],
        metric=metric,
        xlabel="Epoch",
        ylabel="mAP50-95",
        width=6.4,
        height=3,
        dpi=150,
    )
    item = saved.save(saved.SaveRequest(name="验证集指标随训练轮次的变化", config=config))
    key = item["id"]
    link_resource(project, "plots", Link(id=key, linked=True))
    image = figures.register(bytes(saved.snapshot(key).body))
    label = f"{item['name']} · v{item['version']}"
    hashes = [f"{src['name']} · SHA-256 {src['sha256']}" for src in item["sources"]]
    citation = {
        "kind": "plot",
        "id": key,
        "path": f"/plots?saved={key}",
        "label": label,
        "text": "\n".join([metric, *hashes]),
    }
    return f"![图 1　{label}](rf-image:{image['id']})", citation
