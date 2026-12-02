"""The scrape worker: claims jobs from the database and runs them on a shared browser.

The worker owns its own asyncio event loop, Playwright instance and database engine. It can run in
a background thread of the API process (the default) or as a standalone process
(``python -m backend.app.worker``). It talks to the API only through the database, plus an optional
``on_change`` callback that lets an in-process API push live updates without polling.

Running in its own loop also sidesteps a Windows limitation: ``uvicorn --reload`` uses a selector
event loop there, which cannot spawn the browser subprocess.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import socket
import sys
import threading
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import Settings
from backend.app.db.database import Database
from backend.app.db.models import ScrapeJob
from backend.app.repositories import jobs as job_repo
from backend.app.repositories import monitors as monitor_repo
from backend.app.schemas.scrape import ScrapeRequest, ScrapeResponse
from backend.app.services.browser_pool import BrowserPool
from backend.app.services.egress_proxy import EgressProxy
from backend.app.services.errors import ScrapeCancelledError, ScraperError
from backend.app.services.notifications import Notifier
from backend.app.services.robots import RobotsChecker
from backend.app.services.scraper import ProgressUpdate, ScraperDeps, scrape_page
from backend.app.services.url_safety import UrlGuard

logger = logging.getLogger(__name__)

ScrapeFn = Callable[..., Awaitable[ScrapeResponse]]
ChangeCallback = Callable[[str], None]

IDLE_POLL_SECONDS = 2.0
MAINTENANCE_INTERVAL_SECONDS = 15.0
PREVIEW_RETENTION = timedelta(days=1)


def build_scraper_deps(settings: Settings, egress: EgressProxy | None = None) -> ScraperDeps:
    """Create scraper collaborators. Must run inside the worker's event loop."""
    guard = UrlGuard(allow_private=settings.allow_private_networks)
    proxy_url = egress.url if egress is not None else None
    return ScraperDeps(
        browsers=BrowserPool(
            settings.playwright_browser, recycle_after=settings.browser_recycle_after, proxy_url=proxy_url
        ),
        user_agent=settings.user_agent,
        guard=guard,
        robots=RobotsChecker(
            guard=guard,
            user_agent=settings.user_agent,
            robots_user_agent=settings.robots_user_agent,
            cache_ttl_seconds=settings.robots_cache_ttl_seconds,
            proxy_url=proxy_url,
        ),
        max_crawl_delay_seconds=settings.max_crawl_delay_seconds,
        egress=egress,
    )


async def close_scraper_deps(deps: ScraperDeps) -> None:
    await deps.browsers.close()
    await deps.robots.aclose()


class _StopRequested(Exception):
    """Raised inside the task group to stop every slot together."""


