import json

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.services.runtime import build_services
from backend.app.services.url_safety import UrlGuard
from backend.app.services.worker import ScrapeWorker
from tests.helpers import AuthedClient, blocking_scrape, instant_scrape, wait_for_state


def fake_resolver(host: str) -> list[str]:
    return {"example.com": ["93.184.216.34"], "evil.example": ["10.0.0.1"]}.get(host, [])


def make_client(settings: Settings, scrape_fn=instant_scrape) -> AuthedClient:
    services = build_services(settings)
    services.guard = UrlGuard(resolver=fake_resolver)
    services.worker = ScrapeWorker(
        settings,
        scrape_fn=scrape_fn,
        deps_factory=lambda: None,  # type: ignore[arg-type,return-value]
        on_change=services.events.notify_threadsafe,
    )
    return AuthedClient(create_app(settings, services))


@pytest.fixture
def client(settings: Settings):
    with make_client(settings.model_copy(update={"job_rate_limit_per_minute": 3})) as test_client:
        yield test_client


def create(client: TestClient, url: str = "https://example.com/", **extra) -> dict:
    response = client.post("/api/scrape/jobs", json={"url": url, **extra})
    assert response.status_code == 202, response.text
    return response.json()


def test_health_shape(client: TestClient) -> None:
    body = client.get("/api/system/health").json()
    assert set(body) == {"service", "status", "version", "timestamp", "browser", "capacity", "features"}
    assert body["features"] == {"emailNotifications": False}
    assert set(body["capacity"]) == {"maxConcurrentJobs", "runningJobs", "queuedJobs"}


def test_job_lifecycle_and_result(client: TestClient, settings: Settings) -> None:
    created = create(client, paginationMode="next")
    assert created["state"] == "queued"
    assert created["mode"] == "next"
    assert created["result"] is None

    wait_for_state(settings.database_url, created["jobId"], {"completed"})
    job = client.get(f"/api/scrape/jobs/{created['jobId']}").json()
    assert job["state"] == "completed"
    assert job["result"]["finalUrl"] == "https://example.com/"
    assert job["result"]["pagination"]["pagesScraped"] == 1

    stored = client.get(f"/api/results/{job['resultId']}").json()
    assert stored["jobId"] == created["jobId"]
    assert stored["result"]["title"] == "Example"


def test_snake_case_requests_are_still_accepted(client: TestClient) -> None:
    assert create(client, pagination_mode="all", page_limit=4)["pagesTarget"] == 4


def test_jobs_survive_an_api_restart(settings: Settings) -> None:
    with make_client(settings) as first:
        job_id = create(first)["jobId"]
        wait_for_state(settings.database_url, job_id, {"completed"})
    with make_client(settings) as second:
        assert second.get(f"/api/scrape/jobs/{job_id}").json()["state"] == "completed"


def test_event_stream_reports_progress_until_done(client: TestClient) -> None:
    job_id = create(client)["jobId"]
    events: list[tuple[str, dict]] = []
    event_name = None
    with client.stream("GET", f"/api/scrape/jobs/{job_id}/events") as stream:
        assert stream.headers["content-type"].startswith("text/event-stream")
        for line in stream.iter_lines():
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ")
            elif line.startswith("data: ") and event_name:
                events.append((event_name, json.loads(line.removeprefix("data: "))))
                if event_name == "end":
                    break

    statuses = [payload for name, payload in events if name == "status"]
    assert statuses[-1]["state"] == "completed"
    assert all(payload["result"] is None for payload in statuses)
    assert statuses[-1]["resultId"]
    assert events[-1] == ("end", {"state": "completed"})


def test_cancel_running_job(settings: Settings) -> None:
    with make_client(settings, blocking_scrape()) as client:
        job_id = create(client)["jobId"]
        wait_for_state(settings.database_url, job_id, {"running"})
        assert client.post(f"/api/scrape/jobs/{job_id}/cancel").status_code == 200
        wait_for_state(settings.database_url, job_id, {"cancelled"}, timeout=5)


def test_per_client_limit(settings: Settings) -> None:
    with make_client(
        settings.model_copy(update={"max_active_jobs_per_client": 1}), blocking_scrape()
    ) as client:
        create(client)
        response = client.post("/api/scrape/jobs", json={"url": "https://example.com/"})
        assert response.status_code == 429
        assert "maximum number" in response.json()["detail"]


@pytest.mark.parametrize("url", ["http://evil.example/", "http://127.0.0.1:8000/api/system/health"])
def test_private_targets_are_rejected_up_front(client: TestClient, url: str) -> None:
    response = client.post("/api/scrape/jobs", json={"url": url})
    assert response.status_code == 400
    assert "private or internal" in response.json()["detail"]


def test_validation_errors(client: TestClient) -> None:
    assert client.post("/api/scrape/jobs", json={"url": "not a url"}).status_code == 422
    too_many_pages = {"url": "https://example.com/", "pageLimit": 99}
    assert client.post("/api/scrape/jobs", json=too_many_pages).status_code == 422


def test_rate_limit(client: TestClient) -> None:
    statuses = [
        client.post("/api/scrape/jobs", json={"url": "https://example.com/"}).status_code for _ in range(4)
    ]
    assert statuses[-1] == 429


def test_unknown_ids(client: TestClient) -> None:
    assert client.get("/api/scrape/jobs/nope").status_code == 404
    assert client.post("/api/scrape/jobs/nope/cancel").status_code == 404
    assert client.get("/api/scrape/jobs/nope/events").status_code == 404
    assert client.get("/api/results/nope").status_code == 404
