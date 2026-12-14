"""Parse PDFs locally and keep each byte-for-byte version in SQLite."""

from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
from pathlib import PureWindowsPath
from sqlite3 import Connection

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

from ..middleware import MAX_FILE_BYTES
from ..store import NotFound
from ..workspace.links import now, update
from .attachment_hints import pdf_identifiers
from .merges import active_id


@dataclass
class Document:
    filename: str
    content: bytes
    sha256: str
    page_count: int
    title: str
    authors: list[str]
    dois: list[str] = field(default_factory=list)
    arxiv_ids: list[str] = field(default_factory=list)


def read_upload(file: UploadFile, limit: int = MAX_FILE_BYTES) -> tuple[str, bytes]:
    filename = PureWindowsPath(file.filename or "").name
    content = file.file.read(limit + 1)
    if not content or not filename:
        raise HTTPException(422, "请选择非空文件")
    if len(content) > limit:
        raise HTTPException(413, f"文件上限为 {limit // 1024**2} MiB")
    return filename, content


def check_digest(actual: str, expected: str | None) -> None:
    if expected is not None and expected != actual:
        raise HTTPException(409, "所选文件已改变，请重新选择并核对配对结果")


def parse_pdf(file: UploadFile, *, preview: bool = False) -> Document:
    filename, content = read_upload(file)
    if b"%PDF-" not in content[:1024] or not filename.lower().endswith(".pdf"):
        raise HTTPException(422, "文件不是有效 PDF")
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted and not reader.decrypt(""):
            raise HTTPException(422, "请先在本地解除 PDF 密码保护")
        count = len(reader.pages)
        metadata = reader.metadata
        title = str(metadata.title or "").strip() if metadata else ""
        author = str(metadata.author or "").strip() if metadata else ""
    except HTTPException:
        raise
    except Exception as exc:
        # The parser can raise multiple exception types on malformed PDF object trees.
        raise HTTPException(422, "PDF 损坏或无法解析") from exc
    if count < 1:
        raise HTTPException(422, "PDF 没有可阅读的页面")
    dois, arxiv_ids = pdf_identifiers(reader, filename) if preview else ([], [])
    return Document(
        filename,
        content,
        sha256(content).hexdigest(),
        count,
        title[:500] or PureWindowsPath(filename).stem,
        [author] if author else [],
        dois,
        arxiv_ids,
    )


def version_info(db: Connection, paper_id: int, version_id: int) -> dict:
    row = db.execute(
        """SELECT id,page_count,sha256,filename,paper_id FROM paper_versions
                      WHERE id=? AND (paper_id=? OR paper_id=(SELECT source_id FROM paper_merges WHERE keep_id=?))""",
        (version_id, paper_id, paper_id),
    ).fetchone()
    if not row:
        raise NotFound("未找到该文献的 PDF 版本")
    return dict(row)


def get_pdf(db: Connection, paper_id: int, version_id: int | None = None) -> bytes:
    row = db.execute(
        """SELECT v.content FROM paper_versions v JOIN papers p ON (p.id=v.paper_id OR v.paper_id=(SELECT source_id FROM paper_merges WHERE keep_id=p.id))
                    WHERE p.id=? AND v.id=coalesce(?,p.version_id)""",
        (paper_id, version_id),
    ).fetchone()
    if not row:
        raise NotFound("该文献没有此 PDF 版本")
    return row[0]


def add_version(db: Connection, paper_id: int, doc: Document) -> int:
    known = db.execute(
        "SELECT paper_id,id FROM paper_versions WHERE sha256=?", (doc.sha256,)
    ).fetchone()
    if active_id(db, paper_id) != paper_id:
        raise HTTPException(409, "请在合并后的文献上传新版本")
    if known and active_id(db, known[0]) != paper_id:
        raise HTTPException(409, "同一 PDF 已属于其他文献")
    if known:
        return known[1]
    key = db.execute(
        """INSERT INTO paper_versions(paper_id,filename,sha256,content,page_count,created_at)
        VALUES(?,?,?,?,?,?)""",
        (paper_id, doc.filename, doc.sha256, doc.content, doc.page_count, now()),
    ).lastrowid
    update(db, "papers", paper_id, {"version_id": key, "page": 1, "updated_at": now()})
    return key


def linked_files(db: Connection, paper_id: int, table: str, field: str) -> list[dict]:
    return [
        dict(r)
        for r in db.execute(
            f"""
        SELECT id,filename,sha256,length(content) AS size,created_at,{field}
        FROM {table} WHERE paper_id=? OR paper_id=(SELECT source_id FROM paper_merges WHERE keep_id=?)
        ORDER BY id DESC""",
            (paper_id, paper_id),
        )
    ]
