import asyncio

from backend.workers import BackgroundJobManager, JobStatus


def test_background_job_manager_runs_jobs() -> None:
    manager = BackgroundJobManager(concurrency_limit=1)

    async def job() -> str:
        return "done"

    async def run() -> None:
        created = await manager.submit("sample", job)
        task = manager.task(created.job_id)
        assert task is not None
        await task
        assert manager.get(created.job_id) is not None
        assert manager.get(created.job_id).status == JobStatus.succeeded
        assert manager.get(created.job_id).result == "done"

    asyncio.run(run())
