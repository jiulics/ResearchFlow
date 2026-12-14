"""Assemble a working project using public samples and the regular application services."""

from hashlib import sha256
from urllib.parse import urlencode

from .. import store
from ..library.files import add_version
from ..library.models import PaperData
from ..library.papers import create_paper
from ..parser import parse_csv
from ..services.assistant import Query, ask
from ..services.documents import Draft, save
from ..workspace import projects
from .article import AUTHOR, CONDITION, TITLE, article
from .outputs import comparison_plot, project_tasks

METRIC = "metrics/mAP50-95(B)"


def add_runs(db, logs):
    keys = []
    for name, data in logs.items():
        metadata = {
            "name": name,
            "filename": "results.csv",
            "seed": 42,
            "dataset": "Orchard-demo",
            "evaluation": "验证集 · 目标检测 · 输入尺寸 640 × 640",
        }
        keys.append(store.add_run(db, metadata, data, parse_csv(data))["id"])
    return keys


def add_paper(db, logs, project, runs):
    doc, source, translated = article(logs)
    paper = create_paper(
        db,
        PaperData(
            title=TITLE,
            authors=[AUTHOR],
            abstract=CONDITION,
            notes="合成案例 · 随附中文对照译文",
            status="reading",
            favorite=True,
            project_ids=[project],
            run_ids=runs,
        ),
    )
    pid = paper["id"]
    version = add_version(db, pid, doc)
    text = "\n\n".join(source)
    fingerprint = sha256(("example-zh\n" + text).encode()).hexdigest()
    db.execute(
        """INSERT INTO translations VALUES(?,1,?,'中文',?,?,CURRENT_TIMESTAMP)""",
        (doc.sha256, fingerprint, text, "\n\n".join(translated)),
    )
    index = source.index(CONDITION)
    query = urlencode(
        dict(
            version=version,
            page=1,
            paragraph=index + 1,
            digest=sha256(CONDITION.encode()).hexdigest(),
            language="中文",
        )
    )
    reference = {
        "kind": "paper",
        "id": pid,
        "label": TITLE + " · 第 1 页",
        "text": CONDITION,
        "path": f"/reader/{pid}?{query}",
    }
    return reference, translated[index]


def documents(project, ref, translated, runs, answer):
    note = save(
        Draft(
            kind="note",
            title="对照实验前先核对哪些条件？",
            project_id=project,
            papers=[ref["id"]],
            runs=runs,
            body=f"## 实验设计\n\n> {CONDITION}\n\n{translated}\n\n## 复现笔记\n\n先核对验证集和种子，再比较曲线。",
            evidence=[ref],
        )
    )
    image, figure = comparison_plot(project, runs, METRIC)
    (pair,) = answer["details"]["comparisons"]
    a, b = [item["reading"] for item in answer["evidence"]]
    body = (
        f"## 第 {a['epoch']} 轮的验证结果\n\n"
        f"Augment 与 Baseline 的 mAP50-95 相差 **{pair['delta']}**。\n\n"
        "| 实验 | 轮次 | mAP50-95 | CSV 行 | CSV 列 |\n"
        "| :--- | ---: | ---: | ---: | ---: |\n"
        f"| Augment [1] | {a['epoch']} | {a['value']} | {a['line']} | {a['column']} |\n"
        f"| Baseline [2] | {b['epoch']} | {b['value']} | {b['line']} | {b['column']} |\n\n"
        "## 评估条件与训练曲线\n\n两次训练使用相同的验证集划分和训练种子 [3]。"
        "图 1 展示每轮的验证结果 [4]。\n\n"
        f"{image}\n\n"
        "## 下一步\n\n这组数据是合成示例。每组只有一个种子，还需要更换训练种子并重复实验，观察差值的波动。"
    )
    report = save(
        Draft(
            kind="report",
            title="果园目标检测 · 实验简报",
            body=body,
            project_id=project,
            papers=[ref["id"]],
            runs=runs,
            evidence=[*answer["evidence"], ref, figure],
        )
    )
    return note["id"], report["id"], figure["id"]


def prepare(logs):
    with store.database() as db:
        runs = add_runs(db, logs)
        project = projects.save(
            db,
            projects.ProjectCreate(
                name="果园目标检测 · 合成示例",
                description="从论文中的评估条件追到训练日志。",
                run_ids=runs,
            ),
        )["id"]
        ref, translated = add_paper(db, logs, project, runs)
    analysis = ask(
        Query(
            question="两次训练最后一轮的指标相差多少？",
            project_id=project,
            papers=[],
            runs=runs,
            metric=METRIC,
        )
    )
    project_tasks(project)
    note, report, plot = documents(project, ref, translated, runs, analysis)
    return dict(
        project=project,
        reader=ref["path"],
        note=note,
        report=report,
        plot=plot,
        runs=runs,
        analysis=analysis["id"],
    )
