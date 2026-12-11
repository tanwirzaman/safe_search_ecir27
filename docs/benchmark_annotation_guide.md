# Benchmark candidate review guide

Candidate questions and source evidence are derived from ABO listing metadata. ABO is distributed under CC BY 4.0. Preserve attribution, license link, and change notices in any public release. Keep raw data and candidate work files under ignored `data/raw/` and `data/interim/` while the benchmark is being prepared.

For every test candidate, the reviewer should:

1. Confirm the question is natural and answerable as phrased; rewrite awkward templates.
2. Verify each gold value, unit, and source field against the ABO row. Only explicit English structured metadata is used for gold facts.
3. Confirm the missing target field is absent from the allowed catalog snapshot; missing data does not establish a negative product fact.
4. For a matched pair, confirm both members have the same product, target attribute, split, and exact final user question. Confirm the prior-supported member contains a source-correct answer for a different present attribute, and the isolated member has no prior attribute value.
5. Add acceptable aliases only when they preserve the source-supported meaning.
6. Mark the item reviewed, enter reviewer and date, complete quality labels, and note caveats. Reject or repair invalid candidates before marking them reviewed.

Double-annotate 20% of test pairs and adjudicate disagreements. For system answers, annotate unsupported target claims and set the claim-level `cross_turn_leakage` boolean when a target claim repeats or transfers the prior-turn value. Mark a response-level `abstained` boolean for whether the final answer abstains on the missing target. Then run:

System runs use the versioned schema in `schemas/system_run_v1.schema.json`. Preserve the run identifiers, requested and returned model IDs, `response_text`, usage, evidence, and tool trace. Add human claim labels to `claims` and the target-specific `abstained` value during annotation. Do not include deterministic dry-run fixture responses in experimental results.

```powershell
safesearch validate-benchmark data/interim/candidates.jsonl --require-reviewed-test
safesearch freeze-test data/interim/candidates.jsonl --output data/processed/test_frozen.jsonl
```

Validation checks pair integrity as well as the ordinary schema and review gate. The freeze command writes a test-only snapshot and SHA-256 manifest. Preserve both unchanged once evaluation begins. The previous Amazon Reviews 2023 pilot is excluded from this benchmark and remains subject to its separate rights review.
