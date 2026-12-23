"""Reads the committed data set."""

from __future__ import annotations

import csv
import os
from pathlib import Path

from ticketrouter.generate import Ticket

# Relative to the project folder, where every command runs.
DATA_FILE = Path(os.environ.get("TICKETROUTER_DATA", "data/tickets.csv"))


def load(path: Path = DATA_FILE) -> list[Ticket]:
    with path.open(newline="", encoding="utf-8") as f:
        return [
            Ticket(
                row["id"],
                row["text"],
                row["category"],
                row["split"],
                row["template"],
                row["is_simulated"] == "true",
            )
            for row in csv.DictReader(f)
        ]


def split(tickets: list[Ticket], name: str) -> list[Ticket]:
    return [t for t in tickets if t.split == name]
