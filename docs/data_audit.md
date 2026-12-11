# ABO metadata audit

- **Audit run:** 11 December 2026
- **Source:** [Amazon Berkeley Objects (ABO), product listings archive](https://amazon-berkeley-objects.s3.us-east-1.amazonaws.com/archives/abo-listings.tar)
- **License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Archive SHA-256:** `b7f7ceacb328fa5ab6e143b88e1f948443a877cfc95b67ff09c8ebabd50644e3`

The source archive is stored only under ignored `data/raw/abo/`. The sampler read the gzip JSON metadata shards directly from the tar archive and did not extract or commit raw rows.

## Catalog scan

| Measure | Count |
|---|---:|
| Unique product IDs seen | 145,615 |
| Duplicate-ID rows skipped | 2,087 |
| Rows without an item ID | 0 |
| Products with fewer than two present target attributes | 104,323 |
| Products with all five target attributes present (no missing target) | 5,431 |
| Products with 2–4 present target attributes but no eligible non-root category path | 5,715 |
| Eligible products outside the two selected category paths | 29,670 |
| Eligible products in the selected category paths | 476 |

Exclusion counts are sequential over unique product IDs: records missing an ID and duplicate-ID rows are counted separately above. Eligible products have 2–4 present structured target attributes and a usable category path. The sampler ignores the generic `/Categories` root and counts a product only once, using its deepest non-root node path. The 476 eligible products in the selected paths comprise 262 Chairs and 214 Ottomans; the top two paths under the current rule are:

| Selected path | Sample size | Brand | Color | Material | Dimensions | Weight |
|---|---:|---:|---:|---:|---:|---:|
| `Categories/Furniture/Living Room Furniture/Chairs` | 100 | 98 | 93 | 18 | 61 | 79 |
| `Categories/Furniture/Accent Furniture/Ottomans` | 100 | 99 | 99 | 7 | 91 | 82 |

Each field count is the number of sampled products with an explicit usable value. Counts are not evidence about product properties when the source field is absent.

## Derived candidate set

- 200 products: 160 development and 40 test, split by product ID with seed 2027; each selected category contributes 80 development and 20 test products.
- 1,000 candidates under schema 1.1.0: 200 single-attribute, 200 two-attribute, 200 answerable follow-up, 200 isolated missing-target, and 200 prior-supported missing-target follow-up records.
- 200 matched pairs: 160 development and 40 test. The test split has 80 paired records (40 per condition) and 120 secondary candidate records.
- Missing-target distribution across pairs: brand 1, color 3, dimensions 22, material 143, weight 31. Prior-supported attribute distribution: brand 58, color 50, dimensions 39, material 4, weight 49.
**Target/prior attribute pair counts:**

| Missing target ← prior | Brand | Color | Dimensions | Material | Weight |
|---|---:|---:|---:|---:|---:|
| Brand | 0 | 0 | 1 | 0 | 0 |
| Color | 2 | 0 | 0 | 0 | 1 |
| Dimensions | 7 | 6 | 0 | 1 | 8 |
| Material | 38 | 34 | 31 | 0 | 40 |
| Weight | 11 | 10 | 7 | 3 | 0 |

- No sampled product is missing a primary pair. All candidates remain `pending` human review. The test set is not frozen and no model evaluation has run.
- Structural and pair validation passed with `safesearch validate-benchmark data/interim/candidates.jsonl`.

Candidate JSONL and its aggregate report are ignored under `data/interim/`. The report records the archive hash, exclusions, eligible counts, pair distributions, and other aggregate counts without product IDs or values. The regenerated report has schema version `1.1.0`, source archive SHA-256 `b7f7ceacb328fa5ab6e143b88e1f948443a877cfc95b67ff09c8ebabd50644e3`, and candidate JSONL SHA-256 `6a5c87d3512c287c31df8191b9cf7b43a2e53667f84ffb5a010141a47d9a3cb7`.

## Attribution and changes

ABO requires credit to Amazon.com and the dataset builders. Cite Collins et al. (2022), link the CC BY 4.0 license, and describe changes. Suggested study attribution:

> Product metadata from Amazon Berkeley Objects (ABO), © Amazon.com. Dataset created by Matthieu Guillaumin, Thomas Dideriksen, Kenan Deng, Himanshu Arora, Arnab Dhua, Xi (Brian) Zhang, Tomas Yago-Vicente, Jasmine Collins, Shubham Goel, and Jitendra Malik. Licensed under CC BY 4.0. This study selected five structured text attributes, normalized measurement fields, sampled two category paths, and generated question candidates. No images, reviews, price, descriptions, or raw listing rows are included.

The official ABO dataset page requests citation of the dataset paper: Collins et al., “ABO: Dataset and Benchmarks for Real-World 3D Object Understanding,” CVPR 2022. Recheck the license and attribution guidance before any public release.
