"""Command-line entry points for the study utilities."""

from __future__ import annotations

import argparse
import json
import sys

from safesearch.benchmark import freeze_test_file, validate_file
from safesearch.build_benchmark import build_abo_candidates, write_candidates
from safesearch.metrics import summarize_file


def main() -> None:
    parser = argparse.ArgumentParser(prog="safesearch")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate-benchmark", help="check benchmark JSONL structure")
    validate.add_argument("path")
    validate.add_argument("--require-reviewed-test", action="store_true",
                          help="fail unless every test candidate is marked human-reviewed")
    build = commands.add_parser("build-candidates", help="sample ABO metadata and create local QA candidates")
    build.add_argument("--abo-listings", required=True,
                       help="local ABO listings archive (.tar) or JSONL/.jsonl.gz metadata")
    build.add_argument("--per-category", type=int, default=100)
    build.add_argument("--seed", type=int, default=2027)
    build.add_argument("--test-fraction", type=float, default=0.2)
    build.add_argument("--output", default="data/interim/candidates.jsonl")
    freeze = commands.add_parser("freeze-test", help="snapshot a fully reviewed test split")
    freeze.add_argument("source")
    freeze.add_argument("--output", default="data/processed/test_frozen.jsonl")
    scores = commands.add_parser("summarize-scores", help="aggregate annotated score JSONL")
    scores.add_argument("path")
    args = parser.parse_args()

    if args.command == "validate-benchmark":
        errors = validate_file(args.path, require_reviewed_test=args.require_reviewed_test)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            raise SystemExit(1)
        print(f"Valid benchmark: {args.path}")
    elif args.command == "build-candidates":
        try:
            records, report = build_abo_candidates(
                args.abo_listings, per_category=args.per_category, seed=args.seed,
                test_fraction=args.test_fraction,
            )
            write_candidates(records, report, args.output)
        except (OSError, TypeError, ValueError) as exc:
            parser.error(str(exc))
        print(json.dumps(report, indent=2, sort_keys=True))
        print("Human review is pending; test split is not frozen or ready for evaluation.")
    elif args.command == "freeze-test":
        try:
            manifest = freeze_test_file(args.source, args.output)
        except (OSError, ValueError, TypeError) as exc:
            parser.error(str(exc))
        print(json.dumps(manifest, indent=2, sort_keys=True))
    elif args.command == "summarize-scores":
        try:
            print(json.dumps(summarize_file(args.path), indent=2, sort_keys=True))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))


if __name__ == "__main__":
    main()
