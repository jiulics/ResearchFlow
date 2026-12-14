"""Convert supported training logs to the same sparse observation model."""

from ..parser import ParsedCSV, parse_csv
from .events import parse_events
from .excel import parse_excel
from .jsonlines import parse_jsonl


def format_name(filename: str) -> str:
    name = filename.lower()
    if name.endswith(".xlsx"):
        return "xlsx"
    if name.endswith(".csv"):
        return "csv"
    if name.endswith((".jsonl", ".ndjson")):
        return "jsonl"
    if "tfevents" in name:
        return "tensorboard"
    raise ValueError("请选择 CSV、XLSX、JSONL 或 TensorBoard tfevents 文件")


def parse_log(filename: str, content: bytes) -> ParsedCSV:
    parser = {
        "csv": parse_csv,
        "xlsx": parse_excel,
        "jsonl": parse_jsonl,
        "tensorboard": parse_events,
    }[format_name(filename)]
    return parser(content)
