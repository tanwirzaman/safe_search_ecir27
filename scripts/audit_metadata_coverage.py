"""Legacy Amazon Reviews pilot audit; the current ABO pipeline does not use this script.

The script only reads local JSONL files and emits aggregate counts. It never
downloads data and never writes product identifiers or source text to the
report. Keep source rows in the git-ignored data/raw directory.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

ATTRIBUTE_PATTERNS = {
    "brand": ("brand",),
    "color": ("color",),
    "material": ("material",),
    "dimensions": ("product dimensions", "item dimensions", "package dimensions", "dimensions"),
    "weight": ("weight",),
    "compatibility": ("compatibility", "compatible device", "compatible model"),
    "included_components": ("included component", "package include", "included item"),
}


def _details(record: dict[str, Any]) -> dict[str, Any]:
    value = record.get("details")
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return {}
    return value if isinstance(value, dict) else {}


def _present(value: Any) -> bool:
    return value not in (None, "", [], {}, "None")


def summarize(path: Path) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            record = json.loads(line)
            if not isinstance(record, dict):
                raise TypeError(f"Expected JSON object in {path}")
            records.append(record)

    unique_ids = {row.get("parent_asin") for row in records if row.get("parent_asin")}
    field_counts = Counter()
    attribute_counts = Counter()
    for row in records:
        for field in ("title", "features", "description", "details"):
            if _present(row.get(field)):
                field_counts[field] += 1
        normalized = {
            re.sub(r"[^a-z0-9]+", " ", str(key).lower()).strip(): value
            for key, value in _details(row).items()
        }
        for attribute, patterns in ATTRIBUTE_PATTERNS.items():
            if any(any(pattern in key for pattern in patterns) and _present(value) for key, value in normalized.items()):
                attribute_counts[attribute] += 1
        if _present(row.get("price")) and row.get("price") not in (0, 0.0):
            attribute_counts["price_snapshot"] += 1

    total = len(records)
    return {
        "records_sampled": total,
        "parent_asin_nonempty": sum(bool(row.get("parent_asin")) for row in records),
        "parent_asin_unique": len(unique_ids),
        "duplicate_parent_asin_rows": sum(bool(row.get("parent_asin")) for row in records) - len(unique_ids),
        "metadata_field_nonempty_counts": {key: field_counts[key] for key in ("title", "features", "description", "details")},
        "structured_attribute_rows_present": {key: attribute_counts[key] for key in (*ATTRIBUTE_PATTERNS, "price_snapshot")},
        "sample_sha256": _sha256(path),
        "sample_file": path.name,
    }


def _sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--electronics", type=Path, default=Path("data/raw/pilot/Electronics_first500.jsonl"))
    parser.add_argument("--home-and-kitchen", type=Path, default=Path("data/raw/pilot/Home_and_Kitchen_first500.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("data/raw/pilot/coverage_report.json"))
    args = parser.parse_args()

    report = {
        "access_date": "2026-12-10",
        "sample_method": "first 500 metadata records in each official gzip JSONL stream; convenience pilot, not representative random sample",
        "records_requested_per_category": 500,
        "categories": {
            "Electronics": summarize(args.electronics),
            "Home_and_Kitchen": summarize(args.home_and_kitchen),
        },
        "limitations": [
            "Only catalog metadata was sampled; no review text was downloaded.",
            "The first records are a convenience pilot and cannot establish population coverage.",
            "Attribute coverage counts explicit structured detail keys and price; unstructured feature/description mentions are not parsed.",
            "Review-to-metadata joins and the population missing-metadata rate were not measured.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
