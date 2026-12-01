"""Builds the long-lived service objects the API shares across requests."""

from __future__ import annotations

from dataclasses import dataclass

from backend.app.core.config import Settings
from backend.app.services.rate_limit import SlidingWindowRateLimiter
from backend.app.services.robots import RobotsChecker
from backend.app.services.scrape_jobs import ScrapeJobManager
from backend.app.services.scraper import ScraperDeps
from backend.app.services.url_safety import UrlGuard


@dataclass
class AppServices:
    settings: Settings
    scraper_deps: ScraperDeps
    jobs: ScrapeJobManager
    job_rate_limiter: SlidingWindowRateLimiter

    def shutdown(self) -> None:
        self.jobs.shutdown()


def build_services(settings: Settings) -> AppServices:
    guard = UrlGuard(allow_private=settings.allow_private_networks)
    robots = RobotsChecker(
        guard=guard,
        user_agent=settings.user_agent,
        robots_user_agent=settings.robots_user_agent,
        cache_ttl_seconds=settings.robots_cache_ttl_seconds,
    )
    deps = ScraperDeps(
        browser_name=settings.playwright_browser,
        user_agent=settings.user_agent,
        guard=guard,
        robots=robots,
        max_crawl_delay_seconds=settings.max_crawl_delay_seconds,
    )
    jobs = ScrapeJobManager(
        deps_factory=lambda: deps,
        max_concurrent_jobs=settings.max_concurrent_jobs,
        max_pending_jobs=settings.max_pending_jobs,
        max_active_jobs_per_client=settings.max_active_jobs_per_client,
        retention_seconds=settings.job_retention_seconds,
    )
    return AppServices(
        settings=settings,
        scraper_deps=deps,
        jobs=jobs,
        job_rate_limiter=SlidingWindowRateLimiter(limit=settings.job_rate_limit_per_minute),
    )
