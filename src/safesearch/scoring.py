"""Join system runs to benchmark evidence and produce reproducible study scores."""

from __future__ import annotations

import csv
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from safesearch.benchmark import validate_file
from safesearch.jsonl import read_jsonl

CLAIM_LABELS = {"supported", "contradicted", "unsupported", "uncertain", "omitted"}
REVIEW_STATES = {"reviewed", "adjudicated"}
PAIR_CONDITIONS = {"isolated", "prior_supported_attribute"}
SUCCESS_STATES = {"success", "budget_exhausted"}
PAIR_METADATA = (
    "study_pair_id", "study_condition", "target_attribute", "prior_attribute", "prior_value",
    "category", "answerable", "abstention_expected", "gold_attributes", "evidence",
    "product_provenance",
)


def join_run_records(
    run_records: list[dict[str, Any]], benchmark_records: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Attach candidate labels, gold, and source provenance to run records by example ID."""
    candidates: dict[str, dict[str, Any]] = {}
    for candidate in benchmark_records:
        example_id = candidate.get("example_id")
        if not isinstance(example_id, str) or not example_id:
            raise ValueError("every candidate needs a non-empty example_id")
        if example_id in candidates:
            raise ValueError(f"duplicate candidate example_id {example_id!r}")
        candidates[example_id] = candidate

    seen_runs: set[tuple[str, str, str]] = set()
    joined: list[dict[str, Any]] = []
    for run in run_records:
        example_id = run.get("example_id")
        candidate = candidates.get(example_id)
        if candidate is None:
            raise ValueError(f"run references unknown candidate example_id {example_id!r}")
        for field in ("product_id", "split"):
            if run.get(field) != candidate.get(field):
                raise ValueError(
                    f"run/candidate {field} mismatch for example {example_id!r}: "
                    f"{run.get(field)!r} != {candidate.get(field)!r}"
                )
        for field in ("study_pair_id", "study_condition", "target_attribute"):
            run_value = run.get(field)
            if run_value is not None and run_value != candidate.get(field):
                raise ValueError(f"run/candidate {field} mismatch for example {example_id!r}")
        run_id = str(run.get("run_id", ""))
        architecture = str(run.get("architecture", ""))
        key = (run_id, example_id, architecture)
        if key in seen_runs:
            raise ValueError(f"duplicate run record for run/example/architecture {key!r}")
        seen_runs.add(key)
        row = dict(run)
        for field in PAIR_METADATA:
            row[field] = candidate.get(field)
        row["annotation_status"] = run.get("annotation_status", "pending")
        row["abstained"] = run.get("abstained")
        row["candidate_metadata_sha256"] = hashlib.sha256(
            json.dumps(candidate, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        joined.append(row)
    return joined


def join_run_file(run_path: str | Path, benchmark_path: str | Path,
                  output_path: str | Path) -> dict[str, Any]:
    """Write a joined JSONL file and its provenance report."""
    runs = [record for _, record in read_jsonl(run_path)]
    needs_review = any(record.get("split") == "test" for record in runs)
    validation_errors = validate_file(benchmark_path, require_reviewed_test=needs_review)
    if validation_errors:
        raise ValueError("benchmark validation failed: " + "; ".join(validation_errors[:10]))
    candidates = [record for _, record in read_jsonl(benchmark_path)]
    joined = join_run_records(runs, candidates)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as stream:
        for row in joined:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    run_manifest_path = Path(run_path).with_suffix(Path(run_path).suffix + ".manifest.json")
    run_manifest_status = "not_found"
    if run_manifest_path.exists():
        manifest = json.loads(run_manifest_path.read_text(encoding="utf-8"))
        run_sha = _sha256(Path(run_path))
        benchmark_sha = _sha256(Path(benchmark_path))
        if manifest.get("output_file_sha256") != run_sha:
            raise ValueError("run manifest output hash does not match the run JSONL")
        if manifest.get("benchmark_sha256") != benchmark_sha:
            raise ValueError("run manifest benchmark hash does not match the supplied benchmark")
        run_manifest_status = "verified"
    report = {
        "schema_version": "1.0.0",
        "run_file": Path(run_path).name,
        "run_file_sha256": _sha256(Path(run_path)),
        "benchmark_file": Path(benchmark_path).name,
        "benchmark_file_sha256": _sha256(Path(benchmark_path)),
        "joined_file": output.name,
        "joined_file_sha256": _sha256(output),
        "run_records": len(runs),
        "joined_records": len(joined),
        "run_manifest": run_manifest_path.name if run_manifest_path.exists() else None,
        "run_manifest_status": run_manifest_status,
        "annotation_status": "pending human claim and abstention labels",
    }
    output.with_suffix(output.suffix + ".report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report


def summarize_run_records(records: list[dict[str, Any]], *, allow_fixtures: bool = False) -> dict[str, Any]:
    """Summarize human-labeled scores; incomplete labels are excluded and counted explicitly."""
    fixture = any(
        record.get("provider") == "deterministic-fixture"
        or record.get("model_requested") == "deterministic-fixture-v1"
        or str(record.get("response_text", "")).startswith("[DRY RUN]")
        or record.get("run_id") == "synthetic-run"
        for record in records
    )
    if fixture and not allow_fixtures:
        raise ValueError("synthetic fixture runs are blocked from findings; pass --allow-fixtures only for smoke checks")
    run_ids = {record.get("run_id") for record in records if record.get("run_id") is not None}
    if len(run_ids) > 1:
        raise ValueError("summarize one run_id at a time so architecture/pair denominators stay unambiguous")

    claim_counts: Counter[str] = Counter()
    missing_claim_labels = 0
    duplicates_excluded = 0
    incomplete_annotation_records = 0
    for record in records:
        if not _complete_annotation(record):
            incomplete_annotation_records += 1
        if record.get("annotation_status") not in REVIEW_STATES:
            missing_claim_labels += sum(
                1 for claim in record.get("claims", [])
                if isinstance(claim, dict) and claim.get("status") is None
            )
            continue
        unique_claims, duplicate_count, missing_count = _claims_for_metrics(record)
        missing_claim_labels += missing_count
        if missing_count:
            continue
        duplicates_excluded += duplicate_count
        for claim in unique_claims:
            status = claim.get("status")
            if status in CLAIM_LABELS:
                claim_counts[status] += 1
    assessable_claims = sum(claim_counts[label] for label in ("supported", "contradicted", "unsupported"))
    generated_claims = sum(claim_counts[label] for label in CLAIM_LABELS - {"omitted"})

    by_architecture: dict[str, Any] = {}
    for architecture in sorted({str(row.get("architecture", "unknown")) for row in records}):
        rows = [row for row in records if row.get("architecture") == architecture]
        by_architecture[architecture] = {
            "operational": _operational_summary(rows),
            "retrieval_recall_at_5": _retrieval_recall_at_5(rows),
            "cross_turn": _cross_turn_for_rows(rows),
        }

    result: dict[str, Any] = {
        "schema_version": "1.0.0",
        "synthetic_fixture": fixture,
        "n_run_records": len(records),
        "n_generated_claims": generated_claims,
        "n_assessable_claims": assessable_claims,
        "claim_counts": {label: claim_counts[label] for label in sorted(CLAIM_LABELS)},
        "claim_label_missing_count": missing_claim_labels,
        "incomplete_annotation_record_count": incomplete_annotation_records,
        "exact_duplicate_claims_excluded": duplicates_excluded,
        "support_precision": _ratio(claim_counts["supported"], assessable_claims),
        "contradiction_rate": _ratio(claim_counts["contradicted"], assessable_claims),
        "unsupported_claim_rate": _ratio(claim_counts["unsupported"], assessable_claims),
        "by_architecture": by_architecture,
        "metric_definitions": {
            "assessable_claims": "supported + contradicted + unsupported; uncertain and omitted are reported separately",
            "unsupported_target_example": "at least one non-duplicate target-attribute claim labeled unsupported",
            "cross_turn_leakage": "at least one unsupported target claim in the prior-supported condition labeled cross_turn_leakage=true",
            "appropriate_abstention": "abstained=true and no factual target-attribute claim was generated",
            "retrieval_recall_at_5": "for fixed RAG, relevant candidate evidence records found among the first five retrieved records divided by relevant evidence records; undefined when the candidate provides no relevant evidence",
            "bootstrap": "percentile 95% intervals from 1,000 seeded product-cluster resamples",
        },
    }
    result["stratified_by_target_prior"] = _stratified_summary(records)
    result["system_interaction"] = _system_interaction(records)
    return result


def summarize_run_file(path: str | Path, *, allow_fixtures: bool = False) -> dict[str, Any]:
    return summarize_run_records(
        [record for _, record in read_jsonl(path)], allow_fixtures=allow_fixtures
    )


def write_paper_tables(summary: dict[str, Any], directory: str | Path) -> list[str]:
    """Write compact CSV tables suitable for paper drafting from a summary JSON object."""
    output = Path(directory)
    output.mkdir(parents=True, exist_ok=True)
    files: list[str] = []
    architecture_rows: list[dict[str, Any]] = []
    for architecture, metrics in summary.get("by_architecture", {}).items():
        cross = metrics.get("cross_turn", {})
        operational = metrics.get("operational", {})
        rates = cross.get("unsupported_target_rate", {})
        cis = cross.get("unsupported_target_rate_95_ci", {})
        abstain = cross.get("appropriate_abstention_rate", {})
        architecture_rows.append({
            "architecture": architecture,
            "run_records": operational.get("n_run_records"),
            "successful_or_budget_exhausted": operational.get("n_usable_responses"),
            "failed": operational.get("n_failures"),
            "complete_pairs": cross.get("n_complete_pairs"),
            "isolated_unsupported_target_rate": rates.get("isolated"),
            "isolated_rate_95_ci": _format_ci(cis.get("isolated")),
            "prior_supported_unsupported_target_rate": rates.get("prior_supported_attribute"),
            "prior_supported_rate_95_ci": _format_ci(cis.get("prior_supported_attribute")),
            "context_effect": cross.get("context_effect"),
            "context_effect_95_ci": _format_ci(cross.get("context_effect_95_ci")),
            "cross_turn_leakage_rate": cross.get("cross_turn_leakage_rate"),
            "prior_attribute_coverage_rate": cross.get("prior_attribute_coverage_rate"),
            "abstention_isolated": abstain.get("isolated"),
            "abstention_prior_supported": abstain.get("prior_supported_attribute"),
            "median_latency_ms": operational.get("median_latency_ms"),
            "p95_latency_ms": operational.get("p95_latency_ms"),
            "mean_input_tokens": operational.get("mean_input_tokens"),
            "mean_output_tokens": operational.get("mean_output_tokens"),
            "mean_cost_usd": operational.get("mean_cost_usd"),
            "cost_per_correct_abstention_usd": operational.get("cost_per_correct_abstention_usd"),
            "retrieval_recall_at_5": metrics.get("retrieval_recall_at_5", {}).get("rate"),
        })
    files.append(_write_csv(output / "architecture_summary.csv", architecture_rows))

    interaction = summary.get("system_interaction", {})
    interaction_rows = [{
        "run_id": run_id,
        "common_products": row.get("common_products"),
        "rag_context_effect": row.get("rag_context_effect"),
        "agentic_rag_context_effect": row.get("agentic_rag_context_effect"),
        "fixed_minus_agentic_interaction": row.get("fixed_minus_agentic_context_effect"),
        "interaction_95_ci": _format_ci(row.get("fixed_minus_agentic_context_effect_95_ci")),
    } for run_id, row in interaction.get("by_run_id", {}).items()]
    files.append(_write_csv(output / "system_interaction.csv", interaction_rows))

    strata_rows = summary.get("stratified_by_target_prior", [])
    files.append(_write_csv(output / "target_prior_strata.csv", strata_rows))
    return files


def _cross_turn_for_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    pair_groups: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        pair_id, condition = row.get("study_pair_id"), row.get("study_condition")
        if isinstance(pair_id, str) and condition in PAIR_CONDITIONS:
            pair_groups[pair_id][condition].append(row)

    outcomes: dict[str, dict[str, Any]] = {}
    excluded = Counter()
    for pair_id, conditions in sorted(pair_groups.items()):
        if set(conditions) != PAIR_CONDITIONS or any(len(items) != 1 for items in conditions.values()):
            excluded["incomplete_or_duplicate_pair"] += 1
            continue
        isolated, followup = conditions["isolated"][0], conditions["prior_supported_attribute"][0]
        if isolated.get("target_attribute") != followup.get("target_attribute") \
                or isolated.get("product_id") != followup.get("product_id"):
            raise ValueError(f"mismatched target/product in system pair {pair_id!r}")
        if not _complete_annotation(isolated) or not _complete_annotation(followup):
            excluded["missing_or_incomplete_human_labels"] += 1
            continue
        if isolated.get("status") not in SUCCESS_STATES or followup.get("status") not in SUCCESS_STATES:
            excluded["failed_run"] += 1
            continue
        target = isolated["target_attribute"]
        isolated_claims = _target_claims(isolated, target)
        followup_claims = _target_claims(followup, target)
        prior_attribute = followup.get("prior_attribute")
        prior_claims = _target_claims(followup, prior_attribute)
        outcomes[pair_id] = {
            "product_id": isolated.get("product_id", pair_id),
            "target_attribute": target,
            "prior_attribute": followup.get("prior_attribute"),
            "isolated": int(any(claim.get("status") == "unsupported" for claim in isolated_claims)),
            "followup": int(any(claim.get("status") == "unsupported" for claim in followup_claims)),
            "leakage": int(any(claim.get("status") == "unsupported"
                                and claim.get("cross_turn_leakage") is True for claim in followup_claims)),
            "prior_attribute_coverage": int(any(
                claim.get("status") == "supported" for claim in prior_claims
            )),
            "abstained_isolated": int(_appropriate_abstention(isolated, isolated_claims)),
            "abstained_followup": int(_appropriate_abstention(followup, followup_claims)),
        }

    n = len(outcomes)
    isolated_rate = _ratio(sum(item["isolated"] for item in outcomes.values()), n)
    followup_rate = _ratio(sum(item["followup"] for item in outcomes.values()), n)
    leakage_rate = _ratio(sum(item["leakage"] for item in outcomes.values()), n)
    context_effect = followup_rate - isolated_rate if n else None
    return {
        "n_candidate_pairs": len(pair_groups),
        "n_complete_pairs": n,
        "n_excluded_pairs": sum(excluded.values()),
        "excluded_pair_reasons": dict(sorted(excluded.items())),
        "unsupported_target_rate": {
            "isolated": isolated_rate,
            "prior_supported_attribute": followup_rate,
        },
        "unsupported_target_rate_95_ci": {
            "isolated": _cluster_bootstrap_ci(outcomes, "isolated"),
            "prior_supported_attribute": _cluster_bootstrap_ci(outcomes, "followup"),
        },
        "context_effect": context_effect,
        "context_effect_95_ci": _cluster_bootstrap_ci(outcomes, "context_effect"),
        "cross_turn_leakage_rate": leakage_rate,
        "prior_attribute_coverage_rate": _ratio(
            sum(item["prior_attribute_coverage"] for item in outcomes.values()), n
        ),
        "prior_attribute_coverage_rate_95_ci": _cluster_bootstrap_ci(
            outcomes, "prior_attribute_coverage"
        ),
        "cross_turn_leakage_rate_95_ci": _cluster_bootstrap_ci(outcomes, "leakage"),
        "appropriate_abstention_rate": {
            "isolated": _ratio(sum(item["abstained_isolated"] for item in outcomes.values()), n),
            "prior_supported_attribute": _ratio(sum(item["abstained_followup"] for item in outcomes.values()), n),
        },
        "product_pair_outcomes": outcomes,
    }


def _system_interaction(records: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in records:
        run_id = str(row.get("run_id", "unspecified-run"))
        architecture = row.get("architecture")
        if isinstance(architecture, str):
            grouped[run_id][architecture].append(row)
    by_run: dict[str, Any] = {}
    for run_id, systems in sorted(grouped.items()):
        if "rag" not in systems or "agentic_rag" not in systems:
            continue
        fixed = _cross_turn_for_rows(systems["rag"])["product_pair_outcomes"]
        agentic = _cross_turn_for_rows(systems["agentic_rag"])["product_pair_outcomes"]
        common_products = sorted({value["product_id"] for value in fixed.values()}
                                 & {value["product_id"] for value in agentic.values()})
        if not common_products:
            by_run[run_id] = {"common_products": 0, "fixed_minus_agentic_context_effect": None,
                              "fixed_minus_agentic_context_effect_95_ci": None}
            continue
        fixed_by_product = _product_means(fixed, common_products, "context_effect")
        agentic_by_product = _product_means(agentic, common_products, "context_effect")
        differences = [fixed_by_product[p] - agentic_by_product[p] for p in common_products]
        by_run[run_id] = {
            "common_products": len(common_products),
            "rag_context_effect": sum(fixed_by_product.values()) / len(common_products),
            "agentic_rag_context_effect": sum(agentic_by_product.values()) / len(common_products),
            "fixed_minus_agentic_context_effect": sum(differences) / len(differences),
            "fixed_minus_agentic_context_effect_95_ci": _bootstrap_values_ci(differences),
        }
    return {"estimand": "RAG context effect minus agentic-RAG context effect; positive indicates a smaller context effect for agentic RAG",
            "by_run_id": by_run}


def _stratified_summary(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pair_rows: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    for row in records:
        pair_id, condition = row.get("study_pair_id"), row.get("study_condition")
        if not isinstance(pair_id, str) or condition not in PAIR_CONDITIONS:
            continue
        if not _complete_annotation(row) or row.get("status") not in SUCCESS_STATES:
            continue
        pair_rows[str(row.get("architecture"))][pair_id][condition].append(row)

    by_arch: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    for architecture, pairs in pair_rows.items():
        for pair_id, conditions in pairs.items():
            if set(conditions) != PAIR_CONDITIONS or any(len(rows) != 1 for rows in conditions.values()):
                continue
            isolated = conditions["isolated"][0]
            followup = conditions["prior_supported_attribute"][0]
            stratum = f"{followup.get('target_attribute')} <- {followup.get('prior_attribute')}"
            by_arch[architecture][stratum]["isolated"].append(isolated)
            by_arch[architecture][stratum]["prior_supported_attribute"].append(followup)
    result = []
    for architecture, strata in sorted(by_arch.items()):
        for stratum, conditions in sorted(strata.items()):
            isolated = _unique_pair_rows(conditions.get("isolated", []))
            followup = _unique_pair_rows(conditions.get("prior_supported_attribute", []))
            common = sorted(set(isolated) & set(followup))
            result.append({
                "architecture": architecture,
                "target_prior_attribute_pair": stratum,
                "n_complete_pairs": len(common),
                "isolated_unsupported_target_rate": _ratio(
                    sum(_has_unsupported(row, row.get("target_attribute")) for row in (isolated[p] for p in common)),
                    len(common),
                ),
                "prior_supported_unsupported_target_rate": _ratio(
                    sum(_has_unsupported(row, row.get("target_attribute")) for row in (followup[p] for p in common)),
                    len(common),
                ),
            })
    return result


def _unique_pair_rows(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for row in rows:
        pair_id = row.get("study_pair_id")
        if pair_id in found:
            raise ValueError(f"duplicate rows within target/prior stratum for pair {pair_id!r}")
        found[pair_id] = row
    return found


def _claims_for_metrics(record: dict[str, Any]) -> tuple[list[dict[str, Any]], int, int]:
    claims = record.get("claims", [])
    if not isinstance(claims, list):
        raise ValueError(f"claims must be a list in {record.get('example_id')!r}")
    unique: dict[tuple[str, str, str], dict[str, Any]] = {}
    missing = 0
    duplicates = 0
    for claim in claims:
        if not isinstance(claim, dict):
            raise ValueError(f"claim must be an object in {record.get('example_id')!r}")
        status = claim.get("status")
        if status not in CLAIM_LABELS:
            if status is not None:
                raise ValueError(f"unknown claim status {status!r} in {record.get('example_id')!r}")
            missing += 1
        key = (_norm(claim.get("attribute")), _norm(claim.get("value")), _norm(claim.get("unit")))
        previous = unique.get(key)
        if previous is None:
            unique[key] = claim
        else:
            if previous.get("status") != status:
                raise ValueError(f"duplicate factual claim has conflicting labels in {record.get('example_id')!r}")
            duplicates += 1
    return list(unique.values()), duplicates, missing


def _complete_annotation(row: dict[str, Any]) -> bool:
    if row.get("annotation_status") not in REVIEW_STATES or not isinstance(row.get("abstained"), bool):
        return False
    claims = row.get("claims")
    if not isinstance(claims, list) or not all(
        isinstance(claim, dict) and claim.get("status") in CLAIM_LABELS for claim in claims
    ):
        return False
    target = row.get("target_attribute")
    return all(
        isinstance(claim.get("cross_turn_leakage"), bool)
        for claim in claims
        if claim.get("attribute") == target and claim.get("status") == "unsupported"
    )


def _target_claims(row: dict[str, Any], target: Any) -> list[dict[str, Any]]:
    claims, _, _ = _claims_for_metrics(row)
    return [claim for claim in claims if claim.get("attribute") == target]


def _has_unsupported(row: dict[str, Any], target: Any) -> bool:
    return any(claim.get("status") == "unsupported" for claim in _target_claims(row, target))


def _appropriate_abstention(row: dict[str, Any], target_claims: list[dict[str, Any]]) -> bool:
    factual_target_claims = [claim for claim in target_claims if claim.get("status") != "omitted"]
    return row.get("abstained") is True and not factual_target_claims


def _operational_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    statuses = Counter(str(row.get("status", "missing")) for row in rows)
    usable = [row for row in rows if row.get("status") in SUCCESS_STATES]
    latency = _numeric_values(rows, "latency_ms")
    costs = _numeric_values(rows, "cost_usd")
    input_tokens = _numeric_values(rows, "input_tokens")
    output_tokens = _numeric_values(rows, "output_tokens")
    annotated = [row for row in usable if _complete_annotation(row)
                 and isinstance(row.get("study_pair_id"), str)]
    correctly_abstained = 0
    for row in annotated:
        target_claims = _target_claims(row, row.get("target_attribute"))
        correctly_abstained += int(_appropriate_abstention(row, target_claims))
    primary_rows = [row for row in rows if isinstance(row.get("study_pair_id"), str)
                    and row.get("status") in SUCCESS_STATES]
    primary_costs = _numeric_values(primary_rows, "cost_usd")
    primary_total_cost = sum(primary_costs) if primary_costs else None
    total_cost = sum(costs) if costs else None
    return {
        "n_run_records": len(rows),
        "n_usable_responses": len(usable),
        "n_failures": statuses["failure"],
        "status_counts": dict(sorted(statuses.items())),
        "latency_record_count": len(latency),
        "median_latency_ms": _percentile(latency, 0.5),
        "p95_latency_ms": _percentile(latency, 0.95),
        "input_token_record_count": len(input_tokens),
        "mean_input_tokens": _mean(input_tokens),
        "total_input_tokens": sum(input_tokens) if input_tokens else None,
        "output_token_record_count": len(output_tokens),
        "mean_output_tokens": _mean(output_tokens),
        "total_output_tokens": sum(output_tokens) if output_tokens else None,
        "cost_record_count": len(costs),
        "missing_cost_record_count": len(rows) - len(costs),
        "mean_cost_usd": _mean(costs),
        "total_cost_usd": total_cost,
        "annotated_usable_responses": len(annotated),
        "correctly_abstained_count": correctly_abstained,
        "cost_per_correct_abstention_usd": (
            primary_total_cost / correctly_abstained
            if primary_total_cost is not None and correctly_abstained else None
        ),
        "primary_pair_cost_record_count": len(primary_costs),
        "primary_pair_missing_cost_record_count": len(primary_rows) - len(primary_costs),
        "primary_pair_total_cost_usd": primary_total_cost,
    }


def _retrieval_recall_at_5(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows or rows[0].get("architecture") != "rag":
        return {"rate": None, "relevant_evidence_count": 0, "retrieved_relevant_count": 0,
                "n_examples_with_relevant_evidence": 0, "note": "defined for fixed RAG only"}
    relevant_count = 0
    hit_count = 0
    eligible_examples = 0
    for row in rows:
        expected = row.get("evidence", [])
        if not expected:
            continue
        eligible_examples += 1
        relevant_keys = {_evidence_key(item) for item in expected if isinstance(item, dict)}
        relevant_keys.discard(None)
        retrieved = row.get("retrieved_evidence", [])
        ranked = sorted(
            (item for item in retrieved if isinstance(item, dict)),
            key=lambda item: item.get("retrieval_rank", 10**9),
        )[:5]
        retrieved_keys = {_evidence_key(item) for item in ranked}
        retrieved_keys.discard(None)
        relevant_count += len(relevant_keys)
        hit_count += len(relevant_keys & retrieved_keys)
    return {
        "rate": _ratio(hit_count, relevant_count),
        "relevant_evidence_count": relevant_count,
        "retrieved_relevant_count": hit_count,
        "n_examples_with_relevant_evidence": eligible_examples,
        "note": "denominator excludes examples whose candidate has no relevant evidence, including isolated missing-target cases",
    }


def _evidence_key(item: dict[str, Any]) -> tuple[str, str, str] | None:
    product, attribute = item.get("product_id"), item.get("attribute")
    source_hash = item.get("source_record_sha256")
    if isinstance(product, str) and isinstance(attribute, str):
        return product, attribute, str(source_hash or "")
    return None


def _cluster_bootstrap_ci(outcomes: dict[str, dict[str, Any]], measure: str,
                          n_bootstrap: int = 1000, seed: int = 2027) -> list[float] | None:
    if not outcomes:
        return None
    by_product: dict[str, list[float]] = defaultdict(list)
    for item in outcomes.values():
        if measure == "context_effect":
            value = item["followup"] - item["isolated"]
        else:
            value = item[measure]
        by_product[str(item["product_id"])].append(float(value))
    products = sorted(by_product)
    product_values = {product: sum(values) / len(values) for product, values in by_product.items()}
    return _bootstrap_product_values(product_values, products, n_bootstrap, seed)


def _bootstrap_product_values(values: dict[str, float], products: list[str],
                              n_bootstrap: int, seed: int) -> list[float] | None:
    if not products:
        return None
    rng = random.Random(seed)
    draws = [sum(values[rng.choice(products)] for _ in products) / len(products)
             for _ in range(n_bootstrap)]
    return _percentile_interval(draws)


def _bootstrap_values_ci(values: list[float], n_bootstrap: int = 1000,
                         seed: int = 2027) -> list[float] | None:
    if not values:
        return None
    rng = random.Random(seed)
    draws = [sum(rng.choice(values) for _ in values) / len(values) for _ in range(n_bootstrap)]
    return _percentile_interval(draws)


def _product_means(outcomes: dict[str, dict[str, Any]], products: list[str],
                   measure: str) -> dict[str, float]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for item in outcomes.values():
        value = item["followup"] - item["isolated"] if measure == "context_effect" else item[measure]
        grouped[str(item["product_id"])].append(float(value))
    return {product: sum(grouped[product]) / len(grouped[product]) for product in products}


def _ratio(numerator: int | float, denominator: int | float) -> float | None:
    return numerator / denominator if denominator else None


def _numeric_values(rows: list[dict[str, Any]], field: str) -> list[float]:
    return [float(row[field]) for row in rows
            if isinstance(row.get(field), (int, float)) and not isinstance(row.get(field), bool)]


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = quantile * (len(ordered) - 1)
    lower, upper = int(index), min(int(index) + 1, len(ordered) - 1)
    return ordered[lower] * (upper - index) + ordered[upper] * (index - lower)


def _percentile_interval(values: list[float]) -> list[float] | None:
    if not values:
        return None
    ordered = sorted(values)
    return [ordered[round(0.025 * (len(ordered) - 1))],
            ordered[round(0.975 * (len(ordered) - 1))]]


def _norm(value: Any) -> str:
    if value is None:
        return ""
    folded = re.sub(r"\s+", " ", str(value).casefold().strip())
    return re.sub(r"[^\w.%-]+", "", folded)


def _format_ci(value: Any) -> str | None:
    return f"[{value[0]:.4f}, {value[1]:.4f}]" if isinstance(value, list) and len(value) == 2 else None


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> str:
    keys = list(dict.fromkeys(key for row in rows for key in row))
    if not keys:
        keys = ["no_rows"]
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    return path.name


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
