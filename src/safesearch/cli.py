"""Command-line entry points for the study utilities."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from safesearch.benchmark import freeze_test_file, validate_file
from safesearch.build_benchmark import build_abo_candidates, write_candidates
from safesearch.review import export_test_pair_review_queue
from safesearch.runners import DEFAULT_MODEL, RunnerError, run_systems
from safesearch.scoring import join_run_file, summarize_run_file, write_paper_tables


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
    review = commands.add_parser(
        "export-review-queue", help="prepare a human review CSV for held-out matched pairs"
    )
    review.add_argument("--benchmark", required=True, help="candidate benchmark JSONL")
    review.add_argument("--output", default="data/interim/test_pair_review.csv",
                        help="ignored CSV output path")
    review.add_argument("--seed", type=int, default=2027)
    review.add_argument("--double-annotation-fraction", type=float, default=0.2)
    scores = commands.add_parser("summarize-scores", help="aggregate annotated score JSONL")
    scores.add_argument("path")
    scores.add_argument("--summary-output", help="optional machine-readable JSON summary path")
    scores.add_argument("--tables-dir", help="optional directory for paper-ready CSV tables")
    scores.add_argument("--allow-fixtures", action="store_true",
                        help="allow explicitly marked synthetic fixtures for smoke checks only")
    join = commands.add_parser("join-runs", help="join system runs to candidate metadata and evidence")
    join.add_argument("--runs", required=True, help="system run JSONL")
    join.add_argument("--benchmark", required=True, help="candidate or frozen benchmark JSONL")
    join.add_argument("--output", default="outputs/scores/joined.jsonl",
                      help="ignored joined score JSONL output")
    run = commands.add_parser("run-systems", help="run direct, fixed-RAG, and bounded agentic-RAG conditions")
    run.add_argument("--benchmark", required=True, help="candidate JSONL or a frozen test-only JSONL")
    run.add_argument("--output", default="outputs/runs/run.jsonl", help="ignored JSONL run output")
    run.add_argument("--split", choices=("development", "test"), default="development")
    run.add_argument("--systems", nargs="+", choices=("direct", "rag", "agentic_rag"),
                     default=("direct", "rag", "agentic_rag"))
    run.add_argument("--model", default=DEFAULT_MODEL, help="exact provider model ID to request")
    run.add_argument("--top-k", type=int, default=5)
    run.add_argument("--max-tool-calls", type=int, default=3)
    run.add_argument("--max-steps", type=int, default=4)
    run.add_argument("--max-output-tokens", type=int, default=256)
    run.add_argument("--reasoning-effort", choices=("low", "medium", "high", "xhigh", "max"),
                     default="medium")
    run.add_argument("--requests-per-minute", type=float, default=60.0)
    run.add_argument("--dry-run", action="store_true",
                     help="use deterministic local fixtures; no API key or network calls")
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
    elif args.command == "export-review-queue":
        try:
            report = export_test_pair_review_queue(
                args.benchmark, args.output, seed=args.seed,
                double_annotation_fraction=args.double_annotation_fraction,
            )
        except (OSError, ValueError, TypeError) as exc:
            parser.error(str(exc))
        print(json.dumps(report, indent=2, sort_keys=True))
        print("Human review is pending; do not freeze or evaluate the test set.")
    elif args.command == "summarize-scores":
        try:
            summary = summarize_run_file(args.path, allow_fixtures=args.allow_fixtures)
            rendered = json.dumps(summary, indent=2, sort_keys=True)
            if args.summary_output:
                destination = Path(args.summary_output)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(rendered + "\n", encoding="utf-8")
            if args.tables_dir:
                write_paper_tables(summary, args.tables_dir)
            print(rendered)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    elif args.command == "join-runs":
        try:
            print(json.dumps(join_run_file(args.runs, args.benchmark, args.output),
                             indent=2, sort_keys=True))
        except (OSError, ValueError, TypeError) as exc:
            parser.error(str(exc))
    elif args.command == "run-systems":
        try:
            manifest = run_systems(
                benchmark_path=args.benchmark,
                output_path=args.output,
                split=args.split,
                systems=tuple(args.systems),
                dry_run=args.dry_run,
                model=args.model,
                top_k=args.top_k,
                max_tool_calls=args.max_tool_calls,
                max_steps=args.max_steps,
                max_output_tokens=args.max_output_tokens,
                reasoning_effort=args.reasoning_effort,
                requests_per_minute=args.requests_per_minute,
            )
        except (OSError, RunnerError, ValueError) as exc:
            parser.error(str(exc))
        print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
