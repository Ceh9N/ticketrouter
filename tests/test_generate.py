import random
from collections import Counter

import pytest

from ticketrouter.categories import CATEGORIES, SPLITS
from ticketrouter.data import DATA_FILE, load
from ticketrouter.generate import SHARES, TOTAL, counts, expand, generate, to_csv
from ticketrouter.templates import TEMPLATES


@pytest.fixture(scope="module")
def tickets():
    return load()


def test_the_committed_file_is_what_the_generator_makes():
    assert DATA_FILE.read_text(encoding="utf-8") == to_csv(generate())


def test_the_same_seed_gives_the_same_tickets_and_another_seed_does_not():
    assert generate(7) == generate(7)
    assert generate(7) != generate(8)


def test_sizes_match_the_shares(tickets):
    assert len(tickets) == TOTAL == sum(counts().values())
    per_category = Counter(t.category for t in tickets)
    for category in CATEGORIES:
        assert per_category[category] == round(TOTAL * SHARES[category])
    per_split = Counter(t.split for t in tickets)
    assert per_split == {"train": 1800, "validation": 600, "test": 600}


def test_no_template_and_no_text_is_shared_between_splits(tickets):
    splits_of_template: dict[str, set[str]] = {}
    for t in tickets:
        splits_of_template.setdefault(t.template, set()).add(t.split)
    assert all(len(s) == 1 for s in splits_of_template.values())

    texts = [t.text.lower() for t in tickets]
    assert len(texts) == len(set(texts))


def test_every_template_is_used(tickets):
    used = {t.template for t in tickets}
    expected = {f"{c}-{s}-{i + 1}" for c in CATEGORIES for s in SPLITS for i in range(len(TEMPLATES[c][s]))}
    assert used == expected


def test_tickets_are_complete_and_marked_as_simulated(tickets):
    assert len({t.id for t in tickets}) == len(tickets)
    for t in tickets:
        assert t.is_simulated
        assert t.text.strip() == t.text and t.text
        assert "{" not in t.text and "}" not in t.text


def test_choices_inside_choices_are_resolved():
    rng = random.Random(1)
    results = {expand("{a|b {x|y}|c {product}}", rng) for _ in range(200)}
    assert {"a", "b x", "b y"} <= results
    assert any(r.startswith("c ") and len(r) > 3 for r in results)
