from backend.app.schemas.datasets import Dataset, DatasetColumn
from backend.app.services.diff import choose_key, diff_rows, summary, watched_dataset
from tests.factories import make_response

COLUMNS = [
    DatasetColumn(key="title", label="Title"),
    DatasetColumn(key="link", label="Link", attribute="href"),
    DatasetColumn(key="price", label="Price"),
]


def book(title: str, price: str, slug: str | None = None) -> dict:
    return {"title": title, "link": f"/book/{slug or title.lower()}", "price": price}


def test_keyed_diff_reports_added_removed_and_changed() -> None:
    before = [book("Tea", "£3"), book("Coffee", "£4"), book("Cocoa", "£2")]
    after = [book("Tea", "£3"), book("Coffee", "£5"), book("Chai", "£6")]

    diff = diff_rows(before, after, COLUMNS)

    assert diff.key_field == "link"  # links are preferred as row identity
    assert diff.counts == {"added": 1, "removed": 1, "changed": 1}
    assert [row["title"] for row in diff.added] == ["Chai"]
    assert [row["title"] for row in diff.removed] == ["Cocoa"]
    [change] = diff.changed
    assert change.key == "/book/coffee"
    assert [(f.field, f.before, f.after) for f in change.fields] == [("price", "£4", "£5")]
    assert summary(diff) == "1 added, 1 removed, 1 changed"
    assert diff.total == 3


def test_reordering_and_whitespace_are_not_changes() -> None:
    before = [book("Tea", "£3"), book("Coffee", "£4")]
    after = [book("Coffee", " £4 "), book("Tea", "£3")]
    diff = diff_rows(before, after, COLUMNS)
    assert not diff.has_changes
    assert summary(diff) == "no changes"


def test_falls_back_to_whole_rows_without_a_unique_key() -> None:
    columns = [DatasetColumn(key="text", label="Text")]
    before = [{"text": "a"}, {"text": "a"}, {"text": "b"}]
    after = [{"text": "a"}, {"text": "b"}, {"text": "c"}]
    diff = diff_rows(before, after, columns)
    assert diff.key_field is None
    assert diff.counts == {"added": 1, "removed": 1, "changed": 0}
    assert diff.added == [{"text": "c"}]
    assert diff.removed == [{"text": "a"}]


def test_explicit_key_field_wins_and_invalid_one_is_ignored() -> None:
    before = [book("Tea", "£3", "x"), book("Coffee", "£4", "y")]
    after = [book("Tea", "£3", "z"), book("Coffee", "£4", "y")]
    by_title = diff_rows(before, after, COLUMNS, key_field="title")
    assert by_title.key_field == "title"
    assert by_title.counts == {"added": 0, "removed": 0, "changed": 1}
    assert diff_rows(before, after, COLUMNS, key_field="nope").key_field == "link"


def test_choose_key_skips_missing_and_multi_value_columns() -> None:
    columns = [
        DatasetColumn(key="tags", label="Tags", multiple=True),
        DatasetColumn(key="sku", label="SKU"),
        DatasetColumn(key="name", label="Name"),
    ]
    rows = [{"tags": ["a"], "sku": None, "name": "x"}, {"tags": ["b"], "sku": "2", "name": "y"}]
    assert choose_key(columns, rows) == "name"


def test_watched_dataset_prefers_recipe_then_matching_list_then_text() -> None:
    response = make_response()
    detected = [
        Dataset(
            key=f"list:{n}", label=n, source="detected", columns=COLUMNS, rows=[book("A", "1")], total_rows=1
        )
        for n in ("first", "second")
    ]
    response.datasets = detected
    assert watched_dataset(response, "list:second").key == "list:second"
    assert watched_dataset(response, "list:gone").key == "list:first"

    response.datasets = [
        *detected,
        Dataset(
            key="recipe", label="R", source="recipe", columns=COLUMNS, rows=[book("B", "2")], total_rows=1
        ),
    ]
    assert watched_dataset(response).key == "recipe"

    response.datasets = []
    response.headings = ["Welcome"]
    text = watched_dataset(response)
    assert text.key == "page-text"
    assert text.rows == [{"text": "Welcome"}]
