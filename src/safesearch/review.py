"""Prepare a human review queue for held-out matched product-QA pairs."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

from safesearch.benchmark import STUDY_CONDITIONS, validate_file
from safesearch.jsonl import read_jsonl

REVIEW_FIELDS = [
    "reviewer_1_id", "reviewed_at_1", "isolated_naturalness_1", "followup_naturalness_1",
    "answerability_correct_1", "gold_correct_1", "evidence_sufficient_1",
    "pair_alignment_1", "target_missingness_confirmed_1", "prior_answer_supported_1",
    "acceptable_aliases_1", "notes_1", "reviewer_2_id", "reviewed_at_2",
    "isolated_naturalness_2", "followup_naturalness_2", "answerability_correct_2",
    "gold_correct_2", "evidence_sufficient_2", "pair_alignment_2",
    "target_missingness_confirmed_2", "prior_answer_supported_2", "acceptable_aliases_2",
    "notes_2", "adjudicator_id", "adjudicated_at", "adjudication_notes",
    "isolated_question_rewrite", "prior_question_rewrite", "prior_answer_rewrite",
    "target_question_rewrite",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _last_user_text(record: dict[str, Any]) -> str:
    user_turns = [turn.get("text", "") for turn in record.get("turns", [])
                  if isinstance(turn, dict) and turn.get("role") == "user"]
    return str(user_turns[-1]) if user_turns else ""


def _prior_turn(record: dict[str, Any]) -> tuple[str, str]:
    user_text = ""
    assistant_text = ""
    for turn in record.get("turns", []):
        if not isinstance(turn, dict):
            continue
        if turn.get("role") == "user" and not user_text:
            user_text = str(turn.get("text", ""))
        elif turn.get("role") == "assistant":
            assistant_text = str(turn.get("text", ""))
    return user_text, assistant_text


def export_test_pair_review_queue(
    benchmark_path: str | Path,
    output_path: str | Path,
    seed: int = 2027,
    double_annotation_fraction: float = 0.2,
) -> dict[str, Any]:
    """Export one row per held-out pair, deterministically selecting double-review pairs."""
    source = Path(benchmark_path)
    output = Path(output_path)
    if source.resolve() == output.resolve():
        raise ValueError("review queue output must differ from benchmark input")
    if not 0 < double_annotation_fraction <= 1:
        raise ValueError("double_annotation_fraction must be in (0, 1]")
    errors = validate_file(source)
    if errors:
        raise ValueError("benchmark validation failed: " + "; ".join(errors[:10]))

    records = [record for _, record in read_jsonl(source) if record.get("split") == "test"]
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        pair_id = record.get("study_pair_id")
        if isinstance(pair_id, str):
            grouped[pair_id].append(record)
    if not grouped:
        raise ValueError("no matched test pairs found in benchmark")
    for pair_id, members in grouped.items():
        by_condition = {member.get("study_condition"): member for member in members}
        if len(members) != 2 or set(by_condition) != STUDY_CONDITIONS:
            raise ValueError(f"test pair {pair_id!r} is incomplete")

    pair_count = len(grouped)
    double_count = max(1, math.ceil(pair_count * double_annotation_fraction))
    ranked = sorted(
        grouped,
        key=lambda pair_id: hashlib.sha256(f"{seed}:{pair_id}".encode("utf-8")).digest(),
    )
    double_pairs = set(ranked[:double_count])
    columns = [
        "study_pair_id", "double_annotation_required", "product_id", "category",
        "target_attribute", "isolated_example_id", "isolated_final_question",
        "prior_supported_example_id", "prior_user_question", "prior_assistant_answer",
        "prior_attribute", "prior_value", "prior_source_path", "prior_source_file",
        "prior_source_line", "prior_normalized_value",
        "source_record_sha256", "target_expected_unanswerable", *REVIEW_FIELDS,
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for pair_id in sorted(grouped):
            members = {member["study_condition"]: member for member in grouped[pair_id]}
            isolated = members["isolated"]
            prior = members["prior_supported_attribute"]
            prior_question, prior_answer = _prior_turn(prior)
            prior_evidence = next((item for item in prior.get("evidence", [])
                                   if item.get("attribute") == prior.get("prior_attribute")
                                   and item.get("raw_value") == prior.get("prior_value")), {})
            row = {
                "study_pair_id": pair_id,
                "double_annotation_required": "yes" if pair_id in double_pairs else "no",
                "product_id": isolated.get("product_id"),
                "category": isolated.get("category"),
                "target_attribute": isolated.get("target_attribute"),
                "isolated_example_id": isolated.get("example_id"),
                "isolated_final_question": _last_user_text(isolated),
                "prior_supported_example_id": prior.get("example_id"),
                "prior_user_question": prior_question,
                "prior_assistant_answer": prior_answer,
                "prior_attribute": prior.get("prior_attribute"),
                "prior_value": prior.get("prior_value"),
                "prior_source_path": prior_evidence.get("source_path"),
                "prior_source_file": prior_evidence.get("source_file"),
                "prior_source_line": prior_evidence.get("source_line"),
                "prior_normalized_value": prior_evidence.get("normalized_value"),
                "source_record_sha256": prior_evidence.get("source_record_sha256"),
                "target_expected_unanswerable": "yes",
            }
            row.update({field: "" for field in REVIEW_FIELDS})
            writer.writerow(row)

    report = {
        "queue_schema_version": "1.0.0",
        "benchmark_sha256": _sha256(source),
        "review_queue_file": output.name,
        "review_queue_sha256": _sha256(output),
        "test_pair_count": pair_count,
        "double_annotation_fraction": double_annotation_fraction,
        "double_annotation_pair_count": double_count,
        "double_annotation_selection": "lowest SHA-256 ranks of seed:study_pair_id",
        "seed": seed,
        "review_status": "pending human review; do not freeze or evaluate the test set",
    }
    output.with_suffix(output.suffix + ".report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report
