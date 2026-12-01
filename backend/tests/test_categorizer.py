from backend.app.schemas.scrape import ScrapedImage, ScrapedLink
from backend.app.services.categorizer import classify_scrape


def _classify(**overrides):
    params = {
        "url": "https://example.com/",
        "final_url": "https://example.com/",
        "title": "",
        "description": "",
        "headings": [],
        "paragraphs": [],
        "images": [],
        "links": [],
        "tables": [],
        "meta": [],
        "raw_result": {},
    }
    params.update(overrides)
    return classify_scrape(**params)


def test_documentation_site() -> None:
    report = _classify(
        url="https://example.com/docs/api/reference",
        final_url="https://example.com/docs/api/reference",
        title="API Reference - Getting started",
        headings=["Getting started", "Request parameters", "Response body"],
        paragraphs=["Install the SDK and configure the endpoint before sending a request."] * 4,
        raw_result={"analysis": {"counts": {"codeBlockCount": 12, "navLinkCount": 30}}},
    )
    assert report.key == "documentation"
    assert report.rationale


def test_ecommerce_site() -> None:
    report = _classify(
        url="https://shop.example.com/products/widget",
        title="Widget - Buy now",
        paragraphs=["Add to cart today. Free shipping on every product, price includes discount."],
        images=[ScrapedImage(src=f"https://cdn.example.com/{i}.jpg", alt="") for i in range(12)],
        raw_result={"analysis": {"schemaTypes": ["product", "offer"], "counts": {"priceMentionCount": 6}}},
    )
    assert report.key == "ecommerce"
    assert 0.48 <= report.confidence <= 0.98


def test_job_portal_site() -> None:
    report = _classify(
        url="https://example.com/careers/jobs/123",
        title="Senior Engineer - Apply now",
        paragraphs=["Job description: 5 years of experience required. Salary and location below."],
        links=[ScrapedLink(href="https://example.com/apply", text="Apply now")],
        raw_result={"analysis": {"schemaTypes": ["jobposting"], "counts": {"formCount": 1}}},
    )
    assert report.key == "job_portal"


def test_unremarkable_page_is_general() -> None:
    report = _classify(title="Hello", paragraphs=["Just a page with nothing in particular on it at all."])
    assert report.key == "general"
    assert report.label == "General website"
