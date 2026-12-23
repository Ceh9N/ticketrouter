"""TF-IDF features with logistic regression.

Settings are chosen on the validation split. The chosen model is then trained
again on train and validation together, and only that model sees the test split.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from joblib import Parallel, delayed
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from ticketrouter.evaluate import Report, evaluate
from ticketrouter.generate import Ticket


@dataclass(frozen=True)
class Settings:
    # "words": single words and word pairs. "characters": 2 to 5 letters inside words,
    # which also catches typos and word endings.
    features: str
    # Regularisation strength. Higher keeps the weights smaller.
    alpha: float

    def __str__(self) -> str:
        return f"{self.features}, alpha {self.alpha:g}"


# Chosen by `python -m ticketrouter compare` on the validation split.
# A test fails if a new comparison picks something else.
CHOSEN = Settings("characters", 1)

GRID = [Settings(features, alpha) for features in ("words", "characters") for alpha in (1, 0.3, 0.1, 0.03)]


def build(settings: Settings) -> Pipeline:
    if settings.features == "words":
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    elif settings.features == "characters":
        vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)
    else:
        raise ValueError(f"Unknown features: {settings.features}")
    return Pipeline([("tfidf", vectorizer), ("classifier", LogisticRegression(alpha=settings.alpha, max_iter=3000))])


def fit(tickets: Sequence[Ticket], settings: Settings, splits: Sequence[str]) -> Pipeline:
    chosen = [t for t in tickets if t.split in splits]
    return build(settings).fit([t.text for t in chosen], [t.category for t in chosen])


def predictor(model: Pipeline):
    return lambda text: str(model.predict([text])[0])


def _try(tickets: Sequence[Ticket], settings: Settings) -> tuple[Settings, Report]:
    return settings, evaluate(tickets, "validation", predictor(fit(tickets, settings, ["train"])))


def tune(tickets: Sequence[Ticket], grid: Sequence[Settings] = GRID, jobs: int = 4) -> list[tuple[Settings, Report]]:
    """Trains on train and scores on validation, once per setting, in grid order."""
    return Parallel(n_jobs=jobs)(delayed(_try)(tickets, s) for s in grid)


def best(results: Sequence[tuple[Settings, Report]]) -> Settings:
    """The highest validation macro-F1. A tie goes to the setting listed first."""
    top = max(round(r.macro_f1, 3) for _, r in results)
    return next(s for s, r in results if round(r.macro_f1, 3) == top)
