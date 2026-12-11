import json
import tempfile
import unittest
from pathlib import Path

from safesearch.benchmark import validate_file, validate_record
from safesearch.build_benchmark import build_abo_candidates
from safesearch.metrics import summarize
from safesearch.products import normalize_abo_attributes, sample_abo_metadata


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
