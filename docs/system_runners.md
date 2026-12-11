# System runners

## Provider and model snapshot

The initial study configuration uses the OpenAI Responses API and requests model ID `gpt-6.2-sol` for all three conditions. The [model documentation](https://developers.openai.com/api/docs/models/gpt-6.2-sol) lists this ID and the Responses endpoint. The adapter records both the requested ID and the model ID returned by each response, since the provider may expose a moving model alias. Freeze the requested ID, returned ID, prompt, and settings before held-out evaluation; recheck model availability and the current price page on that date.

As checked on 11 December 2026, the [official OpenAI pricing page](https://platform.openai.com/pricing/) lists standard short-context rates of **$2.00 per million input tokens** and **$10.00 per million output tokens** for `gpt-6.2-sol`. This is an initial cost estimate; the run manifest records the price source and check date. Cached, long-context, or special processing rates are not used in the estimate.

Live access requires an OpenAI API project with model access and billing enabled. Provide a project API key through the `OPENAI_API_KEY` environment variable. The runner uses Python's standard library to call the Responses API, so no provider SDK or additional runtime dependency is needed. It never writes the key or request bodies to output files. Do not put credentials in configs or tracked files.

## Conditions and controls

- **direct** is a secondary descriptive baseline. It receives only the product ID and dialogue, with no catalog evidence.
- **rag** is the primary fixed baseline. It retrieves up to five structured evidence records using lexical token overlap, with an exact product-ID match boost.
- **agentic_rag** is the primary adaptive condition. The model can call `product_search` and `attribute_lookup`, up to three tool calls and four total decision steps. Tool results are logged. A budget-exhausted agent returns an explicit abstention-style fallback and is marked as such.

The model ID, reasoning effort (`medium`), output-token cap (256), base answering instructions, and catalog snapshot are shared. The [GPT-6.2 integration guide](https://developers.openai.com/api/docs/guides/latest-model) says to omit `temperature` from Responses requests. The agent's intermediate action selection uses a JSON action contract with the same model and decoding settings; its final response is text. The RAG systems receive the same explicit missing-field message: `not provided in source snapshot`. It does not imply that the product lacks the property. The direct condition receives no such evidence.

The local catalog index is reconstructed from structured evidence and gold fields in records belonging to the selected split only. This prevents a development run from indexing held-out product records. The fixed and agentic systems are complete configurations, so the architecture comparison does not isolate an agent loop from retrieval policy.

## Run commands

Run the deterministic synthetic fixture without an API key or network access:

```powershell
safesearch run-systems `
  --benchmark data/examples/benchmark.jsonl `
  --split development `
  --dry-run `
  --output outputs/runs/fixture.jsonl
```

For a live development run, first set `OPENAI_API_KEY` in the current shell from a secure source, then run:

```powershell
safesearch run-systems `
  --benchmark data/interim/candidates.jsonl `
  --split development `
  --model gpt-6.2-sol `
  --output outputs/runs/development.jsonl
```

The default request limiter is 60 requests per minute. Retryable HTTP responses (408, 409, 429, and 5xx) and transient network errors receive at most five attempts with bounded exponential backoff. Each record logs observed latency, usage tokens, estimated cost when usage and returned model ID match the recorded pricing snapshot, retrieved evidence, tool trace, request IDs, and failures. Output records use [`schemas/system_run_v1.schema.json`](../schemas/system_run_v1.schema.json); the adjacent manifest stores input, prompt, and run-configuration hashes. Run files and manifests live under ignored `outputs/runs/`.

Test runs are blocked unless the input is a test-only frozen JSONL with an adjacent `.manifest.json` produced by `freeze-test`, all test items are human-reviewed, and the manifest hash matches the exact file. For example, after issue #3 completes review:

```powershell
safesearch run-systems `
  --benchmark data/processed/test_frozen.jsonl `
  --split test `
  --model gpt-6.2-sol `
  --output outputs/runs/test.jsonl
```

The fixture is only for checking wiring and output shape. It is not a network/API request or model run and must never be reported as a study result. Its manifest counts deterministic fixture calls separately from live API requests.

After a real run, use `safesearch join-runs` to attach candidate metadata, gold attributes, and evidence provenance. Human-label claims and response abstention before calling `safesearch summarize-scores`; see [`metric_scoring.md`](metric_scoring.md) for status definitions, denominator rules, bootstrap intervals, and aggregate table exports. Synthetic fixtures are blocked from score summaries unless the explicit smoke-check flag is used.
