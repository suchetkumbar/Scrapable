"""Turns raw in-page output (see ``dataset_script``) into ``Dataset`` models and merges pages."""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from backend.app.schemas.datasets import (
    Dataset,
    DatasetColumn,
    DatasetValue,
    RecipeSpec,
    humanize,
    slugify,
)

MAX_ROWS = 2000
MAX_VALUE_LENGTH = 1000
MAX_STRUCTURED_COLUMNS = 15

# Page furniture that is present on almost every site and rarely what anyone is looking for.
IGNORED_SCHEMA_TYPES = frozenset(
    {
        "website",
        "webpage",
        "collectionpage",
        "searchaction",
        "breadcrumblist",
        "listitem",
        "itemlist",
        "organization",
        "imageobject",
        "sitenavigationelement",
        "wpheader",
        "wpfooter",
        "readaction",
        "entrypoint",
        "person",
        "postaladdress",
        "contactpoint",
    }
)
PREFERRED_SCHEMA_KEYS = ("name", "headline", "title", "url", "price", "offers.price", "offers.priceCurrency")

TAG_NAMES = {
    "a": "link",
    "img": "image",
    "p": "text",
    "span": "text",
    "div": "text",
    "li": "item",
    "time": "date",
    "small": "note",
    "strong": "text",
    "em": "text",
    "td": "cell",
    "h1": "title",
    "h2": "title",
    "h3": "title",
    "h4": "title",
    "h5": "title",
    "h6": "title",
}
LAYOUT_CLASS = re.compile(
    r"^(col|row|d|flex|grid|m[tblrxy]?|p[tblrxy]?|text|bg|w|h|g|gap|align|justify)(-|$)", re.I
)


def build_page_datasets(raw: Any, recipe: RecipeSpec | None) -> list[Dataset]:
    """All datasets found on one page, recipe first."""
    if not isinstance(raw, dict):
        return []
    datasets: list[Dataset] = []
    if recipe is not None and isinstance(raw.get("recipe"), dict):
        datasets.append(recipe_dataset(recipe, raw["recipe"]))
    datasets.extend(detected_datasets(raw.get("detected") or []))
    datasets.extend(structured_datasets(raw.get("jsonld") or []))
    return datasets


def recipe_dataset(recipe: RecipeSpec, raw: dict[str, Any]) -> Dataset:
    keys = _unique_keys([field.name for field in recipe.fields])
    columns = [
        DatasetColumn(
            key=key,
            label=field.name,
            selector=field.selector or None,
            attribute=field.attribute,
            multiple=field.multiple,
        )
        for key, field in zip(keys, recipe.fields, strict=True)
    ]
    rows = [
        {key: _value(row.get(field.name)) for key, field in zip(keys, recipe.fields, strict=True)}
        for row in raw.get("rows", [])
        if isinstance(row, dict)
    ]
    return Dataset(
        key="recipe",
        label=recipe.name or "Recipe",
        source="recipe",
        item_selector=recipe.item_selector,
        columns=columns,
        rows=rows,
        total_rows=_int(raw.get("total"), len(rows)),
        errors=[str(error) for error in raw.get("errors", [])][:10],
    )


def detected_datasets(raw_groups: list[Any]) -> list[Dataset]:
    datasets: list[Dataset] = []
    labels: Counter[str] = Counter()
    for group in raw_groups:
        if not isinstance(group, dict) or not group.get("itemSelector"):
            continue
        raw_columns = [column for column in group.get("columns", []) if isinstance(column, dict)]
        keys = _unique_keys([_column_name(column) for column in raw_columns])
        columns = [
            DatasetColumn(
                key=key,
                label=humanize(key),
                selector=str(column.get("selector") or ""),
                attribute=str(column.get("attribute") or "text"),
                multiple=bool(column.get("multiple")),
            )
            for key, column in zip(keys, raw_columns, strict=True)
        ]
        rows = [
            {column.key: _value(cell) for column, cell in zip(columns, row, strict=False)}
            for row in group.get("rows", [])
            if isinstance(row, list)
        ]
        selector = str(group["itemSelector"])
        label = f"{humanize(_group_name(str(group.get('signature') or selector)))} list"
        labels[label] += 1
        if labels[label] > 1:
            label = f"{label} {labels[label]}"  # Two "Item list"s would be hard to tell apart.
        datasets.append(
            Dataset(
                key=f"list:{selector}",
                label=label,
                source="detected",
                item_selector=selector,
                columns=columns,
                rows=rows,
                total_rows=_int(group.get("total"), len(rows)),
            )
        )
    return datasets


def structured_datasets(objects: list[Any]) -> list[Dataset]:
    """Group schema.org JSON-LD objects by type and flatten them into tables."""
    by_type: dict[str, list[dict[str, DatasetValue]]] = {}
    for obj in objects:
        if not isinstance(obj, dict):
            continue
        schema_type = _schema_type(obj.get("@type"))
        if not schema_type or schema_type.casefold() in IGNORED_SCHEMA_TYPES:
            continue
        flat = _flatten(obj)
        if flat:
            by_type.setdefault(schema_type, []).append(flat)

    datasets: list[Dataset] = []
    for schema_type, rows in by_type.items():
        counts = Counter(key for row in rows for key, value in row.items() if value not in (None, "", []))
        threshold = max(1, int(len(rows) * 0.3))
        keys = [key for key, count in counts.items() if count >= threshold]
        keys.sort(key=lambda key: (_preference(key), -counts[key]))
        keys = keys[:MAX_STRUCTURED_COLUMNS]
        columns = [
            DatasetColumn(
                key=slugify(key),
                label=humanize(key),
                attribute=key,
                multiple=any(isinstance(row.get(key), list) for row in rows),
            )
            for key in keys
        ]
        datasets.append(
            Dataset(
                key=f"schema:{schema_type}",
                label=humanize(schema_type),
                source="structured_data",
                columns=columns,
                rows=[
                    {column.key: row.get(key) for column, key in zip(columns, keys, strict=True)}
                    for row in rows
                ],
                total_rows=len(rows),
            )
        )
    return datasets


