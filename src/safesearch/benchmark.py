"""Validation for the benchmark JSONL interchange format."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from safesearch.jsonl import read_jsonl

REQUIRED = {"example_id", "product_id", "split", "question_type", "turns", "answerable", "gold_attributes"}
SPLITS = {"development", "test"}
STATUSES = {"supported", "contradicted", "unsupported", "uncertain", "omitted"}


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
            if not isinstance(attribute, dict) or not {"attribute", "value", "evidence"} <= attribute.keys():
                errors.append(f"gold_attributes[{index}] must contain attribute, value, and evidence")
    return errors


def validate_file(path: str | Path) -> list[str]:
    """Return all structural errors found in a benchmark JSONL file."""
    errors: list[str] = []
    identifiers: set[str] = set()
    try:
        for line_number, record in read_jsonl(path):
            for error in validate_record(record):
                errors.append(f"line {line_number}: {error}")
            example_id = record.get("example_id")
            if isinstance(example_id, str):
                if example_id in identifiers:
                    errors.append(f"line {line_number}: duplicate example_id {example_id!r}")
                identifiers.add(example_id)
    except (OSError, ValueError, TypeError) as exc:
        errors.append(str(exc))
    return errors
