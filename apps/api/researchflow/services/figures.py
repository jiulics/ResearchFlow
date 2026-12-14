"""Local image assets shared by the editor, PDF and Word writers."""

import base64
import re
from hashlib import sha256
from io import BytesIO

from fastapi import APIRouter, HTTPException, Response, UploadFile
from PIL import Image

from ..store import NotFound
from .database import workspace

router = APIRouter(prefix="/api/figures")
MARK = re.compile(r"!\[([^\]\n]*)\]\(rf-image:(\d+)\)")
MAX_BYTES = 12 * 1024 * 1024


@router.post("", status_code=201)
def upload(file: UploadFile):
    return register(file.file.read(MAX_BYTES + 1))


def register(content: bytes) -> dict:
    if not content or len(content) > MAX_BYTES:
        raise HTTPException(413, "请选择 12 MiB 以内的 PNG 或 JPEG")
    try:
        with Image.open(BytesIO(content), formats=("PNG", "JPEG")) as image:
            if image.width * image.height > 24_000_000:
                raise HTTPException(413, "图片尺寸超过 2400 万像素")
            image.load()
            mime = Image.MIME[image.format]
    except (OSError, Image.DecompressionBombError) as e:
        raise HTTPException(422, "请选择有效的 PNG 或 JPEG") from e
    digest = sha256(content).hexdigest()
    with workspace() as db:
        db.execute(
            "INSERT OR IGNORE INTO figures(sha,mime,content) VALUES (?,?,?)",
            (digest, mime, content),
        )
        key = db.execute("SELECT id FROM figures WHERE sha=?", (digest,)).fetchone()[0]
    return {"id": key, "sha256": digest}


def asset(key):
    with workspace() as db:
        row = db.execute("SELECT content,mime FROM figures WHERE id=?", (key,)).fetchone()
    if not row:
        raise NotFound("未找到这张插图")
    return row


@router.get("/{key}")
def download(key: int):
    content, mime = asset(key)
    return Response(content, media_type=mime)


def picture(line):
    matched = MARK.fullmatch(line.strip())
    if not matched:
        return None
    return BytesIO(asset(int(matched[2]))[0]), matched[1]


def embed(text):
    def replace(match):
        data, mime = asset(int(match[2]))
        payload = base64.b64encode(data).decode()
        return f"![{match[1]}](data:{mime};base64,{payload})"

    return MARK.sub(replace, text)
