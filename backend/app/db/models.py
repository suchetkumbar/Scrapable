from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, UTCDateTime, utcnow


def new_id() -> str:
    return str(uuid4())


class ScrapeJob(Base):
    """A unit of scraping work. Rows double as the durable queue the workers claim from."""

    __tablename__ = "scrape_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    # Accounts arrive in Milestone 6; the column exists now so history needs no data migration.
    owner_id: Mapped[str | None] = mapped_column(String(36), index=True)
    client_id: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(Text)
    options: Mapped[dict[str, Any]] = mapped_column(JSON)

    state: Mapped[str] = mapped_column(String(16), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str] = mapped_column(String(255), default="Waiting for a free scraping slot...")
    pages_completed: Mapped[int] = mapped_column(Integer, default=0)
    pages_target: Mapped[int] = mapped_column(Integer, default=1)
    error: Mapped[str | None] = mapped_column(Text)

    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    worker_id: Mapped[str | None] = mapped_column(String(64))
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    result: Mapped[ScrapeResult | None] = relationship(back_populates="job", uselist=False, lazy="raise")

    __table_args__ = (
        Index("ix_scrape_jobs_state_created_at", "state", "created_at"),
        Index("ix_scrape_jobs_client_id_state", "client_id", "state"),
    )


class ScrapeResult(Base):
    """The output of a completed job. Summary columns keep history listings cheap."""

    __tablename__ = "scrape_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    job_id: Mapped[str] = mapped_column(ForeignKey("scrape_jobs.id", ondelete="CASCADE"), unique=True)
    owner_id: Mapped[str | None] = mapped_column(String(36))

    url: Mapped[str] = mapped_column(Text)
    final_url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    category_key: Mapped[str] = mapped_column(String(64))
    category_label: Mapped[str] = mapped_column(String(128))
    status_code: Mapped[int | None] = mapped_column(Integer)
    pages_scraped: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict[str, Any]] = mapped_column(JSON)
    # Test runs from the recipe editor: hidden from history and cleaned up after a day.
    is_preview: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    job: Mapped[ScrapeJob] = relationship(back_populates="result", lazy="raise")

    __table_args__ = (Index("ix_scrape_results_owner_id_created_at", "owner_id", "created_at"),)


class Recipe(Base):
    """A saved extraction recipe: which elements are items, and which values to read from each."""

    __tablename__ = "recipes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str | None] = mapped_column(String(36))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    site: Mapped[str | None] = mapped_column(String(253), index=True)
    item_selector: Mapped[str] = mapped_column(Text)
    fields: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)

    __table_args__ = (Index("ix_recipes_owner_id_updated_at", "owner_id", "updated_at"),)
