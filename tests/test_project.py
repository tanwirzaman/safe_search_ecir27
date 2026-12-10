import json
import tempfile
import unittest
from pathlib import Path

from safesearch.benchmark import validate_file, validate_record
from safesearch.metrics import summarize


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


if __name__ == "__main__":
    unittest.main()
