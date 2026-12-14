"""Progress events for bounded, cancellable background work."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from threading import Event, Lock
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/api/work")
pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="researchflow")
lock = Lock()
TERMINAL = {"done", "failed", "cancelled"}


@dataclass
class Work:
    total: int
    id: str = field(default_factory=lambda: uuid4().hex)
    state: str = "queued"
    current: int = 0
    message: str = ""
    result: object = None
    paused: Event = field(default_factory=Event)
    cancelled: Event = field(default_factory=Event)

    def info(self):
        return {
            k: getattr(self, k) for k in ("id", "state", "current", "total", "message", "result")
        }

    def checkpoint(self):
        while self.paused.is_set() and not self.cancelled.wait(0.2):
            self.state = "paused"
        if self.cancelled.is_set():
            raise InterruptedError
        self.state = "running"


jobs: dict[str, Work] = {}


def _run(work, task):
    try:
        work.checkpoint()
        result = task(work)
        work.checkpoint()
        work.result = result
        work.state = "done"
    except InterruptedError:
        work.state = "cancelled"
    except Exception as exc:
        work.message = (
            exc.detail if isinstance(exc, HTTPException) else "任务失败，请检查输入并重试。"
        )
        work.state = "failed"


def enqueue(total, task):
    work = Work(total)
    with lock:
        if len(jobs) >= 64:
            for key in list(jobs):
                if jobs[key].state in TERMINAL:
                    del jobs[key]
                    break
            else:
                raise HTTPException(429, "待处理任务已满")
        jobs[work.id] = work
    pool.submit(_run, work, task)
    return work.info()


def find(job_id):
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "任务已结束或服务已重启")
    return job


@router.get("/{job_id}")
def progress(job_id: str):
    return find(job_id).info()


@router.post("/{job_id}/{action}")
def change(job_id: str, action: str):
    job = find(job_id)
    if job.state not in TERMINAL:
        if action == "pause":
            job.paused.set()
        elif action == "resume":
            job.paused.clear()
        elif action == "cancel":
            job.cancelled.set()
        else:
            raise HTTPException(422, "操作不存在")
    return job.info()


@router.get("/{job_id}/events")
def events(job_id: str):
    job = find(job_id)

    def stream():
        while True:
            data = job.info()
            yield f"data: {json.dumps(data)}\n\n"
            if data["state"] in TERMINAL:
                return
            time.sleep(0.5)

    return StreamingResponse(stream(), media_type="text/event-stream")
