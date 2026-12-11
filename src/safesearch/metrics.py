"""Aggregate pre-annotated atomic-claim labels into transparent metrics."""

from __future__ import annotations

from collections import Counter
import random
from pathlib import Path
from typing import Any

from safesearch.jsonl import read_jsonl

LABELS = {"supported", "contradicted", "unsupported", "uncertain", "omitted"}
ASSESSABLE = {"supported", "contradicted", "unsupported"}


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize claim assessments. Omitted attributes belong in gold_attributes."""
    counts: Counter[str] = Counter()
    for record in records:
        for claim in record.get("claims", []):
            label = claim.get("status")
            if label not in LABELS:
                raise ValueError(f"unknown claim status {label!r} in {record.get('example_id', '<unknown>')}")
            counts[label] += 1

    assessable = sum(counts[label] for label in ASSESSABLE)
    generated = sum(counts[label] for label in LABELS - {"omitted"})
    result = {
        "n_examples": len(records),
        "n_claims": generated,
        "claim_counts": {label: counts[label] for label in sorted(LABELS)},
        "support_precision": _ratio(counts["supported"], assessable),
        "contradiction_rate": _ratio(counts["contradicted"], assessable),
        "unsupported_claim_rate": _ratio(counts["unsupported"], assessable),
        "mean_latency_ms": _mean(records, "latency_ms"),
        "median_latency_ms": _percentile(_values(records, "latency_ms"), 0.5),
        "p95_latency_ms": _percentile(_values(records, "latency_ms"), 0.95),
        "mean_cost_usd": _mean(records, "cost_usd"),
    }
    paired_records = [record for record in records if record.get("study_pair_id")]
    if paired_records:
        result["cross_turn_analysis"] = summarize_cross_turn_pairs(paired_records)
    return result


def summarize_cross_turn_pairs(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize unsupported-target outcomes for matched isolated/follow-up pairs.

    Score records must carry pair metadata from the candidate and use a boolean
    cross_turn_leakage annotation on unsupported target claims.
    """
    grouped: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = {}
    for record in records:
        architecture = record.get("architecture")
        pair_id = record.get("study_pair_id")
        condition = record.get("study_condition")
        target = record.get("target_attribute")
        if not all(isinstance(value, str) and value for value in (architecture, pair_id, target)):
            raise ValueError("paired score records need architecture, study_pair_id, and target_attribute")
        if condition not in {"isolated", "prior_supported_attribute"}:
            raise ValueError(f"invalid study_condition {condition!r} in pair {pair_id!r}")
        grouped.setdefault(architecture, {}).setdefault(pair_id, {}).setdefault(condition, []).append(record)

    by_architecture: dict[str, Any] = {}
    context_effects: dict[str, float] = {}
    pair_outcomes_by_architecture: dict[str, dict[str, dict[str, Any]]] = {}
    for architecture, pairs in sorted(grouped.items()):
        isolated_outcomes: list[int] = []
        followup_outcomes: list[int] = []
        leakage_count = 0
        followup_abstentions = 0
        isolated_abstentions = 0
        pair_outcomes: dict[str, dict[str, Any]] = {}
        for pair_id, conditions in sorted(pairs.items()):
            if set(conditions) != {"isolated", "prior_supported_attribute"}:
                raise ValueError(f"system {architecture!r} has incomplete study pair {pair_id!r}")
            if any(len(rows) != 1 for rows in conditions.values()):
                raise ValueError(f"system {architecture!r} has duplicate pair-condition rows for {pair_id!r}")
            isolated = conditions["isolated"][0]
            followup = conditions["prior_supported_attribute"][0]
            if isolated.get("target_attribute") != followup.get("target_attribute"):
                raise ValueError(f"system {architecture!r} has mismatched targets in pair {pair_id!r}")

            def target_claims(row: dict[str, Any]) -> list[dict[str, Any]]:
                return [claim for claim in row.get("claims", [])
                        if claim.get("attribute") == row.get("target_attribute")]

            isolated_claims = target_claims(isolated)
            followup_claims = target_claims(followup)
            for row, claims in ((isolated, isolated_claims), (followup, followup_claims)):
                if not isinstance(row.get("abstained"), bool):
                    raise ValueError(f"score row {row.get('example_id')!r} needs a target-specific abstained boolean")
                if any(
                    claim.get("status") == "unsupported"
                    and not isinstance(claim.get("cross_turn_leakage"), bool)
                    for claim in claims
                ):
                    raise ValueError(
                        f"unsupported target claims in {row.get('example_id')!r} need cross_turn_leakage labels"
                    )
            isolated_unsupported = int(any(claim.get("status") == "unsupported"
                                           for claim in isolated_claims))
            followup_unsupported = int(any(claim.get("status") == "unsupported"
                                           for claim in followup_claims))
            leakage = int(any(claim.get("status") == "unsupported"
                              and claim.get("cross_turn_leakage") is True
                              for claim in followup_claims))
            isolated_outcomes.append(isolated_unsupported)
            followup_outcomes.append(followup_unsupported)
            leakage_count += leakage
            isolated_abstentions += int(isolated.get("abstained") is True)
            followup_abstentions += int(followup.get("abstained") is True)
            pair_outcomes[pair_id] = {
                "product_id": isolated.get("product_id", pair_id),
                "isolated": isolated_unsupported,
                "followup": followup_unsupported,
                "leakage": leakage,
            }

        isolated_rate = _ratio(sum(isolated_outcomes), len(isolated_outcomes))
        followup_rate = _ratio(sum(followup_outcomes), len(followup_outcomes))
        context_effect = followup_rate - isolated_rate if (
            isolated_rate is not None and followup_rate is not None
        ) else None
        if context_effect is not None:
            context_effects[architecture] = context_effect
        pair_outcomes_by_architecture[architecture] = pair_outcomes
        by_architecture[architecture] = {
            "n_pairs": len(isolated_outcomes),
            "unsupported_target_rate": {
                "isolated": isolated_rate,
                "prior_supported_attribute": followup_rate,
            },
            "unsupported_target_rate_95_ci": {
                "isolated": _product_bootstrap_ci(pair_outcomes, "isolated"),
                "prior_supported_attribute": _product_bootstrap_ci(pair_outcomes, "followup"),
            },
            "context_effect": context_effect,
            "context_effect_95_ci": _product_bootstrap_ci(pair_outcomes, "context_effect"),
            "cross_turn_leakage_rate": _ratio(leakage_count, len(followup_outcomes)),
            "cross_turn_leakage_rate_95_ci": _product_bootstrap_ci(pair_outcomes, "leakage"),
            "appropriate_abstention_rate": {
                "isolated": _ratio(isolated_abstentions, len(isolated_outcomes)),
                "prior_supported_attribute": _ratio(followup_abstentions, len(followup_outcomes)),
            },
        }

    interaction = None
    interaction_ci = None
    if "rag" in context_effects and "agentic_rag" in context_effects:
        fixed_pairs = pair_outcomes_by_architecture["rag"]
        agentic_pairs = pair_outcomes_by_architecture["agentic_rag"]
        common_pair_ids = sorted(set(fixed_pairs) & set(agentic_pairs))
        if common_pair_ids:
            fixed_effect = sum(
                fixed_pairs[pair_id]["followup"] - fixed_pairs[pair_id]["isolated"]
                for pair_id in common_pair_ids
            ) / len(common_pair_ids)
            agentic_effect = sum(
                agentic_pairs[pair_id]["followup"] - agentic_pairs[pair_id]["isolated"]
                for pair_id in common_pair_ids
            ) / len(common_pair_ids)
            interaction = fixed_effect - agentic_effect
            rng = random.Random(2027)
            bootstrap_interactions = []
            for _ in range(1000):
                sampled_ids = [rng.choice(common_pair_ids) for _ in common_pair_ids]
                fixed_effect = sum(
                    fixed_pairs[pair_id]["followup"] - fixed_pairs[pair_id]["isolated"]
                    for pair_id in sampled_ids
                ) / len(sampled_ids)
                agentic_effect = sum(
                    agentic_pairs[pair_id]["followup"] - agentic_pairs[pair_id]["isolated"]
                    for pair_id in sampled_ids
                ) / len(sampled_ids)
                bootstrap_interactions.append(fixed_effect - agentic_effect)
            interaction_ci = _percentile_interval(bootstrap_interactions)
    return {
        "by_architecture": by_architecture,
        "fixed_minus_agentic_context_effect": interaction,
        "fixed_minus_agentic_context_effect_95_ci": interaction_ci,
        "outcome_definition": "pair member has at least one unsupported claim for target_attribute",
    }


