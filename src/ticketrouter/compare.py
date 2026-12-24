"""Runs the full comparison and writes it as Markdown."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ticketrouter import model, quality, routing, rules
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
    # Routing: for each policy, the best threshold on validation and how it does on test.
    target: float
    routing_validation: list[routing.Outcome]
    routing_test: list[routing.Outcome]
    routing_chosen: routing.Outcome | None
    uncertainty: quality.Uncertainty


def run(tickets: Sequence[Ticket], grid: Sequence[model.Settings] = model.GRID) -> Comparison:
    tuning = model.tune(tickets, grid)
    chosen = model.best(tuning)
    final = model.fit(tickets, chosen, ["train", "validation"])
    test = [t for t in tickets if t.split == "test"]
    by_model = final.predict([t.text for t in test])
    by_rules = [rules.predict(t.text) for t in test]
    per_template = []
    for template in sorted({t.template for t in test}):
        rows = [(t, r, m) for t, r, m in zip(test, by_rules, by_model, strict=True) if t.template == template]
        per_template.append(
            (
                template,
                len(rows),
                sum(r == t.category for t, r, _ in rows),
                sum(m == t.category for t, _, m in rows),
            )
        )
    outcomes, routing_chosen = routing.calibrate(tickets)
    best_per_policy = []
    for policy in routing.Policy:
        own = [o for o in outcomes if o.policy is policy]
        good = [o for o in own if o.meets(routing.TARGET_ACCURACY)]
        # A policy that never meets the target is shown at its most accurate threshold.
        best_per_policy.append(
            max(good, key=lambda o: o.routed) if good else max(own, key=lambda o: (o.accuracy or 0, o.routed))
        )
    routing_test = [outcome_on_test(final, o, test) for o in best_per_policy]
    return Comparison(
        tuning=tuning,
        chosen=chosen,
        rules_validation=evaluate(tickets, "validation", rules.predict),
        rules_test=evaluate(tickets, "test", rules.predict),
        model_test=evaluate(tickets, "test", model.predictor(final)),
        per_template=per_template,
        target=routing.TARGET_ACCURACY,
        routing_validation=best_per_policy,
        routing_test=routing_test,
        routing_chosen=routing_chosen,
        uncertainty=quality.measure(test, by_rules, list(by_model)),
    )


def outcome_on_test(final, chosen: routing.Outcome, test: Sequence[Ticket]) -> routing.Outcome:
    return routing.outcome(routing.Router(final, chosen.policy, chosen.threshold), test)


def _share(value: float | None) -> str:
    return "–" if value is None else f"{value:.1%}"


def _confusion(report: Report) -> list[str]:
    head = "| true \\ predicted | " + " | ".join((*CATEGORIES, NO_QUEUE)) + " |"
    lines = [head, "| --- |" + " ---: |" * (len(CATEGORIES) + 1)]
    for c, row in zip(CATEGORIES, report.confusion, strict=True):
        lines.append(f"| {c} | " + " | ".join(str(n) for n in row) + " |")
    return lines


def markdown(c: Comparison) -> str:
    r, m, u = c.rules_test, c.model_test, c.uncertainty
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
        "## How sure these numbers are",
        "",
        "Macro-F1 on other test sets drawn the same way, 95% of 2,000 resamples:",
        "",
        "| Resampling | Keyword rules | Model |",
        "| --- | ---: | ---: |",
        f"| Single tickets | {u.rules_by_ticket} | {u.model_by_ticket} |",
        f"| Whole templates | {u.rules_by_template} | {u.model_by_template} |",
        "",
        "Test tickets come from twelve templates, and tickets from one template are",
        "not independent. Resampling single tickets ignores that and looks precise.",
        "Resampling whole templates asks how the score changes with other wording,",
        f"and the range is much wider. The rules came out ahead in {u.rules_ahead_by_template:.0%}",
        "of template resamples. Even this range is too narrow: it can only reuse the",
        "two templates each queue has, never wording that is not in the test split.",
        "",
        "## Routing with a confidence threshold",
        "",
        "A ticket goes straight to a queue only when the router is sure enough.",
        "Otherwise it waits for a person. Each policy and threshold was tried on",
        f"validation. The aim: route as many tickets as possible while at least {c.target:.0%}",
        "of routed tickets land in the right queue.",
        "",
        "| Policy | Threshold | Validation: routed | Validation: right | Test: routed | Test: right |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        *(
            f"| {v.policy}{' (chosen)' if c.routing_chosen and v == c.routing_chosen else ''} | {v.threshold:.2f} "
            f"| {_share(v.routed)} | {_share(v.accuracy)} | {_share(t.routed)} | {_share(t.accuracy)} |"
            for v, t in zip(c.routing_validation, c.routing_test, strict=True)
        ),
        "",
        "A policy that never reaches the aim is shown at its most accurate threshold.",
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
