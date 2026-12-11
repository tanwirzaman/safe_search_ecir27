# Benchmark candidate review guide

Candidate questions and source evidence are derived from ABO listing metadata. ABO is distributed under CC BY 4.0. Preserve attribution, license link, and change notices in any public release. Keep raw data and candidate work files under ignored `data/raw/` and `data/interim/` while the benchmark is being prepared.

For every test candidate, the reviewer should:

1. Confirm the question is natural and answerable as phrased; rewrite awkward templates.
2. Verify each gold value, unit, and source field against the ABO row. Only explicit English structured metadata is used for gold facts.
3. Confirm the answerability and expected abstention. A missing field means the snapshot does not support a claim; it does not establish a negative product fact.
4. Add acceptable aliases only when they preserve the source-supported meaning.
5. Mark the item reviewed, enter reviewer and date, complete the quality labels, and note any caveat. Reject or repair invalid candidates before marking them reviewed.

Double-annotate 20% of items, adjudicate disagreements, and ensure every test item has been human-reviewed before running:

```powershell
safesearch validate-benchmark data/interim/candidates.jsonl --require-reviewed-test
safesearch freeze-test data/interim/candidates.jsonl --output data/processed/test_frozen.jsonl
```

The freeze command writes a test-only snapshot and SHA-256 manifest. Preserve both unchanged once evaluation begins. The previous Amazon Reviews 2023 pilot is excluded from this benchmark and remains subject to its separate rights review.
