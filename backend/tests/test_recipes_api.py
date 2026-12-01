import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from tests.helpers import wait_for_state
from tests.test_api import make_client

RECIPE = {
    "name": "Quotes",
    "description": "Quotes and authors",
    "site": "https://www.Quotes.toscrape.com/page/1/",
    "itemSelector": "div.quote",
    "fields": [
        {"name": "Quote", "selector": "span.text"},
        {"name": "Tags", "selector": "a.tag", "multiple": True},
        {"name": "Author page", "selector": "a", "attribute": "href"},
    ],
}


@pytest.fixture
def client(settings: Settings):
    with make_client(settings) as test_client:
        yield test_client


def test_crud(client: TestClient) -> None:
    created = client.post("/api/recipes", json=RECIPE)
    assert created.status_code == 201, created.text
    recipe = created.json()
    assert recipe["site"] == "quotes.toscrape.com"
    assert recipe["fields"][1] == {"name": "Tags", "selector": "a.tag", "attribute": "text", "multiple": True}

    assert client.get(f"/api/recipes/{recipe['id']}").json()["name"] == "Quotes"
    assert [item["id"] for item in client.get("/api/recipes").json()["items"]] == [recipe["id"]]

    updated = client.put(f"/api/recipes/{recipe['id']}", json={**RECIPE, "name": "Famous quotes", "site": ""})
    assert updated.json()["name"] == "Famous quotes"
    assert updated.json()["site"] is None
    assert updated.json()["updatedAt"] >= recipe["updatedAt"]

    assert client.delete(f"/api/recipes/{recipe['id']}").status_code == 204
    assert client.get(f"/api/recipes/{recipe['id']}").status_code == 404


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"itemSelector": "  "}, "itemSelector"),
        ({"fields": []}, "at least 1"),
        ({"fields": [{"name": "A"}, {"name": "a"}]}, "used twice"),
        ({"fields": [{"name": "A", "attribute": "on click"}]}, "pattern"),
        ({"site": "not a host!"}, "hostname"),
        ({"name": ""}, "at least 1"),
    ],
)
def test_validation(client: TestClient, change: dict, message: str) -> None:
    response = client.post("/api/recipes", json={**RECIPE, **change})
    assert response.status_code == 422
    assert message in response.text


def test_templates(client: TestClient) -> None:
    templates = client.get("/api/recipes/templates").json()["items"]
    assert {template["key"] for template in templates} >= {"articles", "products", "table-rows", "links"}
    assert all(template["fields"] for template in templates)


def test_jobs_snapshot_the_saved_recipe(client: TestClient, settings: Settings) -> None:
    recipe_id = client.post("/api/recipes", json=RECIPE).json()["id"]
    job = client.post("/api/scrape/jobs", json={"url": "https://example.com/", "recipeId": recipe_id}).json()
    wait_for_state(settings.database_url, job["jobId"], {"completed"})

    # Editing the recipe afterwards does not change what the job ran with.
    client.put(f"/api/recipes/{recipe_id}", json={**RECIPE, "itemSelector": "li"})

    import asyncio

    from backend.app.db.database import Database
    from backend.app.repositories import jobs as job_repo

    async def options() -> dict:
        db = Database(settings.database_url)
        async with db.session() as session:
            stored = await job_repo.get_job(session, job["jobId"])
        await db.dispose()
        assert stored is not None
        return stored.options

    stored = asyncio.run(options())
    assert stored["recipe_id"] == recipe_id
    assert stored["recipe"]["item_selector"] == "div.quote"
    assert stored["recipe"]["name"] == "Quotes"


def test_recipe_errors_on_job_creation(client: TestClient) -> None:
    missing = client.post("/api/scrape/jobs", json={"url": "https://example.com/", "recipeId": "nope"})
    assert missing.status_code == 404
    both = client.post(
        "/api/scrape/jobs",
        json={
            "url": "https://example.com/",
            "recipeId": "x",
            "recipe": {"itemSelector": "li", "fields": [{"name": "a"}]},
        },
    )
    assert both.status_code == 422
