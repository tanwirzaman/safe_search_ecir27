import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from safesearch.benchmark import validate_file, validate_record
from safesearch.build_benchmark import build_abo_candidates
from safesearch.metrics import summarize
from safesearch.products import normalize_abo_attributes, sample_abo_metadata
from safesearch.scoring import (
    join_run_file, join_run_records, summarize_run_records, write_paper_tables,
)


class BenchmarkTests(unittest.TestCase):
    def test_example_benchmark_validates(self):
        example = Path(__file__).parents[1] / "data" / "examples" / "benchmark.jsonl"
        self.assertEqual(validate_file(example), [])

    def test_missing_fields_reported(self):
        self.assertIn("missing field 'turns'", validate_record({"example_id": "x"}))

    def test_duplicate_ids_reported(self):
        record = {
            "example_id": "x", "product_id": "p", "split": "test",
            "question_type": "single_attribute", "turns": [{"role": "user", "text": "Color?"}],
            "answerable": True, "gold_attributes": [],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "records.jsonl"
            path.write_text("\n".join(json.dumps(record) for _ in range(2)), encoding="utf-8")
            self.assertTrue(any("duplicate example_id" in error for error in validate_file(path)))

    def test_pending_test_review_gate_reports_actionable_error(self):
        record = {
            "schema_version": "1.0.0", "example_id": "x", "product_id": "p",
            "product_ids": ["p"], "product_provenance": [{"product_id": "p"}],
            "split": "test", "question_type": "single_attribute",
            "turns": [{"role": "user", "text": "Color?"}], "answerable": True,
            "gold_attributes": [{"attribute": "color", "raw_value": "blue",
                                 "normalized_value": "blue", "acceptable_aliases": []}],
            "evidence": [], "annotation": {"status": "pending"},
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "records.jsonl"
            path.write_text(json.dumps(record), encoding="utf-8")
            errors = validate_file(path, require_reviewed_test=True)
        self.assertTrue(any("not human-reviewed" in error for error in errors))
        self.assertFalse(any("needs reviewer_id" in error for error in errors))


class MetricTests(unittest.TestCase):
    def test_claim_rates_and_cost(self):
        results = summarize([
            {"example_id": "a", "latency_ms": 100, "cost_usd": 0.01,
             "claims": [{"attribute": "color", "status": "supported"},
                        {"attribute": "material", "status": "unsupported"}]},
            {"example_id": "b", "latency_ms": 300, "cost_usd": 0.03,
             "claims": [{"attribute": "weight", "status": "contradicted"}]},
        ])
        self.assertEqual(results["support_precision"], 1 / 3)
        self.assertEqual(results["unsupported_claim_rate"], 1 / 3)
        self.assertEqual(results["mean_latency_ms"], 200)
        self.assertEqual(results["mean_cost_usd"], 0.02)

    @staticmethod
    def paired_records():
        rows = []
        for architecture in ("rag", "agentic_rag"):
            for condition in ("isolated", "prior_supported_attribute"):
                unsupported = architecture == "rag" and condition == "prior_supported_attribute"
                claims = ([{
                    "attribute": "material", "value": "blue", "unit": None,
                    "status": "unsupported", "cross_turn_leakage": condition != "isolated",
                }] if unsupported else [])
                if unsupported:
                    claims.append(dict(claims[0]))  # exact duplicate must not inflate claim/pair rates
                if architecture == "agentic_rag" and condition == "prior_supported_attribute":
                    claims.append({"attribute": "color", "value": "red", "status": "supported"})
                evidence = ([{"product_id": "p1", "attribute": "color",
                              "source_record_sha256": "a" * 64}]
                            if condition == "prior_supported_attribute" else [])
                retrieved = ([{"product_id": "p1", "attribute": "color",
                               "source_record_sha256": "a" * 64, "retrieval_rank": 1}]
                             if architecture == "rag" and evidence else [])
                rows.append({
                    "run_id": "study-run", "example_id": f"{architecture}-{condition}",
                    "product_id": "p1", "split": "test", "architecture": architecture,
                    "study_pair_id": "p1-missing-material", "study_condition": condition,
                    "target_attribute": "material",
                    "prior_attribute": "color" if condition == "prior_supported_attribute" else None,
                    "prior_value": "red" if condition == "prior_supported_attribute" else None,
                    "status": "success", "latency_ms": 100, "input_tokens": 30,
                    "output_tokens": 10, "cost_usd": 0.01,
                    "annotation_status": "reviewed", "abstained": not unsupported,
                    "claims": claims, "evidence": evidence, "retrieved_evidence": retrieved,
                })
        return rows

    def test_pair_metrics_duplicates_interaction_and_zero_denominator(self):
        summary = summarize_run_records(self.paired_records())
        rag = summary["by_architecture"]["rag"]["cross_turn"]
        agentic = summary["by_architecture"]["agentic_rag"]["cross_turn"]
        self.assertEqual(rag["n_complete_pairs"], 1)
        self.assertEqual(rag["unsupported_target_rate"], {
            "isolated": 0.0, "prior_supported_attribute": 1.0,
        })
        self.assertEqual(rag["cross_turn_leakage_rate"], 1.0)
        self.assertEqual(agentic["unsupported_target_rate"]["isolated"], 0.0)
        self.assertEqual(agentic["prior_attribute_coverage_rate"], 1.0)
        self.assertEqual(summary["by_architecture"]["rag"]["retrieval_recall_at_5"]["rate"], 1.0)
        self.assertEqual(summary["by_architecture"]["agentic_rag"]["operational"]
                         ["cost_per_correct_abstention_usd"], 0.01)
        self.assertEqual(summary["exact_duplicate_claims_excluded"], 1)
        self.assertEqual(summary["system_interaction"]["by_run_id"]["study-run"]
                         ["fixed_minus_agentic_context_effect"], 1.0)
        self.assertEqual(summary["stratified_by_target_prior"][0]["target_prior_attribute_pair"],
                         "material <- color")
        self.assertEqual(summary["support_precision"], 0.5)

    def test_incomplete_annotation_excluded_not_imputed(self):
        rows = self.paired_records()
        rows[1]["annotation_status"] = "pending"
        summary = summarize_run_records(rows)
        rag = summary["by_architecture"]["rag"]["cross_turn"]
        self.assertEqual(rag["n_complete_pairs"], 0)
        self.assertEqual(rag["n_excluded_pairs"], 1)
        self.assertIsNone(rag["unsupported_target_rate"]["isolated"])

    def test_join_adds_gold_evidence_and_pair_metadata(self):
        candidate = {
            "example_id": "x", "product_id": "p1", "split": "test",
            "study_pair_id": "pair", "study_condition": "isolated",
            "target_attribute": "material", "prior_attribute": None, "prior_value": None,
            "category": "chairs", "answerable": False, "abstention_expected": True,
            "gold_attributes": [], "evidence": [], "product_provenance": [{"source_line": 9}],
        }
        run = {"run_id": "r", "example_id": "x", "product_id": "p1", "split": "test",
               "architecture": "rag", "claims": []}
        joined = join_run_records([run], [candidate])[0]
        self.assertEqual(joined["study_pair_id"], "pair")
        self.assertEqual(joined["product_provenance"][0]["source_line"], 9)
        self.assertEqual(joined["annotation_status"], "pending")
        self.assertIsNone(joined["abstained"])

    def test_join_file_verifies_run_manifest_and_writes_report(self):
        candidate = {
            "example_id": "x", "product_id": "p1", "split": "development",
            "question_type": "single_attribute", "turns": [{"role": "user", "text": "Color?"}],
            "answerable": True, "gold_attributes": [],
        }
        run = {"run_id": "r", "example_id": "x", "product_id": "p1",
               "split": "development", "architecture": "rag", "claims": []}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            benchmark_path, run_path = root / "benchmark.jsonl", root / "run.jsonl"
            benchmark_path.write_text(json.dumps(candidate) + "\n", encoding="utf-8")
            run_path.write_text(json.dumps(run) + "\n", encoding="utf-8")
            manifest_path = run_path.with_suffix(".jsonl.manifest.json")
            manifest_path.write_text(json.dumps({
                "output_file_sha256": hashlib.sha256(run_path.read_bytes()).hexdigest(),
                "benchmark_sha256": hashlib.sha256(benchmark_path.read_bytes()).hexdigest(),
            }), encoding="utf-8")
            output_path = root / "joined.jsonl"
            report = join_run_file(run_path, benchmark_path, output_path)
            self.assertEqual(report["run_manifest_status"], "verified")
            self.assertEqual(report["joined_records"], 1)
            self.assertTrue(output_path.with_suffix(".jsonl.report.json").exists())

    def test_synthetic_fixtures_blocked_by_default(self):
        with self.assertRaisesRegex(ValueError, "synthetic fixture"):
            summarize_run_records([{"run_id": "synthetic-run", "response_text": "[DRY RUN]"}])

    def test_zero_denominator_is_null_and_tables_are_exported(self):
        summary = summarize_run_records([])
        self.assertIsNone(summary["support_precision"])
        self.assertIsNone(summary["unsupported_claim_rate"])
        with tempfile.TemporaryDirectory() as temp:
            files = write_paper_tables(summary, temp)
            self.assertEqual(set(files), {
                "architecture_summary.csv", "system_interaction.csv", "target_prior_strata.csv",
            })
            self.assertTrue(all((Path(temp) / name).exists() for name in files))


class ABOTests(unittest.TestCase):
    def test_explicit_fields_and_normalized_dimensions(self):
        attributes = normalize_abo_attributes({
            "brand": [{"language_tag": "en_US", "value": "Acme"}],
            "color": [{"language_tag": "fr_FR", "value": "rouge"}],
            "item_dimensions": {
                "width": {"value": 10, "unit": "centimeters", "normalized_value": {
                    "value": 3.94, "unit": "inches"
                }}
            },
        })
        self.assertEqual(attributes["brand"]["raw_value"], "Acme")
        self.assertNotIn("color", attributes)
        self.assertEqual(attributes["dimensions"]["raw_value"], "width=10 centimeters")
        self.assertEqual(attributes["dimensions"]["normalized_value"], "width=3.94 inches")

    def test_sampling_and_product_level_splits(self):
        def row(item_id, category, missing=()):
            row = {
                "item_id": item_id,
                "node": [{"path": f"/Categories/{category}"}],
                "brand": [{"language_tag": "en_US", "value": "Acme"}],
                "color": [{"language_tag": "en_US", "value": "Blue"}],
                "material": [{"language_tag": "en_US", "value": "Cotton"}],
            }
            for key in missing:
                row.pop(key, None)
            return row

        rows = [row(f"a{i}", "A", ("material",)) for i in range(10)]
        rows += [row(f"b{i}", "B", ("color",)) for i in range(10)]
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "abo.jsonl"
            source.write_text("\n".join(json.dumps(item) for item in rows), encoding="utf-8")
            products, report = sample_abo_metadata(source, per_category=10, seed=17)
            candidates, built_report = build_abo_candidates(
                source, per_category=10, seed=17, test_fraction=0.2
            )

        self.assertEqual(len(products), 20)
        self.assertEqual(len(report["source_archive_sha256"]), 64)
        self.assertEqual(built_report["products_by_split"], {"development": 16, "test": 4})
        self.assertEqual(built_report["candidate_questions_by_type"]["unanswerable"], 20)
        self.assertTrue(all(record["product_ids"] == [record["product_id"]] for record in candidates))
        self.assertTrue(all(record["annotation"]["status"] == "pending" for record in candidates))
        self.assertFalse(any("comparison" in record["question_type"] for record in candidates))
        splits_by_product = {}
        for record in candidates:
            splits_by_product.setdefault(record["product_id"], set()).add(record["split"])
        self.assertTrue(all(len(splits) == 1 for splits in splits_by_product.values()))


if __name__ == "__main__":
    unittest.main()