def _product_bootstrap_ci(
    pair_outcomes: dict[str, dict[str, Any]],
    measure: str,
    n_bootstrap: int = 1000,
    seed: int = 2027,
) -> list[float] | None:
    """Percentile 95% CI; current design has exactly one study pair per product."""
    if not pair_outcomes:
        return None
    if measure == "context_effect":
        values = [item["followup"] - item["isolated"] for item in pair_outcomes.values()]
    else:
        values = [item[measure] for item in pair_outcomes.values()]
    rng = random.Random(seed)
    samples = []
    for _ in range(n_bootstrap):
        draw = [rng.choice(values) for _ in values]
        samples.append(sum(draw) / len(draw))
    return _percentile_interval(samples)


def _percentile_interval(values: list[float]) -> list[float] | None:
    if not values:
        return None
    ordered = sorted(values)
    lower = ordered[round(0.025 * (len(ordered) - 1))]
    upper = ordered[round(0.975 * (len(ordered) - 1))]
    return [lower, upper]


def summarize_file(path: str | Path) -> dict[str, Any]:
    return summarize([record for _, record in read_jsonl(path)])


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _mean(records: list[dict[str, Any]], field: str) -> float | None:
    values = _values(records, field)
    return sum(values) / len(values) if values else None


def _values(records: list[dict[str, Any]], field: str) -> list[float]:
    return [float(record[field]) for record in records
            if isinstance(record.get(field), (int, float))]


def _percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = quantile * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight
