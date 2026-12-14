"""Surface unmatched citation numbers and decimal figures for manual review."""

import re
from decimal import Decimal, InvalidOperation

CITE = re.compile(r"\[([0-9]+)\]")
FIGURE = re.compile(
    r"(?<![a-zA-Z0-9_.])[-+−]?(?:[0-9]*\.[0-9]+|[0-9]+(?=%|％))"
    r"(?:[eE][+-]?[0-9]{1,3})?[%％]?(?![a-zA-Z0-9_])"
)


def numeric(value):
    if len(value) > 64:
        return None
    try:
        text = value.replace("−", "-")
        if text.endswith(("%", "％")):
            return Decimal(text[:-1]) / 100
        return Decimal(text)
    except InvalidOperation:
        return None


def review(answer, items, calculations):
    references = [int(n) if len(n) < 7 else -1 for n in CITE.findall(answer)]
    valid = sorted({n for n in references if 1 <= n <= len(items)})
    warnings = []
    if not references or len(valid) != len(set(references)):
        warnings.append("引用编号缺失或超出来源范围，请核对原始片段。")
    evidence = "\n".join(items[i - 1]["text"] for i in valid)
    supported = {numeric(value) for value in FIGURE.findall(evidence)}
    for pair in calculations:
        if pair["left"] in valid and pair["right"] in valid and pair["delta"] is not None:
            delta = Decimal(pair["delta"])
            supported.update({delta, -delta})
    figures = list(dict.fromkeys(FIGURE.findall(answer)))
    unmatched = [f for f in figures if numeric(f) is None or numeric(f) not in supported]
    if unmatched:
        warnings.append(
            "以下数字未在所引片段或对应差值中找到，请复核：" + "、".join(unmatched[:12])
        )
    return dict(references=valid, warnings=warnings, figures=len(figures))
