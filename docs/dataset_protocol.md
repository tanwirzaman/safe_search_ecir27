# Dataset and annotation protocol

## Dataset source and license

Use metadata-only records from [Amazon Berkeley Objects (ABO)](https://amazon-berkeley-objects.s3.us-east-1.amazonaws.com/index.html). The official dataset page identifies the dataset as CC BY 4.0 and requires appropriate attribution, a license link, and an indication of changes. Cite the ABO dataset paper and credit Amazon.com and the dataset authors in any publication or release. No images or 3D assets are needed for this study.

The planned sample does not use Amazon Reviews 2023. The existing `data/raw/pilot/` files are a prior local-only pilot with unresolved reuse terms; keep them excluded from this study and do not scale or publish them without a separate rights review.

Download `abo-listings.tar` from the official ABO page into ignored `data/raw/abo/`. Record the source URL, retrieval date, archive SHA-256, archive size, code version, and exclusions in a local manifest. The loader reads JSON Lines members from the tar without extracting source rows into Git. Do not collect current Amazon product pages.

## Sampling and normalization

Use English localized values (`language_tag == "en_US"`) for brand, color, and material. Use explicit `item_dimensions` and `item_weight` measurements for dimensions and weight. Preserve source text, normalized value, units, source field, item ID, archive/member line, and a SHA-256 of the canonical source row. No descriptions or bullet-point prose are used to infer the five selected attributes.

Count eligible products by deepest non-root `node` path (at least two path segments; ignore ABO's generic `/Categories` node). A product is eligible when it has a stable `item_id` and at least two of brand, color, material, dimensions, and weight. Select the top two paths by eligible count, breaking ties lexically; require at least 100 eligible products per selected path. Use seeded reservoir sampling of 100 products per category (seed 2027). Within each category, assign exactly 20 products to test by sorting on SHA-256 of `2027:item_id`; the remainder are development. Questions inherit their product split.

The audit report contains category counts, selected paths, sample counts, and per-field missingness only. It must not contain product IDs, values, titles, or descriptions. Sample rows and benchmark candidates stay under ignored `data/raw/` and `data/interim/`.

## Candidate benchmark and human review

The local exchange format is [`schemas/product_qa_candidate_v1.schema.json`](../schemas/product_qa_candidate_v1.schema.json), version `1.0.0`. Generate up to four candidates per product: one single-attribute question, one two-attribute question, one follow-up question, and one unanswerable item when a selected field is absent. The question set does not include product comparisons, cross-source contradictions, recommendation, or multimodal items.

Candidates are templates for annotators, not final natural user queries. Reviewers should rewrite awkward questions; verify answerability, gold values, units, and cited structured fields; and fill acceptable aliases. Missing source data means “not supported by this catalog snapshot,” not a negative product fact. Every test item must be human-reviewed and marked with reviewer, date, and completed quality labels. Double-annotate 20% of items and adjudicate disagreements.

Build candidates with:

```powershell
safesearch build-candidates --abo-listings data/raw/abo/abo-listings.tar `
  --per-category 100 --seed 2027 --test-fraction 0.2 `
  --output data/interim/candidates.jsonl
```

Run `safesearch validate-benchmark data/interim/candidates.jsonl --require-reviewed-test` after annotation, then `safesearch freeze-test data/interim/candidates.jsonl --output data/processed/test_frozen.jsonl`. The freeze command refuses unreviewed test items and writes a manifest with candidate and frozen-file hashes. Freeze before running any model and preserve the test file unchanged thereafter.

## Quality control and response labels

Annotators independently assess question naturalness, answerability, each attribute value, evidence sufficiency, units, aliases, and abstention expectations. Report agreement by field and adjudicate disagreements before evaluation. System responses are logged with `run_id`, `example_id`, architecture, model/version, text, latency, token use, cost, retrieval evidence, tool trace, and atomic claims. Each claim receives one of `supported`, `contradicted`, `unsupported`, `uncertain`, or `omitted`, plus evidence IDs when available.