class ScrapeWorker:
    def __init__(
        self,
        settings: Settings,
        *,
        scrape_fn: ScrapeFn = scrape_page,
        deps_factory: Callable[[], ScraperDeps] | None = None,
        on_change: ChangeCallback | None = None,
        worker_id: str | None = None,
        notifier_factory: Callable[[], Notifier] | None = None,
    ) -> None:
        self.settings = settings
        self.worker_id = worker_id or f"{socket.gethostname()}:{os.getpid()}:{uuid4().hex[:6]}"
        self._scrape_fn = scrape_fn
        self._deps_factory = deps_factory or (lambda: build_scraper_deps(settings, self._egress))
        self._egress: EgressProxy | None = None
        self._on_change = on_change
        self._notifier_factory = notifier_factory or (
            lambda: Notifier(
                settings,
                UrlGuard(allow_private=settings.allow_private_networks),
                proxy_url=self._egress.url if self._egress else None,
            )
        )
        self._notifier: Notifier | None = None
        self._slots = settings.max_concurrent_jobs
        self._lease = settings.job_lease_seconds

        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._stop: asyncio.Event | None = None
        self._wake: asyncio.Event | None = None
        self._maintenance_now: asyncio.Event | None = None
        self._stopping = False
        self._tasks: dict[str, asyncio.Task[None]] = {}
        # Database operations in flight. Shutdown waits for these so no query outlives the loop.
        self._db_tasks: set[asyncio.Task[Any]] = set()
        self._db: Database | None = None

    # Thread-mode controls (callable from any thread) -------------------------------

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._thread_main, name="scrape-worker", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=30):
            raise RuntimeError("The scrape worker did not start.")

    def stop(self, timeout: float = 30.0) -> None:
        if self._loop is not None and self._stop is not None and not self._loop.is_closed():
            with contextlib.suppress(RuntimeError):  # The loop may close between check and call.
                self._loop.call_soon_threadsafe(self._stop.set)
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    def wake(self) -> None:
        """Tell idle slots a job was queued, instead of waiting for the next poll."""
        if self._loop is not None and self._wake is not None and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._wake.set)

    def wake_scheduler(self) -> None:
        """Check for due monitors now instead of at the next maintenance tick."""
        if self._loop is not None and self._maintenance_now is not None and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._maintenance_now.set)

    def cancel(self, job_id: str) -> None:
        """Interrupt a job running in this worker right away (the DB flag covers other workers)."""
        if self._loop is not None and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._cancel_local, job_id)

    def _thread_main(self) -> None:
        loop_factory = getattr(asyncio, "ProactorEventLoop", None) if sys.platform == "win32" else None
        with asyncio.Runner(loop_factory=loop_factory) as runner:
            runner.run(self.run())

    # Main loop ------------------------------------------------------------------

    async def run(self, stop: asyncio.Event | None = None) -> None:
        self._loop = asyncio.get_running_loop()
        self._stop = stop or asyncio.Event()
        self._wake = asyncio.Event()
        self._maintenance_now = asyncio.Event()
        self._db = Database(self.settings.database_url, pooled=self.settings.database_pool)
        if self.settings.egress_proxy:
            self._egress = EgressProxy(allow_private=self.settings.allow_private_networks)
            await self._egress.start()
        deps = self._deps_factory()
        self._notifier = self._notifier_factory()
        self._ready.set()
        logger.info("Scrape worker %s started with %d slot(s)", self.worker_id, self._slots)

        try:
            await self._maintenance()
            async with asyncio.TaskGroup() as group:
                for slot in range(self._slots):
                    group.create_task(self._slot_loop(deps), name=f"slot-{slot}")
                group.create_task(self._maintenance_loop(), name="maintenance")
                group.create_task(self._stop_watcher(), name="stop-watcher")
        except* _StopRequested:
            pass
        finally:
            self._stopping = True
            for task in list(self._tasks.values()):
                task.cancel()
            if self._tasks:
                await asyncio.wait(list(self._tasks.values()), timeout=10)
            if self._db_tasks:
                await asyncio.wait(set(self._db_tasks), timeout=10)
            with contextlib.suppress(Exception):
                await self._in_session(
                    lambda session: job_repo.release_running(session, worker_id=self.worker_id)
                )
            with contextlib.suppress(Exception):
                await close_scraper_deps(deps)
            with contextlib.suppress(Exception):
                await self._notifier.aclose()
            if self._egress is not None:
                with contextlib.suppress(Exception):
                    await self._egress.close()
            await self._db.dispose()
            logger.info("Scrape worker %s stopped", self.worker_id)

    async def _stop_watcher(self) -> None:
        assert self._stop is not None
        await self._stop.wait()
        self._stopping = True
        raise _StopRequested

    async def _slot_loop(self, deps: ScraperDeps) -> None:
        assert self._db is not None
        assert self._wake is not None
        while True:
            job = await self._in_session(
                lambda session: job_repo.claim_next(
                    session, worker_id=self.worker_id, lease_seconds=self._lease
                )
            )

            if job is None:
                self._wake.clear()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._wake.wait(), timeout=IDLE_POLL_SECONDS)
                continue

            self._notify(job.id)
            task = asyncio.create_task(self._run_job(job, deps), name=f"job-{job.id[:8]}")
            self._tasks[job.id] = task
            try:
                await asyncio.wait({task})
            except asyncio.CancelledError:
                # The worker is stopping. Stop the job and wait for it here: once this slot lets go,
                # nothing else would, and the job would keep writing after the engine is disposed.
                task.cancel()
                await asyncio.wait({task}, timeout=10)
                raise
            finally:
                self._tasks.pop(job.id, None)

    async def _maintenance_loop(self) -> None:
        assert self._maintenance_now is not None
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._maintenance_now.wait(), timeout=MAINTENANCE_INTERVAL_SECONDS)
            self._maintenance_now.clear()
            await self._maintenance()

    async def _maintenance(self) -> None:
        assert self._db is not None
        try:
            touched = await self._in_session(
                lambda session: job_repo.requeue_expired(session, max_attempts=self.settings.job_max_attempts)
            )
        except Exception:
            logger.exception("Job maintenance failed")
            return
        for job_id in touched:
            self._notify(job_id)
        try:
            await self._in_session(
                lambda session: job_repo.delete_old_previews(session, older_than=PREVIEW_RETENTION)
            )
        except Exception:
            logger.exception("Preview cleanup failed")
        try:
            started = await self._in_session(lambda session: monitor_repo.claim_due(session))
        except Exception:
            logger.exception("Monitor scheduling failed")
            started = []
        for job_id in started:
            self._notify(job_id)
        if started and self._wake is not None:
            self._wake.set()
        if touched and self._wake is not None:
            self._wake.set()

    # One job --------------------------------------------------------------------

    async def _run_job(self, job: ScrapeJob, deps: ScraperDeps) -> None:
        job_id = job.id
        request = ScrapeRequest.model_validate(job.options)
        monitor_run_id = job.options.get("monitor_run_id")

        async def on_progress(update: ProgressUpdate) -> None:
            cancel_requested = await self._record(
                job_id,
                progress=update.progress,
                stage=update.stage[:255],
                pages_completed=update.pages_completed,
                pages_target=update.pages_target,
            )
            if cancel_requested:
                raise ScrapeCancelledError("The scrape was cancelled.")

        heartbeat = asyncio.create_task(self._heartbeat(job_id))
        try:
            response = await self._scrape_fn(request, deps, on_progress=on_progress)
        except ScrapeCancelledError:
            await self._finish(job_id, "cancelled", "Scrape cancelled.", None, monitor_run_id)
        except asyncio.CancelledError:
            if self._stopping:
                raise  # Shutting down: the job is released back to the queue.
            task = asyncio.current_task()
            if task is not None:
                task.uncancel()
            await self._finish(job_id, "cancelled", "Scrape cancelled.", None, monitor_run_id)
        except ScraperError as exc:
            await self._finish(job_id, "failed", "Scrape failed.", str(exc), monitor_run_id)
        except Exception:
            logger.exception("Unexpected failure in scrape job %s for %s", job_id, request.url)
            await self._finish(
                job_id,
                "failed",
                "Scrape failed.",
                f"An unexpected error occurred while scraping (reference {job_id[:8]}).",
                monitor_run_id,
            )
        else:
            stored = await self._in_session(lambda session: job_repo.complete_job(session, job_id, response))
            self._notify(job_id)
            if monitor_run_id:
                await self._after_monitor_run(
                    lambda session: monitor_repo.finish_run(
                        session,
                        monitor_run_id,
                        response=response,
                        result_id=stored.id,
                        settings=self.settings,
                    )
                )
        finally:
            # Await the heartbeat so none of its database calls outlive the engine at shutdown.
            heartbeat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat

    async def _heartbeat(self, job_id: str) -> None:
        """Keep the lease alive during long page loads and notice cancellations from other processes."""
        while True:
            await asyncio.sleep(max(self._lease / 4, 1))
            try:
                if await self._record(job_id):
                    self._cancel_local(job_id)
            except Exception:
                logger.warning("Heartbeat failed for job %s", job_id, exc_info=True)

    async def _record(self, job_id: str, **fields: object) -> bool:
        cancel = await self._in_session(
            lambda session: job_repo.record_progress(
                session, job_id, worker_id=self.worker_id, lease_seconds=self._lease, **fields
            )
        )
        self._notify(job_id)
        return cancel

    async def _finish(
        self, job_id: str, state: str, stage: str, error: str | None, monitor_run_id: str | None = None
    ) -> None:
        await self._in_session(
            lambda session: job_repo.finish_job(session, job_id, state=state, stage=stage, error=error)
        )
        self._notify(job_id)
        if monitor_run_id:
            await self._after_monitor_run(
                lambda session: monitor_repo.fail_run(
                    session,
                    monitor_run_id,
                    error=error or "The check failed.",
                    cancelled=state == "cancelled",
                    settings=self.settings,
                )
            )

    async def _after_monitor_run(
        self, operation: Callable[[AsyncSession], Awaitable[monitor_repo.PendingAlert | None]]
    ) -> None:
        """Record a monitor check's outcome and deliver its alert. Never fails the job itself."""
        try:
            pending = await self._in_session(operation)
            if pending is None or self._notifier is None:
                return
            outcomes = await self._notifier.send(
                pending.alert, webhook_url=pending.webhook_url, email=pending.email
            )
            await self._in_session(
                lambda session: monitor_repo.record_notification(session, pending.run_id, outcomes)
            )
        except Exception:
            logger.exception("Monitor bookkeeping failed")

    async def _in_session[T](self, operation: Callable[[AsyncSession], Awaitable[T]]) -> T:
        """Run one database operation in its own session, shielded from cancellation.

        Cancelling a task mid-query leaves the query running on aiosqlite's thread; if the loop then
        closes, that thread crashes delivering the result. Shielded, tracked operations always finish,
        and shutdown waits for them before disposing the engine.
        """
        assert self._db is not None
        db = self._db

        async def run() -> T:
            async with db.session() as session:
                return await operation(session)

        task = asyncio.ensure_future(run())
        self._db_tasks.add(task)
        task.add_done_callback(self._forget_db_task)
        return await asyncio.shield(task)

    def _forget_db_task(self, task: asyncio.Task[Any]) -> None:
        self._db_tasks.discard(task)
        if not task.cancelled() and task.exception() is not None and self._stopping:
            logger.debug("Database operation failed during shutdown", exc_info=task.exception())

    def _cancel_local(self, job_id: str) -> None:
        task = self._tasks.get(job_id)
        if task is not None and not task.done():
            task.cancel()

    def _notify(self, job_id: str) -> None:
        if self._on_change is not None:
            try:
                self._on_change(job_id)
            except Exception:
                logger.debug("on_change callback failed", exc_info=True)
