# Research plan

## Working title and contribution

**How Much Does Retrieval Reduce Attribute-Level Hallucination in Conversational Product QA?**

This is a controlled system comparison, not a proposal for a new general e-commerce hallucination benchmark. The study measures how closed-book direct answering, fixed RAG, and bounded agentic RAG differ when answering text-only, product-grounded questions. The central outcomes are support and contradiction of atomic product-attribute claims, answer coverage and abstention, latency, and cost. The candidate question set is an instrument for this comparison; do not claim it is the first product-QA or hallucination benchmark.

The targeted related-work review found strong adjacent work in listing-enrichment hallucination detection, conversational product QA, shopping agents, and multimodal evidence-state evaluation. No reviewed paper was found that combines this specific text-only setup, the three answer conditions, and atomic claim-level factuality/operational-cost analysis. This is a preliminary search result, not proof of priority. See [`related_work.md`](related_work.md); refresh the search before submission.

## Research questions

- **RQ1:** How do closed-book direct, fixed RAG, and bounded agentic RAG differ in supported, contradicted, and unsupported attribute claims?
- **RQ2:** How do answer coverage and appropriate abstention change when a target field is absent, and when the question depends on a conversational follow-up?
- **RQ3:** What latency and API-cost trade-offs accompany the factuality and coverage differences, including cost per supported attribute?

## Data and candidate questions

Use the text metadata in [Amazon Berkeley Objects (ABO)](https://amazon-berkeley-objects.s3.us-east-1.amazonaws.com/index.html), licensed CC BY 4.0. Include attribution and indicate changes. Exclude images, reviews, price, and fields outside the five selected structured attributes: brand, color, material, dimensions, and weight. Read only `en_US` values for localized attributes.

Audit ABO listing metadata and count products with an `item_id` and at least two selected attributes by deepest non-root `node` path (at least two path segments; ignore the generic `/Categories` root). Select the two largest eligible node paths, breaking ties by path; require at least 100 eligible products in each. Sample 100 products per category with seeded reservoir sampling (seed 2027). Within each category, assign the 20% test split by ranking products on SHA-256 of `seed:item_id`; the remaining products are development. All questions for a product inherit its split.

Generate up to four review candidates per product: one single-attribute item, one two-attribute item, one follow-up, and one unanswerable question when any selected field is missing. Missing metadata means the source does not support an answer; it does not establish that the product lacks the property. Do not inject contradictory evidence, add multimodal tasks, or evaluate recommendation/ranking. Human-edit and review every test question and answer key; double-annotate 20% of items and adjudicate disagreements. Freeze the reviewed test JSONL and checksum before model evaluation.

## Systems and controls

1. **Direct:** closed-book LLM answering with conversation and product identity, but no catalog evidence.
2. **Fixed RAG:** same LLM with a fixed lexical retriever (`top_k=5`) over the ABO text records.
3. **Agentic RAG:** same model and catalog with product-search and attribute-lookup tools, capped at three calls and four steps.

Use the same model version, answer format, decoding settings, and output-token cap across systems. These conditions compare whole system setups: direct has no external evidence, while the retrieval conditions can access the catalog. Log retrieved evidence, ranks, tool traces, model version, prompt hash, tokens, latency, and cost. Do not describe the results as isolating only the agent loop from evidence access.

## Metrics and analysis

Annotate atomic answer claims as `supported`, `contradicted`, `unsupported`, `uncertain`, or `omitted`. Report claim support precision, contradiction and unsupported-claim rates, answerable-attribute coverage, appropriate abstention on missing-field questions, and retrieval recall@5 for retrieval systems. Report median and p95 latency, token use, API cost per conversation, and cost per supported attribute.

Use paired comparisons on the same product-held-out test items, product-level bootstrap confidence intervals, and effect sizes. Stratify by selected attribute and question type. Analyze retrieval failures separately from generation failures. Human labels are the reference; any automated judge must be calibrated on double-annotated examples and reported as a secondary tool.

## Scope and validity

The paper targets the SAFE-SEARCH / ECIR 2027 short-paper format. Position the work as complementary to existing product hallucination and QA research. Discuss template artifacts, ABO category coverage, missing catalog fields, the closed-book comparison, model drift, judge limits, and the inability to generalize from two categories. Do not report findings until the experiments and annotation are complete.
