import httpx
import pytest

from backend.app.services.robots import RobotsChecker, policy_from_response
from backend.app.services.url_safety import UrlGuard

pytestmark = pytest.mark.anyio

ROBOTS = """
User-agent: *
Disallow: /admin/

User-agent: ScrapableBot
Disallow: /no-bots/
Crawl-delay: 3
"""


def test_parsed_rules_use_the_bot_specific_group() -> None:
    policy = policy_from_response("https://site.test/robots.txt", 200, ROBOTS)
    blocked = policy.evaluate("https://site.test/no-bots/page", "ScrapableBot")
    allowed = policy.evaluate("https://site.test/admin/page", "ScrapableBot")

    assert blocked.allowed is False
    assert blocked.status == "blocked"
    # The bot-specific group replaces "*", so /admin/ is allowed for ScrapableBot.
    assert allowed.allowed is True
    assert allowed.crawl_delay == 3


@pytest.mark.parametrize(
    ("status_code", "allowed", "status"),
    [
        (404, True, "not_found"),
        (401, True, "unavailable_http_401"),
        (403, True, "unavailable_http_403"),
        (429, False, "unreachable_http_429"),
        (500, False, "unreachable_http_500"),
        (503, False, "unreachable_http_503"),
        (None, False, "unreachable"),
    ],
)
def test_rfc9309_status_semantics(status_code: int | None, allowed: bool, status: str) -> None:
    result = policy_from_response("https://site.test/robots.txt", status_code, "").evaluate(
        "https://site.test/page", "ScrapableBot"
    )
    assert (result.allowed, result.status) == (allowed, status)


def _checker(handler, guard: UrlGuard | None = None) -> RobotsChecker:
    return RobotsChecker(
        guard=guard or UrlGuard(allow_private=True),
        user_agent="ScrapableTest/1.0",
        robots_user_agent="ScrapableBot",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )


async def test_robots_are_cached_per_origin() -> None:
    hits: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hits.append(str(request.url))
        assert request.headers["user-agent"] == "ScrapableTest/1.0"
        return httpx.Response(200, text=ROBOTS)

    checker = _checker(handler)
    await checker.check("https://site.test/a")
    await checker.check("https://site.test/b")
    await checker.check("https://other.test/a")
    assert hits == ["https://site.test/robots.txt", "https://other.test/robots.txt"]


async def test_concurrent_checks_share_one_fetch() -> None:
    import anyio

    hits: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hits.append(str(request.url))
        return httpx.Response(200, text=ROBOTS)

    checker = _checker(handler)
    async with anyio.create_task_group() as group:
        for path in ("a", "b", "c", "d"):
            group.start_soon(checker.check, f"https://site.test/{path}")
    assert hits == ["https://site.test/robots.txt"]


async def test_redirects_are_followed_and_validated() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "site.test":
            return httpx.Response(301, headers={"location": "https://cdn.test/robots.txt"})
        return httpx.Response(200, text=ROBOTS)

    assert (await _checker(handler).check("https://site.test/no-bots/x")).allowed is False


async def test_redirect_to_private_network_is_treated_as_unreachable() -> None:
    class Guard(UrlGuard):
        def _host_problem(self, host: str) -> str | None:
            return "blocked" if host == "internal.test" else None

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://internal.test/robots.txt"})

    result = await _checker(handler, Guard()).check("https://site.test/page")
    assert result.allowed is False
    assert result.status == "unreachable_unsafe_redirect"


async def test_network_errors_disallow() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    assert (await _checker(handler).check("https://site.test/page")).allowed is False
