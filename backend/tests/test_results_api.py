import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.db.database import Database
from backend.app.db.models import ScrapeJob, ScrapeResult
from tests.factories import make_response
from tests.test_api import make_client


def seed(db_url: str, rows: list[tuple[str, str, str]], owner_id: str) -> list[str]:
    """Insert completed results (title, url, category) with increasing timestamps; returns ids."""

    async def run() -> list[str]:
        db = Database(db_url)
        ids: list[str] = []
        start = datetime(2026, 11, 1, tzinfo=UTC)
        async with db.session() as session:
            for index, (title, url, category) in enumerate(rows):
                created = start + timedelta(minutes=index)
                job = ScrapeJob(
                    client_id="c",
                    url=url,
                    options={},
                    state="completed",
                    created_at=created,
                    owner_id=owner_id,
                )
                session.add(job)
                await session.flush()
                data = make_response(url).model_dump(mode="json")
                result = ScrapeResult(
                    job_id=job.id,
                    owner_id=owner_id,
                    url=url,
                    final_url=url,
                    title=title,
                    description="",
                    category_key=category,
                    category_label=category.title(),
                    status_code=200,
                    pages_scraped=1,
                    data=data,
                    created_at=created,
                )
                session.add(result)
                await session.flush()
                ids.append(result.id)
            await session.commit()
        await db.dispose()
        return ids

    return asyncio.run(run())


@pytest.fixture
def client(settings: Settings):
    with make_client(settings) as test_client:
        yield test_client


def test_history_is_newest_first_and_paginates(client: TestClient, settings: Settings) -> None:
    ids = seed(
        settings.database_url,
        [(f"Page {i}", f"https://site{i}.test/", "blog") for i in range(5)],
        client.user_id,
    )

    first = client.get("/api/results", params={"limit": 2}).json()
    assert [item["id"] for item in first["items"]] == [ids[4], ids[3]]
    assert first["total"] == 5
    assert first["nextCursor"]

    second = client.get("/api/results", params={"limit": 2, "cursor": first["nextCursor"]}).json()
    third = client.get("/api/results", params={"limit": 2, "cursor": second["nextCursor"]}).json()
    assert [item["id"] for item in second["items"]] == [ids[2], ids[1]]
    assert [item["id"] for item in third["items"]] == [ids[0]]
    assert third["nextCursor"] is None


def test_search_and_category_filters(client: TestClient, settings: Settings) -> None:
    seed(
        settings.database_url,
        [
            ("Quotes to Scrape", "https://quotes.toscrape.com/", "general"),
            ("Python docs", "https://docs.python.org/3/", "documentation"),
            ("100% off_sale", "https://shop.test/sale", "ecommerce"),
        ],
        client.user_id,
    )

    by_title = client.get("/api/results", params={"q": "QUOTES"}).json()
    assert [item["title"] for item in by_title["items"]] == ["Quotes to Scrape"]

    by_url = client.get("/api/results", params={"q": "python.org"}).json()
    assert by_url["total"] == 1

    # LIKE wildcards in the search are treated literally.
    assert client.get("/api/results", params={"q": "%"}).json()["total"] == 1
    assert client.get("/api/results", params={"q": "f_s"}).json()["total"] == 1

    docs = client.get("/api/results", params={"category": "documentation"}).json()
    assert [item["categoryKey"] for item in docs["items"]] == ["documentation"]
    assert {c["key"]: c["count"] for c in docs["categories"]} == {
        "documentation": 1,
        "ecommerce": 1,
        "general": 1,
    }


def test_invalid_cursor(client: TestClient) -> None:
    assert client.get("/api/results", params={"cursor": "not-a-cursor"}).status_code == 400


def test_delete_removes_result_and_job(client: TestClient, settings: Settings) -> None:
    (result_id,) = seed(
        settings.database_url, [("Gone soon", "https://gone.test/", "general")], client.user_id
    )
    job_id = client.get(f"/api/results/{result_id}").json()["jobId"]

    assert client.delete(f"/api/results/{result_id}").status_code == 204
    assert client.get(f"/api/results/{result_id}").status_code == 404
    assert client.get(f"/api/scrape/jobs/{job_id}").status_code == 404
    assert client.delete(f"/api/results/{result_id}").status_code == 404


def test_active_jobs_list(settings: Settings) -> None:
    from tests.helpers import blocking_scrape, wait_for_state

    with make_client(settings, blocking_scrape()) as client:
        job_id = client.post("/api/scrape/jobs", json={"url": "https://example.com/"}).json()["jobId"]
        wait_for_state(settings.database_url, job_id, {"running"})
        active = client.get("/api/scrape/jobs").json()["items"]
        assert [job["jobId"] for job in active] == [job_id]
        assert active[0]["state"] == "running"

        client.post(f"/api/scrape/jobs/{job_id}/cancel")
        wait_for_state(settings.database_url, job_id, {"cancelled"})
        assert client.get("/api/scrape/jobs").json()["items"] == []


def test_preview_results_stay_out_of_history_and_expire(client: TestClient, settings: Settings) -> None:
    from tests.helpers import wait_for_state

    job_id = client.post("/api/scrape/jobs", json={"url": "https://example.com/", "preview": True}).json()[
        "jobId"
    ]
    result_id = wait_for_state(settings.database_url, job_id, {"completed"}).result_id
    assert client.get(f"/api/results/{result_id}").status_code == 200
    assert client.get("/api/results").json()["total"] == 0

    async def expire() -> int:
        from backend.app.repositories import jobs as job_repo

        db = Database(settings.database_url)
        async with db.session() as session:
            kept = await job_repo.delete_old_previews(session, older_than=timedelta(days=1))
            removed = await job_repo.delete_old_previews(session, older_than=timedelta(seconds=-1))
        await db.dispose()
        assert kept == 0
        return removed

    assert asyncio.run(expire()) == 1
    assert client.get(f"/api/results/{result_id}").status_code == 404
