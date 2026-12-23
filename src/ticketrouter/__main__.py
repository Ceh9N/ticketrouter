"""Command line: python -m ticketrouter generate | check | evaluate."""

from __future__ import annotations

import argparse
import sys

from ticketrouter import rules
from ticketrouter.data import DATA_FILE, load
from ticketrouter.evaluate import evaluate
from ticketrouter.generate import generate, to_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ticketrouter")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("generate", help="write data/tickets.csv")
    commands.add_parser("check", help="confirm data/tickets.csv matches the generator")
    run = commands.add_parser("evaluate", help="score the keyword rules")
    run.add_argument("--split", choices=["train", "validation", "test"], default="validation")
    args = parser.parse_args(argv)

    if args.command == "generate":
        DATA_FILE.write_text(to_csv(generate()), encoding="utf-8")
        print(f"Wrote {DATA_FILE}")
    elif args.command == "check":
        if DATA_FILE.read_text(encoding="utf-8") != to_csv(generate()):
            print("data/tickets.csv differs from the generator. Run: python -m ticketrouter generate")
            return 1
        print(f"data/tickets.csv matches the generator ({len(load())} tickets).")
    else:
        print("Keyword rules")
        print(evaluate(load(), args.split, rules.predict).text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
