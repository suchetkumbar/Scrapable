"""Accounts, sessions, API keys, per-user isolation, quotas and GitHub sign-in."""

import asyncio
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select

from backend.app.core.config import Settings
from backend.app.db.database import Database
from backend.app.db.models import Recipe, ScrapeJob, User, UserSession
from backend.app.main import create_app
from backend.app.services.auth import SESSION_COOKIE, token_hash
from backend.app.services.runtime import build_services
from backend.app.services.url_safety import UrlGuard
from backend.app.services.worker import ScrapeWorker
from tests.helpers import AuthedClient, instant_scrape, wait_for_state

PASSWORD = "correct horse battery staple"
RECIPE = {"name": "R", "itemSelector": "li", "fields": [{"name": "Text"}]}
MONITOR = {"name": "M", "url": "https://example.com/", "intervalMinutes": 60, "enabled": False}


def public(_host: str) -> list[str]:
    return ["93.184.216.34"]


def build_app(settings: Settings, **overrides):
    settings = settings.model_copy(update=overrides)
    services = build_services(settings)
    services.guard = UrlGuard(resolver=public)
    services.worker = ScrapeWorker(
        settings,
        scrape_fn=instant_scrape,
        deps_factory=lambda: None,  # type: ignore[arg-type,return-value]
        on_change=services.events.notify_threadsafe,
    )
    return create_app(settings, services), services


@pytest.fixture
def app(settings: Settings):
    return build_app(settings)[0]


def user_client(app, email: str = "alice@example.com") -> AuthedClient:
    client = AuthedClient(app)
    client.email = email
    return client


def db_count(settings: Settings, model, **where) -> int:
    async def run() -> int:
        db = Database(settings.database_url)
        async with db.session() as session:
            stmt = select(func.count()).select_from(model)
            for key, value in where.items():
                stmt = stmt.where(getattr(model, key) == value)
            count = int(await session.scalar(stmt) or 0)
        await db.dispose()
        return count

    return asyncio.run(run())


def test_register_sets_a_secure_session_cookie(app, settings: Settings) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/register", json={"email": " Alice@Example.com ", "password": PASSWORD}
        )
        assert response.status_code == 201
        assert response.json()["user"]["email"] == "alice@example.com"

        cookie = response.headers["set-cookie"].lower()
        assert f"{SESSION_COOKIE}=" in cookie
        assert "httponly" in cookie
        assert "samesite=lax" in cookie
        assert "path=/api" in cookie

        me = client.get("/api/auth/me").json()
        assert me["auth"] == "session"
        assert me["user"]["hasPassword"] is True

        # Only a hash of the token is stored.
        raw = client.cookies.get(SESSION_COOKIE)
        assert db_count(settings, UserSession, token_hash=token_hash(raw)) == 1
        assert db_count(settings, UserSession, token_hash=raw) == 0


def test_registration_validation(app) -> None:
    with TestClient(app) as client:
        assert (
            client.post("/api/auth/register", json={"email": "a@b.co", "password": "short"}).status_code
            == 422
        )
        assert (
            client.post("/api/auth/register", json={"email": "nope", "password": PASSWORD}).status_code == 422
        )
        assert (
            client.post("/api/auth/register", json={"email": "a@b.co", "password": PASSWORD}).status_code
            == 201
        )
        duplicate = client.post("/api/auth/register", json={"email": "A@B.co", "password": PASSWORD})
        assert duplicate.status_code == 409


def test_login_logout_and_generic_errors(app) -> None:
    with user_client(app) as alice, TestClient(app) as browser:
        wrong = browser.post("/api/auth/login", json={"email": alice.email, "password": "not the password"})
        unknown = browser.post("/api/auth/login", json={"email": "ghost@example.com", "password": PASSWORD})
        assert wrong.status_code == unknown.status_code == 401
        assert wrong.json()["detail"] == unknown.json()["detail"]

        assert (
            browser.post("/api/auth/login", json={"email": alice.email, "password": PASSWORD}).status_code
            == 200
        )
        assert browser.get("/api/auth/me").status_code == 200
        assert browser.post("/api/auth/logout", headers={"X-Requested-With": "scrapable"}).status_code == 204
        assert browser.get("/api/auth/me").status_code == 401


