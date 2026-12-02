from backend.app.schemas.datasets import Dataset, DatasetColumn, RecipeField, RecipeSpec
from backend.app.services.datasets import (
    detected_datasets,
    merge_datasets,
    recipe_dataset,
    structured_datasets,
)


def test_recipe_dataset_uses_field_names_as_columns() -> None:
    recipe = RecipeSpec(
        name="Books",
        item_selector="article",
        fields=[
            RecipeField(name="Title"),
            RecipeField(name="Title!", selector="h3"),
            RecipeField(name="Tags", multiple=True),
        ],
    )
    dataset = recipe_dataset(
        recipe, {"rows": [{"Title": "A", "Title!": "B", "Tags": ["x", "", None]}], "total": 7}
    )
    assert [column.key for column in dataset.columns] == ["title", "title_2", "tags"]
    assert [column.label for column in dataset.columns] == ["Title", "Title!", "Tags"]
    assert dataset.rows == [{"title": "A", "title_2": "B", "tags": ["x"]}]
    assert dataset.total_rows == 7


def test_detected_columns_are_named_from_their_paths() -> None:
    [dataset] = detected_datasets(
        [
            {
                "itemSelector": "ol > li.col-xs-6",
                "signature": "li.col-xs-6.col-sm-4",
                "total": 2,
                "columns": [
                    {"path": "h3:not([class]) a:not([class])", "selector": "h3 a", "attribute": "text"},
                    {"path": "h3:not([class]) a:not([class])", "selector": "h3 a", "attribute": "href"},
                    {"path": "p.price_color", "selector": "p.price_color", "attribute": "text"},
                    {"path": "img.thumbnail", "selector": "img.thumbnail", "attribute": "src"},
                    {"path": "a:not([class])", "selector": "a", "attribute": "text"},
                ],
                "rows": [
                    ["Tea", "/tea", "£3", "/t.jpg", "More"],
                    ["Cocoa", "/cocoa", "£2", "/c.jpg", "More"],
                ],
            }
        ]
    )
    assert dataset.label == "Item list"  # layout classes like col-xs-6 never name a list
    assert [column.key for column in dataset.columns] == [
        "title",
        "title_link",
        "price_color",
        "thumbnail_image",
        "link_text",
    ]
    assert dataset.rows[1]["title_link"] == "/cocoa"


def test_structured_data_flattens_and_skips_page_furniture() -> None:
    datasets = structured_datasets(
        [
            {"@type": "WebSite", "name": "Shop"},
            {"@type": "BreadcrumbList"},
            {
                "@type": ["Product", "Thing"],
                "name": "Tea",
                "image": ["a.jpg", "b.jpg"],
                "offers": [{"@type": "Offer", "price": 3.5, "priceCurrency": "GBP"}],
                "inStock": True,
                "brand": {"@type": "Brand", "name": "Leaf", "logo": {"url": "deep.png"}},
            },
            {"@type": "https://schema.org/Product", "name": "Coffee", "offers": {"price": "4"}},
        ]
    )
    [products] = datasets
    assert products.key == "schema:Product"
    keys = [column.key for column in products.columns]
    assert keys[:2] == ["name", "offers_price"]
    assert "brand_logo_url" not in keys  # nesting stops after one level
    assert products.rows[0]["image"] == ["a.jpg", "b.jpg"]
    assert products.rows[0]["in_stock"] == "true"
    assert "offers_price_currency" in keys
    assert products.rows[1]["offers_price"] == "4"


def test_merge_unions_columns_and_dedupes_rows() -> None:
    def page(rows, columns=("a",), errors=()):
        return [
            Dataset(
                key="recipe",
                label="R",
                source="recipe",
                columns=[DatasetColumn(key=key, label=key) for key in columns],
                rows=rows,
                total_rows=len(rows),
                errors=list(errors),
            )
        ]

    [merged] = merge_datasets(
        [
            page([{"a": "1"}, {"a": "2"}], errors=["bad"]),
            page([{"a": "2"}, {"a": "3", "b": "x"}], ("a", "b"), ["bad"]),
        ],
        max_rows=3,
    )
    assert [column.key for column in merged.columns] == ["a", "b"]
    assert merged.rows == [{"a": "1"}, {"a": "2"}, {"a": "3", "b": "x"}]
    assert merged.total_rows == 4
    assert merged.errors == ["bad"]


def test_duplicate_list_labels_are_numbered() -> None:
    group = {"itemSelector": "ul > li", "signature": "li", "total": 1, "columns": [], "rows": []}
    labels = [d.label for d in detected_datasets([group, {**group, "itemSelector": "ol > li"}])]
    assert labels == ["Item list", "Item list 2"]
