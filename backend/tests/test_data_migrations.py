import asyncio
import json
from pathlib import Path
from typing import Any

from alembic import command
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from backend.app.db.migrate import alembic_config

LEGACY_JOB = {
    "id": "j",
    "client_id": "c",
    "url": "u",
    "options": "{}",
    "state": "completed",
    "progress": 100,
    "stage": "done",
    "pages_completed": 3,
    "pages_target": 3,
    "cancel_requested": False,
    "attempts": 1,
    "created_at": "2026-11-01 00:00:00",
    "updated_at": "2026-11-01 00:00:00",
}
LEGACY_RESULT = {
    "id": "r",
    "job_id": "j",
    "url": "u",
    "final_url": "u",
    "title": "Quotes (+2 pages)",
    "description": "No description was found on the page.",
    "category_key": "general",
    "category_label": "General website",
    "pages_scraped": 3,
    "data": json.dumps(
        {"title": "Quotes (+2 pages)", "description": "No description was found on the page."}
    ),
    "created_at": "2026-11-01 00:00:00",
}


def insert(table: str, row: dict[str, Any]) -> str:
    return f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join(f':{key}' for key in row)})"


def test_0002_cleans_legacy_titles_and_descriptions(tmp_path: Path) -> None:
    url = f"sqlite+aiosqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    config = alembic_config(url)
    command.upgrade(config, "0001")

    async def seed() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as connection:
            await connection.execute(text(insert("scrape_jobs", LEGACY_JOB)), LEGACY_JOB)
            await connection.execute(text(insert("scrape_results", LEGACY_RESULT)), LEGACY_RESULT)
        await engine.dispose()

    async def read() -> tuple[str, str, dict[str, Any]]:
        engine = create_async_engine(url)
        async with engine.connect() as connection:
            row = (
                await connection.execute(text("SELECT title, description, data FROM scrape_results"))
            ).one()
        await engine.dispose()
        return row.title, row.description, json.loads(row.data)

    asyncio.run(seed())
    command.upgrade(config, "head")

    title, description, data = asyncio.run(read())
    assert title == "Quotes"
    assert description == ""
    assert data == {"title": "Quotes", "description": ""}
