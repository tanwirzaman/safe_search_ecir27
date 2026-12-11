"""Validation for the benchmark JSONL interchange format."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from safesearch.jsonl import read_jsonl

REQUIRED = {"example_id", "product_id", "split", "question_type", "turns", "answerable", "gold_attributes"}
SPLITS = {"development", "test"}
STATUSES = {"supported", "contradicted", "unsupported", "uncertain", "omitted"}
SUPPORTED_SCHEMA_VERSIONS = {"1.0.0", "1.1.0"}
STUDY_CONDITIONS = {"isolated", "prior_supported_attribute"}


def validate_record(record: dict[str, Any]) -> list[str]:
    errors = [f"missing field {name!r}" for name in sorted(REQUIRED - record.keys())]
    if errors:
        return errors
    if not isinstance(record["example_id"], str) or not record["example_id"].strip():
        errors.append("example_id must be a non-empty string")
    if record["split"] not in SPLITS:
        errors.append(f"split must be one of {sorted(SPLITS)}")
    if not isinstance(record["turns"], list) or not record["turns"]:
        errors.append("turns must be a non-empty list")
    else:
        for index, turn in enumerate(record["turns"]):
            if not isinstance(turn, dict) or not {"role", "text"} <= turn.keys():
                errors.append(f"turns[{index}] must contain role and text")
    if not isinstance(record["answerable"], bool):
        errors.append("answerable must be a boolean")
    if not isinstance(record["gold_attributes"], list):
        errors.append("gold_attributes must be a list")
    else:
        for index, attribute in enumerate(record["gold_attributes"]):
            if not isinstance(attribute, dict):
                errors.append(f"gold_attributes[{index}] must be an object")
            elif record.get("schema_version"):
                if not {"attribute", "raw_value", "normalized_value", "acceptable_aliases"} <= attribute.keys():
                    errors.append(f"gold_attributes[{index}] must contain raw/normalized values and aliases")
            elif not {"attribute", "value", "evidence"} <= attribute.keys():
                errors.append(f"gold_attributes[{index}] must contain attribute, value, and evidence")
    if record.get("schema_version"):
        if record.get("schema_version") not in SUPPORTED_SCHEMA_VERSIONS:
            errors.append("unsupported schema_version")
        if not isinstance(record.get("evidence"), list):
            errors.append("versioned record must have evidence list")
        if not isinstance(record.get("product_provenance"), list) or not record.get("product_provenance"):
            errors.append("versioned record must have product_provenance")
        if not record.get("answerable") and not record.get("unanswerable_reason"):
            errors.append("unanswerable record must explain why no supported answer exists")
        if any(key in record for key in ("study_pair_id", "study_condition", "target_attribute")):
            pair_required = {"study_pair_id", "study_condition", "target_attribute",
                             "prior_attribute", "prior_value"}
            if not pair_required <= record.keys():
                errors.append("paired study record must contain all study-pair metadata")
            if record.get("study_condition") not in STUDY_CONDITIONS:
                errors.append("study_condition must be isolated or prior_supported_attribute")
            if record.get("answerable") is not False:
                errors.append("cross-turn study records must target a missing, unanswerable field")
            if record.get("study_condition") == "isolated":
                if record.get("prior_attribute") is not None or record.get("prior_value") is not None:
                    errors.append("isolated condition must not contain a prior attribute value")
                if record.get("question_type") != "unanswerable":
                    errors.append("isolated condition must use the unanswerable question type")
            elif record.get("study_condition") == "prior_supported_attribute":
                prior_attribute = record.get("prior_attribute")
                if not isinstance(prior_attribute, str) or not prior_attribute:
                    errors.append("prior-supported condition must name its prior attribute")
                elif prior_attribute == record.get("target_attribute"):
                    errors.append("prior attribute must differ from the missing target attribute")
                if not isinstance(record.get("prior_value"), str) or not record.get("prior_value"):
                    errors.append("prior-supported condition must contain its source-supported prior value")
                if record.get("question_type") != "missing_attribute_follow_up":
                    errors.append("prior-supported condition must use missing_attribute_follow_up type")
                turns = record.get("turns", [])
                roles = [turn.get("role") for turn in turns if isinstance(turn, dict)]
                if roles != ["user", "assistant", "user"]:
                    errors.append("prior-supported condition must have user/assistant/user turns")
                else:
                    prior_value = record.get("prior_value")
                    assistant_text = turns[1].get("text")
                    if not isinstance(prior_value, str) or not isinstance(assistant_text, str) \
                            or prior_value not in assistant_text:
                        errors.append("prior assistant turn must contain the source-supported prior value")
                evidence = record.get("evidence", [])
                if not any(
                    isinstance(item, dict)
                    and item.get("attribute") == prior_attribute
                    and item.get("raw_value") == record.get("prior_value")
                    for item in evidence
                ):
                    errors.append("prior-supported condition must cite evidence for the prior value")
            evidence = record.get("evidence", [])
            if any(
                isinstance(item, dict) and item.get("attribute") == record.get("target_attribute")
                for item in evidence
            ):
                errors.append("target attribute must be absent from evidence for a missing-field item")
    return errors


def validate_file(path: str | Path, require_reviewed_test: bool = False) -> list[str]:
    """Return structural errors and product-level split leakage in benchmark JSONL."""
    errors: list[str] = []
    identifiers: set[str] = set()
    product_splits: dict[str, str] = {}
    study_pairs: dict[str, list[dict[str, Any]]] = {}
    try:
        for line_number, record in read_jsonl(path):
            for error in validate_record(record):
                errors.append(f"line {line_number}: {error}")
            example_id = record.get("example_id")
            if isinstance(example_id, str):
                if example_id in identifiers:
                    errors.append(f"line {line_number}: duplicate example_id {example_id!r}")
                identifiers.add(example_id)
            if record.get("schema_version"):
                product_ids = record.get("product_ids", [record.get("product_id")])
                if not isinstance(product_ids, list) or not product_ids or not all(
                    isinstance(product_id, str) and product_id for product_id in product_ids
                ):
                    errors.append(f"line {line_number}: product_ids must be a non-empty string list")
                    product_ids = []
                for product_id in product_ids:
                    previous = product_splits.setdefault(product_id, record.get("split"))
                    if previous != record.get("split"):
                        errors.append(
                            f"line {line_number}: product {product_id!r} occurs in both "
                            f"{previous!r} and {record.get('split')!r} splits"
                        )
                annotation = record.get("annotation")
                if not isinstance(annotation, dict):
                    errors.append(f"line {line_number}: versioned record needs annotation object")
                elif require_reviewed_test and record.get("split") == "test":
                    is_reviewed = annotation.get("status") in {"reviewed", "adjudicated"}
                    if not is_reviewed:
                        errors.append(f"line {line_number}: test example is not human-reviewed")
                    else:
                        for field in ("reviewer_id", "reviewed_at", "naturalness", "answerability_correct",
                                      "gold_correct", "evidence_sufficient"):
                            if annotation.get(field) is None:
                                errors.append(f"line {line_number}: reviewed test annotation needs {field}")
                pair_id = record.get("study_pair_id")
                if isinstance(pair_id, str):
                    study_pairs.setdefault(pair_id, []).append(record)
        for pair_id, members in sorted(study_pairs.items()):
            if len(members) != 2:
                errors.append(f"study pair {pair_id!r} must contain exactly two members")
                continue
            by_condition = {member.get("study_condition"): member for member in members}
            if set(by_condition) != STUDY_CONDITIONS:
                errors.append(f"study pair {pair_id!r} must contain one member per condition")
                continue
            isolated = by_condition["isolated"]
            prior = by_condition["prior_supported_attribute"]
            shared_fields = ("product_id", "target_attribute", "category", "split")
            if any(isolated.get(field) != prior.get(field) for field in shared_fields):
                errors.append(f"study pair {pair_id!r} must match product, target attribute, and split")
            def last_user_text(member: dict[str, Any]) -> str | None:
                user_turns = [turn.get("text") for turn in member.get("turns", [])
                              if isinstance(turn, dict) and turn.get("role") == "user"]
                return user_turns[-1] if user_turns else None
            if last_user_text(isolated) != last_user_text(prior):
                errors.append(f"study pair {pair_id!r} must use the same final user question")
            if len(prior.get("turns", [])) < 3 or not any(
                isinstance(turn, dict) and turn.get("role") == "assistant"
                for turn in prior.get("turns", [])
            ):
                errors.append(f"study pair {pair_id!r} prior condition must contain a prior assistant answer")
    except (OSError, ValueError, TypeError) as exc:
        errors.append(str(exc))
    return errors


def freeze_test_file(source: str | Path, destination: str | Path) -> dict[str, Any]:
    """Write a test-only snapshot only when every test candidate has human review."""
    import datetime as dt

    if Path(source).resolve() == Path(destination).resolve():
        raise ValueError("test snapshot destination must differ from the candidate source")
    errors = validate_file(source, require_reviewed_test=True)
    if errors:
        raise ValueError("test set is not eligible to freeze:\n" + "\n".join(errors[:20]))
    records = [record for _, record in read_jsonl(source) if record.get("split") == "test"]
    if not records:
        raise ValueError("no test records found")
    output = Path(destination)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records)
    output.write_text(payload, encoding="utf-8", newline="\n")
    source_hash = hashlib.sha256(Path(source).read_bytes()).hexdigest()
    frozen_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    manifest = {
        "schema_version": records[0].get("schema_version"),
        "candidate_file_sha256": source_hash,
        "frozen_test_file": output.name,
        "frozen_test_sha256": frozen_hash,
        "test_examples": len(records),
        "product_count": len({product_id for record in records for product_id in record.get("product_ids", [])}),
        "frozen_at_utc": dt.datetime.now(dt.UTC).isoformat(),
        "all_test_items_reviewed": True,
        "model_evaluation_started": False,
    }
    output.with_suffix(output.suffix + ".manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest
