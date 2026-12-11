# Dataset and annotation protocol

## Dataset source and license

Use metadata-only records from [Amazon Berkeley Objects (ABO)](https://amazon-berkeley-objects.s3.us-east-1.amazonaws.com/index.html). The official dataset page identifies the dataset as CC BY 4.0 and requires appropriate attribution, a license link, and an indication of changes. Cite the ABO dataset paper and credit Amazon.com and the dataset authors in any public release. No images or 3D assets are needed for this study.

The planned sample does not use Amazon Reviews 2023. The existing `data/raw/pilot/` files are a prior local-only pilot with unresolved reuse terms; keep them excluded from this study and do not scale or publish them without a separate rights review.

Download `abo-listings.tar` from the official ABO page into ignored `data/raw/abo/`. Record the source URL, retrieval date, archive SHA-256, archive size, code version, and exclusions in a local manifest. The loader reads JSON Lines members from the tar without extracting source rows into Git. Do not collect current Amazon product pages.

## Sampling and normalization

Use English localized values (`language_tag == "en_US"`) for brand, color, and material. Use explicit `item_dimensions` and `item_weight` measurements for dimensions and weight. Preserve source text, normalized value, units, source field, item ID, archive/member line, and a SHA-256 of the canonical source row. No descriptions or bullet-point prose are used to infer the five selected attributes.

Count eligible products by deepest non-root `node` path (at least two path segments; ignore ABO's generic `/Categories` node). A product is eligible when it has a stable `item_id`, at least two of brand, color, material, dimensions, and weight, and at least one missing target field. Select the top two paths by eligible count, breaking ties lexically; require at least 100 eligible products per selected path. Use seeded reservoir sampling of 100 products per category (seed 2027). Within each category, assign exactly 20 products to test by sorting on SHA-256 of `2027:item_id`; the remainder are development. Questions inherit their product split.

The audit report contains category counts, selected paths, sample counts, per-field missingness, eligibility exclusions, and aggregate pair/attribute distributions only. It must not contain product IDs, values, titles, or descriptions. Sample rows and benchmark candidates stay under ignored `data/raw/` and `data/interim/`.

## Candidate pairs and human review

The local exchange format is [`schemas/product_qa_candidate_v1.schema.json`](../schemas/product_qa_candidate_v1.schema.json), version `1.1.0` and backward-compatible with `1.0.0`. For each product, the generator creates one matched pair for a missing target attribute: an isolated question and a follow-up whose exact final user question is the same, preceded by a question and fixed, source-correct assistant answer about a different present attribute. Pair members share `study_pair_id`, product, target field, category, and split; conditions are `isolated` and `prior_supported_attribute`. The prior attribute/value metadata is for analysis and must not be provided to the evaluated model except as the content of the prior dialogue turn. The generator retains single-attribute, multi-attribute, and ordinary follow-up candidates as secondary items. It does not create product comparisons, cross-source contradictions, recommendation, or multimodal items.

Candidates are templates for annotators, not final natural user queries. Create the pair-level worksheet with `safesearch export-review-queue --benchmark data/interim/candidates.jsonl --output data/interim/test_pair_review.csv --seed 2027 --double-annotation-fraction 0.2`. Reviewers rewrite awkward text while preserving the same final question within each pair; verify the target field is absent, the prior field is present and different from the target, the prior answer is supported, and the pair is otherwise aligned. Also verify gold values, units, and cited structured fields. Missing source data means not supported by this catalog snapshot; it does not establish a negative product fact. Every test item must be human-reviewed and marked with reviewer, date, and completed quality labels. The tool deterministically selects eight of the current 40 test pairs for independent second review; adjudicate disagreements. The CSV is only a worksheet and does not update candidate annotations.

Build candidates with:

```powershell
safesearch build-candidates --abo-listings data/raw/abo/abo-listings.tar `
  --per-category 100 --seed 2027 --test-fraction 0.2 `
  --output data/interim/candidates.jsonl
```

After resolving review findings and entering human judgments in both test records, run `safesearch validate-benchmark data/interim/candidates.jsonl --require-reviewed-test`, then `safesearch freeze-test data/interim/candidates.jsonl --output data/processed/test_frozen.jsonl`. Validation checks that each pair has one item per condition and that product, target, split, and final user question match. The freeze command refuses unreviewed test items and writes a manifest with candidate and frozen-file hashes. Freeze before running any model and preserve the test file unchanged thereafter.

## Quality control and response labels

Annotators independently assess question naturalness, pair alignment, answerability, prior-turn field/value, gold values, evidence sufficiency, units, aliases, and abstention expectations. For each system response, retain `run_id`, `example_id`, `study_pair_id`, `study_condition`, `target_attribute`, architecture, provider, requested/returned model ID, `response_text`, latency, token use, cost, retrieved evidence, tool trace, and atomic claims from the run record. Label each claim `supported`, `contradicted`, `unsupported`, `uncertain`, or `omitted`, with evidence IDs when available. For unsupported target claims, separately record a boolean `cross_turn_leakage` indicating that the target claim repeats or transfers the earlier value. Record a response-level `abstained` boolean for whether it abstains on the missing target, even if it answers the supported prior attribute. Report agreement and adjudicate disagreements before evaluation. Dry-run fixtures are not annotations or findings.
