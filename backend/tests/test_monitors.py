"""Monitors end to end: API, scheduler, worker, change detection and alerts (with fake scrapes)."""

import asyncio
from datetime import timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from backend.app.core.config import Settings
from backend.app.db.base import utcnow
from backend.app.db.database import Database
from backend.app.db.models import Monitor, MonitorRun
from backend.app.main import create_app
from backend.app.repositories import monitors as monitor_repo
from backend.app.schemas.datasets import Dataset, DatasetColumn
from backend.app.services.errors import PageFetchError
from backend.app.services.notifications import Alert, Notifier, webhook_body
from backend.app.services.runtime import build_services
from backend.app.services.url_safety import UrlGuard
from backend.app.services.worker import ScrapeWorker
from tests.factories import make_response
from tests.helpers import AuthedClient, wait_for_state

COLUMNS = [
    DatasetColumn(key="title", label="Title"),
    DatasetColumn(key="link", label="Link", attribute="href"),
    DatasetColumn(key="price", label="Price"),
]


class FakeSite:
    """What the fake scraper returns; tests edit `rows` or set `error` between checks."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = [
            {"title": "Tea", "link": "https://shop.test/tea", "price": "3"},
            {"title": "Coffee", "link": "https://shop.test/coffee", "price": "4"},
        ]
        self.error: Exception | None = None

    async def scrape(self, request, _deps, *, on_progress=None):
        if self.error:
            raise self.error
        response = make_response(str(request.url))
        response.datasets = [
            Dataset(
                key="list:li.product",
                label="Product list",
                source="detected",
                columns=COLUMNS,
                rows=[dict(row) for row in self.rows],
                total_rows=len(self.rows),
            )
        ]
        return response


class RecordingNotifier(Notifier):
    def __init__(self, settings: Settings) -> None:
        super().__init__(settings, UrlGuard(allow_private=True))
        self.alerts: list[Alert] = []

    async def send(self, alert, *, webhook_url, email):
        self.alerts.append(alert)
        return {"webhook": "sent"} if webhook_url else {}


def public_resolver(host: str) -> list[str]:
    return {"internal.test": ["10.0.0.5"]}.get(host, ["93.184.216.34"])


@pytest.fixture
def site() -> FakeSite:
    return FakeSite()


@pytest.fixture
def env(settings: Settings, site: FakeSite):
    settings = settings.model_copy(update={"monitor_min_interval_minutes": 5, "monitor_max_failures": 4})
    notifier = RecordingNotifier(settings)
    services = build_services(settings)
    services.guard = UrlGuard(resolver=public_resolver)
    services.notifier = notifier
    services.worker = ScrapeWorker(
        settings,
        scrape_fn=site.scrape,
        deps_factory=lambda: None,  # type: ignore[arg-type,return-value]
        on_change=services.events.notify_threadsafe,
        notifier_factory=lambda: notifier,
    )
    with AuthedClient(create_app(settings, services)) as client:
        yield client, settings, notifier


MONITOR = {
    "name": "Shop prices",
    "url": "https://shop.test/products",
    "intervalMinutes": 60,
    "webhookUrl": "https://hooks.example.com/scrapable",
}


def create(client: TestClient, **overrides) -> dict:
    """Create a monitor. Disabled by default so the scheduler doesn't race the test's own checks."""
    response = client.post("/api/monitors", json={**MONITOR, "enabled": False, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def enable_quietly(settings: Settings, monitor_id: str) -> None:
    """Enable a monitor without scheduling a check, so only the test triggers checks."""

    async def run() -> None:
        db = Database(settings.database_url)
        async with db.session() as session:
            await session.execute(
                update(Monitor)
                .where(Monitor.id == monitor_id)
                .values(enabled=True, next_run_at=utcnow() + timedelta(days=1))
            )
            await session.commit()
        await db.dispose()

    asyncio.run(run())


def check_now(client: TestClient, settings: Settings, monitor_id: str) -> dict:
    run = client.post(f"/api/monitors/{monitor_id}/run")
    assert run.status_code == 202, run.text
    wait_for_state(settings.database_url, run.json()["jobId"], {"completed", "failed", "cancelled"})
    for _ in range(200):
        latest = client.get(f"/api/monitors/{monitor_id}/runs", params={"limit": 1}).json()["items"][0]
        if latest["status"] != "running" and latest["notificationStatus"] is not None:
            return latest
        asyncio.run(asyncio.sleep(0.02))
    raise AssertionError(f"run never finished: {latest}")


def test_validation(env) -> None:
    client, _, _ = env
    assert client.post("/api/monitors", json={**MONITOR, "intervalMinutes": 1}).status_code == 422
    assert client.post("/api/monitors", json={**MONITOR, "email": "not-an-email"}).status_code == 422
    private = client.post("/api/monitors", json={**MONITOR, "url": "http://internal.test/"})
    assert private.status_code == 400
    webhook = client.post("/api/monitors", json={**MONITOR, "webhookUrl": "http://internal.test/hook"})
    assert webhook.status_code == 400
    assert "Webhook address refused" in webhook.json()["detail"]
    assert client.post("/api/monitors", json={**MONITOR, "recipeId": "missing"}).status_code == 404


def test_first_check_is_a_baseline_then_changes_are_reported(env, site: FakeSite) -> None:
    client, settings, notifier = env
    scheduled = create(client, enabled=True)
    assert scheduled["nextRunAt"] is not None  # enabled monitors check straight away
    monitor = create(client)
    assert monitor["nextRunAt"] is None

    first = check_now(client, settings, monitor["id"])
    assert first["status"] == "first"
    assert "baseline" in first["note"]
    assert first["summary"]["total"] == 2
    assert first["notificationStatus"] == "skipped"  # only changes alert by default

    unchanged = check_now(client, settings, monitor["id"])
    assert unchanged["status"] == "unchanged"
    assert unchanged["diff"] is None

    site.rows = [
        {"title": "Tea", "link": "https://shop.test/tea", "price": "3.50"},
        {"title": "Chai", "link": "https://shop.test/chai", "price": "5"},
    ]
    changed = check_now(client, settings, monitor["id"])
    assert changed["status"] == "changed"
    assert changed["summary"] == {"added": 1, "removed": 1, "changed": 1, "total": 2}
    diff = changed["diff"]
    assert diff["keyField"] == "link"
    assert [row["title"] for row in diff["added"]] == ["Chai"]
    assert [row["title"] for row in diff["removed"]] == ["Coffee"]
    assert diff["changed"][0]["fields"] == [
        {"field": "price", "label": "Price", "before": "3", "after": "3.50"}
    ]
    assert changed["notificationStatus"] == "sent"

    [alert] = notifier.alerts
    assert alert.event == "monitor.changed"
    assert alert.headline == "Shop prices: 1 added, 1 removed, 1 changed"
    assert alert.result_link == f"http://127.0.0.1:5173/r/{changed['resultId']}"
    assert "Changed: Tea (Price 3 -> 3.50)" in alert.preview

    details = client.get(f"/api/monitors/{monitor['id']}").json()
    assert details["lastStatus"] == "changed"
    assert details["lastChangeAt"] is not None
    assert details["datasetKey"] == "list:li.product"

    # Monitor results are browsable but kept out of the main history.
    assert client.get(f"/api/results/{changed['resultId']}").json()["monitorId"] == monitor["id"]
    assert client.get("/api/results").json()["total"] == 0


def test_every_run_mode_alerts_on_every_check(env) -> None:
    client, settings, notifier = env
    monitor = create(client, notifyOn="every_run")
    assert check_now(client, settings, monitor["id"])["notificationStatus"] == "sent"
    assert notifier.alerts[0].headline == "Shop prices: checked, baseline recorded"


def test_failures_alert_once_then_pause(env, site: FakeSite) -> None:
    client, settings, notifier = env
    monitor = create(client)
    enable_quietly(settings, monitor["id"])
    site.error = PageFetchError(message="Target page responded with status 503.", status_code=503)

    statuses = [check_now(client, settings, monitor["id"]) for _ in range(4)]
    assert [run["status"] for run in statuses] == ["failed"] * 4
    assert statuses[0]["error"] == "Target page responded with status 503."
    assert [alert.event for alert in notifier.alerts] == ["monitor.failing", "monitor.paused"]

    paused = client.get(f"/api/monitors/{monitor['id']}").json()
    assert paused["enabled"] is False
    assert paused["nextRunAt"] is None
    assert paused["consecutiveFailures"] == 4

    # Turning it back on resets the failure count and schedules a check straight away.
    resumed = client.put(f"/api/monitors/{monitor['id']}", json={**MONITOR, "enabled": True}).json()
    assert resumed["consecutiveFailures"] == 0
    assert resumed["nextRunAt"] is not None


def test_check_now_refuses_overlapping_runs(env) -> None:
    client, _, _ = env
    # With the worker stopped the first check stays queued, so it is still in flight.
    client.app.state.services.worker.stop()  # type: ignore[attr-defined]
    monitor = create(client)
    assert client.post(f"/api/monitors/{monitor['id']}/run").status_code == 202
    assert client.post(f"/api/monitors/{monitor['id']}/run").status_code == 409


def test_scheduler_claims_each_due_monitor_once(settings: Settings) -> None:
    async def scenario() -> tuple[list[str], list[str], list[str]]:
        db = Database(settings.database_url)
        async with db.session() as session:
            monitor = Monitor(
                name="m",
                url="https://shop.test/",
                options={},
                interval_minutes=30,
                next_run_at=utcnow() - timedelta(minutes=1),
            )
            session.add(monitor)
            await session.commit()
        async with db.session() as a, db.session() as b:
            first, second = await asyncio.gather(monitor_repo.claim_due(a), monitor_repo.claim_due(b))
        async with db.session() as session:
            refreshed = await session.get(Monitor, monitor.id)
            assert refreshed is not None
            assert refreshed.next_run_at is not None
            # The cadence stays anchored to the schedule: due a minute ago -> next in 29 minutes.
            assert utcnow() + timedelta(minutes=28) < refreshed.next_run_at < utcnow() + timedelta(minutes=30)
            again = await monitor_repo.claim_due(session)
        await db.dispose()
        return first, second, again

    first, second, again = asyncio.run(scenario())
    assert len(first) + len(second) == 1
    assert again == []


def test_stale_running_runs_do_not_block_a_monitor(settings: Settings) -> None:
    async def scenario() -> str:
        db = Database(settings.database_url)
        async with db.session() as session:
            monitor = Monitor(name="m", url="https://shop.test/", options={}, interval_minutes=30)
            session.add(monitor)
            await session.flush()
            session.add(MonitorRun(monitor_id=monitor.id, status="running", job_id=None))
            await session.commit()
            job_id = await monitor_repo.start_run(session, monitor.id)
            runs, _ = await monitor_repo.list_runs(session, monitor.id)
        await db.dispose()
        assert [run.status for run in runs] == ["running", "failed"]
        assert runs[1].error == "The check was interrupted before it finished."
        return job_id

    assert asyncio.run(scenario())


def test_old_monitor_results_are_pruned(env) -> None:
    client, settings, _ = env
    settings_keep_two = settings.model_copy(update={"monitor_results_kept": 2})
    client.app.state.services.worker.settings = settings_keep_two  # type: ignore[attr-defined]
    monitor = create(client)
    runs = [check_now(client, settings, monitor["id"]) for _ in range(3)]
    assert client.get(f"/api/results/{runs[0]['resultId']}").status_code == 404
    assert client.get(f"/api/results/{runs[2]['resultId']}").status_code == 200
    # The run itself keeps its history even after its result is pruned.
    history = client.get(f"/api/monitors/{monitor['id']}/runs").json()["items"]
    assert len(history) == 3
    assert history[-1]["resultId"] is None


def test_test_notification_endpoint(env) -> None:
    client, _, notifier = env
    monitor = create(client)
    assert client.post(f"/api/monitors/{monitor['id']}/test-notification").json() == {
        "channels": {"webhook": "sent"}
    }
    assert notifier.alerts[-1].event == "monitor.test"

    quiet = create(client, webhookUrl=None)
    assert client.post(f"/api/monitors/{quiet['id']}/test-notification").status_code == 422


def test_deleting_a_monitor_removes_its_runs(env) -> None:
    client, settings, _ = env
    monitor = create(client)
    check_now(client, settings, monitor["id"])
    assert client.delete(f"/api/monitors/{monitor['id']}").status_code == 204
    assert client.get(f"/api/monitors/{monitor['id']}").status_code == 404
    assert client.get(f"/api/monitors/{monitor['id']}/runs").status_code == 404


ALERT = Alert(
    event="monitor.changed",
    monitor_id="m1",
    monitor_name="Prices",
    page_url="https://shop.test/",
    monitor_link="https://app.test/monitors/m1",
    headline="Prices: 1 added",
    preview=["Added: Chai"],
)


def test_webhook_formats() -> None:
    assert webhook_body(ALERT, "https://hooks.slack.com/services/T/B/X") == {"text": ALERT.text()}
    assert webhook_body(ALERT, "https://discord.com/api/webhooks/1/abc") == {"content": ALERT.text()}
    generic = webhook_body(ALERT, "https://example.com/hook")
    assert generic["event"] == "monitor.changed"
    assert generic["monitor"]["link"] == "https://app.test/monitors/m1"
    assert "Added: Chai" in ALERT.text()


def test_webhook_delivery_outcomes(settings: Settings) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(500 if "broken" in request.url.path else 204)

    class Guard(UrlGuard):
        def _host_problem(self, host: str) -> str | None:
            return "blocked" if host == "internal.test" else None

    async def run() -> list[dict[str, str]]:
        notifier = Notifier(
            settings, Guard(), client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
        )
        outcomes = [
            await notifier.send(ALERT, webhook_url="https://example.com/ok", email=None),
            await notifier.send(ALERT, webhook_url="https://example.com/broken", email=None),
            await notifier.send(ALERT, webhook_url="http://internal.test/hook", email="me@example.com"),
        ]
        await notifier.aclose()
        return outcomes

    ok, broken, refused = asyncio.run(run())
    assert ok == {"webhook": "sent"}
    assert broken == {"webhook": "Webhook responded with HTTP 500"}
    assert refused["webhook"].startswith("Webhook address refused")
    assert refused["email"] == "Email isn't configured on this server"
    assert len(requests) == 2  # the private address was never contacted
