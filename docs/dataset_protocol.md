# Dataset and annotation protocol

## Candidate public source

The starting candidate is [Amazon Reviews 2023](https://amazon-reviews-2023.github.io/), released by the McAuley Lab. It contains review data and item metadata, with product descriptions and other catalog fields. The current source summary lists 33 categories and interactions through September 2023. The full release is far too large to put in this repository; use a documented category/sample and download only what is needed.

The current source documentation provides separate category-level review and metadata JSONL files. Metadata includes `title`, `features`, `description`, `price` (USD at crawl time), `store`, `details`, and `parent_asin`; details may include brand, color, material, size, and dimensions. Use `parent_asin` to identify the catalog metadata record. The source explicitly notes that some items lack metadata. Its current category statistics list about 1.6M Electronics items and 3.7M Home & Kitchen items (item counts are based on products with reviews, so they are not a promise of metadata coverage). The capped 500-per-category study sample is therefore feasible, but coverage must be measured before the protocol is frozen.

**Data rights:** The dataset card has no license declaration. The McAuley Lab says it cannot assign a license or dictate usage terms, describes research as the primary purpose, and leaves users responsible for ethical and applicable legal standards. In a separate discussion, a maintainer replied favorably to one student's thesis use. That reply is specific to that request and is not a general license or redistribution grant. Treat the source as **uncleared for public redistribution**. The project has a conditional go for a small, local research metadata pilot only. Do not publish raw rows, product descriptions, feature text, or a text-derived benchmark until the team obtains an applicable rights review or written permission. The source host's availability does not establish downstream reuse rights.

Before any scale-up, recheck the source's current terms, citation requirements, and redistribution guidance with the institution's research or legal office. A public download does not by itself establish permission to redistribute the data. Keep original source rows locally, do not commit them, and publish only permitted derived annotations or product IDs. Record source URL, retrieval date, exact filenames, SHA-256 checksums, transformation version, row counts, and exclusions in a local manifest. Do not collect additional data from Amazon's live site. The project has not determined how Amazon.com terms apply to the UCSD-hosted historical files; no Amazon product pages were accessed for this pilot.

### Initial metadata pilot

On 2026-12-10, a local-only pilot read the first 500 JSONL records from each official compressed metadata file. The sample is a convenience sample, not a random or representative category sample. The field coverage counts only explicit structured `details` keys and non-empty `price`; feature and description text were not mined for attribute values. Both samples had 500/500 non-empty, unique `parent_asin` values. The full attribute report, source ETags, source sizes, and sample SHA-256 values are in [`metadata_coverage_audit.md`](metadata_coverage_audit.md). Raw pilot rows and a machine-readable local manifest are under `data/raw/pilot/` and are ignored by Git.

The study can sample products directly from metadata, so review text is not needed to select the benchmark product set. A review-to-metadata join and the population rate of review products with missing metadata were not measured. The published item counts are based on products with reviews, and the source says some of those items lack metadata. If later protocol decisions require a review-defined sample frame, measure the join/missingness rate before freezing the benchmark.

## Inclusion and normalization

- Select two product categories after inspecting metadata completeness; record the rationale.
- Include products with stable source identifiers and at least one usable catalog attribute. Preserve absent fields as missing.
- Normalize brand, color, material, dimensions, weight, compatibility, included components, and dated price when available. Preserve raw values and units beside normalized values.
- Avoid using review text as authoritative evidence for product attributes in the primary benchmark.
- Remove duplicate/near-duplicate catalog records and document rules. Check identifiers across splits to prevent leakage.

## Benchmark item schema

The versioned local candidate schema is [`schemas/product_qa_candidate_v1.schema.json`](../schemas/product_qa_candidate_v1.schema.json) (`1.0.0`). Each record includes a stable example ID; one or more `parent_asin` product IDs; category; product-level split; conversation turns; question type; answerability, clarification, and abstention expectations; raw and normalized gold values with units and acceptable-alias slots; field-level source evidence; and a pending/reviewed annotation record. Provenance records include source filename, line, and a SHA-256 of the canonical source row. Normalization uses explicit structured metadata only; it does not infer attribute values from description or feature prose. Missing metadata is never treated as a negative product fact.

Use `safesearch build-candidates --input Electronics=data/raw/pilot/Electronics_first500.jsonl --input Home_and_Kitchen=data/raw/pilot/Home_and_Kitchen_first500.jsonl --max-products 500 --seed 2027 --test-fraction 0.2 --output data/interim/candidates.jsonl` to make local candidates. The loader also streams `.jsonl.gz` files. Full-corpus acquisition remains on hold pending rights review. Sampling is seeded reservoir sampling over eligible rows; for the existing first-500 pilot, this retains its convenience-sample limitation. The aggregate report records source counts, per-attribute missingness, sample size, split counts, and candidate counts, without product values or IDs. Candidate JSONL and its report are local under ignored `data/interim/`.

Every generated question is a **candidate**, not a reviewed benchmark item. Templated single-attribute, multi-attribute, follow-up, missing-field abstention, paired-product comparison, and ambiguous-reference items are included for human editing. All questions for a product inherit its SHA-256/seed split; paired products are only combined within the same category and split. Run `safesearch validate-benchmark data/interim/candidates.jsonl --require-reviewed-test` before using the test set; it must fail until every test candidate is reviewed. Reviewers must verify naturalness, whether the answerability label is correct, the gold value, and source evidence, edit or reject awkward candidates, fill aliases/clarifications, and set annotation status and reviewer/date. Freeze the reviewed test file and its checksum before any model evaluation. No model evaluation or test freeze has taken place.

See `data/examples/benchmark.jsonl` for a synthetic illustration of the earlier exchange format. Questions should sound like realistic shopping conversations while isolating which fact is being tested.

For unanswerable/ambiguous cases, annotate why no unique supported answer exists, what clarification would resolve it, and whether a concise abstention is preferred. For multi-turn cases, record which earlier turn establishes product or constraint references.

## Quality control

Have annotators independently verify question naturalness, answerability, attribute/value, evidence, and accepted aliases. Double annotate at least the configured fraction, report agreement per label/field, adjudicate disagreements, and freeze the test set before model evaluation. If model-generated questions are used, human-review every test question and source-grounded answer key.

## Output schema

Every system answer is stored with `run_id`, `example_id`, architecture, model and version, response text, wall-clock latency, token usage, estimated/actual cost, retrieval evidence, tool trace, and atomic `claims`. A claim has `attribute`, `value`, `status`, and `evidence_ids`. The included score example illustrates the accepted label vocabulary.
