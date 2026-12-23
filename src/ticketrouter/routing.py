"""Decides whether a ticket goes to a queue straight away or to a person first.

Three policies are compared on the validation split:

- model: the model's queue, when its confidence reaches the threshold.
- rules_first: the rules' queue when a rule matches, otherwise the model's
  queue when it is confident enough.
- agree: the queue both name, or the model's queue when it is confident enough.

The policy and threshold that route the most tickets while keeping the
accuracy of routed tickets at the target are used by the API.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from sklearn.pipeline import Pipeline

from ticketrouter import model, rules
from ticketrouter.generate import Ticket


class Policy(StrEnum):
    MODEL = "model"
    RULES_FIRST = "rules_first"
    AGREE = "agree"


THRESHOLDS = [round(0.3 + 0.05 * i, 2) for i in range(13)]  # 0.30 to 0.90

# A business choice, not a fact: how many routing mistakes a team accepts in
# exchange for fewer tickets to sort by hand. Set it with an environment variable.
TARGET_ACCURACY = float(os.environ.get("TICKETROUTER_TARGET_ACCURACY", "0.95"))

# Chosen by `python -m ticketrouter compare` for the target above. A test fails
# if a new comparison picks something else.
CHOSEN_POLICY = Policy.AGREE
CHOSEN_THRESHOLD = 0.45


@dataclass(frozen=True)
class Decision:
    queue: str | None  # None means a person decides
    confidence: float  # the model's probability for its own queue
    model_queue: str
    rule_queue: str | None
    reason: str

    @property
    def needs_review(self) -> bool:
        return self.queue is None


def decide(policy: Policy, threshold: float, rule_queue: str | None, model_queue: str, confidence: float) -> Decision:
    confident = confidence >= threshold

    def make(queue: str | None, reason: str) -> Decision:
        return Decision(queue, confidence, model_queue, rule_queue, reason)

    if policy is Policy.RULES_FIRST and rule_queue is not None:
        return make(rule_queue, "A keyword rule matched")
    if policy is Policy.AGREE and rule_queue == model_queue:
        return make(model_queue, "The rules and the model agree")
    if confident:
        return make(model_queue, "The model is confident")
    if policy is Policy.AGREE and rule_queue is not None:
        return make(None, "The rules and the model disagree, and the model is unsure")
    if policy is not Policy.MODEL and rule_queue is None:
        return make(None, "No keyword rule matched, and the model is unsure")
    return make(None, "The model is unsure")


class Router:
    def __init__(self, trained: Pipeline, policy: Policy, threshold: float):
        self.model = trained
        self.policy = policy
        self.threshold = threshold

    @classmethod
    def train(cls, tickets: Sequence[Ticket], policy: Policy = CHOSEN_POLICY, threshold: float = CHOSEN_THRESHOLD):
        return cls(model.fit(tickets, model.CHOSEN, ["train", "validation"]), policy, threshold)

    def decide_many(self, texts: Sequence[str]) -> list[Decision]:
        probabilities = self.model.predict_proba(list(texts))
        classes = self.model.classes_
        return [
            decide(self.policy, self.threshold, rules.predict(text), str(classes[row.argmax()]), float(row.max()))
            for text, row in zip(texts, probabilities, strict=True)
        ]

    def decide(self, text: str) -> Decision:
        return self.decide_many([text])[0]


@dataclass(frozen=True)
class Outcome:
    policy: Policy
    threshold: float
    routed: float  # share of tickets routed without a person
    accuracy: float | None  # share of routed tickets in the right queue

    def meets(self, target: float) -> bool:
        return self.accuracy is not None and self.accuracy >= target


def outcome(router: Router, tickets: Sequence[Ticket]) -> Outcome:
    decisions = router.decide_many([t.text for t in tickets])
    routed = [(d, t) for d, t in zip(decisions, tickets, strict=True) if not d.needs_review]
    accuracy = float(np.mean([d.queue == t.category for d, t in routed])) if routed else None
    return Outcome(router.policy, router.threshold, len(routed) / len(tickets), accuracy)


def calibrate(tickets: Sequence[Ticket], target: float = TARGET_ACCURACY) -> tuple[list[Outcome], Outcome | None]:
    """Tries every policy and threshold on validation with a model trained on train only.

    Returns all outcomes and the one that routes the most tickets while meeting
    the target. A tie goes to the policy listed first, then the lower threshold.
    """
    trained = model.fit(tickets, model.CHOSEN, ["train"])
    validation = [t for t in tickets if t.split == "validation"]
    outcomes = [outcome(Router(trained, p, th), validation) for p in Policy for th in THRESHOLDS]
    good = [o for o in outcomes if o.meets(target)]
    return outcomes, max(good, key=lambda o: o.routed, default=None)
