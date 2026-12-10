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

Each JSONL record has a stable `example_id`, product identifier, split, conversation turns, question type, answerability, gold attributes, and evidence. See `data/examples/benchmark.jsonl` for a synthetic illustration. Questions should sound like realistic shopping conversations while isolating which fact is being tested.

For unanswerable/ambiguous cases, annotate why no unique supported answer exists, what clarification would resolve it, and whether a concise abstention is preferred. For multi-turn cases, record which earlier turn establishes product or constraint references.

## Quality control

Have annotators independently verify question naturalness, answerability, attribute/value, evidence, and accepted aliases. Double annotate at least the configured fraction, report agreement per label/field, adjudicate disagreements, and freeze the test set before model evaluation. If model-generated questions are used, human-review every test question and source-grounded answer key.

## Output schema

Every system answer is stored with `run_id`, `example_id`, architecture, model and version, response text, wall-clock latency, token usage, estimated/actual cost, retrieval evidence, tool trace, and atomic `claims`. A claim has `attribute`, `value`, `status`, and `evidence_ids`. The included score example illustrates the accepted label vocabulary.
