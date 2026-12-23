from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError

from tests.conftest import TEST_DATABASE_URL
from ticketrouter import db

CLEAR = "The courier never came and tracking shows nothing, where is my parcel?"
# The rules say delivery ("deliver"), while the model finds no confident queue.
UNSURE = "Hello, I have a question about something."


def create(client, text):
    response = client.post("/api/tickets", json={"text": text})
    assert response.status_code == 201, response.text
    return response.json()


def test_a_clear_ticket_goes_straight_to_its_queue(client):
    ticket = create(client, CLEAR)
    assert ticket["status"] == "routed"
    assert ticket["queue"] == "delivery"
    assert ticket["model_queue"] == "delivery" and ticket["rule_queue"] == "delivery"
    assert ticket["reason"] == "The rules and the model agree"
    assert client.get(f"/api/tickets/{ticket['id']}").json() == ticket


def test_an_unclear_ticket_waits_for_a_person(client):
    ticket = create(client, UNSURE)
    assert ticket["status"] == "review"
    assert ticket["queue"] is None
    assert ticket["confidence"] < 0.45
    assert ticket["reason"] == "No keyword rule matched, and the model is unsure"

    waiting = client.get("/api/review").json()
    assert waiting["waiting"] == 1
    assert [t["id"] for t in waiting["tickets"]] == [ticket["id"]]


def test_a_person_decides_and_the_ticket_leaves_the_review_list(client):
    ticket = create(client, UNSURE)
    decided = client.post(f"/api/tickets/{ticket['id']}/review", json={"queue": "product"})
    assert decided.status_code == 200
    body = decided.json()
    assert body["status"] == "reviewed" and body["queue"] == "product" and body["reviewed_at"]
    assert client.get("/api/review").json() == {"waiting": 0, "tickets": []}


def test_a_ticket_can_be_decided_only_once(client):
    ticket = create(client, UNSURE)
    url = f"/api/tickets/{ticket['id']}/review"
    assert client.post(url, json={"queue": "product"}).status_code == 200
    response = client.post(url, json={"queue": "billing"})
    assert response.status_code == 409
    assert response.json()["code"] == "not_waiting"

    routed = create(client, CLEAR)
    assert client.post(f"/api/tickets/{routed['id']}/review", json={"queue": "billing"}).status_code == 409


@pytest.mark.skipif(TEST_DATABASE_URL.startswith("sqlite"), reason="SQLite in memory shares one connection")
def test_two_people_deciding_at_once_cannot_both_win(client):
    ticket = create(client, UNSURE)
    url = f"/api/tickets/{ticket['id']}/review"
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda q: client.post(url, json={"queue": q}).status_code, ["product", "billing"] * 4))
    assert codes == [200] + [409] * 7


def test_the_review_list_is_oldest_first_and_can_be_limited(client):
    ids = [create(client, f"{UNSURE} Number {n}.")["id"] for n in range(3)]
    create(client, CLEAR)
    body = client.get("/api/review", params={"limit": 2}).json()
    assert body["waiting"] == 3
    assert [t["id"] for t in body["tickets"]] == ids[:2]


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"text": ""}, "text"),
        ({"text": "   "}, "text"),
        ({"text": "x" * 2001}, "text"),
        ({}, "text"),
        ({"text": 5}, "text"),
    ],
)
def test_invalid_tickets_are_refused(client, payload, field):
    response = client.post("/api/tickets", json=payload)
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"
    assert response.json()["field"] == field


def test_an_unknown_queue_or_ticket_is_refused(client):
    ticket = create(client, UNSURE)
    bad = client.post(f"/api/tickets/{ticket['id']}/review", json={"queue": "sales"})
    assert bad.status_code == 422 and bad.json()["field"] == "queue"
    missing = client.get("/api/tickets/999999")
    assert missing.status_code == 404 and missing.json()["code"] == "not_found"
    assert client.post("/api/tickets/999999/review", json={"queue": "billing"}).status_code == 404
    assert client.get("/api/review", params={"limit": 0}).status_code == 422


def test_settings_and_health(client):
    assert client.get("/api/settings").json() == {
        "queues": ["delivery", "returns", "billing", "account", "product", "technical"],
        "policy": "agree",
        "threshold": 0.45,
        "max_text": 2000,
    }
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json() == {"status": "ok"}


def test_the_database_refuses_inconsistent_rows(client):
    engine = client.app.state.engine
    base = {"text": "x", "model_queue": "billing", "confidence": 0.5, "reason": "r"}
    for bad in (
        {"status": "routed", "queue": None},
        {"status": "review", "queue": "billing"},
        {"status": "routed", "queue": "sales"},
        {"status": "reviewed", "queue": "billing"},
    ):
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(insert(db.tickets).values(base | bad))
