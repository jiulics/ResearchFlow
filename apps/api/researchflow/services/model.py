"""Provider configuration. Secrets stay in the operating system's credential store."""

import hashlib
import json
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..store import database_path
from .database import workspace

router = APIRouter(prefix="/api/model")
SERVICE = "org.researchflow.models"


class ModelConfig(BaseModel):
    url: str = Field(max_length=2048)
    model: str = Field(max_length=256)
    glossary: str = Field(default="", max_length=16000)
    key: str = Field(default="", max_length=8192)
    clear_key: bool = False


def account(url: str) -> str:
    return hashlib.sha256(f"{database_path()}:{url}".encode()).hexdigest()


def config():
    with workspace() as db:
        row = db.execute("SELECT * FROM model_config WHERE id=1").fetchone()
    return (
        dict(row)
        if row
        else {"url": "http://127.0.0.1:11434/v1", "model": "", "glossary": "", "key_id": ""}
    )


@router.get("")
def settings():
    cfg = config()
    return {k: cfg[k] for k in ("url", "model", "glossary")} | {
        "configured": bool(cfg["model"]),
        "key_saved": bool(cfg["key_id"]),
    }


def secret(action, key_id, value=None):
    try:
        import keyring

        if action == "write":
            keyring.set_password(SERVICE, key_id, value)
        elif action == "read":
            return keyring.get_password(SERVICE, key_id)
        else:
            keyring.delete_password(SERVICE, key_id)
    except Exception as error:
        raise HTTPException(503, "系统凭据库不可用，请解锁后重试。") from error


@router.put("")
def save(data: ModelConfig):
    url = data.url.strip().rstrip("/")
    try:
        parsed = urlsplit(url)
        local = parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1")
        if (
            not parsed.hostname
            or (not local and parsed.scheme != "https")
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError
        _ = parsed.port
    except ValueError as e:
        raise HTTPException(
            422, "请使用 HTTPS 或本机模型地址，例如 http://127.0.0.1:11434/v1"
        ) from e
    old = config()
    key_id = old["key_id"] if old["key_id"] == account(old["url"]) else ""
    if key_id and (data.clear_key or old["url"] != url):
        secret("delete", key_id)
        key_id = ""
    if data.key and not data.clear_key:
        key_id = account(url)
        secret("write", key_id, data.key)
    with workspace() as db:
        db.execute(
            "INSERT OR REPLACE INTO model_config VALUES(1,?,?,?,?)",
            (url, data.model.strip(), data.glossary.strip(), key_id),
        )
    return settings()


def complete(system: str, prompt: str, cfg: dict | None = None):
    cfg = cfg or config()
    if not cfg["model"]:
        raise HTTPException(409, "请先在设置中配置模型服务。")
    headers = {}
    if cfg["key_id"]:
        if cfg["key_id"] != account(cfg["url"]):
            raise HTTPException(409, "工作空间或模型地址已改变，请重新保存凭据。")
        token = secret("read", cfg["key_id"])
        if not token:
            raise HTTPException(409, "请重新保存此模型的密钥。")
        headers["Authorization"] = "Bearer " + token
    body = {
        "model": cfg["model"],
        "temperature": 0.1,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
    }
    try:
        response = httpx.post(
            cfg["url"] + "/chat/completions",
            headers=headers,
            json=body,
            timeout=httpx.Timeout(100, connect=8),
            follow_redirects=False,
            trust_env=False,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError
        return content.strip()
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"模型服务返回 HTTP {e.response.status_code}，请核对配置。") from e
    except (
        httpx.HTTPError,
        KeyError,
        TypeError,
        IndexError,
        ValueError,
        json.JSONDecodeError,
    ) as e:
        raise HTTPException(502, "模型未返回有效文本，请检查连接与模型名称。") from e


@router.post("/check")
def check():
    complete("Reply with OK.", "Test connection.")
    return {"ok": True}
