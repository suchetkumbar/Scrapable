"""Structured extraction against fixture pages in a real browser."""

import pytest

from backend.app.schemas.datasets import RecipeField, RecipeSpec
from backend.app.schemas.scrape import ScrapeRequest
from backend.app.services.scraper import ScraperDeps, scrape_page

pytestmark = [pytest.mark.browser, pytest.mark.anyio]

FAST = {"render_delay_ms": 0, "timeout_ms": 15000, "enable_infinite_scroll": False}


def by_source(result, source):
    return [dataset for dataset in result.datasets if dataset.source == source]


async def test_detects_the_quote_list_ahead_of_navigation(site_url: str, fixture_deps: ScraperDeps) -> None:
    result = await scrape_page(ScrapeRequest(url=f"{site_url}/quotes.html", **FAST), fixture_deps)
    detected = by_source(result, "detected")

    best = detected[0]
    assert best.label == "Quote list"
    assert best.total_rows == 6
    keys = [column.key for column in best.columns]
    assert {"text", "author", "tag", "tag_link"} <= set(keys), keys
    assert best.rows[0]["author"] == "Albert Einstein"
    assert best.rows[4]["author"] == "André Gide"
    assert best.rows[0]["tag"] == ["life", "q1"]
    assert str(best.rows[0]["tag_link"]).startswith("[") or isinstance(best.rows[0]["tag_link"], list)
    # Constant text ("by", "Tags:") is not a column.
    assert all(row["text"] and row["text"].startswith("“Quote number") for row in best.rows)
    # The menu is never the top suggestion.
    assert all("menu" not in (dataset.item_selector or "") for dataset in detected[:1])


async def test_detected_selector_round_trips_as_a_recipe(site_url: str, fixture_deps: ScraperDeps) -> None:
    first = await scrape_page(ScrapeRequest(url=f"{site_url}/quotes.html", **FAST), fixture_deps)
    best = by_source(first, "detected")[0]
    recipe = RecipeSpec(
        name="Quotes",
        item_selector=best.item_selector or "",
        fields=[
            RecipeField(
                name=column.label,
                selector=column.selector or "",
                attribute=column.attribute,
                multiple=column.multiple,
            )
            for column in best.columns
        ],
    )
    second = await scrape_page(
        ScrapeRequest(url=f"{site_url}/quotes.html", detect_lists=False, recipe=recipe, **FAST), fixture_deps
    )
    [dataset] = by_source(second, "recipe")
    assert dataset.total_rows == 6
    assert [row[best.columns[1].key] for row in dataset.rows] == [
        row[best.columns[1].key] for row in best.rows
    ]


async def test_recipe_fields_and_errors(site_url: str, fixture_deps: ScraperDeps) -> None:
    recipe = RecipeSpec(
        name="Products",
        item_selector="article.product_pod",
        fields=[
            RecipeField(name="Name", selector="h3 a"),
            RecipeField(name="Link", selector="h3 a", attribute="href"),
            RecipeField(name="Image", selector="img", attribute="src"),
            RecipeField(name="Alt", selector="img", attribute="alt"),
            RecipeField(name="Price", selector=".price_color"),
            RecipeField(name="Broken", selector="p[[["),
        ],
    )
    result = await scrape_page(
        ScrapeRequest(url=f"{site_url}/products.html", detect_lists=False, recipe=recipe, **FAST),
        fixture_deps,
    )
    [dataset] = by_source(result, "recipe")
    assert dataset.label == "Products"
    assert dataset.rows[0] == {
        "name": "Tea",
        "link": f"{site_url}/p/tea",
        "image": f"{site_url}/img/tea.jpg",
        "alt": "Tea",
        "price": "£3.50",
        "broken": None,
    }
    assert dataset.errors == ['The selector for "Broken" is not valid CSS.']
    assert not by_source(result, "detected")


async def test_invalid_item_selector_is_reported_not_fatal(site_url: str, fixture_deps: ScraperDeps) -> None:
    recipe = RecipeSpec(item_selector="div[[", fields=[RecipeField(name="x")])
    result = await scrape_page(
        ScrapeRequest(url=f"{site_url}/products.html", recipe=recipe, **FAST), fixture_deps
    )
    [dataset] = by_source(result, "recipe")
    assert dataset.rows == []
    assert "not valid CSS" in dataset.errors[0]
    assert result.title == "Products fixture"


async def test_structured_data_is_grouped_by_type(site_url: str, fixture_deps: ScraperDeps) -> None:
    result = await scrape_page(ScrapeRequest(url=f"{site_url}/products.html", **FAST), fixture_deps)
    [products] = by_source(result, "structured_data")
    assert products.label == "Product"
    assert [column.key for column in products.columns][:2] == ["name", "offers_price"]
    assert [row["name"] for row in products.rows] == ["Tea", "Coffee"]
    assert products.rows[1]["offers_price"] == "4.25"


async def test_recipe_rows_merge_across_pages(site_url: str, fixture_deps: ScraperDeps) -> None:
    recipe = RecipeSpec(
        name="Items", item_selector="main li", fields=[RecipeField(name="Item", selector="h2")]
    )
    request = ScrapeRequest(
        url=f"{site_url}/list/1.html",
        pagination_mode="all",
        page_limit=3,
        recipe=recipe,
        detect_lists=False,
        **FAST,
    )
    result = await scrape_page(request, fixture_deps)
    [dataset] = by_source(result, "recipe")
    assert [row["item"] for row in dataset.rows] == [f"Item {n}-{x}" for n in (1, 2, 3) for x in "AB"]
    assert dataset.total_rows == 6


async def test_every_template_is_valid_css(site_url: str, fixture_deps: ScraperDeps) -> None:
    from backend.app.services.recipe_templates import TEMPLATES

    for template in TEMPLATES:
        recipe = RecipeSpec(name=template.name, item_selector=template.item_selector, fields=template.fields)
        result = await scrape_page(
            ScrapeRequest(url=f"{site_url}/list/1.html", detect_lists=False, recipe=recipe, **FAST),
            fixture_deps,
        )
        [dataset] = by_source(result, "recipe")
        assert dataset.errors == [], (template.key, dataset.errors)

    table = next(template for template in TEMPLATES if template.key == "table-rows")
    result = await scrape_page(
        ScrapeRequest(
            url=f"{site_url}/list/1.html",
            detect_lists=False,
            recipe=RecipeSpec(item_selector="table tr", fields=table.fields),
            **FAST,
        ),
        fixture_deps,
    )
    assert by_source(result, "recipe")[0].rows[-1]["column_1"] == "1-A"
