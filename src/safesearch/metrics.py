"""Aggregate pre-annotated atomic-claim labels into transparent metrics."""

from __future__ import annotations

from collections import Counter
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
    return {
        "n_examples": len(records),
        "n_claims": generated,
        "claim_counts": {label: counts[label] for label in sorted(LABELS)},
        "support_precision": _ratio(counts["supported"], assessable),
        "contradiction_rate": _ratio(counts["contradicted"], assessable),
        "unsupported_claim_rate": _ratio(counts["unsupported"], assessable),
        "mean_latency_ms": _mean(records, "latency_ms"),
        "mean_cost_usd": _mean(records, "cost_usd"),
    }


def summarize_file(path: str | Path) -> dict[str, Any]:
    return summarize([record for _, record in read_jsonl(path)])


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _mean(records: list[dict[str, Any]], field: str) -> float | None:
    values = [record[field] for record in records if isinstance(record.get(field), (int, float))]
    return sum(values) / len(values) if values else None