def merge_datasets(pages: list[list[Dataset]], max_rows: int = MAX_ROWS) -> list[Dataset]:
    """Combine each dataset across pages: union of columns, concatenated unique rows."""
    merged: dict[str, Dataset] = {}
    seen_rows: dict[str, set[str]] = {}
    for datasets in pages:
        for dataset in datasets:
            current = merged.get(dataset.key)
            if current is None:
                current = dataset.model_copy(
                    update={"rows": [], "total_rows": 0, "columns": [], "errors": []}
                )
                merged[dataset.key] = current
                seen_rows[dataset.key] = set()

            known = {column.key for column in current.columns}
            current.columns.extend(column for column in dataset.columns if column.key not in known)
            current.total_rows += dataset.total_rows
            current.errors.extend(error for error in dataset.errors if error not in current.errors)

            for row in dataset.rows:
                fingerprint = json.dumps(row, sort_keys=True)
                if fingerprint in seen_rows[dataset.key] or len(current.rows) >= max_rows:
                    continue
                seen_rows[dataset.key].add(fingerprint)
                current.rows.append(row)
    return list(merged.values())


def _value(value: Any) -> DatasetValue:
    if value is None:
        return None
    if isinstance(value, list):
        return [str(item)[:MAX_VALUE_LENGTH] for item in value if item not in (None, "")][:100]
    text = str(value)[:MAX_VALUE_LENGTH]
    return text or None


def _int(value: Any, fallback: int) -> int:
    try:
        return max(int(value), 0)
    except (TypeError, ValueError):
        return fallback


def _unique_keys(names: list[str]) -> list[str]:
    keys: list[str] = []
    for name in names:
        base = slugify(name)
        key, suffix = base, 2
        while key in keys:
            key, suffix = f"{base}_{suffix}", suffix + 1
        keys.append(key)
    return keys


def _class_names(segment: str) -> list[str]:
    segment = segment.split(":", 1)[0]  # drop pseudo-classes such as :not([class])
    return [name.replace("\\", "") for name in segment.split(".")[1:]]


def _tag(segment: str) -> str:
    return re.split(r"[.:]", segment, maxsplit=1)[0]


def _group_name(signature: str) -> str:
    segment = signature.split(" ")[-1].split(">")[-1].strip()
    for name in _class_names(segment):
        if not LAYOUT_CLASS.match(name) and not re.search(r"\d", name):
            return name
    tag = _tag(segment) or "item"
    return TAG_NAMES.get(tag, tag)


def _column_name(column: dict[str, Any]) -> str:
    """Name a detected column after the most specific meaningful part of its path."""
    segments = str(column.get("path") or "").split()
    attribute = str(column.get("attribute") or "text")
    leaf_tag = _tag(segments[-1]) if segments else ""

    base = ""
    # Walk up from the element until a class or a meaningful tag (h3, time, ...) names it,
    # so "h3 a" becomes "title" rather than a generic "link".
    for segment in reversed(segments):
        classes = [name for name in _class_names(segment) if not LAYOUT_CLASS.match(name)]
        tag = _tag(segment)
        if classes:
            base = classes[0]
            break
        if tag not in {"a", "span", "div", "p", "li", "strong", "em", "small"}:
            base = TAG_NAMES.get(tag, tag)
            break
    if not base:
        base = TAG_NAMES.get(leaf_tag, leaf_tag or "text")

    if attribute == "href":
        return base if base == "link" else f"{base} link"
    if attribute == "src":
        return base if base == "image" else f"{base} image"
    if leaf_tag == "a" and base == "link":
        return "link text"
    return base


def _schema_type(value: Any) -> str | None:
    if isinstance(value, list):
        value = next((item for item in value if isinstance(item, str)), None)
    if not isinstance(value, str):
        return None
    return value.rsplit("/", 1)[-1].strip() or None


def _flatten(obj: dict[str, Any], prefix: str = "", depth: int = 0) -> dict[str, DatasetValue]:
    flat: dict[str, DatasetValue] = {}
    for key, value in obj.items():
        if key.startswith("@"):
            continue
        name = f"{prefix}.{key}" if prefix else key
        if isinstance(value, bool):
            flat[name] = "true" if value else "false"
        elif isinstance(value, str | int | float):
            flat[name] = _value(value)
        elif isinstance(value, dict) and depth < 1:
            flat.update(_flatten(value, name, depth + 1))
        elif isinstance(value, list):
            primitives = [
                item for item in value if isinstance(item, str | int | float) and not isinstance(item, bool)
            ]
            if primitives:
                values = _value(primitives)
                flat[name] = values[0] if isinstance(values, list) and len(values) == 1 else values
            elif depth < 1 and value and isinstance(value[0], dict):
                flat.update(_flatten(value[0], name, depth + 1))
    return flat


def _preference(key: str) -> int:
    return PREFERRED_SCHEMA_KEYS.index(key) if key in PREFERRED_SCHEMA_KEYS else len(PREFERRED_SCHEMA_KEYS)
