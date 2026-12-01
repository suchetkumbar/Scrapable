"""robots.txt evaluation following RFC 9309, with per-origin caching."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from backend.app.services.url_safety import UnsafeUrlError, UrlGuard

MAX_REDIRECTS = 5
MAX_ROBOTS_BYTES = 500 * 1024  # RFC 9309 asks parsers to handle at least 500 KiB.
FETCH_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class RobotsCheckResult:
    url: str
    allowed: bool
    status: str
    crawl_delay: float | None = None


@dataclass(frozen=True)
class RobotsPolicy:
    """A parsed robots.txt verdict for one origin."""

    robots_url: str
    status: str
    parser: RobotFileParser | None = None
    allow_all: bool = False

    def evaluate(self, target_url: str, user_agent: str) -> RobotsCheckResult:
        if self.parser is None:
            return RobotsCheckResult(url=self.robots_url, allowed=self.allow_all, status=self.status)

        allowed = self.parser.can_fetch(user_agent, target_url)
        delay = self.parser.crawl_delay(user_agent)
        return RobotsCheckResult(
            url=self.robots_url,
            allowed=allowed,
            status="allowed" if allowed else "blocked",
            crawl_delay=float(delay) if delay is not None else None,
        )


def policy_from_response(robots_url: str, status_code: int | None, body: str) -> RobotsPolicy:
    """Map a robots.txt fetch outcome onto RFC 9309 semantics.

    * 2xx: parse the rules.
    * 4xx (except 429): the file is "unavailable", so crawling is allowed.
    * 429, 5xx or a network failure: the file is "unreachable", so assume full disallow.
    """
    if status_code is None:
        return RobotsPolicy(robots_url=robots_url, status="unreachable", allow_all=False)

    if 200 <= status_code < 300:
        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(body.splitlines())
        return RobotsPolicy(robots_url=robots_url, status="parsed", parser=parser)

    if status_code == 429 or status_code >= 500:
        return RobotsPolicy(robots_url=robots_url, status=f"unreachable_http_{status_code}", allow_all=False)

    if status_code == 404:
        return RobotsPolicy(robots_url=robots_url, status="not_found", allow_all=True)

    return RobotsPolicy(robots_url=robots_url, status=f"unavailable_http_{status_code}", allow_all=True)


class RobotsChecker:
    def __init__(
        self,
        *,
        guard: UrlGuard,
        user_agent: str,
        robots_user_agent: str,
        cache_ttl_seconds: float = 600.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._guard = guard
        self._user_agent = user_agent
        self._robots_user_agent = robots_user_agent
        self._cache_ttl = cache_ttl_seconds
        self._client = client
        self._cache: dict[str, tuple[float, RobotsPolicy]] = {}
        self._lock = threading.Lock()

    def check(self, target_url: str) -> RobotsCheckResult:
        policy = self._policy_for(target_url)
        return policy.evaluate(target_url, self._robots_user_agent)

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

    def _policy_for(self, target_url: str) -> RobotsPolicy:
        parts = urlsplit(target_url)
        origin = f"{parts.scheme}://{parts.netloc}".lower()
        now = time.monotonic()

        with self._lock:
            cached = self._cache.get(origin)
            if cached and cached[0] > now:
                return cached[1]

        policy = self._fetch_policy(f"{origin}/robots.txt")
        with self._lock:
            if len(self._cache) > 512:
                self._cache.clear()
            self._cache[origin] = (now + self._cache_ttl, policy)
        return policy

    def _fetch_policy(self, robots_url: str) -> RobotsPolicy:
        client = self._client or httpx.Client(timeout=FETCH_TIMEOUT_SECONDS)
        try:
            url = robots_url
            for _ in range(MAX_REDIRECTS + 1):
                try:
                    self._guard.validate(url)
                except UnsafeUrlError:
                    return RobotsPolicy(robots_url=robots_url, status="unreachable_unsafe_redirect")

                response = client.get(
                    url,
                    headers={"User-Agent": self._user_agent},
                    follow_redirects=False,
                )
                if response.is_redirect and response.headers.get("location"):
                    url = urljoin(url, response.headers["location"])
                    continue

                body = response.content[:MAX_ROBOTS_BYTES].decode("utf-8", "ignore")
                return policy_from_response(robots_url, response.status_code, body)

            # Too many redirects is treated as "unavailable" by RFC 9309.
            return RobotsPolicy(robots_url=robots_url, status="unavailable_redirect_loop", allow_all=True)
        except httpx.HTTPError:
            return policy_from_response(robots_url, None, "")
        finally:
            if self._client is None:
                client.close()
