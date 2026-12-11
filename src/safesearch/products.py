"""Streaming catalog readers and structured attribute normalizers."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import random
import re
import tarfile
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

ABO_ATTRIBUTES = ("brand", "color", "material", "dimensions", "weight")
ATTRIBUTE_LABELS = {
    "brand": "brand",
    "color": "color",
    "material": "material",
    "dimensions": "dimensions",
    "weight": "weight",
}


def _decode_lines(stream: Any, source_name: str) -> Iterator[tuple[int, dict[str, Any]]]:
    for line_number, raw in enumerate(stream, start=1):
        if not raw.strip():
            continue
        try:
            record = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            message = exc.msg if isinstance(exc, json.JSONDecodeError) else "invalid UTF-8"
            raise ValueError(f"{source_name}:{line_number}: invalid JSON: {message}") from exc
        if not isinstance(record, dict):
            raise TypeError(f"{source_name}:{line_number}: expected a JSON object")
        yield line_number, record


def iter_metadata(path: str | Path) -> Iterator[tuple[int, dict[str, Any], str]]:
    """Yield (line number, JSON object, source member) from JSONL, gzip JSONL, or tar."""
    source = Path(path)
    if tarfile.is_tarfile(source):
        with tarfile.open(source, mode="r:*") as archive:
            for member in archive:
                if not member.isfile() or not member.name.lower().endswith((".jsonl", ".jsonl.gz", ".json", ".json.gz")):
                    continue
                extracted = archive.extractfile(member)
                if extracted is None:
                    continue
                source_member = f"{source.name}:{member.name}"
                if member.name.lower().endswith(".gz"):
                    with gzip.GzipFile(fileobj=extracted, mode="rb") as decompressed, \
                            io.TextIOWrapper(decompressed, encoding="utf-8") as stream:
                        yield from ((line, record, source_member) for line, record in
                                    _decode_lines(stream, source_member))
                else:
                    with io.TextIOWrapper(extracted, encoding="utf-8") as stream:
                        yield from ((line, record, source_member) for line, record in
                                    _decode_lines(stream, source_member))
        return

    if source.suffix.lower() == ".gz":
        with gzip.open(source, "rt", encoding="utf-8") as stream:
            yield from ((line, record, source.name) for line, record in _decode_lines(stream, source.name))
    else:
        with source.open("r", encoding="utf-8") as stream:
            yield from ((line, record, source.name) for line, record in _decode_lines(stream, source.name))


def clean_value(value: Any) -> str | None:
    """Convert a scalar or structured value to a compact string, without inference."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (list, tuple)):
        parts = [clean_value(item) for item in value]
        value = "; ".join(part for part in parts if part)
    elif isinstance(value, dict):
        value = "; ".join(f"{key}: {val}" for key, val in value.items() if val is not None)
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def _localized_value(values: Any, language: str = "en_US") -> tuple[str | None, str | None]:
    if not isinstance(values, list):
        return None, None
    for entry in values:
        if not isinstance(entry, dict) or entry.get("language_tag") != language:
            continue
        raw = clean_value(entry.get("value"))
        standardized = clean_value(entry.get("standardized_values"))
        return raw, standardized or raw
    return None, None


def _abo_fact(raw: str | None, normalized: str | None, source_path: str,
              unit: str | None = None) -> dict[str, str | None] | None:
    if not raw or not normalized:
        return None
    return {
        "raw_value": raw,
        "normalized_value": normalized,
        "unit": unit,
        "source_path": source_path,
    }


