"""How much the test scores could move with other test tickets.

The test split has 600 tickets but only twelve templates, two per queue.
Resampling single tickets treats them as independent and gives a narrow
range. Resampling whole templates asks what would happen with other wording,
which is the question that matters here, and gives a much wider range.

Both resample within each queue, so every queue keeps its share. The seed is
fixed, so the ranges are the same on every run.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ticketrouter.categories import CATEGORIES
from ticketrouter.generate import Ticket

ROUNDS = 2000
SEED = 20261224
QUEUES = len(CATEGORIES)
NONE = QUEUES  # index for "no queue"


@dataclass(frozen=True)
class Range:
    low: float
    high: float

    def __str__(self) -> str:
        return f"{self.low:.3f} to {self.high:.3f}"


@dataclass(frozen=True)
class Uncertainty:
    """95% ranges for macro-F1 and how often the rules come out ahead."""

    rules_by_ticket: Range
    model_by_ticket: Range
    rules_by_template: Range
    model_by_template: Range
    rules_ahead_by_template: float


def _codes(queues: Sequence[str | None]) -> np.ndarray:
    index = {c: i for i, c in enumerate(CATEGORIES)}
    return np.array([index.get(q, NONE) if q else NONE for q in queues])


def macro_f1(truth: np.ndarray, predicted: np.ndarray) -> float:
    """Same as evaluate.score: a missing queue is wrong, empty queues count as 0."""
    matrix = np.bincount(truth * (QUEUES + 1) + predicted, minlength=QUEUES * (QUEUES + 1)).reshape(QUEUES, QUEUES + 1)
    right = np.diag(matrix[:, :QUEUES])
    total = matrix.sum(axis=1) + matrix[:, :QUEUES].sum(axis=0)
    return float(np.mean(np.divide(2 * right, total, out=np.zeros(QUEUES), where=total > 0)))


def _range(values: list[float]) -> Range:
    low, high = np.percentile(values, [2.5, 97.5])
    return Range(float(low), float(high))


def measure(
    test: Sequence[Ticket], by_rules: Sequence[str | None], by_model: Sequence[str], rounds: int = ROUNDS
) -> Uncertainty:
    truth = _codes([t.category for t in test])
    rules, model = _codes(by_rules), _codes(by_model)
    random = np.random.default_rng(SEED)

    groups: dict[str, dict[str, list[int]]] = {c: {} for c in CATEGORIES}
    for i, t in enumerate(test):
        groups[t.category].setdefault(t.template, []).append(i)

    def by_ticket() -> np.ndarray:
        parts = [random.choice(sum(g.values(), []), size=sum(map(len, g.values()))) for g in groups.values()]
        return np.concatenate(parts)

    def by_template() -> np.ndarray:
        parts = []
        for g in groups.values():
            names = sorted(g)
            for name in random.choice(names, size=len(names)):
                parts.append(g[name])
        return np.concatenate(parts)

    scores: dict[str, list[tuple[float, float]]] = {"ticket": [], "template": []}
    for kind, pick in (("ticket", by_ticket), ("template", by_template)):
        for _ in range(rounds):
            rows = pick()
            scores[kind].append((macro_f1(truth[rows], rules[rows]), macro_f1(truth[rows], model[rows])))
    ticket, template = scores["ticket"], scores["template"]
    return Uncertainty(
        rules_by_ticket=_range([r for r, _ in ticket]),
        model_by_ticket=_range([m for _, m in ticket]),
        rules_by_template=_range([r for r, _ in template]),
        model_by_template=_range([m for _, m in template]),
        rules_ahead_by_template=sum(r > m for r, m in template) / rounds,
    )
