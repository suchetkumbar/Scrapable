import asyncio

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy.ext.asyncio import create_async_engine

from backend.app.db import models  # noqa: F401
from backend.app.db.base import Base


def test_migrations_match_models(db_url: str) -> None:
    """Fails when a model changes without a matching Alembic migration."""

    async def diff() -> list:
        engine = create_async_engine(db_url)
        async with engine.connect() as connection:
            result = await connection.run_sync(
                lambda sync: compare_metadata(MigrationContext.configure(sync), Base.metadata)
            )
        await engine.dispose()
        return result

    assert asyncio.run(diff()) == []
