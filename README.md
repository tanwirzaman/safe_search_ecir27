# When Catalog Fields Are Missing: Cross-Turn Attribute Leakage in Conversational Product QA

Research project targeting the SAFE-SEARCH workshop at ECIR 2027. The study tests whether a correct prior answer about one product attribute increases unsupported claims about a different, missing attribute in a follow-up, and whether bounded attribute lookup reduces the effect compared with fixed RAG. It uses matched, human-reviewed Amazon Berkeley Objects (ABO) examples. It builds on product-hallucination, product-QA, and multi-turn RAG research; it does not claim those broader problems are new.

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

The working protocol is in [`docs/research_plan.md`](docs/research_plan.md), the overlap review is in [`docs/related_work.md`](docs/related_work.md), and the matched-pair data instructions are in [`docs/dataset_protocol.md`](docs/dataset_protocol.md). Existing product hallucination, e-commerce QA, and multi-turn RAG work is cited directly; our proposed contribution is a controlled missing-field context manipulation that tests cross-turn attribute-value carryover. This is a protocol until human review and experiments are complete.

Study design:

1. Use metadata-only fields from [Amazon Berkeley Objects (ABO)](https://amazon-berkeley-objects.s3.us-east-1.amazonaws.com/index.html), under CC BY 4.0 with attribution and change notices.
2. For each eligible product, create matched isolated and prior-supported-attribute questions with the same missing target and final query. The prior assistant answer is a fixed reviewed source value.
3. Compare fixed lexical RAG and bounded agentic RAG as primary conditions on the same catalog snapshot. Keep direct closed-book answering as a descriptive secondary reference.
4. Measure unsupported target claims, cross-turn carryover of the prior value, appropriate abstention, latency, and API cost. Human-review and freeze test pairs before evaluation.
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

The ABO normalizer, reproducible sampler, candidate builder, and evaluation review gates are implemented. The official 83 MB archive was audited and produced a 200-product, two-category sample with 651 pending question candidates. Human review and test freezing remain outstanding. No model runs or empirical results have been produced.
