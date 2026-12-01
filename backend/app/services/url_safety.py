"""Guards that stop the scraper from being pointed at internal infrastructure (SSRF).

Every URL the scraper touches - the submitted target, redirects, robots.txt and
sub-resources loaded by the browser - must resolve exclusively to public IP addresses
unless private networks are explicitly allowed for local development.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
import threading
import time
from collections.abc import Callable
from urllib.parse import urlsplit

ALLOWED_SCHEMES = frozenset({"http", "https"})
BLOCKED_HOSTNAMES = frozenset({"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback"})
BLOCKED_HOST_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")

Resolver = Callable[[str], list[str]]


class UnsafeUrlError(ValueError):
    """Raised when a URL targets a non-public destination or uses a forbidden scheme."""


def _default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    return sorted({str(info[4][0]) for info in infos})


def is_public_ip(value: str) -> bool:
    address = ipaddress.ip_address(value.split("%", 1)[0])
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return address.is_global and not address.is_multicast


class UrlGuard:
    """Validates URLs and caches host verdicts so per-request checks stay cheap."""

    def __init__(
        self,
        *,
        allow_private: bool = False,
        resolver: Resolver | None = None,
        cache_ttl_seconds: float = 60.0,
    ) -> None:
        self.allow_private = allow_private
        self._resolver = resolver or _default_resolver
        self._cache_ttl = cache_ttl_seconds
        self._cache: dict[str, tuple[float, str | None]] = {}
        self._lock = threading.Lock()

    def validate(self, url: str) -> str:
        """Return the URL unchanged when safe, otherwise raise UnsafeUrlError."""
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError as exc:
            raise UnsafeUrlError("The URL is malformed.") from exc

        if parts.scheme.lower() not in ALLOWED_SCHEMES:
            raise UnsafeUrlError("Only http:// and https:// URLs can be scraped.")
        if parts.username or parts.password:
            raise UnsafeUrlError("URLs with embedded credentials are not allowed.")
        if port is not None and not 0 < port < 65536:
            raise UnsafeUrlError("The URL port is invalid.")

        host = (parts.hostname or "").strip().rstrip(".").lower()
        if not host:
            raise UnsafeUrlError("The URL is missing a hostname.")

        problem = self._host_problem(host)
        if problem:
            raise UnsafeUrlError(problem)
        return url

    async def validate_async(self, url: str) -> str:
        """Like validate(), but resolves DNS off the event loop when the verdict is not cached."""
        if self.allow_private or self._cached_verdict(url) is not None:
            return self.validate(url)
        return await asyncio.to_thread(self.validate, url)

    async def is_allowed_async(self, url: str) -> bool:
        try:
            await self.validate_async(url)
        except UnsafeUrlError:
            return False
        return True

    def _cached_verdict(self, url: str) -> tuple[float, str | None] | None:
        try:
            host = (urlsplit(url).hostname or "").strip().rstrip(".").lower()
        except ValueError:
            return None
        with self._lock:
            cached = self._cache.get(host)
        return cached if cached and cached[0] > time.monotonic() else None

    def is_allowed(self, url: str) -> bool:
        try:
            self.validate(url)
        except UnsafeUrlError:
            return False
        return True

    def _host_problem(self, host: str) -> str | None:
        if self.allow_private:
            return None

        now = time.monotonic()
        with self._lock:
            cached = self._cache.get(host)
            if cached and cached[0] > now:
                return cached[1]

        problem = self._evaluate_host(host)
        with self._lock:
            if len(self._cache) > 1024:
                self._cache.clear()
            self._cache[host] = (now + self._cache_ttl, problem)
        return problem

    def _evaluate_host(self, host: str) -> str | None:
        blocked_message = "This address points to a private or internal network and cannot be scraped."

        if host in BLOCKED_HOSTNAMES or host.endswith(BLOCKED_HOST_SUFFIXES):
            return blocked_message

        literal = host.strip("[]")
        try:
            ipaddress.ip_address(literal.split("%", 1)[0])
        except ValueError:
            pass
        else:
            return None if is_public_ip(literal) else blocked_message

        try:
            addresses = self._resolver(host)
        except (OSError, UnicodeError):
            return f"The hostname '{host}' could not be resolved."

        if not addresses:
            return f"The hostname '{host}' could not be resolved."
        if not all(is_public_ip(address) for address in addresses):
            return blocked_message
        return None
