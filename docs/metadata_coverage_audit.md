# Amazon Reviews 2023 metadata pilot

> Archived pilot for an earlier project design. The current study uses ABO instead; these figures and the legacy audit script do not inform the ABO sample or results.

## Decision

**Conditional go:** the team downloaded a small local-only metadata pilot for non-commercial research planning. **Hold:** do not scale collection or publicly redistribute source rows, product text, or text-derived benchmark content until the institution reviews applicable rights or the team obtains written permission. The dataset maintainers do not assign a license or dictate usage terms. Their statement that the release is primarily for research, and a separate response to one thesis-use question, do not grant a general redistribution license.

The team accessed the official McAuley Lab dataset host, not Amazon product pages. This audit does not determine how Amazon.com terms apply to the historical UCSD-hosted files. Recheck applicable terms with the institution before scaling the sample or releasing derived content.

## Source and method

- Dataset: [Amazon Reviews 2023](https://amazon-reviews-2023.github.io/), item metadata only.
- Access date: 2026-12-10.
- Files: `meta_Electronics.jsonl.gz` and `meta_Home_and_Kitchen.jsonl.gz`.
- Sample: first 500 JSONL records from each gzip stream. This is a convenience pilot, not a random or representative sample.
- Field rule: count non-empty structured `details` keys matching the target attribute, plus a non-empty `price`. Do not infer presence from free-text `features` or `description`.
- No review files or customer review text were downloaded.
- The full source files are 1,312,900,427 bytes (Electronics) and 2,964,930,883 bytes (Home & Kitchen), based on the partial-response `Content-Range` headers. The pilot requested a byte range beginning at byte 0 and closed after 500 decoded rows. Full source checksums were not computed.
- Local raw rows, a machine-readable coverage report, and a manifest with URLs, ETags, sample hashes, row counts, and response metadata are under `data/raw/pilot/`. `.gitignore` excludes this directory.
- Recompute aggregate coverage from the local samples with `python scripts/audit_metadata_coverage.py`. The script does not download data and emits no product identifiers or source text.

## Structured field coverage

Each cell is `records with an explicit structured value / 500`. Percentages describe this convenience sample only.

| Attribute | Electronics | Home & Kitchen |
|---|---:|---:|
| Brand | 395 / 500 (79.0%) | 423 / 500 (84.6%) |
| Color | 230 / 500 (46.0%) | 348 / 500 (69.6%) |
| Material | 87 / 500 (17.4%) | 377 / 500 (75.4%) |
| Dimensions | 437 / 500 (87.4%) | 453 / 500 (90.6%) |
| Weight | 413 / 500 (82.6%) | 429 / 500 (85.8%) |
| Compatibility | 182 / 500 (36.4%) | 1 / 500 (0.2%) |
| Included components | 18 / 500 (3.6%) | 95 / 500 (19.0%) |
| Crawl-time price | 227 / 500 (45.4%) | 281 / 500 (56.2%) |

Basic metadata fields were also uneven: Electronics had non-empty features for 390/500 rows and descriptions for 287/500; Home & Kitchen had features for 412/500 and descriptions for 266/500. `parent_asin` was non-empty and unique in both 500-row samples. These checks validate the sampled metadata records, not cross-file joins or category-wide metadata completeness.

## Interpretation and next step

Coverage supports using both categories for a pilot, but the current sample is not sufficient to freeze category quotas or the test set. Structured compatibility and included-components fields are especially sparse in this sample. A larger seeded or random metadata sample should precede benchmark freeze. Free-text extraction may recover additional attribute mentions, but it needs a separate annotation/normalization protocol and rights review.

The benchmark can sample products directly from metadata, so a review-to-metadata join is not required by the current design. The population rate of products with reviews but missing metadata remains unknown; the source explicitly warns that some review-counted items lack metadata. If the team changes to a review-defined product sample, audit `parent_asin` joins and missingness before proceeding.

## Sources

- [Official dataset documentation](https://amazon-reviews-2023.github.io/): summary reports 33 categories and interactions through September 2023; item counts are based on products with reviews and some lack metadata; metadata fields and `parent_asin` guidance are documented there.
- [McAuley Lab discussion on licensing](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/discussions/1): maintainer says it cannot assign a license or dictate usage terms, and places responsibility for ethical and applicable legal standards on users.
- [Dataset card](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023): includes citation details and metadata schema; no license declaration was found on the current card.
- Category metadata URLs: [Electronics](https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/meta_categories/meta_Electronics.jsonl.gz), [Home & Kitchen](https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/meta_categories/meta_Home_and_Kitchen.jsonl.gz).

## Scope limits

This is a technical coverage audit and project-use decision, not a legal opinion. It does not establish a license to use or redistribute Amazon-originated product content, infer population-level field coverage from the first 500 rows, or validate review-to-metadata joins.
