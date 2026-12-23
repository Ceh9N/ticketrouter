"""HTTP API: route a ticket, list the tickets waiting for a person, record their choice.

Run with: uvicorn ticketrouter.api:app
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints
from sqlalchemy import Engine, func, select, text, update

from ticketrouter import db
from ticketrouter.categories import CATEGORIES
from ticketrouter.data import load
from ticketrouter.routing import CHOSEN_POLICY, CHOSEN_THRESHOLD, Policy, Router

Queue = Literal["delivery", "returns", "billing", "account", "product", "technical"]
assert set(Queue.__args__) == set(CATEGORIES)

MAX_TEXT = 2000


class TicketIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT)]


class ReviewIn(BaseModel):
    queue: Queue


class TicketOut(BaseModel):
    id: int
    text: str
    status: Literal["routed", "review", "reviewed"]
    queue: Queue | None
    model_queue: Queue
    rule_queue: Queue | None
    confidence: float
    reason: str
    created_at: datetime
    reviewed_at: datetime | None


class ReviewList(BaseModel):
    waiting: int
    tickets: list[TicketOut]


class SettingsOut(BaseModel):
    queues: list[str]
    policy: Policy
    threshold: float
    max_text: int


class Problem(Exception):
    def __init__(self, status: int, code: str, detail: str):
        self.status, self.code, self.detail = status, code, detail


def create_app(router: Router | None = None, engine: Engine | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = engine or db.connect()
        if engine is None and os.environ.get("TICKETROUTER_CREATE_TABLES", "1") == "1":
            db.create_tables(app.state.engine)
        # Training takes a few seconds and needs no files beyond the data set.
        app.state.router = router or Router.train(
            load(),
            Policy(os.environ.get("TICKETROUTER_POLICY", CHOSEN_POLICY)),
            float(os.environ.get("TICKETROUTER_THRESHOLD", CHOSEN_THRESHOLD)),
        )
        yield

    app = FastAPI(title="TicketRouter", version="0.3.0", lifespan=lifespan)

    @app.exception_handler(Problem)
    async def problem(_: Request, exc: Problem):
        return JSONResponse({"code": exc.code, "detail": exc.detail}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError):
        first = exc.errors()[0]
        field = ".".join(str(part) for part in first["loc"] if part not in ("body", "query", "path"))
        return JSONResponse({"code": "invalid_input", "detail": first["msg"], "field": field}, status_code=422)

    @app.exception_handler(HTTPException)
    async def http(_: Request, exc: HTTPException):
        return JSONResponse(
            {"code": "not_found" if exc.status_code == 404 else "error", "detail": exc.detail},
            status_code=exc.status_code,
        )

    def row(engine: Engine, ticket_id: int):
        with engine.connect() as conn:
            found = conn.execute(select(db.tickets).where(db.tickets.c.id == ticket_id)).mappings().first()
        if found is None:
            raise Problem(404, "not_found", f"No ticket {ticket_id}")
        return found

    @app.get("/health", include_in_schema=False)
    def health():
        return {"status": "ok"}

    @app.get("/ready", include_in_schema=False)
    def ready(request: Request):
        with request.app.state.engine.connect() as conn:
            conn.execute(text("select 1"))
        return {"status": "ok"}

    @app.get("/api/settings", response_model=SettingsOut)
    def settings(request: Request):
        r: Router = request.app.state.router
        return SettingsOut(queues=list(CATEGORIES), policy=r.policy, threshold=r.threshold, max_text=MAX_TEXT)

    @app.post("/api/tickets", response_model=TicketOut, status_code=201)
    def create(ticket: TicketIn, request: Request):
        decision = request.app.state.router.decide(ticket.text)
        values = {
            "text": ticket.text,
            "status": "review" if decision.needs_review else "routed",
            "queue": decision.queue,
            "model_queue": decision.model_queue,
            "rule_queue": decision.rule_queue,
            "confidence": round(decision.confidence, 4),
            "reason": decision.reason,
        }
        with request.app.state.engine.begin() as conn:
            new_id = conn.execute(db.tickets.insert().values(values).returning(db.tickets.c.id)).scalar_one()
        return row(request.app.state.engine, new_id)

    @app.get("/api/tickets/{ticket_id}", response_model=TicketOut)
    def get(ticket_id: int, request: Request):
        return row(request.app.state.engine, ticket_id)

    @app.get("/api/review", response_model=ReviewList)
    def waiting(request: Request, limit: Annotated[int, Query(ge=1, le=200)] = 50):
        """Tickets waiting for a person, oldest first."""
        query = select(db.tickets).where(db.tickets.c.status == "review")
        with request.app.state.engine.connect() as conn:
            count = conn.execute(select(func.count()).select_from(query.subquery())).scalar_one()
            rows = conn.execute(query.order_by(db.tickets.c.id).limit(limit)).mappings().all()
        return ReviewList(waiting=count, tickets=rows)

    @app.post("/api/tickets/{ticket_id}/review", response_model=TicketOut)
    def review(ticket_id: int, choice: ReviewIn, request: Request):
        engine = request.app.state.engine
        # Only a ticket that is still waiting can be decided, so two people
        # deciding at once cannot both win.
        with engine.begin() as conn:
            changed = conn.execute(
                update(db.tickets)
                .where(db.tickets.c.id == ticket_id, db.tickets.c.status == "review")
                .values(status="reviewed", queue=choice.queue, reviewed_at=func.now())
            ).rowcount
        if changed == 0:
            current = row(engine, ticket_id)
            raise Problem(409, "not_waiting", f"Ticket {ticket_id} is already {current['status']}")
        return row(engine, ticket_id)

    return app


app = create_app()
