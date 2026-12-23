import pytest

from ticketrouter.data import load
from ticketrouter.routing import CHOSEN_POLICY, CHOSEN_THRESHOLD, Policy, calibrate, decide


@pytest.mark.parametrize(
    ("policy", "rule", "model", "confidence", "queue", "reason"),
    [
        (Policy.AGREE, "billing", "billing", 0.2, "billing", "The rules and the model agree"),
        (Policy.AGREE, "returns", "billing", 0.9, "billing", "The model is confident"),
        (Policy.AGREE, "returns", "billing", 0.3, None, "The rules and the model disagree, and the model is unsure"),
        (Policy.AGREE, None, "billing", 0.3, None, "No keyword rule matched, and the model is unsure"),
        (Policy.RULES_FIRST, "returns", "billing", 0.9, "returns", "A keyword rule matched"),
        (Policy.RULES_FIRST, None, "billing", 0.5, "billing", "The model is confident"),
        (Policy.MODEL, "returns", "returns", 0.3, None, "The model is unsure"),
        (Policy.MODEL, None, "billing", 0.45, "billing", "The model is confident"),
    ],
)
def test_each_policy_decides_as_described(policy, rule, model, confidence, queue, reason):
    d = decide(policy, 0.45, rule, model, confidence)
    assert (d.queue, d.reason, d.needs_review) == (queue, reason, queue is None)


def test_the_api_uses_what_calibration_on_validation_chose():
    outcomes, chosen = calibrate(load(), target=0.95)
    assert (chosen.policy, chosen.threshold) == (CHOSEN_POLICY, CHOSEN_THRESHOLD)
    assert chosen.accuracy >= 0.95
    # Nothing else that meets the target routes more tickets.
    assert all(o.routed <= chosen.routed for o in outcomes if o.meets(0.95))


def test_an_unreachable_target_chooses_nothing():
    assert calibrate(load(), target=1.01)[1] is None
