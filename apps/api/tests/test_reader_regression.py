"""Read actual synthetic PDFs from the API and inspect the resulting geometry and exports."""

from io import BytesIO
from unittest.mock import patch

import pytest
from pypdf import PdfReader

from researchflow import store
from researchflow.services import model, reading
from researchflow.services.columns import read_columns
from researchflow.services.paragraphs import layout

from .reading_fixture import paper
from .test_translation import wait


@pytest.fixture(scope="module")
def journal():
    return paper()


@pytest.fixture
def base(client, journal):
    response = client.post("/api/papers/import", files={"file": ("journal.pdf", journal)})
    record = response.json()
    assert response.status_code == 201
    return f"/api/reading/{record['id']}/{record['version_id']}"


def test_rotated_columns_keep_order_and_coordinates(journal):
    pdf = PdfReader(BytesIO(journal))
    for index in range(5):
        page = pdf.pages[index]
        page_layout = layout(page)
        assert page_layout["layout"] == "double"
        text = read_columns(page)
        assert text.index("Left final") < text.index("Right opening")
        items = page_layout["items"]
        assert [part["column"] for part in items] == ["body"] + ["left"] * 3 + ["right"] * 3
        assert items[2]["original"] == f"Folded validation split P{index + 1}"
        assert len(items[2]["rects"]) == 2
        assert items[5]["original"] == "Result $E=mc^2$ (3)."
        assert len(page.images) == 1
        x, y, w, h = items[5]["rects"][0]
        assert 0 <= x < x + w <= 1 and 0 <= y < y + h <= 1
        assert (w < h) == (index in (1, 3))
        # The baseline is (320,620) relative to media, while the crop origin is (20,25).
        expected = [
            (320 / 600, 1 - 620 / 800),
            (595 / 750, 300 / 560),
            (1 - 300 / 560, 595 / 750),
            (1 - 595 / 750, 1 - 300 / 560),
            (320 / 600, 1 - 620 / 800),
        ][index]
        assert (
            x - 0.001 <= expected[0] <= x + w + 0.001 and y - 0.001 <= expected[1] <= y + h + 0.001
        )


def test_long_search_matches_wrapped_terms_and_reuses_ocr(client, base, monkeypatch):
    query = dict(q="folded validation SPLIT")
    with patch.object(store, "database", wraps=store.database) as connections:
        matches = client.get(base + "/search", params=query).json()
        assert [m["page"] for m in matches] == [p for p in range(1, 81) if p != 6]
        assert connections.call_count <= 6
    assert client.put(
        base + "/pages/6", json={"body": "左侧图\n像\n\nFolded validation\nsplit OCR"}
    ).is_success
    monkeypatch.setattr(
        reading, "source", lambda _: pytest.fail("unexpected PDF read on cache hit")
    )
    with patch.object(store, "database", wraps=store.database) as connections:
        assert len(client.get(base + "/search", params=query).json()) == 80
        assert connections.call_count <= 3
    assert client.get(base + "/search", params={"q": "左侧图像"}).json()[0]["page"] == 6
    assert client.get(base + "/pages/6").json()["ocr"] == 1


def test_ocr_saved_during_native_extraction_has_priority(client, base, monkeypatch):
    paper_id, version_id = map(int, base.split("/")[-2:])
    native = reading.extract_text

    def extract(reader, page):
        if page in (1, 2):
            reading.ocr(paper_id, version_id, page, reading.Text(body=f"OCR page {page}"))
        return native(reader, page)

    monkeypatch.setattr(reading, "extract_text", extract)
    assert client.get(base + "/pages/1").json() == {"body": "OCR page 1", "ocr": 1}
    hits = client.get(base + "/search", params={"q": "OCR page"}).json()
    assert [hit["page"] for hit in hits] == [1, 2]
    assert client.get(base + "/pages/2").json() == {"body": "OCR page 2", "ocr": 1}


def test_original_page_destinations_survive_translation_overflow(
    client, base, journal, monkeypatch
):
    monkeypatch.setattr(model, "complete", lambda _, block, cfg: "翻译 " + block)
    for number in [2, 79]:
        response = client.post(base + "/translate", json={"page": number, "paragraphs": True})
        wait(client, response.json()["id"])
    row, second = client.get(base + "/translations").json()
    assert "$E=mc^2$ (3)." in second["translated"]
    edit = row | {"translated": "First paper translation\n" + "校订段落。\n" * 90 + "Page 2 end."}
    assert client.put(base + "/translations/2", json=edit).is_success
    original = PdfReader(BytesIO(journal))
    for format in ["paired", "pdf"]:
        payload = client.get(base + "/export", params={"format": format})
        result = PdfReader(BytesIO(payload.content))
        starts = [entry for entry in result.outline if not isinstance(entry, list)]
        assert len(starts) == 2 and "79" in starts[1].title
        first, last = [result.get_destination_page_number(entry) for entry in starts]
        assert first == 0 and last >= 3
        offset = int(format == "paired")
        if offset:
            for expected, target in [(1, first), (78, last)]:
                source = original.pages[expected]
                exported = result.pages[target]
                assert exported.rotation == source.rotation == 90
                assert exported.cropbox == source.cropbox
                assert exported.images[0].data == source.images[0].data
                assert source.extract_text() == exported.extract_text()
            assert result.get_destination_page_number(result.outline[1][0]) == 1
        for n in range(first + offset, last):
            assert "2" in result.pages[n].extract_text().splitlines()[0]
        assert "Page 2 end." in result.pages[last - 1].extract_text()
        assert "$E=mc^2$ (3)." in result.pages[last + offset].extract_text()
