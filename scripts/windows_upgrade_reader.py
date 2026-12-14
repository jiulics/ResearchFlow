"""Persist corrected OCR on a synthetic blank page through the installed reader API."""

import json
import re
from hashlib import sha256

from windows_upgrade_packages import version_key

CORRECTION = "Synthetic calibration · 合成校订\nmAP50-95 = 93.5 ± 0.4% at 4.8 GHz [3]"


def blank_pdf() -> bytes:
    """A valid one-page PDF with no native text that could mask loss of the correction."""
    objects = (
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources <<>> >>",
    )
    pdf = b"%PDF-1.4\n"
    offsets = b"xref\n0 4\n0000000000 65535 f \n"
    for number, entry in enumerate(objects, 1):
        offsets += f"{len(pdf):010} 00000 n \n".encode()
        pdf += f"{number} 0 obj\n".encode() + entry + b"\nendobj\n"
    trailer = f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{len(pdf)}\n%%EOF\n"
    return pdf + offsets + trailer.encode()


def attach_page(fetch, paper: int) -> dict:
    data = (
        b'--rf-test\r\nContent-Disposition: form-data; name="file"; filename="blank.pdf"\r\n'
        b"Content-Type: application/pdf\r\n\r\n" + blank_pdf() + b"\r\n--rf-test--\r\n"
    )
    path = f"api/papers/{paper}"
    fetch(f"{path}/versions", data, mime="multipart/form-data; boundary=rf-test")
    return json.loads(fetch(path))


def correct_page(fetch, path: str) -> None:
    native = json.loads(fetch(path + "?editing=true"))
    if native["body"].strip() or native["ocr"]:
        raise RuntimeError("Expected an empty native page before writing synthetic OCR")
    payload = {"body": CORRECTION, "expected_revision": native["revision"]}
    fetch(path, payload, method="PUT")


def cache(fetch, detail: dict, version: str, *, seed: bool) -> dict | None:
    paper = detail["id"]
    if seed and version_key(version) >= (0, 4, 0):
        detail = attach_page(fetch, paper)
    elif not detail.get("version_id"):
        return None  # Earlier releases had only a bibliographic record in this profile.

    file_id = detail["version_id"]
    original = fetch(f"api/papers/{paper}/pdf?version_id={file_id}")
    if original != blank_pdf() or sha256(original).hexdigest() != detail["sha256"]:
        raise RuntimeError("Synthetic PDF content or stored digest changed")
    path = f"api/reading/{paper}/{file_id}/pages/1"
    if seed:
        correct_page(fetch, path)
    page = json.loads(fetch(path + "?editing=true"))
    if (
        page["body"] != CORRECTION
        or page["ocr"] != 1
        or not re.fullmatch("[0-9a-f]{64}", page["revision"])
    ):
        raise RuntimeError("Synthetic OCR correction or its revision is missing")
    return {"id": file_id, "sha256": detail["sha256"], "revision": page["revision"]}
