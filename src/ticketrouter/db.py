"""Stores tickets and their routing decisions."""

from __future__ import annotations

import os

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Engine,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    func,
)
from sqlalchemy.pool import StaticPool

from ticketrouter.categories import CATEGORIES

metadata = MetaData()

_queues = ", ".join(f"'{c}'" for c in CATEGORIES)

tickets = Table(
    "tickets",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("text", Text, nullable=False),
    # routed: sent to a queue by the router. review: waiting for a person.
    # reviewed: a person chose the queue.
    Column("status", String(10), nullable=False),
    Column("queue", String(20)),
    Column("model_queue", String(20), nullable=False),
    Column("rule_queue", String(20)),
    Column("confidence", Float, nullable=False),
    Column("reason", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("reviewed_at", DateTime(timezone=True)),
    CheckConstraint("status IN ('routed', 'review', 'reviewed')", name="status_known"),
    CheckConstraint("(status = 'review') = (queue IS NULL)", name="queue_unless_waiting"),
    CheckConstraint(f"queue IS NULL OR queue IN ({_queues})", name="queue_known"),
    CheckConstraint("(status = 'reviewed') = (reviewed_at IS NOT NULL)", name="reviewed_has_time"),
    CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_range"),
)


def database_url() -> str:
    return os.environ.get("DATABASE_URL", "sqlite+pysqlite:///ticketrouter.db")


def connect(url: str | None = None) -> Engine:
    url = url or database_url()
    if url.endswith(":memory:"):
        # One shared connection, or every request would see an empty database.
        return create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})
    return create_engine(url, pool_pre_ping=True)


def create_tables(engine: Engine) -> None:
    metadata.create_all(engine)
