"""Read back native tables, emphasis, citations and page breaks from the delivered files."""

from io import BytesIO

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader

PATH = "/api/documents"
BODY = r"""## 验证集对比

**Augment** improves *validation* by `0.1166`. The model uses $x_i + y_j$.

> 比较相同评估设置下的结果。

| Run | Score | Missing |
| :--- | ---: | ---: |
| Baseline | 0.6098 | — |
| Augment | **0.7264** | 0 |

- 检查原始数据
- 保存对照组

3. 复制训练设置
4. 复测

```python
# preserve literal markup
seed = 42
print("**A**")
```
"""


def create(client, body=BODY):
    evidence = [{"label": "原始记录 [1]", "text": "mAP = 0.7264\n## raw_1 * 3 < 4"}]
    data = {"kind": "report", "title": "合成实验 & Results", "body": body, "evidence": evidence}
    item = client.post(PATH, json=data).json()
    return PATH + "/" + str(item["id"])


def test_word_export_uses_editable_native_layout(client):
    path = create(client)
    word = Document(BytesIO(client.get(path + "/export?format=docx").content))
    assert len(word.tables) == 1
    table = word.tables[0]
    assert [cell.text for cell in table.rows[1].cells] == ["Baseline", "0.6098", "—"]
    assert table.cell(2, 2).text == "0" and table.cell(2, 1).paragraphs[0].runs[0].bold
    assert table.rows[0]._tr.find(".//" + qn("w:tblHeader")) is not None
    assert any(
        p.style.name.startswith("Heading") and p.text == "验证集对比" for p in word.paragraphs
    )
    paragraph = next(p for p in word.paragraphs if p.text.startswith("Augment"))
    assert any(r.bold and r.text == "Augment" for r in paragraph.runs)
    assert any(r.italic and r.text == "validation" for r in paragraph.runs)
    assert "$x_i + y_j$" in paragraph.text
    assert any('print("**A**")' in p.text for p in word.paragraphs)
    assert "## raw_1 * 3 < 4" in word.paragraphs[-1].text
    assert word.core_properties.title == "合成实验 & Results"
    assert "PAGE" in word.sections[0].footer._element.xml
    assert client.get(path).json()["body"] == BODY


def test_pdf_export_repeats_table_header_after_page_breaks(client):
    rows = "".join(f"| A{i:03} | {i} |\n" for i in range(126))
    path = create(client, "## Ablation\n\n| RunCode | Value |\n| --- | ---: |\n" + rows)
    pdf = PdfReader(BytesIO(client.get(path + "/export?format=pdf").content))
    pages = [page.extract_text() for page in pdf.pages]
    assert len(pages) > 1
    table_pages = [p for p in pages if "A00" in p or "A0" in p or "A1" in p]
    assert len(table_pages) >= 2 and all("RunCode" in page for page in table_pages)
    text = "\n".join(pages)
    assert "A000" in text and "A125" in text and "| ---" not in text
    assert pdf.metadata.title == "合成实验 & Results"


def test_links_stay_text_and_fenced_image_syntax_does_not_resolve_files(client):
    body = "[source](https://example.org/study)\n\n```\n![Ref](rf-image:126)\n```"
    path = create(client, body)
    word = Document(BytesIO(client.get(path + "/export?format=docx").content))
    text = "\n".join(p.text for p in word.paragraphs)
    assert "https://example.org/study" in text and "![Ref](rf-image:126)" in text
    assert not word.inline_shapes
    assert client.get(path + "/export?format=pdf").is_success
    md = client.get(path + "/export?format=md")
    assert md.is_success and body in md.text


def test_word_keeps_terminal_escape_bytes_readable(client):
    body = "```text\nval_loss = 0.3100 \x1b[0m\n```"
    path = create(client, body)
    doc = Document(BytesIO(client.get(path + "/export?format=docx").content))
    assert any(r"0.3100 \x1b[0m" in p.text for p in doc.paragraphs)
    assert client.get(path).json()["body"] == body
