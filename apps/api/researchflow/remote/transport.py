"""Only a configured agent may authenticate, and host keys must already be trusted."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

import asyncssh
from fastapi import HTTPException


def trusted_hosts() -> Path:
    return Path.home() / ".ssh" / "known_hosts"


@asynccontextmanager
async def session(profile: dict):
    known_hosts = trusted_hosts()
    if not known_hosts.is_file():
        raise HTTPException(412, "请先在 OpenSSH 中核实主机指纹并保存到 known_hosts")
    try:
        async with asyncio.timeout(35), asyncssh.connect_agent() as agent:
            keys = await agent.get_keys()
            if not keys:
                raise HTTPException(412, "请先在本机 SSH Agent 中加载所需的密钥")
            async with asyncssh.connect(
                profile["host"],
                port=profile["port"],
                username=profile["username"],
                known_hosts=str(known_hosts),
                config=None,
                client_keys=keys,
                agent_path=None,
                preferred_auth="publickey",
                agent_forwarding=False,
                connect_timeout=10,
                login_timeout=10,
            ) as connection:
                yield connection
    except asyncssh.HostKeyNotVerifiable as exc:
        raise HTTPException(412, "主机身份未通过验证，请先核对 known_hosts") from exc
    except asyncssh.PermissionDenied as exc:
        raise HTTPException(403, "服务器未接受当前 SSH Agent 身份") from exc
    except (OSError, ValueError, asyncssh.Error) as exc:
        raise HTTPException(502, "SSH 操作未完成，请检查 SSH Agent、主机配置、权限和网络") from exc