def normalize_abo_attributes(record: dict[str, Any]) -> dict[str, dict[str, str | None]]:
    """Read only ABO's explicit structured fields and English localized values."""
    result: dict[str, dict[str, str | None]] = {}
    for attribute in ("brand", "color", "material"):
        raw, normalized = _localized_value(record.get(attribute))
        fact = _abo_fact(raw, normalized, attribute)
        if fact:
            result[attribute] = fact

    dimensions = record.get("item_dimensions")
    if isinstance(dimensions, dict):
        parts_raw: list[str] = []
        parts_normalized: list[str] = []
        units: set[str] = set()
        for axis in ("height", "length", "width"):
            measure = dimensions.get(axis)
            if not isinstance(measure, dict):
                continue
            raw_value = clean_value(measure.get("value"))
            raw_unit = clean_value(measure.get("unit"))
            value = raw_value
            unit = raw_unit
            normalized = measure.get("normalized_value")
            if isinstance(normalized, dict):
                value = clean_value(normalized.get("value")) or value
                unit = clean_value(normalized.get("unit")) or unit
            if raw_value:
                parts_raw.append(f"{axis}={raw_value}{' ' + raw_unit if raw_unit else ''}")
            if value:
                parts_normalized.append(f"{axis}={value}{' ' + unit if unit else ''}")
                if unit:
                    units.add(unit)
        if parts_raw:
            unit_value = ", ".join(sorted(units)) if units else None
            fact = _abo_fact("; ".join(parts_raw), "; ".join(parts_normalized), "item_dimensions", unit_value)
            if fact:
                result["dimensions"] = fact

    weights = record.get("item_weight")
    if isinstance(weights, list) and weights:
        weight = weights[0]
        if isinstance(weight, dict):
            raw_value = clean_value(weight.get("value"))
            unit = clean_value(weight.get("unit"))
            normalized = weight.get("normalized_value")
            if isinstance(normalized, dict):
                normalized_value = clean_value(normalized.get("value")) or raw_value
                unit = clean_value(normalized.get("unit")) or unit
            else:
                normalized_value = raw_value
            raw = f"{raw_value}{' ' + unit if raw_value and unit else ''}" if raw_value else None
            norm = f"{normalized_value}{' ' + unit if normalized_value and unit else ''}" if normalized_value else None
            fact = _abo_fact(raw, norm, "item_weight", unit)
            if fact:
                result["weight"] = fact
    return result


def category_for_abo_record(record: dict[str, Any]) -> str | None:
    """Choose a deterministic deepest ABO node path for products with multiple nodes."""
    nodes = record.get("node")
    if not isinstance(nodes, list):
        return None
    paths = []
    for node in nodes:
        if not isinstance(node, dict):
            continue
        path = clean_value(node.get("node_name") or node.get("path"))
        if path:
            normalized_path = path.strip("/")
            # ABO also contains a generic /Categories root node; it is not a usable
            # product category for category-stratified sampling.
            if len([segment for segment in normalized_path.split("/") if segment]) >= 2:
                paths.append(normalized_path)
    if not paths:
        return None
    return min(paths, key=lambda path: (-path.count("/"), path.casefold()))


