"""Build evidence from final rows and compare like-for-like observations."""

from decimal import Decimal
from urllib.parse import urlencode

from .. import store


def measure(db, key, metric):
    run = store.summary(db, key)
    fields = run["metrics"]
    if not fields:
        return []
    field = metric or next((m for m in fields if "map50-95" in m.lower()), fields[0])
    conditions = {name: run[name] for name in ("dataset", "seed", "evaluation")}
    snapshot = {"name": run["name"], "sha256": run["sha256"], "metric": field, **conditions}
    description = [
        f"{run['filename']} · SHA-256 {run['sha256']}",
        "，".join(
            f"{label} {value if value is not None else '未填写'}"
            for label, value in zip(("数据集", "种子", "评估"), conditions.values(), strict=True)
        ),
    ]
    if field not in fields:
        description.append(f"未包含 {field} 指标")
        snapshot.update(value=None, epoch=None, line=None, column=None)
        path = f"/experiments?run={key}"
    else:
        snapshot.update(readings(db, run, field, description))
        query = urlencode({"run": key, "metric": field, "epoch": snapshot["epoch"]})
        path = "/experiments?" + query
    return [
        dict(
            kind="run",
            id=key,
            label=f"{run['name']} · {field}",
            text="\n".join(description),
            path=path,
            reading=snapshot,
        )
    ]


def readings(db, run, metric, description):
    valid = []
    for row in store.observations(db, run):
        value = row["values"][metric]
        if value is not None:
            valid.append((value, row["epoch"]))
        last = row["epoch"]
    source = store.source(db, run["id"], last, metric)
    final = source["value"]
    description.append(
        f"{metric} 最终轮 epoch {last}，记录 {source['line']}，"
        f"列 {source['column']}，数值 {final if final is not None else '缺失'}"
    )
    if valid:

        def describe(pair):
            return f"{pair[0]} (epoch {pair[1]})"

        description.append(
            f"有效记录 {len(valid)}，最大 {describe(max(valid))}，"
            f"最小 {describe(min(valid))}，最后有效值 {describe(valid[-1])}"
        )
    return {k: source[k] for k in ("epoch", "line", "column", "value")}


def incompatible(a, b):
    if a["epoch"] is None or b["epoch"] is None or a["metric"] != b["metric"]:
        return "缺少共同指标"
    if a["value"] is None or b["value"] is None:
        return "最终轮读数缺失"
    if a["epoch"] != b["epoch"]:
        return "最终轮次不同"
    for key, label in (("dataset", "数据集"), ("evaluation", "评估设置")):
        if a[key] and b[key] and a[key] != b[key]:
            return label + "不同"
    return ""


def compare(left, right):
    a, b = left["reading"], right["reading"]
    reason = incompatible(a, b)
    notes = []
    delta = None
    if reason:
        notes.append(reason + "，未计算差值")
    else:
        delta = str(Decimal(str(a["value"])) - Decimal(str(b["value"])))
        for key, label in (("dataset", "数据集"), ("evaluation", "评估设置"), ("seed", "训练种子")):
            if a[key] in (None, "") or b[key] in (None, ""):
                notes.append(label + "未填全")
        if a["seed"] is not None and b["seed"] is not None and a["seed"] != b["seed"]:
            notes.append("训练种子不同")
    return dict(left=left["ref"], right=right["ref"], delta=delta, notes=notes)


def differences(items):
    rows = [
        dict(ref=i, reading=item["reading"]) for i, item in enumerate(items, 1) if "reading" in item
    ]
    return [compare(rows[0], row) for row in rows[1:]]


def render(items, comparisons):
    lines = []
    for pair in comparisons:
        i, j = pair["left"], pair["right"]
        a, b = items[i - 1]["reading"], items[j - 1]["reading"]
        message = f"{a['name']} [{i}] − {b['name']} [{j}]"
        if pair["delta"] is not None:
            message += (
                f" · {a['metric']} · epoch {a['epoch']}，"
                f"{a['value']} − {b['value']} = {pair['delta']}"
            )
        lines.append(" · ".join([message, *pair["notes"]]))
    return "\n\n".join(lines)
