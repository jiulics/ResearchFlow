"""Reading, evidence, model integration and report services."""

from fastapi import APIRouter

from . import (
    assistant,
    capture,
    documents,
    experiments,
    figures,
    glossary,
    jobs,
    model,
    planning,
    reading,
    translation,
    updates,
)

router = APIRouter()
for module in (
    glossary,
    figures,
    planning,
    experiments,
    jobs,
    model,
    reading,
    translation,
    updates,
    capture,
    documents,
    assistant,
):
    router.include_router(module.router)


def stop():
    with jobs.lock:
        for job in jobs.jobs.values():
            job.cancelled.set()
