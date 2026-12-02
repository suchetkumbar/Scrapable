"""The egress proxy connects only to public addresses, closing the DNS-rebinding gap."""

import httpx
import pytest

from backend.app.schemas.scrape import ScrapeRequest
from backend.app.services.browser_pool import BrowserPool
from backend.app.services.egress_proxy import EgressProxy
from backend.app.services.robots import RobotsCheckResult
from backend.app.services.scraper import ScraperDeps, UnsafeTargetError, scrape_page
from tests.conftest import HostBlockingGuard

pytestmark = pytest.mark.anyio

FAST = {"render_delay_ms": 0, "timeout_ms": 15000, "enable_infinite_scroll": False}


def resolver(mapping: dict[str, list[str]]):
    async def resolve(host: str, _port: int) -> list[str]:
        if host not in mapping:
            raise OSError("unknown host")
        return mapping[host]

    return resolve


async def test_forwards_http_to_allowed_addresses(site_url: str) -> None:
    port = site_url.rsplit(":", 1)[1]
    proxy = EgressProxy(allow_private=True, resolver=resolver({"fixture.test": ["127.0.0.1"]}))
    async with httpx.AsyncClient(proxy=await proxy.start()) as client:
        response = await client.get(f"http://fixture.test:{port}/list/1.html")
    await proxy.close()
    assert response.status_code == 200
    assert "Catalog page 1" in response.text


async def test_refuses_hosts_that_resolve_to_private_addresses(site_url: str) -> None:
    port = site_url.rsplit(":", 1)[1]
    proxy = EgressProxy(
        allow_private=False,
        resolver=resolver({"rebind.test": ["93.184.216.34", "127.0.0.1"], "public.test": ["93.184.216.34"]}),
    )
    async with httpx.AsyncClient(proxy=await proxy.start()) as client:
        plain = await client.get(f"http://rebind.test:{port}/list/1.html")
        literal = await client.get(f"http://127.0.0.1:{port}/list/1.html")
        with pytest.raises(httpx.ProxyError):
            await client.get("https://rebind.test/")
    await proxy.close()

    assert plain.status_code == 403
    assert plain.headers["x-scrapable-egress"] == "blocked"
    assert literal.headers["x-scrapable-egress"] == "blocked"
    assert proxy.was_blocked("rebind.test")
    assert not proxy.was_blocked("public.test")


class AllowAllRobots:
    async def check(self, url: str) -> RobotsCheckResult:
        return RobotsCheckResult(url=f"{url}/robots.txt", allowed=True, status="allowed")

    async def aclose(self) -> None:
        pass


async def browser_deps(proxy: EgressProxy) -> ScraperDeps:
    # The guard approves every name except localhost: it stands for the first, harmless DNS answer.
    return ScraperDeps(
        browsers=BrowserPool("chromium", proxy_url=await proxy.start()),
        user_agent="ScrapableTest/1.0",
        guard=HostBlockingGuard(blocked_hosts={"localhost"}),
        robots=AllowAllRobots(),  # type: ignore[arg-type]
        max_crawl_delay_seconds=0,
        egress=proxy,
    )


@pytest.mark.browser
async def test_browser_traffic_goes_through_the_proxy(site_url: str) -> None:
    port = site_url.rsplit(":", 1)[1]
    proxy = EgressProxy(allow_private=True, resolver=resolver({"fixture.test": ["127.0.0.1"]}))
    deps = await browser_deps(proxy)
    try:
        # "fixture.test" only exists in the proxy's resolver, so loading it proves the route.
        result = await scrape_page(ScrapeRequest(url=f"http://fixture.test:{port}/list/1.html", **FAST), deps)
    finally:
        await deps.browsers.close()
        await proxy.close()
    assert result.title == "Catalog page 1"


@pytest.mark.browser
async def test_dns_rebinding_is_stopped_at_connect_time(site_url: str) -> None:
    port = site_url.rsplit(":", 1)[1]
    # The guard saw a public answer; when the proxy resolves it, it points at this machine.
    proxy = EgressProxy(allow_private=False, resolver=resolver({"rebind.test": ["127.0.0.1"]}))
    deps = await browser_deps(proxy)
    try:
        with pytest.raises(UnsafeTargetError, match="private or internal"):
            await scrape_page(ScrapeRequest(url=f"http://rebind.test:{port}/list/1.html", **FAST), deps)
    finally:
        await deps.browsers.close()
        await proxy.close()


async def test_robots_fetches_go_through_the_proxy(site_url: str) -> None:
    from backend.app.services.robots import RobotsChecker

    port = site_url.rsplit(":", 1)[1]
    proxy = EgressProxy(allow_private=False, resolver=resolver({"rebind.test": ["127.0.0.1"]}))
    checker = RobotsChecker(
        guard=HostBlockingGuard(blocked_hosts=set()),
        user_agent="ScrapableTest/1.0",
        robots_user_agent="ScrapableBot",
        proxy_url=await proxy.start(),
    )
    result = await checker.check(f"http://rebind.test:{port}/list/1.html")
    await checker.aclose()
    await proxy.close()
    assert result.status == "unreachable_unsafe_address"
    assert result.allowed is False