def _record_hash(record: dict[str, Any]) -> str:
    payload = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sample_abo_metadata(
    path: str | Path,
    per_category: int = 100,
    seed: int = 2027,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Audit ABO categories, then seeded-reservoir-sample the two largest eligible ones."""
    if per_category < 1:
        raise ValueError("per_category must be positive")
    source = Path(path)
    category_counts: Counter[str] = Counter()
    seen: set[str] = set()
    missing_ids = 0
    duplicate_ids = 0
    fewer_than_two_attributes = 0
    no_missing_target_attribute = 0
    missing_category = 0

    for _, record, _ in iter_metadata(source):
        product_id = clean_value(record.get("item_id"))
        if not product_id:
            missing_ids += 1
            continue
        if product_id in seen:
            duplicate_ids += 1
            continue
        seen.add(product_id)
        attributes = normalize_abo_attributes(record)
        if len(attributes) < 2:
            fewer_than_two_attributes += 1
            continue
        if len(attributes) == len(ABO_ATTRIBUTES):
            no_missing_target_attribute += 1
            continue
        category = category_for_abo_record(record)
        if not category:
            missing_category += 1
            continue
        category_counts[category] += 1

    selected_categories = [category for category, count in sorted(
        category_counts.items(), key=lambda item: (-item[1], item[0].casefold(), item[0])
    ) if count >= per_category][:2]
    if len(selected_categories) != 2:
        raise ValueError(
            f"ABO source has only {len(selected_categories)} categories with at least "
            f"{per_category} eligible products; two are required"
        )

    reservoirs: dict[str, list[dict[str, Any]]] = {category: [] for category in selected_categories}
    rngs = {category: random.Random(f"{seed}:{category}") for category in selected_categories}
    eligible_seen: Counter[str] = Counter()
    seen.clear()
    for line_number, record, source_member in iter_metadata(source):
        product_id = clean_value(record.get("item_id"))
        if not product_id or product_id in seen:
            continue
        seen.add(product_id)
        category = category_for_abo_record(record)
        if category not in reservoirs:
            continue
        attributes = normalize_abo_attributes(record)
        if len(attributes) < 2 or len(attributes) == len(ABO_ATTRIBUTES):
            continue
        eligible_seen[category] += 1
        item = {
            "product_id": product_id,
            "category": category,
            "source_file": source_member,
            "source_line": line_number,
            "source_record_sha256": _record_hash(record),
            "attributes": attributes,
        }
        reservoir = reservoirs[category]
        if len(reservoir) < per_category:
            reservoir.append(item)
        else:
            index = rngs[category].randrange(eligible_seen[category])
            if index < per_category:
                reservoir[index] = item

    products = [product for category in selected_categories for product in reservoirs[category]]
    products.sort(key=lambda product: (product["category"], product["product_id"]))
    report = {
        "dataset": "Amazon Berkeley Objects (ABO)",
        "license": "CC BY 4.0; attribution required",
        "source_file": source.name,
        "source_archive_sha256": _file_hash(source),
        "eligible_product_count": sum(category_counts.values()),
        "unique_product_ids_seen": len(seen),
        "missing_item_id_records": missing_ids,
        "duplicate_item_id_records_skipped": duplicate_ids,
        "eligibility_exclusions": {
            "fewer_than_two_present_target_attributes": fewer_than_two_attributes,
            "no_missing_target_attribute_all_five_present": no_missing_target_attribute,
            "no_eligible_non_root_category_path": missing_category,
            "eligible_products_outside_selected_categories": sum(category_counts.values())
            - sum(category_counts[category] for category in selected_categories),
        },
        "selected_categories": selected_categories,
        "eligible_products_by_selected_category": {
            category: category_counts[category] for category in selected_categories
        },
        "category_selection_rule": "two largest non-root node paths (>=2 path segments) with >=2 present and >=1 missing structured target attributes and at least per_category products; ties by path",
        "seed": seed,
        "per_category_limit": per_category,
        "split_key": "item_id",
        "attribute_nonmissing_counts": {
            category: {
                attribute: sum(attribute in product["attributes"] for product in reservoirs[category])
                for attribute in ABO_ATTRIBUTES
            }
            for category in selected_categories
        },
        "sampled_products_per_category": {category: len(reservoirs[category]) for category in selected_categories},
    }
    return products, report


def split_for_product(product_id: str, seed: int, test_fraction: float) -> str:
    """Assign a product deterministically; all its questions inherit the same split."""
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    digest = hashlib.sha256(f"{seed}:{product_id}".encode()).digest()
    value = int.from_bytes(digest[:8], "big") / 2**64
    return "test" if value < test_fraction else "development"


def assign_product_splits(
    products: list[dict[str, Any]], seed: int, test_fraction: float
) -> None:
    """Assign an exact product-level split ratio within each category by seeded hash rank."""
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    groups: dict[str, list[dict[str, Any]]] = {}
    for product in products:
        groups.setdefault(product["category"], []).append(product)
    for rows in groups.values():
        ranked = sorted(
            rows,
            key=lambda product: hashlib.sha256(
                f"{seed}:{product['product_id']}".encode()
            ).digest(),
        )
        test_count = max(1, min(len(ranked) - 1, round(len(ranked) * test_fraction)))
        test_ids = {product["product_id"] for product in ranked[:test_count]}
        for product in rows:
            product["split"] = "test" if product["product_id"] in test_ids else "development"