def test_endpoints_require_sign_in(app) -> None:
    with TestClient(app) as client:
        assert client.get("/api/system/health").status_code == 200
        assert client.get("/api/auth/providers").json() == {
            "password": True,
            "registration": True,
            "github": False,
        }
        for method, path in [
            ("GET", "/api/results"),
            ("GET", "/api/recipes"),
            ("GET", "/api/monitors"),
            ("GET", "/api/scrape/jobs"),
            ("POST", "/api/scrape/jobs"),
            ("GET", "/api/account/usage"),
        ]:
            response = client.request(method, path, json={"url": "https://example.com/"})
            assert response.status_code == 401, (method, path)


def test_cookie_writes_need_the_csrf_header(app) -> None:
    with user_client(app) as client:
        del client.headers["X-Requested-With"]
        assert client.post("/api/recipes", json=RECIPE).status_code == 403
        assert client.get("/api/recipes").status_code == 200  # reads are fine
        assert (
            client.post("/api/recipes", json=RECIPE, headers={"X-Requested-With": "scrapable"}).status_code
            == 201
        )


def test_api_keys(app) -> None:
    with user_client(app) as browser, TestClient(app) as script:
        created = browser.post("/api/account/api-keys", json={"name": "CI"})
        assert created.status_code == 201
        key = created.json()["key"]
        assert key.startswith("sk_scr_")
        assert created.json()["prefix"] == key[:12]

        listed = browser.get("/api/account/api-keys").json()["items"]
        assert [item["name"] for item in listed] == ["CI"]
        assert "key" not in listed[0]

        bearer = {"Authorization": f"Bearer {key}"}
        assert script.get("/api/auth/me", headers=bearer).json()["auth"] == "api_key"
        # API-key calls don't need the CSRF header, but can't mint more keys.
        assert script.post("/api/recipes", json=RECIPE, headers=bearer).status_code == 201
        assert script.post("/api/account/api-keys", json={"name": "x"}, headers=bearer).status_code == 403
        assert browser.get("/api/account/api-keys").json()["items"][0]["lastUsedAt"] is not None

        assert browser.delete(f"/api/account/api-keys/{created.json()['id']}").status_code == 204
        revoked = script.get("/api/auth/me", headers=bearer)
        assert revoked.status_code == 401
        assert "revoked" in revoked.json()["detail"]
        assert (
            script.get("/api/auth/me", headers={"Authorization": "Bearer sk_scr_made_up"}).status_code == 401
        )


def test_people_only_see_their_own_data(app, settings: Settings) -> None:
    with user_client(app, "alice@example.com") as alice, user_client(app, "bob@example.com") as bob:
        recipe = alice.post("/api/recipes", json=RECIPE).json()
        monitor = alice.post("/api/monitors", json=MONITOR).json()
        job = alice.post("/api/scrape/jobs", json={"url": "https://example.com/"}).json()
        result_id = wait_for_state(settings.database_url, job["jobId"], {"completed"}).result_id

        assert alice.get("/api/results").json()["total"] == 1
        assert bob.get("/api/results").json()["total"] == 0
        assert bob.get("/api/recipes").json()["items"] == []
        assert bob.get("/api/monitors").json()["items"] == []

        for path in [
            f"/api/results/{result_id}",
            f"/api/recipes/{recipe['id']}",
            f"/api/monitors/{monitor['id']}",
            f"/api/monitors/{monitor['id']}/runs",
            f"/api/scrape/jobs/{job['jobId']}",
            f"/api/scrape/jobs/{job['jobId']}/events",
        ]:
            assert bob.get(path).status_code == 404, path
        assert bob.delete(f"/api/results/{result_id}").status_code == 404
        assert bob.put(f"/api/recipes/{recipe['id']}", json=RECIPE).status_code == 404
        assert bob.post(f"/api/monitors/{monitor['id']}/run").status_code == 404
        assert bob.post(f"/api/scrape/jobs/{job['jobId']}/cancel").status_code == 404
        # Someone else's recipe can't be borrowed either.
        stolen = {"url": "https://example.com/", "recipeId": recipe["id"]}
        assert bob.post("/api/scrape/jobs", json=stolen).status_code == 404
        assert bob.post("/api/monitors", json={**MONITOR, "recipeId": recipe["id"]}).status_code == 404

        assert alice.get(f"/api/results/{result_id}").status_code == 200


