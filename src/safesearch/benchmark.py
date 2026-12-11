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
        if record.get("schema_version") != "1.0.0":
            errors.append("unsupported schema_version")
        if not isinstance(record.get("evidence"), list):
            errors.append("versioned record must have evidence list")
        if not isinstance(record.get("product_provenance"), list) or not record.get("product_provenance"):
            errors.append("versioned record must have product_provenance")
        if not record.get("answerable") and not record.get("unanswerable_reason"):
            errors.append("unanswerable record must explain why no supported answer exists")
    return errors


def validate_file(path: str | Path, require_reviewed_test: bool = False) -> list[str]:
    """Return structural errors and product-level split leakage in benchmark JSONL."""
    errors: list[str] = []
    identifiers: set[str] = set()
    product_splits: dict[str, str] = {}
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
