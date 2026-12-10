# Research plan

## Problem and contribution

E-commerce assistants answer questions about product properties over multiple turns. A fluent answer can still be wrong on one decisive facet (for example, material or compatibility), and product records are incomplete or ambiguous. The proposed study evaluates factuality at the product-attribute/claim level and tests how answer architecture affects factuality, coverage, abstention, latency, and cost.

Potential contribution, contingent on execution: a source-grounded conversational product QA benchmark with attribute-level annotations; a controlled comparison of direct LLM, RAG, and agentic RAG; and an analysis of unsupported/contradicted claims and operational trade-offs. Novelty must be checked against related work before making a priority claim.

## Research questions

- **RQ1:** How do direct answering, fixed RAG, and agentic RAG differ in attribute-level support, contradiction, and unsupported-claim rates?
- **RQ2:** What factuality/coverage/abstention trade-offs arise for missing, ambiguous, or conflicting product attributes and for follow-up turns?
- **RQ3:** How do retrieval quality, conversation length, and question type relate to answer factuality?
- **RQ4:** What are the latency and API cost trade-offs at matched quality and under a fixed tool-call budget?

## Dataset and benchmark

Use a manageable, stratified product sample from public Amazon product metadata (Amazon Reviews 2023 is the initial candidate). Freeze the source snapshot and record its URL, access date, exact files, checksums, and applicable terms. The dataset is large; begin with two metadata-rich product categories and a capped sample, then revise only before test evaluation.

For each product, retain only fields needed to ask/answer questions. Normalize fields into atomic attributes with original text, normalized value, unit, source field, and provenance. Preserve missingness and conflicting values explicitly. Treat price as a dated snapshot. Do not use customer review claims as product truth in the primary experiment; optionally analyze them separately as noisy evidence.

Create multi-turn question sets covering single-attribute lookup, multi-attribute synthesis, comparisons, follow-ups with references to prior turns, unanswerable questions, and ambiguous/conflicting evidence. Each answer key records the expected attribute/value, evidence span or source field, answerability, acceptable normalization/aliases, and whether abstention or clarification is appropriate. Use train/development versus held-out test products; avoid product leakage across splits. Human-check generated questions and answer keys before evaluating models.

## Systems and controls

1. **Direct LLM:** question and conversation history with no external product evidence; product identity/context is held constant and explicitly documented.
2. **RAG:** same LLM and prompt family, with a fixed retriever over product records and a pre-registered top-k. Log retrieved passages and ranks.
3. **Agentic RAG:** same model family and evidence store, with bounded search/lookup tools, maximum steps/calls, and trace logging. Freeze tools and stopping rules before test evaluation.

Use matched decoding and output budgets. Record any unavoidable differences. Evaluate all systems on identical conversations and product splits. Include a retrieval oracle or evidence-only upper bound if resources permit. Use paired statistical comparisons with product-level resampling and confidence intervals; report category-level results where sample size allows.

## Metrics

Annotate answer claims against the frozen catalog snapshot. Each atomic claim receives one of `supported`, `contradicted`, `unsupported`, `uncertain`, or `omitted`, with evidence IDs where possible. Report at minimum:

- Attribute support precision: supported claims / all assessable emitted claims.
- Contradiction rate: contradicted claims / all assessable emitted claims.
- Unsupported-claim rate: unsupported claims / all assessable emitted claims.
- Attribute coverage/recall: correctly answered gold attributes / answerable gold attributes.
- Abstention quality: appropriate abstention on unanswerable cases and unnecessary abstention on answerable cases.
- Evidence citation precision/recall when systems cite evidence; retrieval recall@k for RAG systems.
- End-to-end median and p95 latency, input/output tokens, API cost per conversation, and cost per supported attribute.

Specify handling of empty answers, duplicates, hedges, units, and contradictory metadata before scoring. Report micro and macro averages, stratification by attribute/type/turn, and uncertainty. LLM judges may assist claim extraction/classification but must be calibrated on a human double-annotated sample and must not be treated as ground truth without validation. Report agreement and adjudication.

## Analysis and validity

Primary comparisons are paired across the same test conversations. Include bootstrap confidence intervals and effect sizes, not only p-values. Analyze architecture × question type, architecture × turn count, and evidence-availability effects. Track retrieval failures separately from generation failures. Discuss dataset representativeness, catalog snapshot staleness, synthetic-question artifacts, judge/annotator bias, benchmark leakage, and model/version drift.

## Decisions to lock before test runs

- Dataset snapshot, category sample, number of products/questions, and split seed.
- Question authoring (human, model-assisted, or hybrid) and quality-control process.
- Model/provider/version, prompts, retrieval index/configuration, agent tools and budgets.
- Annotation handbook, number of annotators, adjudication, judge calibration, and metric definitions.
- Statistical analysis, exclusions, and exact reporting tables.

Document changes in `docs/decisions.md` before looking at test results.
