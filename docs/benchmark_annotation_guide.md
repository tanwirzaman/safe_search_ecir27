# Benchmark candidate review guide

Candidate JSONL may contain Amazon-originated or source-derived text. Keep it on authorized local storage under ignored `data/interim/` or `data/processed/`; do not attach it to GitHub issues, commit it, or redistribute it pending rights review.

For each candidate, a reviewer should:

1. Confirm the user turns are understandable and natural; rewrite or reject templated questions that sound artificial.
2. Confirm every claimed product fact is directly supported by the cited structured metadata field and that the raw value, normalized value, and unit match the source.
3. Confirm `answerable`, `unanswerable_reason`, `clarification_expected`, and `abstention_expected`. A field missing from metadata means “not supported by this source,” not “the product does not have this property.”
4. Add acceptable aliases only when they preserve the source-supported meaning. For comparisons, check both products independently. For ambiguous references, confirm that the two values genuinely compete for the same unresolved reference.
5. Set `annotation.status` to `reviewed`, enter reviewer/date, complete the four review labels, and record any caveats. Rejected or substantially rewritten candidates should not be marked reviewed without a valid replacement gold/evidence annotation.

After reviews, run:

```powershell
safesearch validate-benchmark data/interim/candidates.jsonl --require-reviewed-test
safesearch freeze-test data/interim/candidates.jsonl --output data/processed/test_frozen.jsonl
```

The freeze command refuses any file with an unreviewed test example and writes a test-only JSONL plus SHA-256 manifest. Preserve that frozen file unchanged once model evaluation starts. Rebuild development candidates separately if needed; do not regenerate or edit the frozen test set after looking at model outputs.

The first-500-per-category pilot is a convenience sample and all generated items still require an independent human review. Full-source sampling remains gated on institutional rights review or written permission.
