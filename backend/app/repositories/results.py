"""Queries over stored scrape results (the history)."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, and_, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import ScrapeJob, ScrapeResult


class InvalidCursorError(ValueError):
    pass


@dataclass(frozen=True)
class ResultPage:
    items: list[ScrapeResult]
    next_cursor: str | None
    total: int


def encode_cursor(result: ScrapeResult) -> str:
    raw = f"{result.created_at.isoformat()}|{result.id}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, str]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        created_at, result_id = raw.split("|", 1)
        return datetime.fromisoformat(created_at), result_id
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise InvalidCursorError("The cursor is invalid.") from exc


def _filtered(owner_id: str, query: str | None, category: str | None) -> Select[ScrapeResult]:
    stmt = select(ScrapeResult).where(
        ScrapeResult.owner_id == owner_id,
        ScrapeResult.is_preview.is_(False),
        ScrapeResult.monitor_id.is_(None),
    )
    if query:
        needle = query.strip().lower()
        stmt = stmt.where(
            or_(
                func.lower(ScrapeResult.title).contains(needle, autoescape=True),
                func.lower(ScrapeResult.url).contains(needle, autoescape=True),
                func.lower(ScrapeResult.final_url).contains(needle, autoescape=True),
            )
        )
    if category:
        stmt = stmt.where(ScrapeResult.category_key == category)
    return stmt


async def list_results(
    session: AsyncSession,
    *,
    owner_id: str,
    query: str | None = None,
    category: str | None = None,
    limit: int = 25,
    cursor: str | None = None,
) -> ResultPage:
    """Newest first, with keyset pagination so deep pages stay fast."""
    base = _filtered(owner_id, query, category)
    total = int(await session.scalar(select(func.count()).select_from(base.subquery())) or 0)

    stmt = base.order_by(ScrapeResult.created_at.desc(), ScrapeResult.id.desc()).limit(limit + 1)
    if cursor:
        created_at, result_id = decode_cursor(cursor)
        stmt = stmt.where(
            or_(
                ScrapeResult.created_at < created_at,
                and_(ScrapeResult.created_at == created_at, ScrapeResult.id < result_id),
            )
        )

    rows = list((await session.scalars(stmt)).all())
    has_more = len(rows) > limit
    items = rows[:limit]
    return ResultPage(items=items, next_cursor=encode_cursor(items[-1]) if has_more else None, total=total)


async def category_counts(
    session: AsyncSession, *, owner_id: str, query: str | None = None
) -> list[tuple[str, str, int]]:
    filtered = _filtered(owner_id, query, None).subquery()
    rows = await session.execute(
        select(filtered.c.category_key, func.max(filtered.c.category_label), func.count())
        .group_by(filtered.c.category_key)
        .order_by(func.count().desc(), filtered.c.category_key)
    )
    return [(key, label, int(count)) for key, label, count in rows.all()]


async def delete_result(session: AsyncSession, result_id: str, *, owner_id: str) -> bool:
    """Delete a result together with the job that produced it."""
    job_id = await session.scalar(
        select(ScrapeResult.job_id).where(ScrapeResult.id == result_id, ScrapeResult.owner_id == owner_id)
    )
    if job_id is None:
        return False
    await session.execute(delete(ScrapeResult).where(ScrapeResult.id == result_id))
    await session.execute(delete(ScrapeJob).where(ScrapeJob.id == job_id))
    await session.commit()
    return True
