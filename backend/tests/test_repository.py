from datetime import timedelta

import pytest
from sqlalchemy import update

from backend.app.db.base import utcnow
from backend.app.db.database import Database
from backend.app.db.models import ScrapeJob
from backend.app.repositories import jobs as job_repo
from backend.app.schemas.scrape import ScrapeRequest
from tests.factories import make_response

pytestmark = pytest.mark.anyio

REQUEST = ScrapeRequest(url="https://example.com/")


async def _job(db: Database, client_id: str = "c") -> str:
    async with db.session() as session:
        return (await job_repo.create_job(session, request=REQUEST, client_id=client_id, pages_target=1)).id


async def test_claim_is_exclusive_and_fifo(db_url: str) -> None:
    db = Database(db_url)
    first, second = await _job(db), await _job(db)

    async with db.session() as a, db.session() as b:
        claimed_a = await job_repo.claim_next(a, worker_id="w1", lease_seconds=60)
        claimed_b = await job_repo.claim_next(b, worker_id="w2", lease_seconds=60)
        claimed_c = await job_repo.claim_next(a, worker_id="w1", lease_seconds=60)

    assert claimed_a is not None
    assert claimed_b is not None
    assert (claimed_a.id, claimed_b.id) == (first, second)
    assert claimed_a.attempts == 1
    assert claimed_c is None
    await db.dispose()


async def test_cancel_queued_and_running(db_url: str) -> None:
    db = Database(db_url)
    queued, running = await _job(db), await _job(db)
    async with db.session() as session:
        await job_repo.claim_next(session, worker_id="w", lease_seconds=60)  # claims `queued` (oldest)
        await job_repo.claim_next(session, worker_id="w", lease_seconds=60)
        await session.execute(update(ScrapeJob).where(ScrapeJob.id == queued).values(state="queued"))
        await session.commit()

        cancelled = await job_repo.request_cancel(session, queued)
        flagged = await job_repo.request_cancel(session, running)
        assert await job_repo.record_progress(session, running, worker_id="w", lease_seconds=60) is True

    assert cancelled is not None
    assert cancelled.state == "cancelled"
    assert flagged is not None
    assert (flagged.state, flagged.cancel_requested) == ("running", True)
    await db.dispose()


async def test_expired_leases_are_requeued_then_abandoned(db_url: str) -> None:
    db = Database(db_url)
    job_id = await _job(db)
    expired = utcnow() - timedelta(seconds=1)

    async with db.session() as session:
        for attempt in range(1, 4):
            claimed = await job_repo.claim_next(session, worker_id="dead", lease_seconds=60)
            assert claimed is not None
            assert claimed.attempts == attempt
            await session.execute(update(ScrapeJob).values(lease_expires_at=expired))
            await session.commit()
            assert await job_repo.requeue_expired(session, max_attempts=3) == [job_id]

        status = await job_repo.get_status(session, job_id)

    assert status is not None
    assert status.state == "failed"
    assert status.error is not None
    assert "interrupted repeatedly" in status.error
    await db.dispose()


async def test_completed_job_exposes_result(db_url: str) -> None:
    db = Database(db_url)
    job_id = await _job(db)
    async with db.session() as session:
        await job_repo.claim_next(session, worker_id="w", lease_seconds=60)
        stored = await job_repo.complete_job(session, job_id, make_response())
        light = await job_repo.get_status(session, job_id)
        full = await job_repo.get_status(session, job_id, include_result=True)

    assert light is not None
    assert full is not None
    assert light.result is None
    assert light.result_id == stored.id
    assert full.result is not None
    assert full.result.title == "Example"
    assert full.created_at.tzinfo is not None
    await db.dispose()
