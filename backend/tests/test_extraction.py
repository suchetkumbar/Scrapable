from backend.app.schemas.scrape import ScrapeRequest
from backend.app.services.extraction import select_next_candidate, snapshot_from_raw
from backend.app.services.robots import RobotsCheckResult

ROBOTS = RobotsCheckResult(url="https://site.test/robots.txt", allowed=True, status="allowed")


def test_snapshot_normalises_raw_output() -> None:
    raw = {
        "title": "  Hello   world ",
        "description": "",
        "headings": ["Intro", "Intro", "x"],
        "paragraphs": ["short", "A paragraph that is definitely longer than thirty characters."],
        "links": [{"href": "https://site.test/a#frag", "text": ""}, {"href": "mailto:x@y.z", "text": "mail"}],
        "images": [{"src": "https://site.test/i.png", "alt": "logo"}],
        "tables": [{"caption": "", "rows": [["a", "b"], []]}],
        "meta": [{"key": "og:title", "value": "Hello"}],
        "pagination": {
            "hasPagination": True,
            "nextUrl": "https://site.test/page/2",
            "candidates": [
                {"kind": "next", "label": "Next", "href": "https://site.test/page/2", "pageNumber": None}
            ],
        },
    }
    snapshot = snapshot_from_raw(
        raw=raw,
        request=ScrapeRequest(url="https://site.test/"),
        url="https://site.test/",
        final_url="https://site.test/#top",
        page_number=1,
        status_code=200,
        robots=ROBOTS,
    )

    assert snapshot.title == "Hello world"
    assert snapshot.final_url == "https://site.test/"
    assert snapshot.headings == ["Intro"]
    assert len(snapshot.paragraphs) == 1
    assert snapshot.description.startswith("A paragraph")
    assert [link.href for link in snapshot.links] == ["https://site.test/a"]
    assert snapshot.tables[0].caption is None
    assert any(item.key == "robots:status" for item in snapshot.meta)
    assert select_next_candidate(snapshot.pagination_candidates, set()) is not None


def test_snapshot_tolerates_garbage() -> None:
    snapshot = snapshot_from_raw(
        raw="not a dict",
        request=ScrapeRequest(url="https://site.test/"),
        url="https://site.test/",
        final_url="",
        page_number=1,
        status_code=None,
        robots=ROBOTS,
    )
    assert snapshot.title == "https://site.test/"
    assert snapshot.description == ""
    assert snapshot.links == []
