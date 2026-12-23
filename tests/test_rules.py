import pytest

from ticketrouter.rules import predict, scores


@pytest.mark.parametrize(
    ("text", "queue"),
    [
        ("My parcel never arrived, the courier did not come.", "delivery"),
        ("I would like to send back the kettle, it is damaged.", "returns"),
        ("I was charged twice, please refund me.", "billing"),
        ("I forgot my password and cannot log in.", "account"),
        ("Is the blender back in stock soon? Is it available in red?", "product"),
        ("The app crashes with an error on start.", "technical"),
    ],
)
def test_clear_tickets_go_to_their_queue(text, queue):
    assert predict(text) == queue


def test_matching_ignores_case_and_needs_whole_words():
    assert predict("THE APP CRASHES") == "technical"
    # "happy" holds "app", but is not about the app.
    assert scores("I am happy")["technical"] == 0


def test_a_tie_goes_to_the_queue_listed_first():
    assert scores("delivery refund") == {**dict.fromkeys(scores(""), 0), "delivery": 1, "billing": 1}
    assert predict("delivery refund") == "delivery"


def test_no_match_gives_no_queue():
    assert predict("Hello, I have a question.") is None
