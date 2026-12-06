"""Send a job to the right place: inline thread (light) or RQ worker (heavy)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.registry import get_tool
from app.services.job_runner import run_job
from app.services.job_store import JobRecord, JobStore
from app.services.storage import JobStorage

logger = logging.getLogger(__name__)


class JobDispatcher:
    def __init__(
        self,
        store: JobStore,
        storage: JobStorage,
        queue: Any | None = None,
        heavy_timeout_seconds: int = 600,
        inline_concurrency: int = 4,
    ) -> None:
        self.store = store
        self.storage = storage
        self.queue = queue
        self.heavy_timeout = heavy_timeout_seconds
        self._tasks: set[asyncio.Task[None]] = set()
        self._slots = asyncio.Semaphore(inline_concurrency)  # created in the loop that uses it

    def dispatch(self, record: JobRecord, secrets: dict[str, Any] | None = None) -> None:
        if secrets and get_tool(record.tool).heavy:
            # Secrets would have to travel through Redis; tools with secrets are light.
            raise RuntimeError("tools with secret options must not be heavy")
        if get_tool(record.tool).heavy and self.queue is not None:
            self.queue.enqueue(
                "app.workers.tasks.run_job_task",
                record.job_id,
                job_timeout=self.heavy_timeout,
                result_ttl=0,
            )
            return
        if get_tool(record.tool).heavy:
            logger.warning("heavy_job_inline", extra={"job_id": record.job_id})
        task = asyncio.create_task(self._run_inline(record.job_id, secrets))
        self._tasks.add(task)  # keep a reference until it finishes
        task.add_done_callback(self._tasks.discard)

    async def _run_inline(self, job_id: str, secrets: dict[str, Any] | None) -> None:
        async with self._slots:  # queued jobs wait here; status stays "queued"
            await asyncio.to_thread(run_job, job_id, self.store, self.storage, secrets)

    async def drain(self) -> None:
        """Wait for inline jobs (used on shutdown and in tests)."""
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
