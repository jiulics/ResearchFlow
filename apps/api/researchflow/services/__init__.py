"""Reading, evidence, model integration and report services."""

from fastapi import APIRouter

from . import assistant, capture, documents, jobs, model, reading, translation

router = APIRouter()
for module in (jobs, model, reading, translation, capture, documents, assistant):
    router.include_router(module.router)


def stop():
    with jobs.lock:
        for job in jobs.jobs.values():
            job.cancelled.set()
