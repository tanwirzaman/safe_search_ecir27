# Evaluating Attribute-Level Hallucinations in LLM-Powered E-Commerce Conversational Search

Research project targeting the SAFE-SEARCH workshop at ECIR 2027. The study compares direct LLM answering, retrieval-augmented generation (RAG), and agentic RAG on product-grounded conversational questions, measuring attribute-level factuality alongside latency and cost.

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

The working study plan is in [`docs/research_plan.md`](docs/research_plan.md); the 3–4 week execution schedule is in [`docs/timeline.md`](docs/timeline.md). The protocol is deliberately framed as a proposal until data selection, annotation, and experiments have been completed. Do not report expected outcomes as findings.

Initial design:

1. Build a product-grounded question/answer benchmark from public product metadata (Amazon Reviews 2023 is the current candidate), with source-backed attribute values, conversational follow-ups, and explicit answerability/abstention cases.
2. Compare a direct LLM baseline, a fixed retriever + LLM RAG baseline, and an agentic RAG system under matched model, evidence, token, and tool budgets where possible.
3. Evaluate claim/attribute support, contradiction, unsupported claims, coverage, abstention, and evidence citation, plus end-to-end latency and cost.
4. Report dataset provenance, category/split construction, annotation agreement, judge calibration, uncertainty, and reproducible run configuration.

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

No model provider is required for the data utilities. Add credentials only to `.env`; do not commit them. No Amazon dataset is downloaded by setup. Read `docs/dataset_protocol.md` first, verify the dataset's current access terms and permitted redistribution, then place files under `data/raw/`.

## Quick start

```powershell
safesearch validate-benchmark data/examples/benchmark.jsonl
safesearch summarize-scores data/examples/scores.jsonl
python -m unittest discover -s tests -v
```

The example files are synthetic and are only for validating the scaffold. They are not experimental observations.

To generate local benchmark candidates from the authorized pilot, run:

```powershell
safesearch build-candidates `
  --input Electronics=data/raw/pilot/Electronics_first500.jsonl `
  --input Home_and_Kitchen=data/raw/pilot/Home_and_Kitchen_first500.jsonl `
  --max-products 500 --seed 2027 --test-fraction 0.2 `
  --output data/interim/candidates.jsonl
safesearch validate-benchmark data/interim/candidates.jsonl
```

Candidate JSONL and its aggregate `.report.json` are ignored local artifacts. The report keeps counts and missingness only. **Do not evaluate on generated test candidates:** human review and rights review must be completed first. Use `--require-reviewed-test` as the evaluation gate after annotation.

## Reproducibility and integrity

- Keep raw data, credentials, model responses, and large vector indexes out of Git. Track schemas, configs, code, aggregate tables, and a data manifest with source URL, access date, and checksums.
- Record model/version, prompt hash, decoding parameters, retriever/index version, agent/tool limits, hardware, timestamps, token counts, and estimated/observed cost for every run.
- Keep a blind submission copy without author-identifying acknowledgements or repository links. Check OpenReview's current instructions and the workshop page again before submitting.

## Status

Project scaffold only: no benchmark, model runs, or empirical results have been produced yet.
