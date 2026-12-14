"""Construct a real portable library without shipping a large binary fixture."""

import json
import os
import sys
from hashlib import file_digest, sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "apps" / "api"))


def fixture(path: Path):
    if path.exists():
        raise FileExistsError(path)
    os.environ["RESEARCHFLOW_DB"] = str(path)
    from researchflow.library.models import PaperData
    from researchflow.library.papers import create_paper
    from researchflow.store import database
    from researchflow.workspace.links import now

    with database() as db:
        paper = create_paper(db, PaperData(title="Synthetic large collection"))
        for index in range(14):
            data = bytes([index]) * (8 * 1024**2)
            digest = sha256(data).hexdigest()
            db.execute(
                """INSERT INTO attachments(paper_id,filename,sha256,content,content_type,created_at)
                   VALUES(?,?,?,?,?,?)""",
                (
                    paper["id"],
                    f"sample-{index}.bin",
                    digest,
                    data,
                    "application/octet-stream",
                    now(),
                ),
            )
    with path.open("rb") as file:
        return {"hash": file_digest(file, "sha256").hexdigest(), "attachment": digest}


if __name__ == "__main__":
    print(json.dumps(fixture(Path(sys.argv[1]).resolve())))
