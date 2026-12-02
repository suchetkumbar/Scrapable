"""Builds the long-lived objects the API shares across requests."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import httpx

from backend.app.core.config import Settings
from backend.app.db.database import Database
from backend.app.db.migrate import upgrade_to_head
from backend.app.services.egress_proxy import EgressProxy
from backend.app.services.job_events import JobEventHub
from backend.app.services.notifications import Notifier
from backend.app.services.rate_limit import SlidingWindowRateLimiter
from backend.app.services.url_safety import UrlGuard
from backend.app.services.worker import ScrapeWorker


@dataclass
class AppServices:
    settings: Settings
    db: Database
    guard: UrlGuard
    events: JobEventHub
    job_rate_limiter: SlidingWindowRateLimiter
    notifier: Notifier
    login_rate_limiter: SlidingWindowRateLimiter
    login_ip_rate_limiter: SlidingWindowRateLimiter
    http: httpx.AsyncClient
    worker: ScrapeWorker | None = None
    egress: EgressProxy | None = None

    async def start(self) -> None:
        if self.settings.auto_migrate:
            await asyncio.to_thread(upgrade_to_head, self.settings.database_url)
        self.events.bind(asyncio.get_running_loop())
        if self.settings.egress_proxy and self.egress is None:
            # Test alerts are sent from the API process, so it gets its own egress proxy too.
            self.egress = EgressProxy(allow_private=self.settings.allow_private_networks)
            self.notifier.proxy_url = await self.egress.start()
        if self.worker is not None:
            await asyncio.to_thread(self.worker.start)

    async def shutdown(self) -> None:
        if self.worker is not None:
            await asyncio.to_thread(self.worker.stop)
        await self.notifier.aclose()
        await self.http.aclose()
        if self.egress is not None:
            await self.egress.close()
            self.egress = None
        await self.db.dispose()


def build_services(settings: Settings, *, worker: ScrapeWorker | None = None) -> AppServices:
    events = JobEventHub()
    if worker is None and settings.run_worker:
        worker = ScrapeWorker(settings, on_change=events.notify_threadsafe)
    guard = UrlGuard(allow_private=settings.allow_private_networks)
    return AppServices(
        settings=settings,
        db=Database(settings.database_url, pooled=settings.database_pool),
        guard=guard,
        notifier=Notifier(settings, guard),
        events=events,
        job_rate_limiter=SlidingWindowRateLimiter(limit=settings.job_rate_limit_per_minute),
        # Sign-in attempts: per email and IP, and a looser cap per IP alone.
        login_rate_limiter=SlidingWindowRateLimiter(
            limit=settings.login_attempts_per_15_minutes, window_seconds=900
        ),
        login_ip_rate_limiter=SlidingWindowRateLimiter(
            limit=settings.login_attempts_per_15_minutes * 5, window_seconds=900
        ),
        http=httpx.AsyncClient(timeout=15.0),
        worker=worker,
    )
