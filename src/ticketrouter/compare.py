"""Runs the full comparison and writes it as Markdown."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ticketrouter import model, rules
from ticketrouter.categories import CATEGORIES
from ticketrouter.evaluate import NO_QUEUE, Report, evaluate
from ticketrouter.generate import Ticket


@dataclass(frozen=True)
class Comparison:
    tuning: list[tuple[model.Settings, Report]]
    chosen: model.Settings
    rules_validation: Report
    rules_test: Report
    model_test: Report
    # Test accuracy per template: (template, tickets, rules right, model right).
    per_template: list[tuple[str, int, int, int]]


def run(tickets: Sequence[Ticket], grid: Sequence[model.Settings] = model.GRID) -> Comparison:
    tuning = model.tune(tickets, grid)
    chosen = model.best(tuning)
    final = model.fit(tickets, chosen, ["train", "validation"])
    test = [t for t in tickets if t.split == "test"]
    by_model = final.predict([t.text for t in test])
    per_template = []
    for template in sorted({t.template for t in test}):
        rows = [(t, p) for t, p in zip(test, by_model, strict=True) if t.template == template]
        per_template.append(
            (
                template,
                len(rows),
                sum(rules.predict(t.text) == t.category for t, _ in rows),
                sum(p == t.category for t, p in rows),
            )
        )
    return Comparison(
        tuning=tuning,
        chosen=chosen,
        rules_validation=evaluate(tickets, "validation", rules.predict),
        rules_test=evaluate(tickets, "test", rules.predict),
        model_test=evaluate(tickets, "test", model.predictor(final)),
        per_template=per_template,
    )


def _confusion(report: Report) -> list[str]:
    head = "| true \\ predicted | " + " | ".join((*CATEGORIES, NO_QUEUE)) + " |"
    lines = [head, "| --- |" + " ---: |" * (len(CATEGORIES) + 1)]
    for c, row in zip(CATEGORIES, report.confusion, strict=True):
        lines.append(f"| {c} | " + " | ".join(str(n) for n in row) + " |")
    return lines


def markdown(c: Comparison) -> str:
    r, m = c.rules_test, c.model_test
    lines = [
        "# Results",
        "",
        "Written by `python -m ticketrouter compare`. Do not edit by hand.",
        "",
        f"## Test split, {r.size} tickets",
        "",
        "| | Keyword rules | Model |",
        "| --- | ---: | ---: |",
        f"| **Macro-F1** | **{r.macro_f1:.3f}** | **{m.macro_f1:.3f}** |",
        f"| Accuracy | {r.accuracy:.3f} | {m.accuracy:.3f} |",
        f"| No queue | {r.unrouted} | {m.unrouted} |",
    ]
    lines += [f"| F1 {q} | {r.per_class[q][2]:.3f} | {m.per_class[q][2]:.3f} |" for q in CATEGORIES]
    lines += [
        "",
        f"The model uses {c.chosen}, trained on train and validation together.",
        "",
        "## Choosing the model settings",
        "",
        "Each setting was trained on train and scored on validation. The test split",
        "was not used.",
        "",
        "| Features | alpha | Validation macro-F1 |",
        "| --- | ---: | ---: |",
    ]
    lines += [
        f"| {s.features} | {s.alpha:g} | {rep.macro_f1:.3f}{' (chosen)' if s == c.chosen else ''} |"
        for s, rep in c.tuning
    ]
    lines += [
        "",
        f"For reference, the keyword rules reach {c.rules_validation.macro_f1:.3f} on validation.",
        "",
        "## Test accuracy per template",
        "",
        "Test tickets come from 12 templates, two per queue. One unfamiliar phrasing",
        "can sink a whole queue, so the scores above move a lot with the choice of",
        "templates.",
        "",
        "| Template | Tickets | Keyword rules | Model |",
        "| --- | ---: | ---: | ---: |",
        *(f"| {name} | {n} | {r_ok / n:.0%} | {m_ok / n:.0%} |" for name, n, r_ok, m_ok in c.per_template),
        "",
        "## Where each approach goes wrong on test",
        "",
        "Keyword rules:",
        "",
        *_confusion(r),
        "",
        "Model:",
        "",
        *_confusion(m),
        "",
    ]
    return "\n".join(lines)
