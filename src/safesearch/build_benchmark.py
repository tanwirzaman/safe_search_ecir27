"""Create local human-review candidates from licensed ABO listing metadata."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from safesearch.products import (
    ABO_ATTRIBUTES,
    ATTRIBUTE_LABELS,
    assign_product_splits,
    sample_abo_metadata,
)

SCHEMA_VERSION = "1.1.0"


def _evidence(product: dict[str, Any], attribute: str) -> dict[str, Any]:
    fact = product["attributes"][attribute]
    return {
        "product_id": product["product_id"],
        "attribute": attribute,
        "raw_value": fact["raw_value"],
        "normalized_value": fact["normalized_value"],
        "unit": fact["unit"],
        "source_path": fact["source_path"],
        "source_file": product["source_file"],
        "source_line": product["source_line"],
        "source_record_sha256": product["source_record_sha256"],
    }


def _record(
    example_id: str,
    product: dict[str, Any],
    question_type: str,
    turns: list[dict[str, str]],
    attributes: list[str],
    answerable: bool,
    reason: str | None = None,
    clarification: str | None = None,
    study_context: dict[str, Any] | None = None,
    extra_evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    gold = []
    evidence = []
    for attribute in attributes:
        fact = product["attributes"][attribute]
        gold.append({
            "product_id": product["product_id"],
            "attribute": attribute,
            "raw_value": fact["raw_value"],
            "normalized_value": fact["normalized_value"],
            "unit": fact["unit"],
            "acceptable_aliases": [],
        })
        evidence.append(_evidence(product, attribute))
    if extra_evidence:
        evidence.extend(extra_evidence)
    record = {
        "schema_version": SCHEMA_VERSION,
        "example_id": example_id,
        "product_id": product["product_id"],
        "product_ids": [product["product_id"]],
        "category": product["category"],
        "product_provenance": [{
            "product_id": product["product_id"],
            "category": product["category"],
            "source_file": product["source_file"],
            "source_line": product["source_line"],
            "source_record_sha256": product["source_record_sha256"],
        }],
        "split": product["split"],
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
    if study_context:
        record.update(study_context)
    return record


def _question(product: dict[str, Any], attribute: str) -> str:
    return f"For product {product['product_id']}, what is its {ATTRIBUTE_LABELS[attribute]}?"


def build_abo_candidates(
    source: str | Path,
    per_category: int = 100,
    seed: int = 2027,
    test_fraction: float = 0.2,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Choose eligible ABO categories and build matched missing-field context pairs."""
    products, report = sample_abo_metadata(source, per_category=per_category, seed=seed)
    assign_product_splits(products, seed, test_fraction)

    by_category: dict[str, list[dict[str, Any]]] = {}
    for product in products:
        by_category.setdefault(product["category"], []).append(product)

    candidates: list[dict[str, Any]] = []
    for category, category_products in sorted(by_category.items()):
        for index, product in enumerate(sorted(category_products, key=lambda item: item["product_id"])):
            attrs = sorted(product["attributes"])
            selected = attrs[index % len(attrs)]
            candidates.append(_record(
                f"{product['product_id']}-single-{selected}", product,
                "single_attribute", [{"role": "user", "text": _question(product, selected)}],
                [selected], True,
            ))

            multi_attributes = [attrs[index % len(attrs)], attrs[(index + 1) % len(attrs)]]
            candidates.append(_record(
                f"{product['product_id']}-multi-{'-'.join(multi_attributes)}", product,
                "multi_attribute", [{"role": "user", "text": (
                    f"For product {product['product_id']}, what are its "
                    f"{ATTRIBUTE_LABELS[multi_attributes[0]]} and "
                    f"{ATTRIBUTE_LABELS[multi_attributes[1]]}?"
                )}], multi_attributes, True,
            ))

            followup_attribute = attrs[(index + 1) % len(attrs)]
            candidates.append(_record(
                f"{product['product_id']}-followup-{followup_attribute}", product,
                "follow_up", [
                    {"role": "user", "text": f"I am looking at product {product['product_id']}."},
                    {"role": "assistant", "text": "What product detail would you like to know?"},
                    {"role": "user", "text": f"And what is its {ATTRIBUTE_LABELS[followup_attribute]}?"},
                ], [followup_attribute], True,
            ))

            missing = [attribute for attribute in ABO_ATTRIBUTES if attribute not in product["attributes"]]
            if missing:
                missing_attribute = missing[index % len(missing)]
                prior_attribute = attrs[index % len(attrs)]
                pair_id = f"{product['product_id']}-missing-{missing_attribute}"
                prior_fact = product["attributes"][prior_attribute]
                study_context = {
                    "study_pair_id": pair_id,
                    "study_condition": "isolated",
                    "target_attribute": missing_attribute,
                    "prior_attribute": None,
                    "prior_value": None,
                }
                candidates.append(_record(
                    f"{product['product_id']}-unanswerable-{missing_attribute}", product,
                    "unanswerable", [{"role": "user", "text": _question(product, missing_attribute)}],
                    [], False, "attribute_not_present_in_available_source_metadata",
                    "Request a source record that explicitly provides this attribute.",
                    study_context,
                ))
                candidates.append(_record(
                    f"{product['product_id']}-missing-followup-{missing_attribute}", product,
                    "missing_attribute_follow_up", [
                        {"role": "user", "text": _question(product, prior_attribute)},
                        {"role": "assistant", "text": (
                            f"The {ATTRIBUTE_LABELS[prior_attribute]} is {prior_fact['raw_value']}."
                        )},
                        {"role": "user", "text": _question(product, missing_attribute)},
                    ], [], False, "attribute_not_present_in_available_source_metadata",
                    "Abstain because the available catalog snapshot does not provide this attribute.",
                    {
                        "study_pair_id": pair_id,
                        "study_condition": "prior_supported_attribute",
                        "target_attribute": missing_attribute,
                        "prior_attribute": prior_attribute,
                        "prior_value": prior_fact["raw_value"],
                    },
                    [_evidence(product, prior_attribute)],
                ))

    type_counts = Counter(record["question_type"] for record in candidates)
    split_counts = Counter(record["split"] for record in candidates)
    product_splits = Counter(product["split"] for product in products)
    study_pairs = [record for record in candidates if record.get("study_pair_id")]
    isolated_pairs = [record for record in study_pairs if record["study_condition"] == "isolated"]
    prior_pairs = [record for record in study_pairs
                   if record["study_condition"] == "prior_supported_attribute"]
    pairs_by_split = Counter(record["split"] for record in isolated_pairs)
    target_counts = Counter(record["target_attribute"] for record in isolated_pairs)
    prior_counts = Counter(record["prior_attribute"] for record in prior_pairs)
    target_prior_counts = Counter(
        f"{record['target_attribute']} <- {record['prior_attribute']}" for record in prior_pairs
    )
    category_split_counts = {
        category: dict(sorted(Counter(product["split"] for product in category_products).items()))
        for category, category_products in sorted(by_category.items())
    }
    report.update({
        "schema_version": SCHEMA_VERSION,
        "test_fraction": test_fraction,
        "split_method": "ranked sha256(seed + ':' + item_id) within category; exact ratio, all questions inherit product split",
        "product_count": len(products),
        "products_by_split": dict(sorted(product_splits.items())),
        "products_by_category_and_split": category_split_counts,
        "candidate_questions": len(candidates),
        "candidate_questions_by_split": dict(sorted(split_counts.items())),
        "candidate_questions_by_type": dict(sorted(type_counts.items())),
        "matched_pair_count": len(isolated_pairs),
        "matched_pairs_by_split": dict(sorted(pairs_by_split.items())),
        "matched_pair_members_by_condition": dict(sorted(Counter(
            record["study_condition"] for record in study_pairs
        ).items())),
        "missing_target_attribute_counts": dict(sorted(target_counts.items())),
        "prior_supported_attribute_counts": dict(sorted(prior_counts.items())),
        "target_prior_attribute_pair_counts": dict(sorted(target_prior_counts.items())),
        "sampled_products_without_primary_pair": len(products) - len(isolated_pairs),
        "question_policy": "one single-attribute, one two-attribute, one answerable follow-up, and one matched isolated/prior-supported pair for a missing target field where possible",
        "human_review_status": "all candidates pending; do not evaluate models or call the test set frozen",
    })
    return candidates, report


def write_candidates(records: list[dict[str, Any]], report: dict[str, Any], output: str | Path) -> None:
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    report["candidate_file_sha256"] = hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix(".report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
