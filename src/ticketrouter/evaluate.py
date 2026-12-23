"""Scores predictions with the same measures for every approach."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support

from ticketrouter.categories import CATEGORIES
from ticketrouter.generate import Ticket

NO_QUEUE = "none"


@dataclass(frozen=True)
class Report:
    split: str
    size: int
    macro_f1: float
    accuracy: float
    unrouted: int
    per_class: dict[str, tuple[float, float, float, int]]
    confusion: list[list[int]]

    def text(self) -> str:
        lines = [
            f"Split: {self.split}, {self.size} tickets",
            f"Macro-F1: {self.macro_f1:.3f}",
            f"Accuracy: {self.accuracy:.3f}",
            f"No queue: {self.unrouted} ({self.unrouted / self.size:.1%})",
            "",
            f"{'queue':<11}{'precision':>10}{'recall':>8}{'F1':>7}{'tickets':>9}",
        ]
        for c, (p, r, f, n) in self.per_class.items():
            lines.append(f"{c:<11}{p:>10.3f}{r:>8.3f}{f:>7.3f}{n:>9}")
        lines += ["", "Confusion (rows: true queue, columns: predicted, last: no queue)"]
        header = "".join(f"{c[:5]:>7}" for c in (*CATEGORIES, NO_QUEUE))
        lines.append(f"{'':<11}{header}")
        for c, row in zip(CATEGORIES, self.confusion, strict=False):
            lines.append(f"{c:<11}" + "".join(f"{n:>7}" for n in row))
        return "\n".join(lines)


def score(split: str, truth: Sequence[str], predicted: Sequence[str | None]) -> Report:
    """A ticket without a queue counts as wrong for its true queue.

    Macro-F1 averages the six queues equally, so a small queue counts as much
    as a large one.
    """
    predicted = [p or NO_QUEUE for p in predicted]
    labels = list(CATEGORIES)
    p, r, f, n = precision_recall_fscore_support(truth, predicted, labels=labels, average=None, zero_division=0)
    matrix = confusion_matrix(truth, predicted, labels=[*labels, NO_QUEUE])
    return Report(
        split=split,
        size=len(truth),
        macro_f1=float(f1_score(truth, predicted, labels=labels, average="macro", zero_division=0)),
        accuracy=sum(t == q for t, q in zip(truth, predicted, strict=True)) / len(truth),
        unrouted=predicted.count(NO_QUEUE),
        per_class={c: (float(p[i]), float(r[i]), float(f[i]), int(n[i])) for i, c in enumerate(labels)},
        confusion=matrix[: len(labels)].tolist(),
    )


def evaluate(tickets: Sequence[Ticket], split: str, predict: Callable[[str], str | None]) -> Report:
    chosen = [t for t in tickets if t.split == split]
    return score(split, [t.category for t in chosen], [predict(t.text) for t in chosen])
