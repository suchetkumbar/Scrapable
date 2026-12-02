"""Serving the built frontend, security headers, request ids and JSON logs."""

import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.observability import JsonFormatter, request_id_var
from backend.app.main import create_app
from backend.app.services.runtime import build_services


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    (root / "assets" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (root / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("not public", encoding="utf-8")
    return root


def client_for(settings: Settings, **overrides) -> TestClient:
    settings = settings.model_copy(update=overrides)
    return TestClient(create_app(settings, build_services(settings)))


def test_serves_the_single_page_app(settings: Settings, dist: Path) -> None:
    with client_for(settings, static_dir=str(dist)) as client:
        for path in ("/", "/history", "/r/some-result", "/monitors/abc/edit"):
            page = client.get(path)
            assert page.status_code == 200
            assert "id=root" in page.text
            assert page.headers["cache-control"] == "no-cache"

        asset = client.get("/assets/index-abc123.js")
        assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert client.get("/favicon.svg").headers["cache-control"] == "public, max-age=3600"

        # Unknown API paths stay JSON 404s instead of returning the app.
        missing = client.get("/api/nope")
        assert missing.status_code == 404
        assert missing.headers["content-type"].startswith("application/json")
        assert client.get("/api/system/health").status_code == 200

        # Path traversal can't escape the build directory.
        for sneaky in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"):
            assert "not public" not in client.get(sneaky).text


def test_security_headers(settings: Settings, dist: Path) -> None:
    with client_for(settings, static_dir=str(dist)) as client:
        page = client.get("/")
        assert page.headers["x-content-type-options"] == "nosniff"
        assert page.headers["x-frame-options"] == "DENY"
        csp = page.headers["content-security-policy"]
        assert "script-src 'self'" in csp
        assert "frame-ancestors 'none'" in csp
        assert "strict-transport-security" not in page.headers
        # Swagger UI loads assets from a CDN, so /docs is exempt from the app's CSP.
        assert "content-security-policy" not in client.get("/docs").headers

    with client_for(settings, cookie_secure=True) as secure:
        assert secure.get("/api/system/health").headers["strict-transport-security"].startswith("max-age=")


def test_request_ids(settings: Settings) -> None:
    with client_for(settings) as client:
        generated = client.get("/api/system/health").headers["x-request-id"]
        assert len(generated) == 32
        assert (
            client.get("/api/system/health", headers={"X-Request-ID": "trace-12345678"}).headers[
                "x-request-id"
            ]
            == "trace-12345678"
        )
        # Malformed ids are replaced rather than echoed into logs.
        assert (
            client.get("/api/system/health", headers={"X-Request-ID": "bad id\n"}).headers["x-request-id"]
            != "bad id\n"
        )


def test_json_log_lines() -> None:
    record = logging.LogRecord("backend.app", logging.INFO, __file__, 1, "Scrape %s done", ("abc",), None)
    record.request_id = "trace-12345678"
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "Scrape abc done"
    assert entry["level"] == "INFO"
    assert entry["request_id"] == "trace-12345678"
    assert request_id_var.get() is None


def test_postgres_urls_use_the_async_driver() -> None:
    from backend.app.core.config import normalise_database_url

    assert normalise_database_url("postgres://u:p@db:5432/app?sslmode=require") == (
        "postgresql+asyncpg://u:p@db:5432/app?ssl=require"
    )
    assert normalise_database_url("postgresql+asyncpg://u@db/app") == "postgresql+asyncpg://u@db/app"
    assert normalise_database_url("sqlite+aiosqlite:///x.db") == "sqlite+aiosqlite:///x.db"
