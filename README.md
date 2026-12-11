# When Correct Product Answers Lead to Unsupported Follow-Ups in Conversational Product Search: Testing Cross-Turn Attribute Spillover for Missing Catalog Fields

This project specifies a controlled study for the SAFE-SEARCH workshop at ECIR 2027. It asks whether a source-correct answer about one product attribute changes an LLM's answer about a different attribute that is missing from the available catalog record. The paper builds on existing work in product-attribute hallucination, e-commerce product QA, and multi-turn RAG; it does not claim those broader problems or evaluation settings are new.

**Study status:** the protocol and benchmark-building code are in progress. The matched candidates still need to be regenerated and audited, then human-reviewed and frozen before any held-out model evaluation. No human-reviewed test set or experimental results are available yet.

## Workshop and submission

- **Venue:** SAFE-SEARCH: Safety, Accountability, Faithfulness, and Evaluation in Conversational Search, a half-day, in-person workshop at ECIR 2027, St Mary's Stadium, Southampton, UK.
- **Workshop date:** 25 March 2027 (ECIR runs 21–25 March).
- **Paper deadline:** 15 January 2027, 23:59 AoE (UTC−12).
- **Decision:** 23 February 2027. **Camera-ready:** 9 March 2027.
- **Submission:** PDF in English, double-blind, through [OpenReview](https://openreview.net/).
- **Formats:** short 5–9 pages or full 10–15 pages, references excluded; use the single-column [CEURART style](https://www.overleaf.com/latex/templates/template-for-submissions-to-ceur-workshop-proceedings-ceur-ws-dot-org/wqyfdgftmcfw).
- At least two PC members review each submission. Reciprocal reviewing requires at least one author to review another submission. At least one author of an accepted paper is expected to attend and present in person. Archival CEUR Workshop Proceedings publication is planned, subject to eligibility.
- Questions: [safe-search-workshop@googlegroups.com](mailto:safe-search-workshop@googlegroups.com).

See [`docs/workshop.md`](docs/workshop.md) for the full topic list, review/presentation details, program, keynote speakers, and organizers.

The workshop emphasizes multi-turn safety and robustness, accountability and responsible interaction, faithfulness and reliability, and evaluation and effective intervention. This project is especially aligned with grounding across conversations, uncertain or changing evidence, error propagation and recovery, benchmark/metric limitations, evaluation controls, and measuring reliability alongside latency and usefulness.

## Research plan

The research question is: **When a requested product attribute is absent from the catalog, does a prior, correctly grounded answer about a different attribute increase unsupported target-attribute claims in the follow-up, and does bounded attribute lookup reduce that increase compared with fixed RAG?**

The specific contribution is a controlled, product-held-out context comparison: each pair uses the same product, missing target attribute, and final question. One item asks the question in isolation; the other first includes a fixed, source-correct answer about a different present attribute. We measure unsupported target claims and separately identify claims that carry over the earlier attribute value. This is a targeted diagnostic within established product QA and multi-turn RAG research, not a new general benchmark or a claim of global priority.

The paper and protocol cite neighboring work on product-listing hallucination detection, context-aware product QA, multi-turn RAG, and missing/conflicting product evidence. See [`paper/main.tex`](paper/main.tex), the comparison in [`docs/related_work.md`](docs/related_work.md), and the detailed protocol in [`docs/research_plan.md`](docs/research_plan.md). The matched-pair data instructions are in [`docs/dataset_protocol.md`](docs/dataset_protocol.md).

Study design:

1. Use selected structured metadata from [Amazon Berkeley Objects (ABO)](https://amazon-berkeley-objects.s3.us-east-1.amazonaws.com/index.html), under CC BY 4.0 with attribution and a description of transformations.
2. Build one matched isolated/follow-up pair per eligible product. Human review confirms the prior answer is source-correct and the target field is absent from the catalog snapshot.
3. Compare fixed lexical RAG and bounded agentic RAG as primary conditions using the same catalog snapshot and model settings. Keep direct closed-book answering as a descriptive secondary reference because it receives no catalog evidence.
4. The primary endpoint is the rate of examples with an unsupported claim for the missing target attribute. The primary contrast is the isolated-to-follow-up change for fixed RAG versus agentic RAG. Also measure cross-turn value carryover, target-specific abstention, retrieval behavior, latency, tokens, and cost.
5. Human-review and freeze the product-held-out test pairs before evaluation. Treat this repository as a study protocol until that process and the planned experiments are complete.

## Repository layout

```text
configs/                 versioned experiment defaults (no secrets)
data/{raw,interim,processed}/   local data only; ignored by Git
docs/                    protocol, timeline, and dataset/annotation notes
paper/                   CEURART manuscript and bibliography
src/safesearch/          JSONL loading, benchmark checks, metric aggregation
tests/                   lightweight deterministic checks for project utilities
```

## Setup

Python 3.11 or newer is recommended. From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

No model provider is required for data utilities. Add credentials only to `.env`; do not commit them. Read `docs/dataset_protocol.md`, download the ABO listing archive from the official dataset page into ignored `data/raw/abo/`, and retain the CC BY 4.0 attribution details. The earlier Amazon Reviews 2023 pilot remains outside this study pending a separate rights review.

## Quick start

```powershell
safesearch validate-benchmark data/examples/benchmark.jsonl
safesearch summarize-scores data/examples/scores.jsonl
python -m unittest discover -s tests -v
```

The example files are synthetic and are only for validating the scaffold. They are not experimental observations.

To generate local benchmark candidates from the ABO listing archive, run:

```powershell
safesearch build-candidates --abo-listings data/raw/abo/abo-listings.tar `
  --per-category 100 --seed 2027 --test-fraction 0.2 `
  --output data/interim/candidates.jsonl
safesearch validate-benchmark data/interim/candidates.jsonl
```

Candidate JSONL and its aggregate `.report.json` are ignored local artifacts. The report keeps aggregate counts and missingness only. **Do not evaluate on generated test candidates:** every test item must be human-reviewed first. Use `--require-reviewed-test` and `freeze-test` as the evaluation gate after annotation.

## Reproducibility and integrity

- Keep raw data, credentials, model responses, and large vector indexes out of Git. Track schemas, configs, code, aggregate tables, and a data manifest with source URL, access date, and checksums.
- Record model/version, prompt hash, decoding parameters, retriever/index version, agent/tool limits, hardware, timestamps, token counts, and estimated/observed cost for every run.
- Keep a blind submission copy without author-identifying acknowledgements or repository links. Check OpenReview's current instructions and the workshop page again before submitting.

## Status

The ABO normalizer, reproducible sampler, schema 1.1.0 matched-pair candidate builder, pair validation, and evaluation review gates are implemented. The existing 200-product, two-category, 651-candidate audit was produced before the matched-pair protocol and is not the current paired candidate count. Regenerating candidates and publishing a fresh aggregate audit is tracked in [issue #7](https://github.com/tanwirzaman/safe_search_ecir27/issues/7). Human review and test freezing remain outstanding, and no model runs or empirical results have been produced.
