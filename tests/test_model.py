from dataclasses import replace

import pytest

from ticketrouter import compare, model
from ticketrouter.data import load
from ticketrouter.evaluate import score

CHOSEN = model.Settings("characters", 1)


@pytest.fixture(scope="module")
def tickets():
    return load()


@pytest.fixture(scope="module")
def full(tickets):
    return compare.run(tickets)


def test_the_committed_results_are_what_the_comparison_gives(full):
    with open("docs/RESULTS.md", encoding="utf-8") as f:
        assert f.read() == compare.markdown(full)


def test_the_recorded_scores(full):
    # Recorded in the README. Any change to data, rules or model must update both.
    assert full.chosen == CHOSEN
    assert round(full.rules_test.macro_f1, 3) == 0.784
    assert round(full.model_test.macro_f1, 3) == 0.599
    assert sum(n for _, n, _, _ in full.per_template) == full.model_test.size == 600


def test_the_recorded_ranges(full):
    # Recorded in the README and docs/QUALITY.md.
    u = full.uncertainty
    assert (str(u.rules_by_template), str(u.model_by_template)) == ("0.705 to 0.844", "0.456 to 0.715")
    assert u.rules_ahead_by_template == 1.0
    for path in ("README.md", "docs/QUALITY.md"):
        with open(path, encoding="utf-8") as f:
            text = " ".join(f.read().split())
        assert "0.705" in text and "0.844" in text and "0.456" in text and "0.715" in text


def test_choosing_the_settings_never_looks_at_the_test_split(tickets):
    scrambled = [replace(t, category="billing", text="x") if t.split == "test" else t for t in tickets]
    original = model.tune(tickets, [CHOSEN], jobs=1)
    changed = model.tune(scrambled, [CHOSEN], jobs=1)
    assert original[0][1] == changed[0][1]


def test_the_best_setting_wins_and_a_tie_goes_to_the_first():
    good = score("validation", ["delivery"], ["delivery"])
    bad = score("validation", ["delivery"], ["billing"])
    a, b, c = (model.Settings("words", x) for x in (1, 0.3, 0.1))
    assert model.best([(a, bad), (b, good), (c, good)]) == b


def test_unknown_features_are_refused():
    with pytest.raises(ValueError):
        model.build(model.Settings("letters", 1))


def test_the_model_learns_what_it_was_shown(tickets):
    trained = model.fit(tickets, CHOSEN, ["train"])
    train = [t for t in tickets if t.split == "train"]
    right = sum(p == t.category for t, p in zip(train, trained.predict([t.text for t in train]), strict=True))
    # It fits the training tickets perfectly, which is why it struggles with new wording.
    assert right == len(train)