def test_first_account_claims_existing_data(app, settings: Settings) -> None:
    async def seed() -> None:
        db = Database(settings.database_url)
        async with db.session() as session:
            session.add(Recipe(name="Old", item_selector="li", fields=[{"name": "t"}]))
            await session.commit()
        await db.dispose()

    asyncio.run(seed())
    with user_client(app, "first@example.com") as first, user_client(app, "second@example.com") as second:
        assert [item["name"] for item in first.get("/api/recipes").json()["items"]] == ["Old"]
        assert second.get("/api/recipes").json()["items"] == []


def test_daily_scrape_quota(settings: Settings) -> None:
    # A high concurrency cap keeps this test about the daily quota alone.
    app, _ = build_app(settings, daily_scrape_quota=2, max_active_jobs_per_client=10)
    with user_client(app) as client:
        for _ in range(2):
            assert client.post("/api/scrape/jobs", json={"url": "https://example.com/"}).status_code == 202
        limited = client.post("/api/scrape/jobs", json={"url": "https://example.com/"})
        assert limited.status_code == 429
        assert "2 scrapes" in limited.json()["detail"]
        # Recipe test runs don't count against the quota.
        preview = {"url": "https://example.com/", "preview": True}
        assert client.post("/api/scrape/jobs", json=preview).status_code == 202
        usage = client.get("/api/account/usage").json()
        assert usage["scrapesToday"] == 2
        assert usage["dailyScrapeQuota"] == 2


def test_sign_in_attempts_are_throttled(settings: Settings) -> None:
    app, _ = build_app(settings, login_attempts_per_15_minutes=3)
    with TestClient(app) as client:
        codes = [
            client.post("/api/auth/login", json={"email": "x@example.com", "password": "wrong"}).status_code
            for _ in range(4)
        ]
        assert codes == [401, 401, 401, 429]


def test_password_change_signs_out_other_sessions(app) -> None:
    with user_client(app) as laptop, TestClient(app) as phone:
        phone.post("/api/auth/login", json={"email": laptop.email, "password": PASSWORD})
        assert phone.get("/api/auth/me").status_code == 200

        wrong = laptop.post(
            "/api/account/password", json={"currentPassword": "nope", "newPassword": "a new password!"}
        )
        assert wrong.status_code == 403
        changed = laptop.post(
            "/api/account/password", json={"currentPassword": PASSWORD, "newPassword": "a new password!"}
        )
        assert changed.status_code == 204
        assert laptop.get("/api/auth/me").status_code == 200
        assert phone.get("/api/auth/me").status_code == 401
        login = phone.post("/api/auth/login", json={"email": laptop.email, "password": "a new password!"})
        assert login.status_code == 200


def test_account_deletion_removes_everything(app, settings: Settings) -> None:
    with user_client(app) as client, user_client(app, "other@example.com") as other:
        other.post("/api/recipes", json=RECIPE)
        client.post("/api/recipes", json=RECIPE)
        job = client.post("/api/scrape/jobs", json={"url": "https://example.com/"}).json()
        wait_for_state(settings.database_url, job["jobId"], {"completed"})
        user_id = client.user_id

        refused = client.request(
            "DELETE", "/api/account", json={"confirmEmail": "wrong@example.com", "password": PASSWORD}
        )
        assert refused.status_code == 422
        deleted = client.request(
            "DELETE", "/api/account", json={"confirmEmail": client.email, "password": PASSWORD}
        )
        assert deleted.status_code == 204

        assert client.get("/api/auth/me").status_code == 401
        assert db_count(settings, User, id=user_id) == 0
        assert db_count(settings, Recipe, owner_id=user_id) == 0
        assert db_count(settings, ScrapeJob, owner_id=user_id) == 0
        assert db_count(settings, Recipe) == 1  # other people's data is untouched


