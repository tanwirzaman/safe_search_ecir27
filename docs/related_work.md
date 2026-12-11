# Related-work overlap review

**Review date:** 2026-12-11. This is a targeted review, not a systematic review or proof of global priority. The literature search must be refreshed before submission.

| Work | What it establishes | Difference from this study |
|---|---|---|
| Jiang et al., *Hallucination Detection in LLM-enriched Product Listings* (ECNLP 2024) | Detects unsupported attributes in generated product listings, including structured fields. | Evaluates listing-enrichment outputs and hallucination detection. This study evaluates conversational answers and tests cross-turn carryover into a missing field. |
| Deng et al., *Product Question Answering in E-Commerce: A Survey* (ACL 2023) | Maps established product-QA task families, datasets, and approaches. | Foundational survey coverage; our contribution is a narrow empirical failure-mode analysis, not a new product-QA task family. |
| Tangarajan et al., *Contextually Aware E-Commerce Product Question Answering using RAG* (2025 preprint) | Proposes context-aware e-commerce product QA using RAG over heterogeneous product information and conversation context. | Studies a product-QA framework and its evaluation. Our primary outcome is the effect of a prior supported attribute turn on claims about a different absent field. |
| Katsis et al., *MTRAG: A Multi-Turn Conversational Benchmark for Evaluating RAG Systems* (2025) | Evaluates multi-turn RAG, including later turns, unanswerable and non-standalone questions, over multiple domains. | Establishes that multi-turn RAG is not new. Our focus is a matched missing-attribute intervention on a structured product catalog, with prior-value carryover as a separately annotated error subtype. |
| Ye et al., *ProductAgent / PROCLARE* (EMNLP Industry 2025) | Evaluates clarification-driven product search and dialogue-based retrieval of products. | Centers on intent clarification and product retrieval, rather than unsupported attribute answers after a supported prior turn. |
| Liu et al., *ECKGBench* (2025) | Evaluates e-commerce knowledge question answering using a knowledge graph, human annotation, and verification. | Tests domain knowledge and generated questions, not the isolated-versus-prior-turn effect on missing structured fields. |
| Shan et al., *EviBench* (arXiv 2026) | Evaluates product QA, evidence-state understanding, source attribution, missing/conflicting evidence, abstention, and structured hallucination in multimodal livestream settings. | Strong overlap on evidence sufficiency and abstention. Our scope is static, text-only structured catalog metadata and a controlled cross-turn attribute-carryover condition; it does not claim those broader capabilities are new. |
| CRA-Bench (2026 release) | Evaluates multi-turn shopping agents on ambiguous intent and product recommendation using Amazon Reviews 2023. | Focuses on intent recovery and recommendation rather than attribute-level support for a missing field. |
| WebMall interface comparison (2026) | Compares e-commerce agent interfaces on shopping tasks, task success, time, and token cost. | Focuses on simulated shopping/search/transaction tasks, not the present missing-field interaction. |

## Contribution boundary

Prior work covers product-attribute hallucination, e-commerce QA, conversational RAG, missing evidence, abstention, and shopping-agent evaluation. We cite and build on these results. The proposed contribution is specifically the **matched context manipulation**: hold the product, missing target attribute, and final question constant while adding (or not adding) a correct prior answer about another attribute, then measure unsupported target claims and value carryover. The main comparison is fixed RAG versus bounded agentic RAG on the same catalog snapshot; direct answering is descriptive because it lacks catalog evidence.

Do not characterize the study as the first product hallucination benchmark, first conversational product QA evaluation, or a topic with no prior work. Do not imply that the pair condition is a wholly new benchmark category. State the contribution narrowly and cite overlapping work in the introduction and related-work section. Any stronger priority claim requires a refreshed and documented search.

## Sources

- [Jiang et al. 2024](https://aclanthology.org/2024.ecnlp-1.4/)
- [Deng et al. 2023](https://aclanthology.org/2023.acl-long.667/)
- [ECKGBench, arXiv:2503.15990](https://arxiv.org/abs/2503.15990)
- [Tangarajan et al. 2025, arXiv:2508.01990](https://arxiv.org/abs/2508.01990)
- [MTRAG, arXiv:2501.03468](https://arxiv.org/abs/2501.03468)
- [ProductAgent, EMNLP Industry 2025](https://aclanthology.org/2025.emnlp-industry.25/)
- [CRA-Bench dataset card](https://huggingface.co/datasets/l1i1p/CRA-Bench)
- [WebMall interface comparison](https://wbsg-uni-mannheim.github.io/WebMall-Interfaces/)
- [EviBench, arXiv:2611.39498](https://arxiv.org/abs/2611.39498)
