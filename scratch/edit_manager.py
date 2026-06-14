from pathlib import Path

file_path = Path("/home/dheeraj/resume-section-classification/backend/workers/manager.py")
content = file_path.read_text(encoding="utf-8")

# 1. Add current_job ContextVar
old_imports = """class JobStatus(str, Enum):"""
new_imports = """import contextvars

class JobStatus(str, Enum):"""

if old_imports in content and "current_job" not in content:
    content = content.replace(old_imports, """import contextvars

current_job: contextvars.ContextVar[BackgroundJob | None] = contextvars.ContextVar("current_job", default=None)

class JobStatus(str, Enum):""")

# 2. Add progress and progress_message to BackgroundJob dataclass
old_job = """    result: Any = None
    error: str | None = None"""
new_job = """    result: Any = None
    error: str | None = None
    progress: float = 0.0
    progress_message: str = "" """

if old_job in content and "progress: float" not in content:
    content = content.replace(old_job, new_job)

# 3. Add token = current_job.set(job) and current_job.reset(token) to _run method
old_run = """        async with self._semaphore:
            job.status = JobStatus.running
            job.started_at = datetime.now(timezone.utc)
            try:
                result = await job_callable(*args, **kwargs)"""

new_run = """        async with self._semaphore:
            job.status = JobStatus.running
            job.started_at = datetime.now(timezone.utc)
            token = current_job.set(job)
            try:
                result = await job_callable(*args, **kwargs)"""

if old_run in content and "current_job.set" not in content:
    content = content.replace(old_run, new_run)

# Add finally block to reset the token
old_except = """            except asyncio.CancelledError:"""
new_except = """            except asyncio.CancelledError:"""

# Let's replace the whole try/except block to be clean
old_try_block = """            try:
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
                return result"""

new_try_block = """            try:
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
                current_job.reset(token)"""

if old_try_block in content and "current_job.reset" not in content:
    content = content.replace(old_try_block, new_try_block)

file_path.write_text(content, encoding="utf-8")
print("Successfully updated manager.py")
