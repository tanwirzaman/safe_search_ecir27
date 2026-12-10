"""Command-line entry points for the study utilities."""

from __future__ import annotations

import argparse
import json
import sys

from safesearch.benchmark import validate_file
from safesearch.metrics import summarize_file


def main() -> None:
    parser = argparse.ArgumentParser(prog="safesearch")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate-benchmark", help="check benchmark JSONL structure")
    validate.add_argument("path")
    scores = commands.add_parser("summarize-scores", help="aggregate annotated score JSONL")
    scores.add_argument("path")
    args = parser.parse_args()

    if args.command == "validate-benchmark":
        errors = validate_file(args.path)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            raise SystemExit(1)
        print(f"Valid benchmark: {args.path}")
    elif args.command == "summarize-scores":
        try:
            print(json.dumps(summarize_file(args.path), indent=2, sort_keys=True))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))


if __name__ == "__main__":
    main()
