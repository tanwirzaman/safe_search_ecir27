# Related-work overlap review

**Review date:** 2026-12-10. This is a targeted search, not an exhaustive systematic review and not proof of global priority.

| Work | Existing overlap | Boundary of this study |
|---|---|---|
| Jiang et al., *Hallucination Detection in LLM-enriched Product Listings* (ECNLP 2024) | Detects unsupported generated product attributes and evaluates at attribute level. | Detects hallucinations in listing-enrichment outputs; this study evaluates conversational answers across answer architectures. |
| Deng et al., *Product Question Answering in E-Commerce: A Survey* (ACL 2023) | Surveys product QA tasks, datasets, and evaluation. | Treat as foundational coverage; do not claim product QA evaluation is new. |
| Liu et al., *ECKGBench* (2025) | Generates e-commerce knowledge questions from a knowledge graph and evaluates language models with domain expertise, human annotation, and verification. | Focuses on knowledge questions and model knowledge, rather than dialogue answers grounded in a product-held-out catalog. |
| Tangarajan et al., *Contextually Aware E-Commerce Product Question Answering using RAG* (2025) | Uses conversational context and product information in a RAG product-QA framework, with proposed evaluation metrics. | Studies a RAG framework; this project compares closed-book, fixed-RAG, and bounded-agentic conditions using claim labels and operational measures. |
| Ye et al., *ProductAgent / PROCLARE* (EMNLP Industry 2025) | Multi-turn product search, product facets, clarification, tool use, and a conversational shopping benchmark. | Evaluates clarification-driven retrieval/recommendation quality, not truth support for each answer claim. |
| CRA-Bench (2026 release) | Amazon Reviews 2023, ambiguous intent, multi-turn shopping agents, and tool-based retrieval. | Centers on recovering user intent and recommending products, rather than attribute-answer factuality. |
| WebMall interface comparison (2026) | Compares e-commerce agent interfaces including RAG and reports task success, time, and token-based cost. | Evaluates simulated shopping/search/transaction tasks, not claim-level factuality in product QA. |
| Shan et al., *EviBench* (arXiv, 2026) | Product QA, attribute identification, evidence attribution, missing/conflicting evidence, and abstention. | Uses multimodal Chinese livestream evidence and studies evidence-state decisions/training. This study is text-only structured catalog metadata and compares answer-system conditions. |

## Positioning rule

Do not claim “first benchmark,” “first e-commerce hallucination evaluation,” or “first conversational product QA system.” State the narrow contribution as a controlled empirical comparison of three answer-system conditions on text-only product-attribute conversations, measuring atomic claim support together with coverage, abstention, latency, and cost. The claim remains provisional until the search is refreshed immediately before submission.

## Sources

- [Jiang et al. 2024](https://aclanthology.org/2024.ecnlp-1.4/)
- [Deng et al. 2023](https://aclanthology.org/2023.acl-long.667/)
- [ECKGBench, arXiv:2503.15990](https://arxiv.org/abs/2503.15990)
- [Tangarajan et al. 2025, arXiv:2508.01990](https://arxiv.org/abs/2508.01990)
- [ProductAgent, EMNLP Industry 2025](https://aclanthology.org/2025.emnlp-industry.25/)
- [CRA-Bench dataset card](https://huggingface.co/datasets/l1i1p/CRA-Bench)
- [WebMall interface comparison](https://wbsg-uni-mannheim.github.io/WebMall-Interfaces/)
- [EviBench, arXiv:2611.39498](https://arxiv.org/abs/2611.39498)
