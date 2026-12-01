import time

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.services.rate_limit import SlidingWindowRateLimiter
from backend.app.services.runtime import build_services
from backend.app.services.scrape_jobs import ScrapeJobManager
from backend.app.services.url_safety import UrlGuard
from tests.factories import make_response


def fake_resolver(host: str) -> list[str]:
    return {"example.com": ["93.184.216.34"], "evil.example": ["10.0.0.1"]}.get(host, [])


@pytest.fixture
def client():
    settings = Settings(SCRAPABLE_JOB_RATE_LIMIT_PER_MINUTE=3)
    services = build_services(settings)
    services.jobs.shutdown()
    services.scraper_deps.guard = UrlGuard(resolver=fake_resolver)
    services.jobs = ScrapeJobManager(
        deps_factory=lambda: services.scraper_deps,
        scrape_fn=lambda request, deps, **_: make_response(str(request.url)),
    )
    services.job_rate_limiter = SlidingWindowRateLimiter(limit=3)
    with TestClient(create_app(settings, services)) as test_client:
        yield test_client


def test_health_does_not_leak_internals(client: TestClient) -> None:
    body = client.get("/api/system/health").json()
    assert set(body) == {"service", "status", "version", "timestamp", "browser", "capacity"}
    assert set(body["browser"]) == {"browser", "installed"}


def test_job_lifecycle(client: TestClient) -> None:
    created = client.post("/api/scrape/jobs", json={"url": "https://example.com/"})
    assert created.status_code == 202
    job_id = created.json()["job_id"]
    assert created.headers["location"].endswith(job_id)

    for _ in range(200):
        body = client.get(f"/api/scrape/jobs/{job_id}").json()
        if body["state"] == "completed":
            break
        time.sleep(0.01)
    assert body["state"] == "completed"
    assert body["result"]["final_url"] == "https://example.com/"


@pytest.mark.parametrize("url", ["http://evil.example/", "http://127.0.0.1:8000/api/system/health"])
def test_private_targets_are_rejected_up_front(client: TestClient, url: str) -> None:
    response = client.post("/api/scrape/jobs", json={"url": url})
    assert response.status_code == 400
    assert "private or internal" in response.json()["detail"]


def test_validation_errors(client: TestClient) -> None:
    assert client.post("/api/scrape/jobs", json={"url": "not a url"}).status_code == 422
    assert (
        client.post("/api/scrape/jobs", json={"url": "https://example.com/", "page_limit": 99}).status_code
        == 422
    )


def test_rate_limit(client: TestClient) -> None:
    statuses = [
        client.post("/api/scrape/jobs", json={"url": "https://example.com/"}).status_code for _ in range(4)
    ]
    assert statuses[-1] == 429
    assert 202 in statuses


def test_unknown_job_and_cancel(client: TestClient) -> None:
    assert client.get("/api/scrape/jobs/does-not-exist").status_code == 404
    assert client.post("/api/scrape/jobs/does-not-exist/cancel").status_code == 404


def test_sync_scrape_endpoint_is_gone(client: TestClient) -> None:
    assert client.post("/api/scrape", json={"url": "https://example.com/"}).status_code in {404, 405}
