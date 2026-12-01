"""Compare two snapshots of a table and describe what changed between them.

Rows are matched by a key column, so an edited row shows up as "changed" with before/after
values instead of one removal plus one addition. Without a usable key, whole rows are compared.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from backend.app.schemas.datasets import Dataset, DatasetColumn, DatasetValue
from backend.app.schemas.scrape import ScrapeResponse

MAX_LISTED_CHANGES = 200
PAGE_TEXT_KEY = "page-text"

Row = dict[str, DatasetValue]


@dataclass
class FieldChange:
    field: str
    before: DatasetValue
    after: DatasetValue


@dataclass
class RowChange:
    key: str
    row: Row
    fields: list[FieldChange]


@dataclass
class TableDiff:
    key_field: str | None
    columns: list[DatasetColumn]
    added: list[Row] = field(default_factory=list)
    removed: list[Row] = field(default_factory=list)
    changed: list[RowChange] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=lambda: {"added": 0, "removed": 0, "changed": 0})
    total: int = 0

    @property
    def has_changes(self) -> bool:
        return any(self.counts.values())


def watched_dataset(result: ScrapeResponse, preferred_key: str | None = None) -> Dataset:
    """The table a monitor tracks: the recipe output, else a matching or the first detected list,
    else the page's own text."""
    datasets = [dataset for dataset in result.datasets if dataset.rows]
    for dataset in datasets:
        if dataset.source == "recipe":
            return dataset
    if preferred_key:
        for dataset in datasets:
            if dataset.key == preferred_key:
                return dataset
    if datasets:
        return datasets[0]

    rows: list[Row] = [{"text": text} for text in [*result.headings, *result.paragraphs]]
    return Dataset(
        key=PAGE_TEXT_KEY,
        label="Page text",
        source="detected",
        columns=[DatasetColumn(key="text", label="Text")],
        rows=rows,
        total_rows=len(rows),
    )


def choose_key(columns: Sequence[DatasetColumn], *snapshots: Sequence[Row]) -> str | None:
    """A column whose values are present and unique in every snapshot, preferring links."""
    candidates = sorted(columns, key=lambda column: (column.attribute != "href", columns.index(column)))
    for column in candidates:
        if column.multiple:
            continue
        if all(_unique_and_present([row.get(column.key) for row in rows]) for rows in snapshots if rows):
            return column.key
    return None


def diff_rows(
    before: Sequence[Row],
    after: Sequence[Row],
    columns: Sequence[DatasetColumn],
    key_field: str | None = None,
) -> TableDiff:
    if key_field is None or key_field not in {column.key for column in columns}:
        key_field = choose_key(columns, before, after)

    result = TableDiff(key_field=key_field, columns=list(columns), total=len(after))
    if key_field is None:
        _diff_whole_rows(before, after, result)
    else:
        _diff_keyed_rows(before, after, key_field, columns, result)
    return result


def summary(diff: TableDiff) -> str:
    parts = [
        f"{count} {label}"
        for label, count in (
            ("added", diff.counts["added"]),
            ("removed", diff.counts["removed"]),
            ("changed", diff.counts["changed"]),
        )
        if count
    ]
    return ", ".join(parts) if parts else "no changes"


def _diff_keyed_rows(
    before: Sequence[Row],
    after: Sequence[Row],
    key_field: str,
    columns: Sequence[DatasetColumn],
    result: TableDiff,
) -> None:
    old = {_text(row.get(key_field)): row for row in before}
    new = {_text(row.get(key_field)): row for row in after}

    for key, row in new.items():
        if key not in old:
            result.counts["added"] += 1
            _append(result.added, row)
            continue
        changes = [
            FieldChange(field=column.key, before=old[key].get(column.key), after=row.get(column.key))
            for column in columns
            if column.key != key_field and _norm(old[key].get(column.key)) != _norm(row.get(column.key))
        ]
        if changes:
            result.counts["changed"] += 1
            _append(result.changed, RowChange(key=key, row=row, fields=changes))

    for key, row in old.items():
        if key not in new:
            result.counts["removed"] += 1
            _append(result.removed, row)


def _diff_whole_rows(before: Sequence[Row], after: Sequence[Row], result: TableDiff) -> None:
    old = [_fingerprint(row) for row in before]
    new = [_fingerprint(row) for row in after]
    remaining = list(old)
    for fingerprint, row in zip(new, after, strict=True):
        if fingerprint in remaining:
            remaining.remove(fingerprint)
        else:
            result.counts["added"] += 1
            _append(result.added, row)
    unmatched = list(new)
    for fingerprint, row in zip(old, before, strict=True):
        if fingerprint in unmatched:
            unmatched.remove(fingerprint)
        else:
            result.counts["removed"] += 1
            _append(result.removed, row)


def _append(target: list[Any], item: Any) -> None:
    if len(target) < MAX_LISTED_CHANGES:
        target.append(item)


def _unique_and_present(values: list[DatasetValue]) -> bool:
    texts = [_text(value) for value in values]
    return all(texts) and len(set(texts)) == len(texts)


def _text(value: DatasetValue) -> str:
    if isinstance(value, list):
        return " | ".join(value)
    return (value or "").strip()


def _norm(value: DatasetValue) -> Any:
    if isinstance(value, list):
        return tuple(item.strip() for item in value)
    return (value or "").strip()


def _fingerprint(row: Row) -> str:
    return json.dumps({key: _norm(value) for key, value in row.items()}, sort_keys=True, default=list)
