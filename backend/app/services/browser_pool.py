"""A single long-lived browser shared by all scrapes, with one isolated context per scrape."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Any

from playwright.async_api import Browser, BrowserContext, Playwright, async_playwright
from playwright.async_api import Error as PlaywrightError

from backend.app.services.errors import PlaywrightUnavailableError
from backend.app.services.playwright_runtime import inspect_playwright

logger = logging.getLogger(__name__)


class BrowserPool:
    """Launches the browser lazily, relaunches it after crashes and recycles it periodically.

    Chromium slowly accumulates memory across contexts, so after ``recycle_after`` contexts the
    browser is restarted the next time it is idle.
    """

    def __init__(
        self,
        browser_name: str,
        *,
        recycle_after: int = 200,
        headless: bool = True,
        proxy_url: str | None = None,
    ) -> None:
        self.browser_name = browser_name
        self._proxy_url = proxy_url
        self._recycle_after = recycle_after
        self._headless = headless
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._lock = asyncio.Lock()
        self._active_contexts = 0
        self._contexts_served = 0

    @asynccontextmanager
    async def context(self, **options: Any) -> AsyncIterator[BrowserContext]:
        browser = await self._get_browser()
        try:
            context = await browser.new_context(**options)
        except PlaywrightError as exc:
            raise PlaywrightUnavailableError("The scraping browser could not open a new page.") from exc

        self._active_contexts += 1
        self._contexts_served += 1
        try:
            yield context
        finally:
            self._active_contexts -= 1
            with suppress(PlaywrightError):
                await context.close()

    async def close(self) -> None:
        async with self._lock:
            await self._close_locked()

    async def _get_browser(self) -> Browser:
        async with self._lock:
            needs_recycle = self._contexts_served >= self._recycle_after and self._active_contexts == 0
            if self._browser is not None and (needs_recycle or not self._browser.is_connected()):
                logger.info("Restarting browser (recycle=%s)", needs_recycle)
                await self._close_browser_locked()
            if self._browser is None:
                self._browser = await self._launch_locked()
                self._contexts_served = 0
            return self._browser

    async def _launch_locked(self) -> Browser:
        if not inspect_playwright(self.browser_name).installed:
            raise PlaywrightUnavailableError("The scraping browser is not installed on the server.")
        try:
            if self._playwright is None:
                self._playwright = await async_playwright().start()
            browser_type = getattr(self._playwright, self.browser_name, None)
            if browser_type is None:
                raise PlaywrightUnavailableError(f"Unsupported browser '{self.browser_name}'.")
            proxy = {"server": self._proxy_url} if self._proxy_url else None
            # Containers ship a tiny /dev/shm, which crashes Chromium on large pages.
            return await browser_type.launch(
                headless=self._headless, proxy=proxy, args=["--disable-dev-shm-usage"]
            )
        except (PlaywrightError, OSError, NotImplementedError) as exc:
            logger.exception("Failed to launch %s", self.browser_name)
            raise PlaywrightUnavailableError(
                "The scraping browser could not be started. "
                "Check the browser installation and restart the backend."
            ) from exc

    async def _close_browser_locked(self) -> None:
        if self._browser is not None:
            with suppress(PlaywrightError):
                await self._browser.close()
            self._browser = None

    async def _close_locked(self) -> None:
        await self._close_browser_locked()
        if self._playwright is not None:
            with suppress(PlaywrightError):
                await self._playwright.stop()
            self._playwright = None
