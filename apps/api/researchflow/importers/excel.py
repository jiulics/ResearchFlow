"""Read the first worksheet as a numeric table with physical cell coordinates."""

import json
from io import BytesIO
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from ..parser import Observation, ParsedCSV, _metric_value, integer


def headers(values: list[str]) -> list[str]:
    while values and not values[-1]:
        values.pop()
    if len(set(values)) != len(values) or "" in values:
        raise ValueError("Excel 表头含空列或重名列")
    if len(values) < 2 or len({"epoch", "step"} & set(values)) != 1:
        raise ValueError("第一张工作表应含 epoch 或 step 列及数值指标")
    return values


def records(sheet):
    # Read actual cells even if workbook metadata only reports A1 as the used range.
    sheet.reset_dimensions()
    for line, cells in enumerate(sheet.iter_rows(), 1):
        if len(cells) > 256 or line > 100_000:
            raise ValueError("请将第一张工作表拆分为 10 万行、256 列以内的表格")
        texts = []
        for cell in cells:
            if cell.data_type in ("f", "e"):
                raise ValueError(f"{cell.coordinate} 含公式或错误，请先粘贴为数值")
            texts.append("" if cell.value is None else str(cell.value).strip())
        if any(texts):
            yield line, texts


def read_sheet(sheet) -> ParsedCSV:
    iterator = records(sheet)
    header_line, fields = next(iterator, (None, []))
    columns = headers(fields)
    axis = "epoch" if "epoch" in columns else "step"
    index = columns.index(axis)
    metrics = [key for key in columns if key != axis]
    rows = []
    seen = set()
    for line, values in iterator:
        if any(values[len(columns) :]):
            raise ValueError(f"第 {line} 行有超出表头范围的单元格")
        values = values[: len(columns)] + [""] * (len(columns) - len(values))
        raw = json.dumps(values, ensure_ascii=False)
        epoch = integer(values.pop(index), f"第 {line} 行的 {axis}")
        if epoch in seen:
            raise ValueError(f"第 {line} 行的 {axis} {epoch} 重复")
        if (len(rows) + 1) * len(metrics) > 2_000_000:
            raise ValueError("指标与轮次组合超过 200 万个，请按实验拆分文件")
        seen.add(epoch)
        readings = [_metric_value(v, line, k) for k, v in zip(metrics, values, strict=True)]
        rows.append(Observation(epoch, line, raw, readings))
    if not any(v is not None for r in rows for v in r.values):
        raise ValueError("工作表中没有有效数值")
    header = {"sheet": sheet.title, "line": header_line, "columns": columns}
    return ParsedCSV(json.dumps(header, ensure_ascii=False), metrics, rows)


def parse_excel(content: bytes) -> ParsedCSV:
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        with ZipFile(BytesIO(content)) as source:
            if sum(e.file_size for e in source.infolist()) > 64 * 1024 * 1024:
                raise ValueError("工作簿解压后超过 64 MiB，请拆分工作表")
        book = load_workbook(BytesIO(content), read_only=True, data_only=False, keep_links=False)
        try:
            return read_sheet(book.worksheets[0])
        finally:
            book.close()
    except (
        BadZipFile,
        InvalidFileException,
        ParseError,
        KeyError,
        IndexError,
        OSError,
        TypeError,
        RuntimeError,
        OverflowError,
    ) as exc:
        raise ValueError("无法读取 Excel 工作表，请使用完整的 XLSX 文件") from exc
