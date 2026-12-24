import numpy as np
import pytest

from ticketrouter import quality
from ticketrouter.categories import CATEGORIES
from ticketrouter.evaluate import score
from ticketrouter.generate import Ticket


def tickets(per_template=5):
    return [
        Ticket(f"{c}-{t}-{i}", f"text {c} {t} {i}", c, "test", f"{c}-test-{t}", True)
        for c in CATEGORIES
        for t in (1, 2)
        for i in range(per_template)
    ]


@pytest.mark.parametrize(
    "predict",
    [
        lambda t: t.category,
        lambda t: None,
        lambda t: "billing",
        lambda t: t.category if t.template.endswith("1") else "delivery",
    ],
)
def test_the_fast_macro_f1_matches_the_report(predict):
    test = tickets()
    predicted = [predict(t) for t in test]
    fast = quality.macro_f1(quality._codes([t.category for t in test]), quality._codes(predicted))
    assert fast == pytest.approx(score("test", [t.category for t in test], predicted).macro_f1)


def test_perfect_predictions_give_a_range_of_one():
    test = tickets()
    result = quality.measure(test, [t.category for t in test], [t.category for t in test], rounds=50)
    assert result.rules_by_template == quality.Range(1.0, 1.0)
    assert result.rules_ahead_by_template == 0


def test_wording_that_fails_widens_the_range_by_template_more_than_by_ticket():
    test = tickets(per_template=20)
    # Right on the first template of each queue, wrong on the second.
    half = [t.category if t.template.endswith("1") else None for t in test]
    result = quality.measure(test, half, [t.category for t in test], rounds=400)
    by_ticket = result.rules_by_ticket.high - result.rules_by_ticket.low
    by_template = result.rules_by_template.high - result.rules_by_template.low
    assert by_template > 2 * by_ticket
    assert result.rules_ahead_by_template == 0


def test_the_same_seed_gives_the_same_ranges():
    test = tickets()
    guess = [t.category if t.id.endswith(("0", "1")) else "returns" for t in test]
    first = quality.measure(test, guess, [t.category for t in test], rounds=100)
    assert quality.measure(test, guess, [t.category for t in test], rounds=100) == first


def test_codes_put_a_missing_queue_last():
    assert list(quality._codes(["delivery", None, "technical"])) == [0, quality.NONE, 5]
    assert np.issubdtype(quality._codes(["billing"]).dtype, np.integer)
