"""Check replication assumptions on the runs actually contributing to one statistic."""

import json
import sqlite3
from dataclasses import dataclass

from .. import store
from ..schemas import Run

EXTRA_FIELDS = ("fold", "link_seed", "resampling_seed")
CONDITIONS = {
    "dataset": "数据集",
    "evaluation": "评估设置",
    "fold": "交叉验证折次",
    "link_seed": "链路种子",
    "resampling_seed": "重采样种子",
}
SOURCE_FIELDS = ("seed", *CONDITIONS)
EpochRange = tuple[int, int] | None


class PlotRun(Run):
    fold: int | None
    link_seed: int | None
    resampling_seed: int | None


def load_run(db: sqlite3.Connection, key: int) -> PlotRun:
    run = store.summary(db, key)
    for field in ("dataset", "evaluation"):
        run[field] = (run[field] or "").strip() or None
    row = db.execute("SELECT metadata FROM run_meta WHERE run_id = ?", (key,)).fetchone()
    extra = json.loads(row[0]) if row else {}
    return PlotRun(
        **run,
        fold=extra.get("fold"),
        link_seed=extra.get("link_seed"),
        resampling_seed=extra.get("resampling_seed"),
    )


def source_fields(run: PlotRun) -> dict:
    return {key: run[key] for key in SOURCE_FIELDS}


@dataclass(frozen=True, slots=True)
class Assessment:
    ids: tuple[int, ...]
    status: str
    reasons: tuple[str, ...] = ()

    @property
    def blocked(self) -> bool:
        return self.status in ("duplicate_seed", "duplicate_file", "mixed_conditions")


def disagreements(runs: list[PlotRun]) -> list[str]:
    conflicts = []
    for key, title in CONDITIONS.items():
        recorded = [r[key] for r in runs if r[key] is not None]
        if len(set(recorded)) > 1:
            conflicts.append(title + "不一致")
        if 0 < len(recorded) < len(runs):
            conflicts.append(title + "部分未记录")
    return conflicts


def assess(runs: list[PlotRun], epoch_range: EpochRange) -> Assessment:
    ids = tuple(r["id"] for r in runs)
    if len(ids) < 2:
        return Assessment(ids, "insufficient_n")
    conflicts = disagreements(runs)
    reasons = conflicts.copy()
    status = "mixed_conditions" if conflicts else "assumed_independent"
    for key in ("dataset", "evaluation"):
        if all(r[key] is None for r in runs):
            reasons.append(CONDITIONS[key] + "未记录")
    seeds = [r["seed"] for r in runs if r["seed"] is not None]
    if len(seeds) < len(ids):
        reasons.append("训练种子部分未记录" if seeds else "训练种子未记录")
        if not conflicts:
            status = "unverified_seed"
    if len({r["sha256"] for r in runs}) < len(ids):
        status = "duplicate_file"
        reasons.append("实验源文件重复")
    if len(set(seeds)) < len(seeds):
        status = "duplicate_seed"
        reasons.append("训练种子重复")
    if epoch_range and epoch_range[0] != epoch_range[1]:
        reasons.append(
            f"按各次实验的最后有效值汇总，实际轮次为 {epoch_range[0]} 至 {epoch_range[1]}"
        )
    return Assessment(ids, status, tuple(reasons))
