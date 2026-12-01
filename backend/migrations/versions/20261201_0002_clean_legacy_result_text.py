"""Remove the "(+N pages)" title suffix and placeholder description from stored results.

Before 0.3.0 the scraper appended " (+N pages)" to multi-page titles and used the sentence
"No description was found on the page." when a page had no description. The page count is
reported separately, and an empty description is now an empty string.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-01
"""

import re
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SUFFIX = re.compile(r" \(\+\d+ pages\)$")
PLACEHOLDER = "No description was found on the page."

results = sa.table(
    "scrape_results",
    sa.column("id", sa.String),
    sa.column("title", sa.Text),
    sa.column("description", sa.Text),
    sa.column("data", sa.JSON),
)


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.select(results.c.id, results.c.title, results.c.description, results.c.data)).all()
    for row in rows:
        title = SUFFIX.sub("", row.title)
        description = "" if row.description == PLACEHOLDER else row.description
        data: dict[str, Any] = dict(row.data or {})
        if isinstance(data.get("title"), str):
            data["title"] = SUFFIX.sub("", data["title"])
        if data.get("description") == PLACEHOLDER:
            data["description"] = ""
        if (title, description, data) != (row.title, row.description, row.data):
            bind.execute(
                results.update()
                .where(results.c.id == row.id)
                .values(title=title, description=description, data=data)
            )


def downgrade() -> None:
    # The original text cannot be reconstructed, and the cleaned values are valid in every version.
    pass
