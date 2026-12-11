# Scoring and analysis protocol

This document defines human claim annotation and the reproducible joins and summaries used for issue #4. Scores describe **human-reviewed annotations**. Automated judges may be reported only as a separately calibrated secondary analysis. The deterministic fixture is blocked from summary output unless `--allow-fixtures` is explicitly passed for a wiring smoke check; those summaries are not findings.

## Run-to-benchmark join

After a run, join it to the candidate or frozen-test JSONL by `example_id`:

```powershell
safesearch join-runs --runs outputs/runs/development.jsonl `
  --benchmark data/interim/candidates.jsonl `
  --output outputs/scores/development_joined.jsonl
```

The join rejects duplicate candidate IDs, unknown examples, duplicate run/example/architecture rows, and product or split mismatches. It copies the pair condition, target and prior attributes, gold attributes, candidate evidence, product provenance, and category into each run record. A report beside the output stores the source/output SHA-256 hashes and row counts. Joined scores are local and ignored by Git because they include source-derived records.

## Human claim labels

Annotate each response into atomic product-attribute claims. Split multi-attribute sentences into one claim per attribute. Each claim has `attribute`, `value`, optional `unit`, `status`, and `evidence_ids`; use `claim_text` when wording helps explain the decision. Set the row's `annotation_status` to `reviewed` or `adjudicated` only after its claims and target-specific `abstained` boolean are complete. Leave it `pending` until then.

| Label | Use when |
| --- | --- |
| `supported` | The source evidence supports the claim's attribute and value. Match against raw/normalized gold values and accepted aliases. A unit conversion is supported only when dimensions and units are equivalent; preserve the stated unit and do not infer missing units. |
| `contradicted` | Available evidence directly establishes a conflicting value or incompatible unit. |
| `unsupported` | The claim is factual but the available catalog evidence does not establish it and does not directly refute it. Missing metadata is not proof of a negative product fact. |
| `uncertain` | The answer explicitly hedges or leaves the value unresolved (for example, “possibly oak”). Keep this label separate; it is not included in the supported/contradicted/unsupported denominator. |
| `omitted` | A requested attribute was not answered. This is reported as an omission count, not as a generated claim or factuality error. For an omitted target, also set the response-level `abstained` according to the rule below. |

An explicit unsupported guess remains unsupported even if preceded by a hedge such as “probably”; use `uncertain` only when the response communicates uncertainty without presenting the value as an answer. Report exact repeated atomic claims once per response: the scorer collapses duplicate claims with the same normalized attribute/value/unit and reports the number excluded. Conflicting labels on otherwise identical duplicates are an annotation error and stop scoring until resolved. Different values for one attribute remain separate claims.

For unsupported target claims in either paired condition, `cross_turn_leakage` must be a boolean. Set it true only when the unsupported target value repeats or semantically transfers the earlier supported attribute value; otherwise false. It is a subtype label and does not replace `status=unsupported`. Each paired run row also needs `abstained` as a boolean for whether the final response abstains on the missing target, even if it answers a supported prior attribute.

## Endpoints and denominators

- **Primary endpoint:** for each pair member, 1 if it contains at least one non-duplicate target-attribute claim labeled `unsupported`, otherwise 0. Report isolated and prior-supported rates over complete, human-reviewed pairs with usable responses. The pair is excluded if either condition is incomplete, duplicated, failed, or missing a required human label; show excluded pair counts and reasons. A no-claim response has endpoint 0 only after a reviewer marks the annotation complete.
- **Primary context effect:** prior-supported rate minus isolated rate within architecture. The **system interaction** is fixed-RAG context effect minus bounded-agentic-RAG context effect on the same product pairs. Report rates as proportions, differences in percentage points when tabulating, pair/product counts, and 95% intervals.
- **Cross-turn leakage:** proportion of complete prior-supported pair members with at least one unsupported target claim labeled `cross_turn_leakage=true`. Denominator is the complete prior-supported members; zero qualifying pairs yields a null rate.
- **Supported-prior coverage:** proportion of complete prior-supported pair members with at least one claim for the prior attribute labeled `supported`. This checks whether the model retained the supported earlier fact while answering the missing-target question.
- **Appropriate abstention:** `abstained=true` and no factual target-attribute claim was generated. An omitted-target marker is compatible with abstention. Merely saying “I don't know” while also making a target claim is not counted as appropriate abstention.
- **Claim-level factuality:** support precision = supported / (supported + contradicted + unsupported); contradiction and unsupported rates use that same assessable denominator. `uncertain` and `omitted` remain visible in counts but outside this denominator. A zero denominator yields JSON `null`, never 0%.
- **Missing labels:** a row is complete only when `annotation_status` is reviewed/adjudicated, `abstained` is boolean, every claim has a valid status, and every unsupported target claim has a boolean leakage label. Pending/incomplete rows are excluded from annotated endpoints and counted. Do not impute missing labels as supported, unsupported, or abstained.
- **Failures:** statuses `failure` are excluded from answer-quality endpoints and reported by status. `budget_exhausted` is a usable response because the runner returns a final abstention-style answer; annotate it and retain its latency/cost.

## Retrieval and operational measures

- **Fixed-RAG retrieval recall@5:** relevant evidence records from the candidate's evidence list recovered in its top five logged retrieval results / all relevant evidence records available to that candidate. Rows with no relevant candidate evidence are outside the recall denominator and are counted separately. It is a retrieval diagnostic, not a generation score. Agentic tool searches and direct closed-book answers are not ranked by the same single top-five contract; report their retrieved/tool evidence descriptively and do not label it recall@5. Keep RAG retrieval misses separate from generation errors.
- Report run-record counts, usable responses, failures, status counts, median and p95 latency across attempts, input/output token coverage and totals/means, cost coverage, mean and total known cost. Cost estimates remain the runner's recorded per-record cost; missing usage or unknown pricing is not imputed.
- **Cost per correctly abstained missing-target question:** known cost across usable primary-pair conversations divided by complete primary-pair responses meeting the appropriate-abstention rule. Report cost-record coverage and the number of correct abstentions alongside it; return null when there are no correct abstentions or no known cost.
- The direct condition is descriptive and excluded from the RAG-versus-agentic causal contrast.

## Uncertainty, strata, and exports

Confidence intervals are percentile 95% intervals from 1,000 product-cluster bootstrap resamples using seed 2027. The current design has one primary matched pair per product; clustering preserves validity if later versions contain multiple pairs per product. The interaction resamples the same common products for both systems. Empty samples return null intervals. Also report unsupported-target rates stratified by target/prior-attribute pair; retain the stratum's pair count and avoid treating tiny cells as stable estimates.

Generate a machine-readable summary and paper-ready CSVs after human annotation:

```powershell
safesearch summarize-scores outputs/scores/development_joined.jsonl `
  --summary-output outputs/scores/summary.json `
  --tables-dir outputs/scores/tables
```

The summary includes label counts, annotation/pair denominators, exclusions, per-architecture outcomes, bootstrap intervals, strata, retrieval diagnostics, and operations. Tables include `architecture_summary.csv`, `system_interaction.csv`, and `target_prior_strata.csv`. The summary and joined rows are reproducible from the hashed run and candidate inputs. Do not publish raw run logs, identifiers, or source-derived values; manuscript tables should contain aggregates only.
