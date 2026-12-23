"""HTTP API: route a ticket, list the tickets waiting for a person, record their choice.

Run with: uvicorn ticketrouter.api:app
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints
from sqlalchemy import Engine, text
from starlette.exceptions import HTTPException

from ticketrouter import db, service, web
from ticketrouter.categories import CATEGORIES
from ticketrouter.data import load
from ticketrouter.routing import CHOSEN_POLICY, CHOSEN_THRESHOLD, Policy, Router
from ticketrouter.service import MAX_TEXT, Problem

Queue = Literal["delivery", "returns", "billing", "account", "product", "technical"]
assert set(Queue.__args__) == set(CATEGORIES)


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
    async def problem(request: Request, exc: Problem):
        if not request.url.path.startswith("/api/"):
            return web.problem_page(request, exc)
        body = {"code": exc.code, "detail": exc.detail} | ({"field": exc.field} if exc.field else {})
        return JSONResponse(body, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        first = exc.errors()[0]
        if not request.url.path.startswith("/api/"):
            return web.problem_page(
                request, Problem(422, "invalid_input", "The address has a value that is not allowed.")
            )
        field = ".".join(str(part) for part in first["loc"] if part not in ("body", "query", "path"))
        return JSONResponse({"code": "invalid_input", "detail": first["msg"], "field": field}, status_code=422)

    @app.exception_handler(Exception)
    async def crash(request: Request, exc: Exception):
        if not request.url.path.startswith("/api/"):
            return web.problem_page(request, Problem(500, "server_error", "Something went wrong"))
        return JSONResponse({"code": "server_error", "detail": "Something went wrong"}, status_code=500)

    @app.exception_handler(HTTPException)
    async def http(request: Request, exc: HTTPException):
        if not request.url.path.startswith("/api/"):
            return web.problem_page(request, Problem(exc.status_code, "error", str(exc.detail)))
        return JSONResponse(
            {"code": "not_found" if exc.status_code == 404 else "error", "detail": exc.detail},
            status_code=exc.status_code,
        )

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
        return service.create(request.app.state.engine, request.app.state.router, ticket.text)

    @app.get("/api/tickets/{ticket_id}", response_model=TicketOut)
    def get(ticket_id: int, request: Request):
        return service.get(request.app.state.engine, ticket_id)

    @app.get("/api/review", response_model=ReviewList)
    def waiting(request: Request, limit: Annotated[int, Query(ge=1, le=200)] = 50):
        """Tickets waiting for a person, oldest first."""
        count, rows = service.listing(request.app.state.engine, "review", limit, oldest_first=True)
        return ReviewList(waiting=count, tickets=rows)

    @app.post("/api/tickets/{ticket_id}/review", response_model=TicketOut)
    def review(ticket_id: int, choice: ReviewIn, request: Request):
        return service.decide(request.app.state.engine, ticket_id, choice.queue)

    web.install(app)
    return app


app = create_app()
