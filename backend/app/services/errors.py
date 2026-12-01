"""Scraper failures. Their messages are written for end users and are safe to return."""

from __future__ import annotations

from dataclasses import dataclass

from backend.app.services.robots import RobotsCheckResult


@dataclass
class ScraperError(Exception):
    message: str

    def __str__(self) -> str:
        return self.message


@dataclass
class RobotsBlockedError(ScraperError):
    robots: RobotsCheckResult


@dataclass
class PageFetchError(ScraperError):
    status_code: int


@dataclass
class BlockedAccessError(ScraperError):
    status_code: int


class ScrapeTimeoutError(ScraperError):
    pass


class PlaywrightUnavailableError(ScraperError):
    pass


class UnsafeTargetError(ScraperError):
    pass


class ScrapeCancelledError(ScraperError):
    pass
