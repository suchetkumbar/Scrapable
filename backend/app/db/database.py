from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

logger = logging.getLogger(__name__)


class Database:
    """An async engine plus session factory.

    Engines are bound to the event loop that first uses them, so the API and the worker each
    create their own ``Database`` for the same URL.
    """

    def __init__(self, url: str, *, echo: bool = False, pooled: bool = True) -> None:
        self.url = url
        self.engine: AsyncEngine = _create_engine(url, echo=echo, pooled=pooled)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.sessions() as session:
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()


def _create_engine(url: str, *, echo: bool, pooled: bool) -> AsyncEngine:
    parsed = make_url(url)
    connect_args: dict[str, Any] = {}

    if parsed.get_backend_name() == "sqlite":
        if parsed.database and parsed.database != ":memory:":
            Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
        connect_args["timeout"] = 30

    pool_options: dict[str, Any] = {"pool_pre_ping": True} if pooled else {"poolclass": NullPool}
    engine = create_async_engine(url, echo=echo, connect_args=connect_args, **pool_options)

    if parsed.get_backend_name() == "sqlite":

        @event.listens_for(engine.sync_engine, "connect")
        def _sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            # Wait for locks instead of failing; this must come first so the statements below wait too.
            cursor.execute("PRAGMA busy_timeout=30000")
            # WAL lets the API read while the worker writes. The mode is stored in the database file,
            # and switching needs an exclusive lock, so only switch when it isn't already set.
            # Migrations set it first (see migrations/env.py); this covers databases created elsewhere.
            cursor.execute("PRAGMA journal_mode")
            if str(cursor.fetchone()[0]).lower() != "wal":
                try:
                    cursor.execute("PRAGMA journal_mode=WAL")
                except Exception:  # Another connection holds a lock; WAL is an optimisation.
                    logger.debug("Could not switch SQLite to WAL mode yet", exc_info=True)
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine
