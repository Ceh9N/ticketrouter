"""Builds the synthetic ticket data set. The same seed always gives the same file."""

from __future__ import annotations

import csv
import io
import random
import re
from dataclasses import dataclass

from ticketrouter.categories import CATEGORIES
from ticketrouter.templates import ASIDES, CLOSERS, OPENERS, PRODUCTS, SIZES, TEMPLATES, WEEKDAYS

SEED = 20261222
TOTAL = 3000
# Some queues get more tickets than others, as in a real shop. Shares are made up.
SHARES = {
    "delivery": 0.26,
    "returns": 0.18,
    "billing": 0.18,
    "account": 0.14,
    "product": 0.14,
    "technical": 0.10,
}
SPLIT_SHARES = {"train": 0.6, "validation": 0.2, "test": 0.2}
ASIDE_RATE = 0.1
LOWERCASE_RATE = 0.15
TYPO_RATE = 0.12
NO_FULL_STOP_RATE = 0.1

FIELDS = ("id", "text", "category", "split", "template", "is_simulated")

_CHOICE = re.compile(r"\{([^{}]*\|[^{}]*)\}")
_SLOT = re.compile(r"\{(\w+)\}")


@dataclass(frozen=True)
class Ticket:
    id: str
    text: str
    category: str
    split: str
    template: str
    is_simulated: bool = True


def expand(template: str, rng: random.Random) -> str:
    """Fills the slots, then resolves choices from the inside out."""
    first, second = rng.sample(PRODUCTS, 2)
    low = rng.randint(5, 300)
    values = {
        "order": rng.choice(["order #{n}", "order {n}", "my order #{n}"]).format(n=rng.randint(100000, 999999)),
        "product": first,
        "product2": second,
        "days": str(rng.randint(2, 12)),
        "amount": f"EUR {low + rng.randint(1, 99)}.{rng.randint(0, 99):02d}",
        "amount2": f"EUR {low}.{rng.randint(0, 99):02d}",
        "weekday": rng.choice(WEEKDAYS),
        "size": rng.choice(SIZES),
    }
    text = _SLOT.sub(lambda m: values[m.group(1)], template)
    while (match := _CHOICE.search(text)) is not None:
        text = text[: match.start()] + rng.choice(match.group(1).split("|")) + text[match.end() :]
    return text


def _typo(text: str, rng: random.Random) -> str:
    """Swaps two letters inside one longer word, as in a hastily typed message."""
    words = text.split(" ")
    long_words = [i for i, word in enumerate(words) if len(word) >= 6 and word.isalpha()]
    if not long_words:
        return text
    i = rng.choice(long_words)
    word = words[i]
    j = rng.randint(1, len(word) - 3)
    words[i] = word[:j] + word[j + 1] + word[j] + word[j + 2 :]
    return " ".join(words)


def compose(category: str, template: str, rng: random.Random) -> str:
    body = expand(template, rng)
    body = body[0].upper() + body[1:]
    if rng.random() < ASIDE_RATE:
        other = rng.choice([c for c in CATEGORIES if c != category])
        body += " " + expand(rng.choice(ASIDES[other]), rng)
    parts = [rng.choice(OPENERS), body, rng.choice(CLOSERS)]
    text = " ".join(part for part in parts if part)
    if rng.random() < TYPO_RATE:
        text = _typo(text, rng)
    if rng.random() < LOWERCASE_RATE:
        text = text.lower()
    if rng.random() < NO_FULL_STOP_RATE and text.endswith("."):
        text = text[:-1]
    return text


def counts() -> dict[tuple[str, str], int]:
    """Tickets per category and split. Rounding is fixed so the total is exact."""
    result = {}
    for category in CATEGORIES:
        per_category = round(TOTAL * SHARES[category])
        train = round(per_category * SPLIT_SHARES["train"])
        validation = round(per_category * SPLIT_SHARES["validation"])
        result |= {
            (category, "train"): train,
            (category, "validation"): validation,
            (category, "test"): per_category - train - validation,
        }
    return result


def generate(seed: int = SEED) -> list[Ticket]:
    rng = random.Random(seed)
    tickets: list[Ticket] = []
    seen: set[str] = set()
    for (category, split), wanted in counts().items():
        templates = TEMPLATES[category][split]
        made = attempts = 0
        while made < wanted:
            attempts += 1
            if attempts > wanted * 50:
                raise RuntimeError(f"Templates for {category}/{split} give too few different tickets")
            index = made % len(templates)
            text = compose(category, templates[index], rng)
            # Identical texts would let a model see a test ticket during training.
            if text.lower() in seen:
                continue
            seen.add(text.lower())
            tickets.append(Ticket("", text, category, split, f"{category}-{split}-{index + 1}"))
            made += 1

    rng.shuffle(tickets)
    return [Ticket(f"T-{i:05d}", t.text, t.category, t.split, t.template) for i, t in enumerate(tickets, start=1)]


def to_csv(tickets: list[Ticket]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for t in tickets:
        writer.writerow([t.id, t.text, t.category, t.split, t.template, "true"])
    return out.getvalue()
