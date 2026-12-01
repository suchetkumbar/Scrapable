"""Accounts, browser sessions and API keys."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.base import utcnow
from backend.app.db.models import ApiKey, Monitor, Recipe, ScrapeJob, ScrapeResult, User, UserSession
from backend.app.services.auth import hash_password, new_api_key, new_session_token, token_hash

# Refresh "last seen" (and slide the expiry) at most this often, to avoid a write per request.
SESSION_TOUCH_INTERVAL = timedelta(hours=1)
API_KEY_TOUCH_INTERVAL = timedelta(minutes=1)
MAX_API_KEYS = 20


class EmailTakenError(Exception):
    pass


def normalise_email(email: str) -> str:
    return email.strip().lower()


async def get_user(session: AsyncSession, user_id: str) -> User | None:
    return await session.get(User, user_id)


async def find_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == normalise_email(email)))


async def find_by_github(session: AsyncSession, github_id: str) -> User | None:
    return await session.scalar(select(User).where(User.github_id == github_id))


async def create_user(
    session: AsyncSession,
    *,
    email: str,
    password: str | None,
    name: str = "",
    github_id: str | None = None,
) -> User:
    email = normalise_email(email)
    if await find_by_email(session, email) is not None:
        raise EmailTakenError(email)

    first_account = not await session.scalar(select(func.count()).select_from(User))
    user = User(
        email=email,
        name=name.strip(),
        password_hash=hash_password(password) if password else None,
        github_id=github_id,
    )
    session.add(user)
    await session.flush()
    if first_account:
        # Data created before accounts existed belongs to whoever sets the server up.
        for model in (ScrapeJob, ScrapeResult, Recipe, Monitor):
            await session.execute(update(model).where(model.owner_id.is_(None)).values(owner_id=user.id))
    await session.commit()
    return user


# Sessions ---------------------------------------------------------------------------


async def start_session(session: AsyncSession, user: User, *, days: int, user_agent: str) -> str:
    """Create a browser session and return the raw token for the cookie."""
    token = new_session_token()
    now = utcnow()
    session.add(
        UserSession(
            user_id=user.id,
            token_hash=token_hash(token),
            user_agent=user_agent[:255],
            last_seen_at=now,
            expires_at=now + timedelta(days=days),
        )
    )
    user.last_login_at = now
    await session.commit()
    return token


async def resolve_session(session: AsyncSession, token: str, *, days: int) -> tuple[User, UserSession] | None:
    now = utcnow()
    row = await session.scalar(
        select(UserSession).where(UserSession.token_hash == token_hash(token), UserSession.expires_at > now)
    )
    if row is None:
        return None
    user = await session.get(User, row.user_id)
    if user is None:
        return None
    if now - row.last_seen_at > SESSION_TOUCH_INTERVAL:
        row.last_seen_at = now
        row.expires_at = now + timedelta(days=days)
        await session.commit()
    return user, row


async def end_session(session: AsyncSession, token: str) -> None:
    await session.execute(delete(UserSession).where(UserSession.token_hash == token_hash(token)))
    await session.commit()


async def end_other_sessions(session: AsyncSession, user_id: str, keep_session_id: str | None) -> None:
    stmt = delete(UserSession).where(UserSession.user_id == user_id)
    if keep_session_id:
        stmt = stmt.where(UserSession.id != keep_session_id)
    await session.execute(stmt)
    await session.commit()


# API keys ---------------------------------------------------------------------------


async def list_api_keys(session: AsyncSession, user_id: str) -> list[ApiKey]:
    return list(
        (
            await session.scalars(
                select(ApiKey)
                .where(ApiKey.user_id == user_id, ApiKey.revoked_at.is_(None))
                .order_by(ApiKey.created_at.desc())
            )
        ).all()
    )


async def create_api_key(session: AsyncSession, user_id: str, name: str) -> tuple[ApiKey, str]:
    if len(await list_api_keys(session, user_id)) >= MAX_API_KEYS:
        raise ValueError(f"You can have at most {MAX_API_KEYS} active keys. Revoke one first.")
    raw = new_api_key()
    key = ApiKey(user_id=user_id, name=name.strip() or "API key", prefix=raw[:12], key_hash=token_hash(raw))
    session.add(key)
    await session.commit()
    return key, raw


async def revoke_api_key(session: AsyncSession, user_id: str, key_id: str) -> bool:
    revoked = await session.execute(
        update(ApiKey)
        .where(ApiKey.id == key_id, ApiKey.user_id == user_id, ApiKey.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    await session.commit()
    return bool(getattr(revoked, "rowcount", 0))


async def resolve_api_key(session: AsyncSession, raw: str) -> tuple[User, ApiKey] | None:
    key = await session.scalar(
        select(ApiKey).where(ApiKey.key_hash == token_hash(raw), ApiKey.revoked_at.is_(None))
    )
    if key is None:
        return None
    user = await session.get(User, key.user_id)
    if user is None:
        return None
    now = utcnow()
    if key.last_used_at is None or now - key.last_used_at > API_KEY_TOUCH_INTERVAL:
        key.last_used_at = now
        await session.commit()
    return user, key


# Usage ------------------------------------------------------------------------------


async def scrapes_since(session: AsyncSession, user_id: str, since: datetime) -> int:
    """Scrapes the person started themselves. Monitor checks and recipe test runs don't count."""
    return int(
        await session.scalar(
            select(func.count())
            .select_from(ScrapeJob)
            .where(
                ScrapeJob.owner_id == user_id,
                ScrapeJob.created_at >= since,
                ScrapeJob.client_id.like("user:%"),
            )
        )
        or 0
    )


async def count_owned(session: AsyncSession, model: type[Recipe] | type[Monitor], user_id: str) -> int:
    return int(
        await session.scalar(select(func.count()).select_from(model).where(model.owner_id == user_id)) or 0
    )


async def delete_user(session: AsyncSession, user: User) -> None:
    """Delete the account; foreign keys cascade to every job, result, recipe and monitor it owns."""
    await session.delete(user)
    await session.commit()
