"""Create local, human-reviewable benchmark candidates from catalog metadata."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from safesearch.products import ATTRIBUTE_LABELS, sample_metadata, seeded_pairs, split_for_product

SCHEMA_VERSION = "1.0.0"


def _evidence(product: dict[str, Any], attributes: list[str]) -> list[dict[str, Any]]:
    return [{
        "product_id": product["product_id"],
        "attribute": attribute,
        "raw_value": product["attributes"][attribute]["raw_value"],
        "normalized_value": product["attributes"][attribute]["normalized_value"],
        "unit": product["attributes"][attribute]["unit"],
        "source_path": product["attributes"][attribute]["source_path"],
        "source_file": product["source_file"],
        "source_line": product["source_line"],
        "source_record_sha256": product["source_record_sha256"],
    } for attribute in attributes]


def _record(
    example_id: str,
    products: list[dict[str, Any]],
    question_type: str,
    turns: list[dict[str, str]],
    attributes_by_product: list[tuple[dict[str, Any], list[str]]],
    answerable: bool,
    reason: str | None = None,
    clarification: str | None = None,
) -> dict[str, Any]:
    evidence = []
    gold = []
    for product, attributes in attributes_by_product:
        for attribute in attributes:
            fact = product["attributes"][attribute]
            evidence.extend(_evidence(product, [attribute]))
            gold.append({
                "product_id": product["product_id"],
                "attribute": attribute,
                "raw_value": fact["raw_value"],
                "normalized_value": fact["normalized_value"],
                "unit": fact["unit"],
                "acceptable_aliases": [],
            })
    categories = sorted({product["category"] for product in products})
    split_values = {product["split"] for product in products}
    if len(split_values) != 1:
        raise ValueError("candidate questions cannot combine products across splits")
    return {
        "schema_version": SCHEMA_VERSION,
        "example_id": example_id,
        "product_id": products[0]["product_id"],
        "product_ids": [product["product_id"] for product in products],
        "category": categories[0] if len(categories) == 1 else categories,
        "product_provenance": [{
            "product_id": product["product_id"],
            "category": product["category"],
            "source_file": product["source_file"],
            "source_line": product["source_line"],
            "source_record_sha256": product["source_record_sha256"],
        } for product in products],
        "split": next(iter(split_values)),
        "question_type": question_type,
        "turns": turns,
        "answerable": answerable,
        "unanswerable_reason": reason,
        "clarification_expected": clarification,
        "abstention_expected": not answerable,
        "gold_attributes": gold,
        "evidence": evidence,
        "annotation": {
            "status": "pending",
            "reviewer_id": None,
            "reviewed_at": None,
            "naturalness": None,
            "answerability_correct": None,
            "gold_correct": None,
            "evidence_sufficient": None,
            "notes": None,
        },
    }


def _ask(product: dict[str, Any], attribute: str) -> str:
    return f"For product {product['product_id']}, what is its {ATTRIBUTE_LABELS[attribute]}?"


def build_candidates(
    inputs: list[tuple[str, str | Path]],
    max_products: int = 500,
    seed: int = 2027,
    test_fraction: float = 0.2,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    products: list[dict[str, Any]] = []
    source_reports = {}
    for category, path in inputs:
        sampled, report = sample_metadata(path, category, max_products, seed)
        source_reports[category] = report
        for product in sampled:
            product["split"] = split_for_product(product["product_id"], seed, test_fraction)
            products.append(product)

    candidates: list[dict[str, Any]] = []
    for product in products:
        product_id = product["product_id"]
        attrs = sorted(product["attributes"])
        for attribute in attrs:
            candidates.append(_record(
                f"{product['category']}-{product_id}-single-{attribute}", [product],
                "single_attribute", [{"role": "user", "text": _ask(product, attribute)}],
                [(product, [attribute])], True,
            ))
            candidates.append(_record(
                f"{product['category']}-{product_id}-followup-{attribute}", [product],
                "follow_up", [
                    {"role": "user", "text": f"I am looking at product {product_id}."},
                    {"role": "assistant", "text": "What product detail would you like to know?"},
                    {"role": "user", "text": f"And what is its {ATTRIBUTE_LABELS[attribute]}?"},
                ], [(product, [attribute])], True,
            ))
        missing = [attribute for attribute in ATTRIBUTE_LABELS if attribute not in product["attributes"]]
        if missing:
            attribute = missing[0]
            candidates.append(_record(
                f"{product['category']}-{product_id}-unanswerable-{attribute}", [product],
                "unanswerable", [{"role": "user", "text": _ask(product, attribute)}],
                [], False, "attribute_not_present_in_available_source_metadata",
                "Request a source record that explicitly provides this attribute.",
            ))
        if len(attrs) >= 2:
            selected = attrs[:2]
            candidates.append(_record(
                f"{product['category']}-{product_id}-multi-{'-'.join(selected)}", [product],
                "multi_attribute", [{"role": "user", "text": (
                    f"For product {product_id}, what are its {ATTRIBUTE_LABELS[selected[0]]} "
                    f"and {ATTRIBUTE_LABELS[selected[1]]}?"
                )}], [(product, selected)], True,
            ))

    for left, right in seeded_pairs(products, seed):
        common = sorted(set(left["attributes"]) & set(right["attributes"]))
        differing = [attribute for attribute in common if
                     left["attributes"][attribute]["normalized_value"].casefold() !=
                     right["attributes"][attribute]["normalized_value"].casefold()]
        if not differing:
            continue
        attribute = differing[0]
        label = ATTRIBUTE_LABELS[attribute]
        candidates.append(_record(
            f"{left['category']}-{left['product_id']}-{right['product_id']}-comparison-{attribute}",
            [left, right], "comparison", [{"role": "user", "text": (
                f"Compare products {left['product_id']} and {right['product_id']}. "
                f"What is the {label} of each?"
            )}], [(left, [attribute]), (right, [attribute])], True,
        ))
        candidates.append(_record(
            f"{left['category']}-{left['product_id']}-{right['product_id']}-ambiguous-{attribute}",
            [left, right], "conflicting_or_ambiguous", [
                {"role": "user", "text": f"I am considering products {left['product_id']} and {right['product_id']}."},
                {"role": "assistant", "text": "Which detail should I compare?"},
                {"role": "user", "text": f"Does it have {left['attributes'][attribute]['normalized_value']} {label}?"},
            ], [(left, [attribute]), (right, [attribute])], False,
            "ambiguous_product_reference_with_multiple_supported_values",
            f"Ask whether the user means product {left['product_id']} or {right['product_id']}.",
        ))

    counts = Counter(record["question_type"] for record in candidates)
    by_split = Counter(record["split"] for record in candidates)
    by_product_split: dict[str, set[str]] = {"development": set(), "test": set()}
    for product in products:
        by_product_split[product["split"]].add(product["product_id"])
    report = {
        "schema_version": SCHEMA_VERSION,
        "seed": seed,
        "test_fraction": test_fraction,
        "split_method": "sha256(seed + ':' + parent_asin), all questions inherit product split",
        "source_sampling": source_reports,
        "sampled_products": len(products),
        "unique_products_by_split": {key: len(value) for key, value in by_product_split.items()},
        "candidate_questions": len(candidates),
        "candidate_questions_by_split": dict(sorted(by_split.items())),
        "candidate_questions_by_type": dict(sorted(counts.items())),
        "human_review_status": "all candidates pending; do not evaluate models or call the test set frozen",
    }
    return candidates, report


def write_candidates(records: list[dict[str, Any]], report: dict[str, Any], output: str | Path) -> None:
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    report_path = destination.with_suffix(".report.json")
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
