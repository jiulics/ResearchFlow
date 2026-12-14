"""Compare remote source files with the immutable manifest from the original submission."""

from hashlib import sha256

import asyncssh

from . import sync, transport

MAX_CODE_BYTES = 10 * 1024 * 1024


async def difference(sftp, path: str, expected: str) -> str:
    try:
        if await sftp.realpath(path) != path:
            return "redirected"
        async with sftp.open(path, "rb") as source:
            data = await source.read(MAX_CODE_BYTES + 1)
    except (asyncssh.SFTPNoSuchFile, asyncssh.SFTPNoSuchPath):
        return "missing"
    return "matches" if sha256(data).hexdigest() == expected else "changed"


async def verify(profile: dict, job: dict) -> dict:
    report = {"matches": [], "changed": [], "missing": [], "redirected": []}
    async with transport.session(profile) as conn, conn.start_sftp_client() as sftp:
        for name, digest in sorted(job["files"].items()):
            state = "redirected"
            if sync.allowed(name):
                state = await difference(sftp, job["directory"] + "/" + name, digest)
            report[state].append(name)
    return report
