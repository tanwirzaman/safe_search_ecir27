# ABO metadata audit

**Audit run:** 10 December 2026  
**Source:** [Amazon Berkeley Objects (ABO), product listings archive](https://amazon-berkeley-objects.s3.us-east-1.amazonaws.com/archives/abo-listings.tar)  
**License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)  
**Archive SHA-256:** `b7f7ceacb328fa5ab6e143b88e1f948443a877cfc95b67ff09c8ebabd50644e3`

The source archive is stored only under ignored `data/raw/abo/`. The sampler read the gzip JSON metadata shards directly from the tar archive and did not extract or commit raw rows.

## Catalog scan

| Measure | Count |
|---|---:|
| Unique product IDs seen | 145,615 |
| Duplicate-ID rows skipped | 2,087 |
| Rows without an item ID | 0 |
| Products with at least two target attributes on eligible non-root node paths | 34,158 |

The sampler ignores the generic `/Categories` root and counts a product only once, using its deepest non-root node path. It selected the two largest eligible paths:

| Selected path | Sample size | Brand | Color | Material | Dimensions | Weight |
|---|---:|---:|---:|---:|---:|---:|
| `Categories/Furniture/Living Room Furniture/Chairs` | 100 | 100 | 99 | 73 | 87 | 92 |
| `Categories/Furniture/Living Room Furniture/Sofas & Couches` | 100 | 95 | 94 | 85 | 95 | 99 |

Each field count is the number of sampled products with an explicit usable value. Counts are not evidence about product properties when the source field is absent.

## Derived candidate set

- 200 products: 160 development and 40 test, split by product ID with seed 2027.
- 651 question candidates: 200 single-attribute, 200 two-attribute, 200 follow-up, and 51 missing-field questions.
- 130 candidate questions inherit the held-out test product split.
- All candidates remain `pending` human review. The test set is not frozen and no model evaluation has run.

Candidate JSONL and its aggregate report are ignored under `data/interim/`. The report records the archive hash and aggregate counts without product IDs or values.

## Attribution and changes

ABO requires credit to Amazon.com and the dataset builders. Cite Collins et al. (2022), link the CC BY 4.0 license, and describe changes. Suggested study attribution:

> Product metadata from Amazon Berkeley Objects (ABO), © Amazon.com. Dataset created by Matthieu Guillaumin, Thomas Dideriksen, Kenan Deng, Himanshu Arora, Arnab Dhua, Xi (Brian) Zhang, Tomas Yago-Vicente, Jasmine Collins, Shubham Goel, and Jitendra Malik. Licensed under CC BY 4.0. This study selected five structured text attributes, normalized measurement fields, sampled two category paths, and generated question candidates. No images, reviews, price, descriptions, or raw listing rows are included.

The official ABO dataset page requests citation of the dataset paper: Collins et al., “ABO: Dataset and Benchmarks for Real-World 3D Object Understanding,” CVPR 2022. Recheck the license and attribution guidance before any public release.
