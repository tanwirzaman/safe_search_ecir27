# Benchmark candidate review guide

Candidate questions and source evidence are derived from ABO listing metadata. ABO is distributed under CC BY 4.0. Preserve attribution, license link, and change notices in any public release. Keep raw data and candidate work files under ignored `data/raw/` and `data/interim/` while the benchmark is being prepared.

Create a pair-level review sheet before annotation. It contains one row per held-out pair and a deterministic sample for second review:

```powershell
safesearch export-review-queue --benchmark data/interim/candidates.jsonl `
  --output data/interim/test_pair_review.csv --seed 2027 `
  --double-annotation-fraction 0.2
```

Keep the CSV and its `.report.json` beside the ignored candidate data; they contain product identifiers and source-derived text. The report records the candidate and queue checksums, pair count, selection seed, and pending status. The selection is stable for a given seed and pair IDs. For the current 40-pair test split, eight pairs are marked for independent second review.

For every member of every test pair, the reviewer should:

1. Confirm the questions are natural and judge answerability against the stated missing target; rewrite awkward templates.
2. Verify each gold value, unit, and source field against the ABO row. Only explicit English structured metadata is used for gold facts.
3. Confirm the missing target field is absent from the allowed catalog snapshot; missing data does not establish a negative product fact.
4. For a matched pair, confirm both members have the same product, target attribute, split, and exact final user question. Confirm the prior-supported member contains a source-correct answer for a different present attribute, and the isolated member has no prior attribute value. Record pair alignment, target missingness, and prior-answer support in the corresponding reviewer columns.
5. Add acceptable aliases only when they preserve the source-supported meaning.
6. Mark the item reviewed, enter reviewer and date, complete quality labels, and note caveats. Reject or repair invalid candidates before marking them reviewed.

Complete reviewer 1's fields for all pairs. On rows marked `double_annotation_required=yes`, a second reviewer must independently fill reviewer 2's fields without seeing reviewer 1's labels. Adjudicate every disagreement and record the adjudicator, date, and resolution. Rewrite questions or prior turns in the provided fields when needed, then repair the candidate JSONL so the pair's final questions still match exactly. Transfer the final human judgments to each test record's `annotation` object, using `status=reviewed` or `status=adjudicated`, before validation. Do not mark unresolved or rejected candidates as reviewed.

Use `yes` or `no` for judgment fields, enter timestamps in ISO 8601 with a timezone, and use notes for explanations or acceptable aliases. Review both condition questions separately for naturalness; pair alignment, target missingness, and prior-answer support are pair-level judgments.

The CSV is a review worksheet, not an automatic annotation import or approval: its completion does not change candidate records or satisfy the freeze gate. For system answers, annotate unsupported target claims and set the claim-level `cross_turn_leakage` boolean when a target claim repeats or transfers the prior-turn value. Mark a response-level `abstained` boolean for whether the final answer abstains on the missing target. Then run:

System runs use the versioned schema in `schemas/system_run_v1.schema.json`. Preserve the run identifiers, requested and returned model IDs, `response_text`, usage, evidence, and tool trace. Add human claim labels to `claims` and the target-specific `abstained` value during annotation. Do not include deterministic dry-run fixture responses in experimental results.

```powershell
safesearch validate-benchmark data/interim/candidates.jsonl --require-reviewed-test
safesearch freeze-test data/interim/candidates.jsonl --output data/processed/test_frozen.jsonl
```

Validation checks pair integrity as well as the ordinary schema and review gate. The freeze command writes a test-only snapshot and SHA-256 manifest. Preserve both unchanged once evaluation begins. The previous Amazon Reviews 2023 pilot is excluded from this benchmark and remains subject to its separate rights review.
