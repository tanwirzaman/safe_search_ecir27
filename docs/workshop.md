# SAFE-SEARCH @ ECIR 2027: workshop details

Source: [workshop home page](https://safe-search-workshop.github.io/ecir-2027/) and [submission guidelines](https://safe-search-workshop.github.io/ecir-2027/submit/), checked 10 December 2026. The page footer says it was last updated 23 November 2026. Recheck the live pages before submitting.

## Overview

**SAFE-SEARCH** means Safety, Accountability, Faithfulness, and Evaluation in Conversational Search. It is a half-day, in-person workshop at ECIR 2027, held at St Mary's Stadium, Southampton, UK. ECIR runs 21–25 March 2027; the workshop day is Thursday, 25 March.

The workshop addresses guardrails for multi-turn conversational search: intent changes or becomes adversarial across turns; retrieved content can steer generation or propagate prior errors; systems need to decide when to answer, clarify, correct, abstain, or refuse. The goal is to bring together IR, conversational search, NLP, recommender systems, and security researchers to develop a taxonomy of multi-turn failures, identify benchmark/evaluation gaps, and set priorities for guardrail research and shared tasks.

## Topics of interest

The site groups its topics into four areas:

### Safety and robustness

- Multi-turn attacks and evolving harmful intent, including jailbreaks, intent obfuscation, adversarial prompting, and attacks that exploit accumulated context.
- Security of retrieval/RAG pipelines: prompt injection, corpus poisoning, manipulated documents/sources, and defenses against unsafe information entering the pipeline.
- Safety of tools and search agents: unsafe planning/execution, inappropriate tool invocation, authorization/permission failures, cascading errors, and action constraints.
- Conversational context and memory: accumulated state, persistent/cross-session memory, context contamination, information leakage, and unsafe reuse.

### Accountability and responsible interaction

- Privacy and responsible personalization: collection, retention, updating, and use of conversational histories, preferences, profiles, and memories.
- Privacy-aware training, including noising/anonymizing personal data to prevent sensitive-data memorization.
- Sycophancy, over-reliance, selective exposure, user autonomy, and information access.
- Fairness, transparency, differential harms, hidden assumptions, and opaque decisions that emerge during interactions.

### Faithfulness and reliability

- Grounding across conversations: preserving support for claims, summaries, corrections, and citations as evidence/context changes.
- Uncertain, conflicting, or changing evidence: source disagreement, stale information, misinformation, manipulated evidence, and conflicts with model knowledge.
- Error propagation and recovery from early retrieval, interpretation, or generation failures.

### Evaluation and effective intervention

- Limitations in current datasets, benchmarks, metrics, and experimental setups for conversational safety/reliability.
- Missing interaction-level behavior, cumulative effects, and recovery capabilities.
- Biases, confounders, judge and annotator effects, model contamination, unrealistic attack assumptions, missing baselines, and experimental controls.
- Evaluation methodology: LLM-judge validity, human evaluation, adversarial/longitudinal evaluation, simulation, and jointly measuring safety, relevance, usefulness, latency, and user autonomy.
- Intervention/recovery: when to clarify, retrieve more, verify, correct, warn, abstain, refuse, or limit agent actions.
- Red teaming/deployment evidence, incident analysis, production failures, negative results, and operational lessons.

The project particularly fits grounding across turns, uncertainty when product evidence is missing, evaluation validity and controls, and reliability/latency measurement. The benchmark does not inject conflicting evidence.

## Call for papers and contribution types

The workshop invites methods, empirical studies, evaluations, datasets, benchmarks, systems, deployment experience, and forward-looking perspectives about safety and reliability in conversational information access. Work should consider risks across dialogue, retrieval, personalization, memory, generation, and tool use.

| Contribution | Length | Scope |
|---|---:|---|
| Original research | Short 5–9 pages; full 10–15 pages | New methods, findings, evaluations, or empirical analyses |
| Systems and applied | Short 5–9 pages; full 10–15 pages | Implemented systems, tools, datasets, benchmarks; deployment/design/evaluation detail encouraged |
| Experience reports | Short 5–9 pages; full 10–15 pages | Deployment lessons, incidents, failures, red teaming, operational trade-offs |
| Position and vision | Short 5–9 pages; full 10–15 pages | Research questions, frameworks, taxonomies, critiques, problem formulations, future directions |

Page limits exclude references. Papers must be in English, submitted as PDF, and use the single-column [CEURART template](https://www.overleaf.com/latex/templates/template-for-submissions-to-ceur-workshop-proceedings-ceur-ws-dot-org/wqyfdgftmcfw), following the [CEUR-WS submission guide](https://ceur-ws.org/HOWTOSUBMIT.html).

## Reviewing and publication

- At least two Program Committee members review each submission.
- Reviewing is double-blind.
- Reciprocal reviewing: at least one author of each submitted paper is required to review at least one other submission.
- Accepted research papers may be oral or posters, as decided by the PC.
- At least one author of every accepted contribution is expected to attend in person and present.
- The organizers plan archival publication in CEUR Workshop Proceedings, subject to eligibility.

## Dates and submission

All deadlines are 23:59 UTC−12:00 (Anywhere on Earth).

| Milestone | Date |
|---|---|
| Submissions open | 23 November 2026 |
| Paper submission deadline | 15 January 2027 |
| Acceptance notification | 23 February 2027 |
| Camera-ready deadline | 9 March 2027 |
| ECIR 2027 | 21–25 March 2027 |
| SAFE-SEARCH workshop | 25 March 2027 |

Submit through the [SAFE-SEARCH OpenReview venue](https://openreview.net/group?id=ECIR/2027/Workshop/SAFE-SEARCH). Questions go to [safe-search-workshop@googlegroups.com](mailto:safe-search-workshop@googlegroups.com).

## Tentative program

Times are provisional and may shift with the ECIR schedule.

| Time | Session |
|---|---|
| 09:00–09:10 | Welcome and workshop goals |
| 09:10–09:40 | Academic keynote: Emine Yilmaz, University College London |
| 09:40–10:10 | Spotlight talks from accepted contributions |
| 10:10–10:30 | Coffee break |
| 10:30–11:15 | Poster session |
| 11:15–11:45 | Industry keynote: Sumit Bhatia, Adobe Research |
| 11:45–12:30 | Invited panel and community discussion |

**Emine Yilmaz** is a UCL Professor of Computer Science leading the Web Intelligence Group; her work spans IR, conversational search, and evaluation. **Sumit Bhatia** is a Research Manager at Adobe Research leading IR and NLP research; his work spans RAG, conversational AI, agentic systems, knowledge graphs, and multimodal retrieval.

## Organizers

- Shasvat Desai — Walmart Global Tech, USA
- Utshab Kumar Ghosh — Missouri University of Science and Technology, USA
- Ozel Yilmazel — University of Massachusetts Amherst, USA
- Rheeya Uppaal — University of Wisconsin–Madison, USA
- Vijeta Deshpande — University of Massachusetts Lowell, USA
- Keigo Sakurai — Hokkaido University, Japan
- Utkarsh Porwal — Apple, USA
- Shubham Chatterjee — Missouri University of Science and Technology, USA
- Tracy Holloway King — Adobe, USA
- Debasis Ganguly — University of Glasgow, UK

## Fit of the proposed paper

The paper is best positioned as **original research** or **systems and applied** work, depending on whether its primary contribution is the controlled empirical comparison or the implemented benchmark/system. Its product-grounded attribute-level evaluation directly addresses faithfulness and benchmark/metric gaps. To strengthen fit, retain multi-turn follow-ups and unanswerable/conflicting-evidence cases; report abstention/recovery behavior in addition to accuracy, latency, and cost; document judge/annotator controls and limitations.
