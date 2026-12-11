# Decision log

Record protocol choices here with date, rationale, and whether test-set access has begun. Do not silently change a choice after test evaluation.

| Date | Decision | Rationale / impact | Test set viewed? |
|---|---|---|---|
| 2026-12-10 | Start with Amazon Reviews 2023 catalog metadata as candidate source; no data downloaded yet | Public product metadata supports attribute-grounded QA; access terms and field coverage still need review | No |
| 2026-12-10 | Initial category candidates: Electronics and Home & Kitchen; sample cap 500/category | Manageable pilot breadth; adjust based on field coverage before benchmark freeze | No |
| 2026-12-10 | Permit a local-only, non-redistributed metadata pilot; hold full acquisition and public dataset release pending rights review | Maintainer assigns no license or usage terms. A 1,000-record convenience pilot found useful but uneven structured attribute coverage. Use metadata as the product sampling frame and keep raw source rows out of Git. | No |
| 2026-12-10 | Define benchmark candidate schema v1.0.0, seeded reservoir sample, and product-hash split; keep generated items local and pending human review | Metadata normalization is limited to explicit structured fields. The pilot's first-500 convenience sample is not representative. Product-level split assignment prevents one product's questions from crossing development/test. Test candidates are not frozen or available for evaluation until human review and rights clearance. | No |
