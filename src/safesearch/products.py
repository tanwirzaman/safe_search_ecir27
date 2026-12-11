"""Streaming readers and conservative normalizers for Amazon catalog metadata.

Generated benchmark records can contain restricted source-derived text. Keep those
records under the ignored data/ tree and do not publish them without rights review.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any, TextIO

ATTRIBUTE_KEYS: dict[str, tuple[str, ...]] = {
    "brand": ("brand",),
    "color": ("color",),
    "material": ("material",),
    "dimensions": ("product dimensions", "item dimensions lxwxh", "item dimensions l x w x h"),
    "weight": ("item weight",),
    "compatibility": (
        "compatible devices", "compatible with", "compatible phone models",
        "compatible mountings", "motherboard compatability", "compatibility options",
        "dishwasher compatible",
    ),
    "included_components": ("included components",),
    "price_snapshot": ("price",),
}

ATTRIBUTE_LABELS = {
    "brand": "brand", "color": "color", "material": "material",
    "dimensions": "dimensions", "weight": "weight", "compatibility": "compatibility",
    "included_components": "included components", "price_snapshot": "price",
}


def _open_text(path: Path) -> TextIO:
    if path.suffix.lower() == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("r", encoding="utf-8")


def iter_metadata(path: str | Path):
    """Yield validated metadata objects with source line numbers, without loading all rows."""
    source = Path(path)
    with _open_text(source) as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{source}:{line_number}: invalid JSON: {exc.msg}") from exc
            if not isinstance(record, dict):
                raise TypeError(f"{source}:{line_number}: expected a JSON object")
            yield line_number, record


def clean_value(value: Any) -> str | None:
    """Convert a source value to a whitespace-normalized string without inference."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (list, tuple)):
        parts = [clean_value(item) for item in value]
        value = "; ".join(part for part in parts if part)
    elif isinstance(value, dict):
        value = "; ".join(f"{key}: {val}" for key, val in value.items() if val is not None)
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def normalize_attributes(record: dict[str, Any]) -> dict[str, dict[str, str | None]]:
    """Map explicit structured source fields; never mine descriptions or feature prose."""
    details = record.get("details")
    details = details if isinstance(details, dict) else {}
    keyed = {re.sub(r"\s+", " ", str(key)).strip().lower(): (str(key), value)
             for key, value in details.items()}
    result: dict[str, dict[str, str | None]] = {}
    for attribute, aliases in ATTRIBUTE_KEYS.items():
        found: tuple[str, Any] | None = None
        if attribute == "price_snapshot":
            value = clean_value(record.get("price"))
            if value:
                found = ("price", record["price"])
        else:
            for alias in aliases:
                if alias in keyed and clean_value(keyed[alias][1]):
                    found = keyed[alias]
                    break
        if not found:
            continue
        source_key, raw = found
        raw_text = clean_value(raw)
        if not raw_text:
            continue
        unit = None
        if attribute == "price_snapshot":
            unit = "USD at source crawl time" if re.search(r"\$|USD", raw_text, re.IGNORECASE) else None
        elif attribute == "dimensions":
            match = re.search(r"\b(inches?|in|centimeters?|cm|millimeters?|mm|feet|ft)\b", raw_text, re.IGNORECASE)
            unit = match.group(0) if match else None
        elif attribute == "weight":
            match = re.search(r"\b(pounds?|lbs?|ounces?|oz|kilograms?|kg|grams?|g)\b", raw_text, re.IGNORECASE)
            unit = match.group(0) if match else None
        result[attribute] = {
            "raw_value": raw_text,
            "normalized_value": raw_text,
            "unit": unit,
            "source_path": f"details.{source_key}" if attribute != "price_snapshot" else "price",
        }
    return result


def sample_metadata(path: str | Path, category: str, limit: int, seed: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Use seeded reservoir sampling; deduplicate by parent_asin and retain safe provenance."""
    if limit < 1:
        raise ValueError("sample limit must be positive")
    source = Path(path)
    rng = random.Random(f"{seed}:{category}")
    reservoir: list[dict[str, Any]] = []
    seen: set[str] = set()
    eligible = 0
    missing_id = 0
    duplicates = 0
    for line_number, record in iter_metadata(source):
        product_id = clean_value(record.get("parent_asin"))
        if not product_id:
            missing_id += 1
            continue
        if product_id in seen:
            duplicates += 1
            continue
        seen.add(product_id)
        attributes = normalize_attributes(record)
        if not attributes:
            continue
        eligible += 1
        item = {
            "product_id": product_id,
            "category": category,
            "source_file": source.name,
            "source_line": line_number,
            "source_record_sha256": hashlib.sha256(
                json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
            "attributes": attributes,
        }
        if len(reservoir) < limit:
            reservoir.append(item)
        else:
            index = rng.randrange(eligible)
            if index < limit:
                reservoir[index] = item
    reservoir.sort(key=lambda item: item["product_id"])
    field_counts = Counter(attribute for item in reservoir for attribute in item["attributes"])
    report = {
        "source_file": source.name,
        "records_with_stable_ids": len(seen),
        "records_missing_parent_asin": missing_id,
        "duplicate_parent_asin_records_skipped": duplicates,
        "eligible_records_with_any_target_attribute": eligible,
        "sampled_products": len(reservoir),
        "sample_limit": limit,
        "sampling": "seeded reservoir sample over input rows with a stable parent_asin and >=1 target attribute",
        "seed": seed,
        "attribute_nonmissing_counts_in_sample": dict(sorted(field_counts.items())),
        "attribute_missing_counts_in_sample": {
            name: len(reservoir) - field_counts[name] for name in ATTRIBUTE_KEYS
        },
    }
    return reservoir, report


def split_for_product(product_id: str, seed: int, test_fraction: float) -> str:
    """Assign a product deterministically; all its questions inherit the same split."""
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    digest = hashlib.sha256(f"{seed}:{product_id}".encode()).digest()
    value = int.from_bytes(digest[:8], "big") / 2**64
    return "test" if value < test_fraction else "development"


def seeded_pairs(products: list[dict[str, Any]], seed: int) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Pair products within category and split, reproducibly, without cross-split leakage."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for item in products:
        groups.setdefault((item["category"], item["split"]), []).append(item)
    pairs = []
    for key in sorted(groups):
        group = sorted(groups[key], key=lambda item: item["product_id"])
        random.Random(f"{seed}:{key[0]}:{key[1]}").shuffle(group)
        pairs.extend(zip(group[::2], group[1::2]))
    return pairs
