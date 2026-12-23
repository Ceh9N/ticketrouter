"""The baseline: keyword rules, as a support team might write them by hand.

Each queue has a list of phrases. A ticket goes to the queue with the most
matches. A tie goes to the queue listed first in CATEGORIES. Without any match
the ticket gets no queue and would go to a person.

The phrases come from the queue descriptions in docs/DATA.md. They were tuned
on the validation split only. The test split is kept for the final comparison.
"""

from __future__ import annotations

import re

from ticketrouter.categories import CATEGORIES

KEYWORDS: dict[str, list[str]] = {
    "delivery": [
        "deliver",
        "delivery",
        "delivered",
        "courier",
        "driver",
        "tracking",
        "arrive",
        "arrived",
        "not here",
        "parcel",
        "package",
        "shipped",
        "where is it",
        "time slot",
        "address for",
    ],
    "returns": [
        "return",
        "returning",
        "send back",
        "sending it back",
        "send it back",
        "exchange",
        "swap",
        "damaged",
        "broken",
        "crack",
        "wrong size",
        "wrong colour",
        "replacement",
        "stopped working",
    ],
    "billing": [
        "charged",
        "charge",
        "invoice",
        "receipt",
        "payment",
        "paid",
        "refund",
        "card",
        "bank",
        "pay by",
        "pay with",
        "instalments",
        "vat",
        "money",
    ],
    "account": [
        "password",
        "log in",
        "login",
        "sign in",
        "account",
        "accounts",
        "email address",
        "verification code",
        "newsletter",
        "marketing emails",
        "profile",
        "phone number",
    ],
    "product": [
        "in stock",
        "available",
        "dimensions",
        "made of",
        "size should",
        "recommend",
        "suitable",
        "come with",
        "include",
        "difference between",
        "spare parts",
        "refills",
        "warranty",
    ],
    "technical": [
        "app",
        "website",
        "site",
        "error",
        "crash",
        "crashes",
        "load",
        "loading",
        "button",
        "blank screen",
        "freezes",
        "search",
        "notifications",
        "logs me out",
        "update",
    ],
}

_PATTERNS = {
    category: [re.compile(rf"\b{re.escape(phrase)}\b") for phrase in phrases] for category, phrases in KEYWORDS.items()
}


def scores(text: str) -> dict[str, int]:
    lowered = text.lower()
    return {c: sum(1 for p in _PATTERNS[c] if p.search(lowered)) for c in CATEGORIES}


def predict(text: str) -> str | None:
    """The queue for a ticket, or None when no rule matches."""
    found = scores(text)
    best = max(found.values())
    if best == 0:
        return None
    return next(c for c in CATEGORIES if found[c] == best)
