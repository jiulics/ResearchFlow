"""Select installed typefaces consistently for preview, saved figures and export."""

import re

from .models import Plot
from .statistics import Data

CHINESE_SANS = (
    "Microsoft YaHei",
    "Noto Sans CJK SC",
    "Noto Sans SC",
    "Source Han Sans CN",
    "PingFang SC",
    "SimHei",
    "WenQuanYi Micro Hei",
    "Noto Sans CJK JP",
)
# SimSun's embedded bitmap strikes leave 7–8 pt labels blank in some Agg exports.
# Prefer outline fonts for both SVG previews and raster files.
CHINESE_SERIF = (
    "STSong",
    "Noto Serif CJK SC",
    "Noto Serif SC",
    "Source Han Serif CN",
    "Songti SC",
    "STZhongsong",
    "FangSong",
    "STFangsong",
    "Noto Serif CJK JP",
)
LATIN_SANS = ("Arial", "Liberation Sans", "DejaVu Sans")
LATIN_SERIF = ("Times New Roman", "Liberation Serif", "DejaVu Serif")


def choose(family: str, installed: set[str]) -> list[str]:
    serif = family == "serif"
    chinese = CHINESE_SERIF + CHINESE_SANS if serif else CHINESE_SANS + CHINESE_SERIF
    latin = LATIN_SERIF if serif else LATIN_SANS
    if family == "auto":
        latin = ("DejaVu Sans",)
    primary = next((name for name in latin if name in installed), latin[-1])
    fallback = next((name for name in chinese if name in installed), None)
    if not fallback:
        return [primary]
    return [fallback, primary] if family == "auto" else [primary, fallback]


def families(plot: Plot) -> list[str]:
    from matplotlib import font_manager

    return choose(plot.font_family, {entry.name for entry in font_manager.fontManager.ttflist})


def warnings(plot: Plot, data: Data, stack: list[str]) -> list[str]:
    if len(stack) > 1:
        return []
    labels = [plot.title, plot.xlabel, plot.ylabel or plot.metric]
    if plot.legend != "hide" or plot.reduced or plot.kind == "heatmap":
        labels.extend(trace.label for trace in data.traces)
    if re.search(r"[\u3400-\u9fff]", "".join(labels)):
        return ["未识别到中文字体，请在系统中安装中文字体后重启研流，并核对图中文字"]
    return []
