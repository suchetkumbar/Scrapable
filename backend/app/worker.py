"""Run a scrape worker as its own process: ``python -m backend.app.worker``.

Use this with ``SCRAPABLE_RUN_WORKER=false`` on the API to scale scraping independently.
"""

from __future__ import annotations

import asyncio
import contextlib
import signal
import sys

from backend.app.core.config import get_settings
from backend.app.core.observability import configure_logging, configure_sentry
from backend.app.db.migrate import upgrade_to_head
from backend.app.services.worker import ScrapeWorker


async def main() -> None:
    settings = get_settings()
    configure_logging(settings)
    configure_sentry(settings, component="worker")
    if settings.auto_migrate:
        await asyncio.to_thread(upgrade_to_head, settings.database_url)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):  # Windows has no add_signal_handler.
            loop.add_signal_handler(sig, stop.set)

    await ScrapeWorker(settings).run(stop)


if __name__ == "__main__":
    loop_factory = getattr(asyncio, "ProactorEventLoop", None) if sys.platform == "win32" else None
    with contextlib.suppress(KeyboardInterrupt), asyncio.Runner(loop_factory=loop_factory) as runner:
        runner.run(main())