def test_registration_can_be_turned_off(settings: Settings) -> None:
    app, _ = build_app(settings, allow_registration=False)
    with TestClient(app) as client:
        assert client.get("/api/auth/providers").json()["registration"] is False
        assert (
            client.post("/api/auth/register", json={"email": "a@b.co", "password": PASSWORD}).status_code
            == 403
        )


# GitHub sign-in ---------------------------------------------------------------------


def github_app(settings: Settings, emails: list[dict]):
    app, services = build_app(
        settings,
        github_client_id="client-123",
        github_client_secret=SecretStr("secret"),
        public_url="http://app.test",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/login/oauth/access_token":
            assert b"code=good-code" in request.content
            return httpx.Response(200, json={"access_token": "gh-token"})
        assert request.headers["authorization"] == "Bearer gh-token"
        if request.url.path == "/user":
            return httpx.Response(200, json={"id": 42, "login": "octo", "name": "Octo Cat"})
        if request.url.path == "/user/emails":
            return httpx.Response(200, json=emails)
        return httpx.Response(404)

    services.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return app


def start_github(client: TestClient, next_path: str = "/monitors") -> str:
    response = client.get("/api/auth/github/start", params={"next": next_path}, follow_redirects=False)
    assert response.status_code == 302
    location = urlsplit(response.headers["location"])
    query = parse_qs(location.query)
    assert location.netloc == "github.com"
    assert query["client_id"] == ["client-123"]
    assert query["redirect_uri"] == ["http://app.test/api/auth/github/callback"]
    return query["state"][0]


def test_github_sign_in_creates_an_account(settings: Settings) -> None:
    app = github_app(settings, [{"email": "Octo@Example.com", "primary": True, "verified": True}])
    with TestClient(app) as client:
        assert client.get("/api/auth/providers").json()["github"] is True
        state = start_github(client)
        callback = client.get(
            "/api/auth/github/callback", params={"code": "good-code", "state": state}, follow_redirects=False
        )
        assert callback.status_code == 302
        assert callback.headers["location"] == "http://app.test/monitors"
        me = client.get("/api/auth/me").json()["user"]
        assert me["email"] == "octo@example.com"
        assert me["githubLinked"] is True
        assert me["hasPassword"] is False


def test_github_links_an_existing_account_by_verified_email(app, settings: Settings) -> None:
    with user_client(app, "octo@example.com"):
        pass
    gh = github_app(settings, [{"email": "octo@example.com", "primary": True, "verified": True}])
    with TestClient(gh) as client:
        state = start_github(client)
        client.get(
            "/api/auth/github/callback", params={"code": "good-code", "state": state}, follow_redirects=False
        )
        me = client.get("/api/auth/me").json()["user"]
        assert me["hasPassword"] is True
        assert me["githubLinked"] is True
    assert db_count(settings, User) == 1


@pytest.mark.parametrize(
    ("emails", "params", "error"),
    [
        (
            [{"email": "o@example.com", "primary": True, "verified": True}],
            {"code": "good-code", "state": "forged"},
            "github-state",
        ),
        (
            [{"email": "o@example.com", "primary": True, "verified": False}],
            {"code": "good-code"},
            "github-email",
        ),
    ],
)
def test_github_sign_in_failures(settings: Settings, emails, params, error) -> None:
    app = github_app(settings, emails)
    with TestClient(app) as client:
        state = start_github(client)
        response = client.get(
            "/api/auth/github/callback", params={"state": state, **params}, follow_redirects=False
        )
        assert response.headers["location"] == f"http://app.test/login?error={error}"
        assert client.get("/api/auth/me").status_code == 401


def test_github_next_cannot_redirect_off_site(settings: Settings) -> None:
    app = github_app(settings, [{"email": "o@example.com", "primary": True, "verified": True}])
    with TestClient(app) as client:
        state = start_github(client, next_path="//evil.example/steal")
        callback = client.get(
            "/api/auth/github/callback", params={"code": "good-code", "state": state}, follow_redirects=False
        )
        assert callback.headers["location"] == "http://app.test/"
