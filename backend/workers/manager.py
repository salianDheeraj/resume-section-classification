from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Awaitable, Callable
from uuid import uuid4


import contextvars

current_job: contextvars.ContextVar[BackgroundJob | None] = contextvars.ContextVar("current_job", default=None)

class JobStatus(str, Enum):
    pending = "pending"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"


@dataclass(slots=True)
class BackgroundJob:
    job_id: str
    name: str
    status: JobStatus = JobStatus.pending
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: Any = None
    error: str | None = None
    progress: float = 0.0
    progress_message: str = "" 


JobCallable = Callable[..., Awaitable[Any]]


class BackgroundJobManager:
    def __init__(self, *, concurrency_limit: int = 4) -> None:
        self._jobs: dict[str, BackgroundJob] = {}
        self._tasks: dict[str, asyncio.Task[Any]] = {}
        self._semaphore = asyncio.Semaphore(concurrency_limit)

    def create_job(self, name: str) -> BackgroundJob:
        job = BackgroundJob(job_id=f"job_{uuid4().hex}", name=name)
        self._jobs[job.job_id] = job
        return job

    async def submit(self, name: str, job_callable: JobCallable, *args: Any, **kwargs: Any) -> BackgroundJob:
        job = self.create_job(name)
        task = asyncio.create_task(self._run(job, job_callable, *args, **kwargs))
        self._tasks[job.job_id] = task
        return job

    async def _run(self, job: BackgroundJob, job_callable: JobCallable, *args: Any, **kwargs: Any) -> Any:
        async with self._semaphore:
            job.status = JobStatus.running
            job.started_at = datetime.now(timezone.utc)
            token = current_job.set(job)
            try:
                result = await job_callable(*args, **kwargs)
            except asyncio.CancelledError:
                job.status = JobStatus.cancelled
                job.finished_at = datetime.now(timezone.utc)
                raise
            except Exception as exc:  # pragma: no cover - defensive scaffolding
                job.status = JobStatus.failed
                job.error = str(exc)
                job.finished_at = datetime.now(timezone.utc)
                raise
            else:
                job.status = JobStatus.succeeded
                job.result = result
                job.finished_at = datetime.now(timezone.utc)
                return result
            finally:
                current_job.reset(token)

    def get(self, job_id: str) -> BackgroundJob | None:
        return self._jobs.get(job_id)

    def list(self) -> list[BackgroundJob]:
        return list(self._jobs.values())

    def task(self, job_id: str) -> asyncio.Task[Any] | None:
        return self._tasks.get(job_id)
