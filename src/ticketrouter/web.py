"""Web pages over the same functions as the API. Plain HTML forms, no JavaScript."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ticketrouter import service
from ticketrouter.categories import CATEGORIES
from ticketrouter.service import MAX_TEXT, Problem

HERE = Path(__file__).parent
PAGE_SIZE = 25

QUEUES = {
    "delivery": ("Delivery", "Late, missing or partly delivered orders, couriers and tracking"),
    "returns": ("Returns", "Sending items back, exchanges, damaged or wrong items"),
    "billing": ("Billing", "Charges, invoices, payment methods and refunds"),
    "account": ("Account", "Signing in, passwords, personal details and newsletters"),
    "product": ("Product questions", "Stock, sizes, materials and warranty before buying"),
    "technical": ("Technical", "Errors and faults in the app or on the website"),
}
assert tuple(QUEUES) == CATEGORIES

STATUS_LABELS = {"routed": "Routed", "review": "Waiting for a person", "reviewed": "Decided by a person"}

# Made up for the demo. The first ones are routed, the last waits for a person.
EXAMPLES = [
    "My parcel was due on Friday and the tracking has not moved since.",
    "I was charged twice for the same order. Please refund one payment.",
    "The app closes every time I open my basket.",
    "Hi, can someone call me back about my last order?",
]

TIMEZONE = ZoneInfo(os.environ.get("TICKETROUTER_TIMEZONE", "Europe/Amsterdam"))

# Pages need nothing from other sites. Styles come only from the stylesheet.
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self'; img-src 'self' data:; "
    "form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def when(value: datetime | None) -> str:
    if value is None:
        return ""
    if value.tzinfo is None:  # SQLite returns UTC without a zone
        value = value.replace(tzinfo=UTC)
    return value.astimezone(TIMEZONE).strftime("%-d %b %Y, %H:%M")


env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(default=True))
env.globals |= {"QUEUES": QUEUES, "STATUS_LABELS": STATUS_LABELS, "MAX_TEXT": MAX_TEXT}
env.filters["when"] = when
env.filters["percent"] = lambda value: f"{value:.0%}"
templates = Jinja2Templates(env=env)


def page(request: Request, name: str, status: int = 200, **context) -> HTMLResponse:
    engine = request.app.state.engine
    context |= {"waiting": service.counts(engine)["review"], "router": request.app.state.router}
    response = templates.TemplateResponse(request, name, context, status_code=status)
    response.headers.update(HEADERS)
    return response


def problem_page(request: Request, exc: Problem) -> HTMLResponse:
    titles = {404: "Page not found", 409: "Already decided", 500: "Something went wrong"}
    try:
        return page(request, "problem.html", exc.status, title=titles.get(exc.status, "Request refused"), problem=exc)
    except Exception:  # the database may be the problem
        return HTMLResponse("<h1>Something went wrong</h1>", status_code=exc.status, headers=HEADERS)


def install(app: FastAPI) -> None:
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def home(request: Request, example: Annotated[int | None, Query(ge=1, le=len(EXAMPLES))] = None):
        _, recent = service.listing(request.app.state.engine, limit=5)
        text = EXAMPLES[example - 1] if example else ""
        return page(request, "home.html", text=text, recent=recent, examples=EXAMPLES)

    @app.post("/route", include_in_schema=False)
    def route(request: Request, text: Annotated[str, Form()] = ""):
        try:
            ticket = service.create(request.app.state.engine, request.app.state.router, text)
        except Problem as exc:
            if exc.status != 422:
                raise
            _, recent = service.listing(request.app.state.engine, limit=5)
            return page(
                request, "home.html", 422, text=text[: MAX_TEXT * 2], recent=recent, examples=EXAMPLES, error=exc.detail
            )
        return RedirectResponse(f"/tickets/{ticket['id']}", status_code=303)

    @app.get("/review", response_class=HTMLResponse, include_in_schema=False)
    def review(request: Request, done: Annotated[int | None, Query(ge=1)] = None):
        engine = request.app.state.engine
        total, tickets = service.listing(engine, "review", limit=20, oldest_first=True)
        decided = None
        if done:
            try:
                decided = service.get(engine, done)
            except Problem:
                decided = None
        return page(request, "review.html", total=total, tickets=tickets, decided=decided)

    @app.get("/tickets", response_class=HTMLResponse, include_in_schema=False)
    def tickets(
        request: Request,
        status: Annotated[str | None, Query(pattern="^(routed|review|reviewed)$")] = None,
        page_number: Annotated[int, Query(alias="page", ge=1, le=10_000)] = 1,
    ):
        engine = request.app.state.engine
        total, rows = service.listing(engine, status, PAGE_SIZE, (page_number - 1) * PAGE_SIZE)
        return page(
            request,
            "tickets.html",
            tickets=rows,
            total=total,
            current=status,
            number=page_number,
            pages=max(1, -(-total // PAGE_SIZE)),
            counts=service.counts(engine),
        )

    @app.get("/tickets/{ticket_id}", response_class=HTMLResponse, include_in_schema=False)
    def ticket(request: Request, ticket_id: int):
        return page(request, "ticket.html", ticket=service.get(request.app.state.engine, ticket_id))

    @app.post("/tickets/{ticket_id}/decide", include_in_schema=False)
    def decide(
        request: Request,
        ticket_id: int,
        queue: Annotated[str, Form()] = "",
        back: Annotated[str, Form()] = "",
    ):
        engine = request.app.state.engine
        if queue not in QUEUES:
            ticket = service.get(engine, ticket_id)
            return page(request, "ticket.html", 422, ticket=ticket, error="Choose a queue.")
        try:
            service.decide(engine, ticket_id, queue)
        except Problem as exc:
            if exc.status != 409:
                raise
            return page(
                request,
                "ticket.html",
                409,
                ticket=service.get(engine, ticket_id),
                notice="Someone else decided this ticket first. Their choice stays.",
            )
        if back == "review":
            return RedirectResponse(f"/review?done={ticket_id}", status_code=303)
        return RedirectResponse(f"/tickets/{ticket_id}", status_code=303)
