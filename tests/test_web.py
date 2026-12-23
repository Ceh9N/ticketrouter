import re

import pytest

from tests.test_api import CLEAR, UNSURE


def route(client, text):
    response = client.post("/route", data={"text": text}, follow_redirects=False)
    assert response.status_code == 303
    return int(response.headers["location"].rsplit("/", 1)[1])


def test_the_home_page_offers_the_form_examples_and_queues(client):
    page = client.get("/")
    assert page.status_code == 200
    html = page.text
    assert '<html lang="en">' in html
    assert '<label for="text">Customer message</label>' in html
    assert "No tickets yet." in html
    for queue in ("Delivery", "Returns", "Billing", "Account", "Product questions", "Technical"):
        assert queue in html
    assert "default-src 'self'" in page.headers["content-security-policy"]


def test_an_example_fills_the_form(client):
    assert "tracking has not moved" in client.get("/?example=1").text
    assert client.get("/?example=99").status_code == 422


def test_a_clear_ticket_shows_where_it_went_and_why(client):
    ticket_id = route(client, CLEAR)
    html = client.get(f"/tickets/{ticket_id}").text
    assert re.search(r"Sent to <span class=\"tag q-delivery\">Delivery</span>", html)
    assert "The rules and the model agree." in html
    assert "Model confidence <strong>" in html
    assert "Send to queue" not in html
    assert CLEAR in client.get("/").text


def test_an_unclear_ticket_can_be_decided_from_the_review_page(client):
    ticket_id = route(client, UNSURE)
    review = client.get("/review").text
    assert "1 ticket waits for a person" in review
    assert f"Send ticket #{ticket_id} to" in review
    assert 'class="count">1<' in review

    done = client.post(
        f"/tickets/{ticket_id}/decide", data={"queue": "product", "back": "review"}, follow_redirects=True
    )
    assert "Nothing waits" in done.text
    assert f'Ticket <a href="/tickets/{ticket_id}">#{ticket_id}</a> sent to' in done.text
    page = client.get(f"/tickets/{ticket_id}").text
    assert 'Product questions</span> <span class="by">by a person</span>' in page


def test_deciding_on_the_ticket_page_returns_to_it(client):
    ticket_id = route(client, UNSURE)
    response = client.post(f"/tickets/{ticket_id}/decide", data={"queue": "billing"}, follow_redirects=False)
    assert response.headers["location"] == f"/tickets/{ticket_id}"


def test_a_decision_needs_a_queue_and_comes_only_once(client):
    ticket_id = route(client, UNSURE)
    missing = client.post(f"/tickets/{ticket_id}/decide", data={"queue": "sales"})
    assert missing.status_code == 422 and "Choose a queue." in missing.text
    assert "<title>Error: " in missing.text
    client.post(f"/tickets/{ticket_id}/decide", data={"queue": "billing"})
    again = client.post(f"/tickets/{ticket_id}/decide", data={"queue": "returns"})
    assert again.status_code == 409 and "Someone else decided this ticket first" in again.text
    assert 'Billing</span> <span class="by">by a person' in again.text


@pytest.mark.parametrize(("text", "message"), [("  ", "Write the ticket text."), ("x" * 2001, "under 2,000")])
def test_a_refused_ticket_keeps_the_text_and_explains(client, text, message):
    page = client.post("/route", data={"text": text})
    assert page.status_code == 422
    assert message in page.text
    assert 'aria-invalid="true"' in page.text
    assert "<title>Error: " in page.text


def test_text_is_escaped(client):
    ticket_id = route(client, "<script>alert(1)</script> my parcel is late")
    html = client.get(f"/tickets/{ticket_id}").text
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html


def test_the_list_filters_by_status_and_pages(client):
    route(client, CLEAR)
    for n in range(26):
        route(client, f"{UNSURE} Number {n}.")
    everything = client.get("/tickets").text
    assert "Page 1 of 2" in everything and "Older" in everything
    waiting = client.get("/tickets?status=review").text
    assert "Page 1 of 2" in waiting and CLEAR not in waiting
    assert "None with this status" in client.get("/tickets?status=reviewed").text
    assert client.get("/tickets?status=lost").status_code == 422


def test_empty_pages_say_what_to_do(client):
    assert "Nothing waits" in client.get("/review").text
    assert "No tickets yet" in client.get("/tickets").text


def test_unknown_pages_show_a_page_and_the_api_keeps_json(client):
    missing = client.get("/tickets/999999")
    assert missing.status_code == 404 and "Page not found" in missing.text
    assert client.get("/nowhere").status_code == 404
    assert "Page not found" in client.get("/nowhere").text
    assert client.get("/api/tickets/999999").json()["code"] == "not_found"
    assert client.get("/api/nowhere").json()["code"] == "not_found"


def test_a_failure_shows_a_plain_page_without_details(client, monkeypatch):
    from ticketrouter import service

    def broken(*args, **kwargs):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(service, "listing", broken)
    from fastapi.testclient import TestClient

    with TestClient(client.app, raise_server_exceptions=False) as quiet:
        page = quiet.get("/")
        assert page.status_code == 500
        assert "Something went wrong" in page.text and "secret detail" not in page.text
        api = quiet.get("/api/review")
        assert api.status_code == 500 and api.json()["code"] == "server_error"


def test_the_examples_show_both_outcomes(router):
    from ticketrouter.web import EXAMPLES

    decisions = router.decide_many(EXAMPLES)
    assert [d.queue for d in decisions] == ["delivery", "billing", "technical", None]
