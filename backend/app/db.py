"""
Tiny in-process job store. Single-operator tool, no multi-node need — swap
for Redis/Postgres later if you ever scale this past one host.
"""
import asyncio

from .models import Job


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = asyncio.Lock()

    async def create(self, job: Job) -> Job:
        async with self._lock:
            self._jobs[job.id] = job
        return job

    async def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    async def update(self, job: Job) -> None:
        async with self._lock:
            self._jobs[job.id] = job

    async def list(self) -> list[Job]:
        return list(self._jobs.values())


job_store = JobStore()
