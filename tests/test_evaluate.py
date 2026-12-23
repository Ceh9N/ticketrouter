import pytest

from ticketrouter.data import load
from ticketrouter.evaluate import NO_QUEUE, evaluate, score
from ticketrouter.rules import predict


def test_macro_f1_averages_the_queues_equally():
    # delivery: precision 1/2, recall 1/1, F1 2/3. billing: precision 1/1, recall 1/2, F1 2/3.
    # The other four queues have no tickets and no predictions, so they count as 0.
    report = score("x", ["delivery", "billing", "billing"], ["delivery", "delivery", "billing"])
    assert report.per_class["delivery"][2] == pytest.approx(2 / 3)
    assert report.per_class["billing"][2] == pytest.approx(2 / 3)
    assert report.macro_f1 == pytest.approx((2 / 3 + 2 / 3) / 6)
    assert report.accuracy == pytest.approx(2 / 3)


def test_a_ticket_without_a_queue_counts_as_missed():
    report = score("x", ["delivery", "delivery"], ["delivery", None])
    assert report.unrouted == 1
    assert report.per_class["delivery"][:2] == (1.0, 0.5)
    assert report.confusion[0][-1] == 1


def test_the_report_lists_every_queue():
    text = evaluate(load(), "validation", predict).text()
    for word in ("Macro-F1", "delivery", "technical", NO_QUEUE):
        assert word in text


def test_rules_reach_the_recorded_validation_score():
    # Recorded in the README. A change to the rules or the data must update both.
    report = evaluate(load(), "validation", predict)
    assert report.size == 600
    assert round(report.macro_f1, 3) == 0.913
