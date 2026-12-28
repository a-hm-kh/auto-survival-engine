from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app import database

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int], None]
CancellationCheck = Callable[[], bool]
JobHandler = Callable[[dict[str, Any], ProgressCallback, CancellationCheck], Awaitable[None]]


class JobWorker:
    """Single-process async worker. Only jobs with explicitly registered handlers are claimed."""

    def __init__(
        self,
        handlers: dict[str, JobHandler] | None = None,
        poll_interval: float = 1.5,
    ) -> None:
        self.handlers = handlers or {}
        self.poll_interval = poll_interval
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None
        self.last_error: str | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "registered_handlers": sorted(self.handlers),
            "last_error": self.last_error,
        }

    async def run_once(self) -> bool:
        job = database.claim_next_job(sorted(self.handlers))
        if job is None:
            return False
        handler = self.handlers[job["kind"]]

        def report_progress(value: int) -> None:
            database.update_running_job(job["id"], value)

        def cancelled() -> bool:
            return database.is_job_cancelled(job["id"])

        try:
            await handler(job, report_progress, cancelled)
            if not cancelled():
                database.finish_running_job(job["id"], "completed")
        except asyncio.CancelledError:
            # Leave it running; startup recovery will put it back in the queue.
            raise
        except Exception as error:  # Handler failures are visible and require an explicit retry.
            message = f"{type(error).__name__}: {error}"[:2000]
            self.last_error = message
            logger.exception("Job %s failed", job["id"])
            database.finish_running_job(job["id"], "failed", message)
        return True

    async def serve(self) -> None:
        self._stop.clear()
        while not self._stop.is_set():
            try:
                processed = await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                self.last_error = f"{type(error).__name__}: {error}"[:2000]
                logger.exception("Worker loop error")
                processed = False
            if not processed:
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.poll_interval)
                except TimeoutError:
                    pass

    async def start(self) -> None:
        if self.running:
            return
        # TestClient and app restarts may create a fresh event loop; bind a fresh Event.
        self._stop = asyncio.Event()
        self._task = asyncio.create_task(self.serve(), name="auto-survival-job-worker")

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=5)
            except TimeoutError:
                self._task.cancel()
                try:
                    await self._task
                except asyncio.CancelledError:
                    pass
            self._task = None
