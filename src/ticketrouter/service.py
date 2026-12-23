"""What the API and the web pages do with tickets. Both use these functions."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import Engine, func, select, update

from ticketrouter import db
from ticketrouter.routing import Router

STATUSES = ("routed", "review", "reviewed")
MAX_TEXT = 2000

Row = Mapping[str, Any]


class Problem(Exception):
    def __init__(self, status: int, code: str, detail: str, field: str | None = None):
        super().__init__(detail)
        self.status, self.code, self.detail, self.field = status, code, detail, field


def clean_text(text: str) -> str:
    text = text.strip()
    if not text:
        raise Problem(422, "invalid_input", "Write the ticket text.", "text")
    if len(text) > MAX_TEXT:
        raise Problem(422, "invalid_input", f"Keep the ticket under {MAX_TEXT:,} characters.", "text")
    return text


def create(engine: Engine, router: Router, text: str) -> Row:
    text = clean_text(text)
    decision = router.decide(text)
    values = {
        "text": text,
        "status": "review" if decision.needs_review else "routed",
        "queue": decision.queue,
        "model_queue": decision.model_queue,
        "rule_queue": decision.rule_queue,
        "confidence": round(decision.confidence, 4),
        "reason": decision.reason,
    }
    with engine.begin() as conn:
        new_id = conn.execute(db.tickets.insert().values(values).returning(db.tickets.c.id)).scalar_one()
    return get(engine, new_id)


def get(engine: Engine, ticket_id: int) -> Row:
    with engine.connect() as conn:
        found = conn.execute(select(db.tickets).where(db.tickets.c.id == ticket_id)).mappings().first()
    if found is None:
        raise Problem(404, "not_found", f"No ticket {ticket_id}")
    return found


def decide(engine: Engine, ticket_id: int, queue: str) -> Row:
    # Only a ticket that is still waiting can be decided, so two people
    # deciding at once cannot both win.
    with engine.begin() as conn:
        changed = conn.execute(
            update(db.tickets)
            .where(db.tickets.c.id == ticket_id, db.tickets.c.status == "review")
            .values(status="reviewed", queue=queue, reviewed_at=func.now())
        ).rowcount
    if changed == 0:
        current = get(engine, ticket_id)
        raise Problem(409, "not_waiting", f"Ticket {ticket_id} is already {current['status']}")
    return get(engine, ticket_id)


def listing(
    engine: Engine, status: str | None = None, limit: int = 50, offset: int = 0, oldest_first: bool = False
) -> tuple[int, list[Row]]:
    """Tickets with the given status, or all, and how many there are in total."""
    query = select(db.tickets)
    if status is not None:
        query = query.where(db.tickets.c.status == status)
    order = db.tickets.c.id if oldest_first else db.tickets.c.id.desc()
    with engine.connect() as conn:
        total = conn.execute(select(func.count()).select_from(query.subquery())).scalar_one()
        rows = conn.execute(query.order_by(order).limit(limit).offset(offset)).mappings().all()
    return total, list(rows)


def counts(engine: Engine) -> dict[str, int]:
    with engine.connect() as conn:
        found = dict(conn.execute(select(db.tickets.c.status, func.count()).group_by(db.tickets.c.status)).all())
    return {s: found.get(s, 0) for s in STATUSES}
