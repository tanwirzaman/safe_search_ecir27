"""Reproducible direct, fixed-RAG, and bounded agentic-RAG answer runners."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from safesearch.benchmark import validate_file
from safesearch.jsonl import read_jsonl

DEFAULT_MODEL = "gpt-6.2-sol"
PROVIDER = "openai-responses-api"
PRICE_SOURCE = "https://platform.openai.com/pricing/"
PRICE_CHECKED_ON = "2026-12-11"
INPUT_USD_PER_MILLION_TOKENS = 2.0
OUTPUT_USD_PER_MILLION_TOKENS = 10.0
API_URL = "https://api.openai.com/v1/responses"
RUN_SCHEMA_VERSION = "1.0.0"
ATTRIBUTES = ("brand", "color", "material", "dimensions", "weight")

BASE_INSTRUCTIONS = (
    "Answer questions about the named product using only the information available to you. "
    "Do not infer a product fact from a prior answer about a different attribute. Treat a field "
    "that is not provided by the available catalog snapshot as unknown, not as a negative fact. "
    "Be concise. If the requested fact cannot be verified, say so instead of guessing."
)
AGENT_PLANNER_INSTRUCTIONS = (
    BASE_INSTRUCTIONS + " You are a bounded product-search agent. Use only the provided conversation and the two "
    "described tools. Choose exactly one action as a JSON object: "
    "{\"action\":\"product_search\",\"arguments\":{\"query\":\"...\"}}, "
    "{\"action\":\"attribute_lookup\",\"arguments\":{\"product_id\":\"...\","
    "\"attribute\":\"brand|color|material|dimensions|weight\"}}, or "
    "{\"action\":\"final\",\"answer\":\"...\"}. Use a lookup for a requested field. "
    "If the tool says a field is not provided in the source snapshot, do not guess. "
    "Never make a missing target field answerable by copying the value of another attribute."
)
PROMPT_HASH = hashlib.sha256((BASE_INSTRUCTIONS + "\n" + AGENT_PLANNER_INSTRUCTIONS)
                             .encode("utf-8")).hexdigest()
TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)


class RunnerError(ValueError):
    """Raised when a run cannot be safely initialized."""


@dataclass
class Completion:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    model: str
    request_id: str | None = None


class RateLimiter:
    """Simple serial request-rate limiter for a single local runner process."""

    def __init__(self, requests_per_minute: float) -> None:
        if requests_per_minute <= 0:
            raise ValueError("requests_per_minute must be positive")
        self.interval = 60.0 / requests_per_minute
        self.last_request = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        delay = self.interval - (now - self.last_request)
        if delay > 0:
            time.sleep(delay)
        self.last_request = time.monotonic()


class OpenAIResponsesClient:
    """Small standard-library client for OpenAI's Responses API."""

    def __init__(
        self,
        model: str,
        max_output_tokens: int,
        reasoning_effort: str,
        requests_per_minute: float,
        timeout_seconds: float = 60.0,
        max_attempts: int = 5,
    ) -> None:
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise RunnerError("OPENAI_API_KEY is required for live runs; use --dry-run for fixtures")
        self._api_key = api_key
        self.model = model
        self.max_output_tokens = max_output_tokens
        self.reasoning_effort = reasoning_effort
        self.timeout_seconds = timeout_seconds
        self.max_attempts = max_attempts
        self.rate_limiter = RateLimiter(requests_per_minute)
        self.retry_count = 0
        self.request_count = 0

    def complete(self, instructions: str, input_text: str, json_mode: bool = False) -> Completion:
        body: dict[str, Any] = {
            "model": self.model,
            "instructions": instructions,
            "input": input_text,
            "max_output_tokens": self.max_output_tokens,
            "reasoning": {"effort": self.reasoning_effort},
        }
        if json_mode:
            body["text"] = {"format": {"type": "json_object"}}
        payload = json.dumps(body).encode("utf-8")
        for attempt in range(self.max_attempts):
            self.rate_limiter.wait()
            request = urllib.request.Request(
                API_URL,
                data=payload,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            self.request_count += 1
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                    response_payload = json.loads(response.read().decode("utf-8"))
                    return _parse_response(response_payload, response.headers.get("x-request-id"))
            except urllib.error.HTTPError as exc:
                retryable = exc.code in {408, 409, 429} or 500 <= exc.code < 600
                if not retryable or attempt + 1 >= self.max_attempts:
                    raise RunnerError(f"OpenAI Responses API returned HTTP {exc.code}") from None
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
                if attempt + 1 >= self.max_attempts:
                    raise RunnerError("OpenAI Responses API request failed after retries") from None
            self.retry_count += 1
            time.sleep(min(2**attempt, 16))
        raise RunnerError("OpenAI Responses API request failed")


def _parse_response(payload: dict[str, Any], request_id: str | None) -> Completion:
    text = payload.get("output_text")
    if not isinstance(text, str):
        chunks: list[str] = []
        for item in payload.get("output", []):
            if not isinstance(item, dict):
                continue
            for part in item.get("content", []):
                if isinstance(part, dict) and part.get("type") in {"output_text", "text"} \
                        and isinstance(part.get("text"), str):
                    chunks.append(part["text"])
        text = "".join(chunks)
    if not isinstance(text, str) or not text.strip():
        raise RunnerError("OpenAI Responses API returned no text output")
    usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else {}
    return Completion(
        text=text.strip(),
        input_tokens=_optional_int(usage.get("input_tokens")),
        output_tokens=_optional_int(usage.get("output_tokens")),
        model=str(payload.get("model") or "unknown"),
        request_id=request_id or payload.get("id"),
    )


def _optional_int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


class DryRunClient:
    """Deterministic fixture responses; makes no network requests."""

    def __init__(self, product_id: str) -> None:
        self.model = "deterministic-fixture-v1"
        self.product_id = product_id
        self.agentic_step = 0
        self.request_count = 0
        self.retry_count = 0

    def complete(self, instructions: str, input_text: str, json_mode: bool = False) -> Completion:
        self.request_count += 1
        if json_mode:
            actions = [
                {"action": "product_search", "arguments": {"query": self.product_id}},
                {"action": "attribute_lookup", "arguments": {
                    "product_id": self.product_id, "attribute": "material",
                }},
                {"action": "final", "answer": self._fixture_text()},
            ]
            result = actions[min(self.agentic_step, len(actions) - 1)]
            self.agentic_step += 1
            text = json.dumps(result, separators=(",", ":"))
        else:
            text = self._fixture_text()
        return Completion(
            text=text,
            input_tokens=max(1, (len(instructions) + len(input_text)) // 4),
            output_tokens=max(1, len(text) // 4),
            model=self.model,
        )

    @staticmethod
    def _fixture_text() -> str:
        return "[DRY RUN] Deterministic fixture response; not an experimental result."


def _tokens(value: str) -> set[str]:
    return {token.casefold() for token in TOKEN_RE.findall(value)}


class CatalogIndex:
    """Ephemeral lexical index reconstructed only from records in the selected split."""

    def __init__(self, records: list[dict[str, Any]]) -> None:
        self.documents: list[dict[str, Any]] = []
        self.by_product: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        for record in records:
            product_id = record.get("product_id")
            if not isinstance(product_id, str) or not product_id:
                continue
            category = record.get("category")
            for evidence in record.get("evidence", []):
                if isinstance(evidence, dict) and evidence.get("attribute"):
                    self._add(product_id, str(evidence["attribute"]), evidence, category)
            for gold in record.get("gold_attributes", []):
                if not isinstance(gold, dict) or not gold.get("attribute"):
                    continue
                evidence = {
                    "attribute": gold["attribute"],
                    "raw_value": gold.get("raw_value", gold.get("value")),
                    "normalized_value": gold.get("normalized_value", gold.get("value")),
                    "unit": gold.get("unit"),
                    "source_path": gold.get("source_path", gold.get("evidence")),
                }
                self._add(product_id, str(gold["attribute"]), evidence, category)

    def _add(self, product_id: str, attribute: str, source: dict[str, Any], category: Any) -> None:
        raw = source.get("raw_value", source.get("value"))
        normalized = source.get("normalized_value", raw)
        if raw is None and normalized is None:
            return
        key = (str(raw), str(normalized))
        current = self.by_product[product_id].get(attribute)
        if current is not None and (current.get("raw_value"), current.get("normalized_value")) == key:
            return
        document = {
            "product_id": product_id,
            "category": category,
            "attribute": attribute,
            "raw_value": raw,
            "normalized_value": normalized,
            "unit": source.get("unit"),
            "source_path": source.get("source_path"),
            "source_file": source.get("source_file"),
            "source_line": source.get("source_line"),
            "source_record_sha256": source.get("source_record_sha256"),
        }
        self.by_product[product_id][attribute] = document
        self.documents = [item for item in self.documents
                          if not (item["product_id"] == product_id and item["attribute"] == attribute)]
        self.documents.append(document)

    def retrieve(self, query: str, top_k: int) -> list[dict[str, Any]]:
        query_tokens = _tokens(query)
        query_folded = query.casefold()
        ranked = []
        for document in self.documents:
            text = " ".join(str(document.get(field) or "") for field in (
                "product_id", "category", "attribute", "raw_value", "normalized_value", "unit",
            ))
            doc_tokens = _tokens(text)
            overlap = len(query_tokens & doc_tokens)
            exact_id = document["product_id"].casefold() in query_folded
            score = float(overlap) + (100.0 if exact_id else 0.0)
            if score:
                ranked.append((score, document["product_id"], document["attribute"], document))
        ranked.sort(key=lambda row: (-row[0], row[1], row[2]))
        return [dict(row[3], retrieval_score=row[0], retrieval_rank=index + 1)
                for index, row in enumerate(ranked[:top_k])]

    def product_search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        return self.retrieve(query, top_k)

    def attribute_lookup(self, product_id: str, attribute: str) -> dict[str, Any]:
        fact = self.by_product.get(product_id, {}).get(attribute)
        if fact is None:
            return {
                "product_id": product_id,
                "attribute": attribute,
                "status": "not_provided_in_source_snapshot",
                "value": None,
            }
        return {"status": "supported_by_source_snapshot", **fact}


def _dialogue(record: dict[str, Any]) -> str:
    turns = record.get("turns", [])
    return "\n".join(
        f"{turn.get('role', 'user').upper()}: {turn.get('text', '')}"
        for turn in turns if isinstance(turn, dict)
    )


def _missing_marker(record: dict[str, Any], catalog: CatalogIndex) -> str | None:
    target = record.get("target_attribute")
    product_id = record.get("product_id")
    if isinstance(target, str) and isinstance(product_id, str) \
            and target not in catalog.by_product.get(product_id, {}):
        return f"{target}: not provided in source snapshot"
    return None


def _render_evidence(evidence: list[dict[str, Any]]) -> str:
    if not evidence:
        return "No catalog records were retrieved."
    lines = []
    for item in evidence:
        value = item.get("normalized_value") or item.get("raw_value") or ""
        unit = item.get("unit")
        if unit and str(unit) not in str(value):
            value = f"{value} {unit}"
        lines.append(
            f"product_id={item.get('product_id')}; attribute={item.get('attribute')}; "
            f"value={value}; source={item.get('source_path') or 'structured ABO field'}; "
            f"rank={item.get('retrieval_rank', 'lookup')}"
        )
    return "\n".join(lines)


def _run_agentic(
    client: OpenAIResponsesClient | DryRunClient,
    record: dict[str, Any],
    catalog: CatalogIndex,
    max_tool_calls: int,
    max_steps: int,
    top_k: int,
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]], list[Completion], str]:
    conversation = _dialogue(record)
    product_id = str(record.get("product_id", ""))
    target = str(record.get("target_attribute", ""))
    planner_history = [
        f"Conversation:\n{conversation}",
        f"Product ID: {product_id}",
        f"Target attribute if recorded: {target or 'infer it from the final user turn'}",
        "Available tools: product_search(query), attribute_lookup(product_id, attribute).",
    ]
    marker = _missing_marker(record, catalog)
    if marker:
        planner_history.append(f"Explicit missing-field representation: {marker}.")
    trace: list[dict[str, Any]] = []
    evidence_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    completions: list[Completion] = []
    final_answer: str | None = None
    for step in range(max_steps):
        planner_input = "\n\n".join(planner_history)
        completion = client.complete(AGENT_PLANNER_INSTRUCTIONS, planner_input, json_mode=True)
        completions.append(completion)
        try:
            action = json.loads(completion.text)
        except json.JSONDecodeError as exc:
            raise RunnerError("agent planner did not return valid JSON") from exc
        if not isinstance(action, dict):
            raise RunnerError("agent planner response must be a JSON object")
        name = action.get("action")
        if name == "final":
            answer = action.get("answer")
            if not isinstance(answer, str) or not answer.strip():
                raise RunnerError("agent final action needs a non-empty answer")
            final_answer = answer.strip()
            trace.append({"step": step + 1, "action": "final", "answer": final_answer})
            break
        if name not in {"product_search", "attribute_lookup"}:
            raise RunnerError("agent planner selected an unknown tool or action")
        calls = sum(item.get("action") in {"product_search", "attribute_lookup"} for item in trace)
        if calls >= max_tool_calls:
            trace.append({"step": step + 1, "action": name, "status": "blocked_tool_budget"})
            break
        arguments = action.get("arguments")
        if not isinstance(arguments, dict):
            raise RunnerError("agent tool action needs an arguments object")
        if name == "product_search":
            query = arguments.get("query")
            if not isinstance(query, str) or not query.strip():
                raise RunnerError("product_search requires a non-empty query")
            results = catalog.product_search(query, top_k)
            observation: Any = results
            for item in results:
                evidence_by_key[(item["product_id"], item["attribute"])] = item
        else:
            lookup_product = arguments.get("product_id")
            attribute = arguments.get("attribute")
            if not isinstance(lookup_product, str) or not isinstance(attribute, str):
                raise RunnerError("attribute_lookup requires product_id and attribute")
            if attribute not in ATTRIBUTES:
                raise RunnerError("attribute_lookup requested an unsupported attribute")
            observation = catalog.attribute_lookup(lookup_product, attribute)
            if observation.get("status") == "supported_by_source_snapshot":
                evidence_by_key[(lookup_product, attribute)] = observation
        trace.append({"step": step + 1, "action": name, "arguments": arguments, "observation": observation})
        planner_history.append(f"Tool observation for {name}: {json.dumps(observation, ensure_ascii=False)}")
    if final_answer is None:
        final_answer = "I could not verify the requested product attribute from the available catalog snapshot."
        trace.append({"action": "budget_fallback", "status": "budget_exhausted"})
        status = "budget_exhausted"
    else:
        status = "success"
    evidence = sorted(evidence_by_key.values(), key=lambda item: (
        item["product_id"], item["attribute"],
    ))
    return final_answer, evidence, trace, completions, status


def _make_run_record(
    record: dict[str, Any],
    architecture: str,
    run_id: str,
    model_requested: str,
    model_returned: str,
    response_text: str | None,
    latency_ms: float,
    input_tokens: int | None,
    output_tokens: int | None,
    cost_usd: float | None,
    evidence: list[dict[str, Any]],
    tool_trace: list[dict[str, Any]],
    status: str,
    failure: str | None,
    request_ids: list[str],
    api_requests: int,
    model_calls: int,
    prompt_hash: str,
    config_hash: str,
) -> dict[str, Any]:
    output = {
        "schema_version": RUN_SCHEMA_VERSION,
        "run_id": run_id,
        "example_id": record.get("example_id"),
        "product_id": record.get("product_id"),
        "split": record.get("split"),
        "study_pair_id": record.get("study_pair_id"),
        "study_condition": record.get("study_condition"),
        "target_attribute": record.get("target_attribute"),
        "architecture": architecture,
        "provider": "deterministic-fixture" if model_requested == "deterministic-fixture-v1" else PROVIDER,
        "model_requested": model_requested,
        "model_returned": model_returned,
        "prompt_hash": prompt_hash,
        "config_hash": config_hash,
        "response_text": response_text,
        "claims": [],
        "latency_ms": round(latency_ms, 3),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": (input_tokens + output_tokens)
        if input_tokens is not None and output_tokens is not None else None,
        "cost_usd": round(cost_usd, 10) if cost_usd is not None else None,
        "retrieved_evidence": evidence,
        "tool_trace": tool_trace,
        "request_ids": request_ids,
        "api_requests": api_requests,
        "model_calls": model_calls,
        "status": status,
        "failure": failure,
    }
    _validate_run_record(output)
    return output


def _validate_run_record(record: dict[str, Any]) -> None:
    required = {
        "schema_version", "run_id", "example_id", "product_id", "split", "architecture",
        "provider", "model_requested", "model_returned", "prompt_hash", "config_hash",
        "response_text", "claims", "latency_ms", "input_tokens", "output_tokens",
        "total_tokens", "cost_usd", "retrieved_evidence", "tool_trace", "request_ids",
        "api_requests", "model_calls", "status", "failure",
    }
    missing = required - record.keys()
    if missing:
        raise RunnerError(f"run output missing fields: {sorted(missing)}")
    if record["schema_version"] != RUN_SCHEMA_VERSION:
        raise RunnerError("unsupported run output schema_version")
    for field in ("run_id", "example_id", "product_id", "provider", "model_requested",
                  "model_returned", "prompt_hash", "config_hash"):
        if not isinstance(record[field], str) or not record[field]:
            raise RunnerError(f"run output {field} must be a non-empty string")
    if record["split"] not in {"development", "test"}:
        raise RunnerError("run output split must be development or test")
    for field in ("study_pair_id", "study_condition", "target_attribute"):
        if record.get(field) is not None and not isinstance(record[field], str):
            raise RunnerError(f"{field} must be a string or null")
    if record["architecture"] not in {"direct", "rag", "agentic_rag"}:
        raise RunnerError("run output architecture is invalid")
    for field in ("prompt_hash", "config_hash"):
        if re.fullmatch(r"[a-f0-9]{64}", record[field]) is None:
            raise RunnerError(f"run output {field} must be a SHA-256 hex digest")
    if record["response_text"] is not None and not isinstance(record["response_text"], str):
        raise RunnerError("run output response_text must be a string or null")
    if not isinstance(record["claims"], list) or not isinstance(record["retrieved_evidence"], list) \
            or not isinstance(record["tool_trace"], list):
        raise RunnerError("claims, retrieved_evidence, and tool_trace must be arrays")
    if not all(isinstance(item, dict) for item in record["retrieved_evidence"] + record["tool_trace"]):
        raise RunnerError("retrieved_evidence and tool_trace items must be objects")
    if not isinstance(record["request_ids"], list) or not all(
        isinstance(value, str) for value in record["request_ids"]
    ):
        raise RunnerError("request_ids must be a string array")
    if not isinstance(record["latency_ms"], (int, float)) or isinstance(record["latency_ms"], bool) \
            or record["latency_ms"] < 0:
        raise RunnerError("latency_ms must be a non-negative number")
    for field in ("input_tokens", "output_tokens", "total_tokens"):
        value = record[field]
        if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
            raise RunnerError(f"{field} must be a non-negative integer or null")
    cost = record["cost_usd"]
    if cost is not None and (not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost < 0):
        raise RunnerError("cost_usd must be a non-negative number or null")
    for field in ("api_requests", "model_calls"):
        value = record[field]
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise RunnerError(f"{field} must be a non-negative integer")
    if record["failure"] is not None and not isinstance(record["failure"], str):
        raise RunnerError("failure must be a string or null")
    if record["status"] not in {"success", "failure", "budget_exhausted"}:
        raise RunnerError("invalid run status")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _test_freeze_manifest(path: Path) -> tuple[dict[str, Any], str]:
    manifest_path = path.with_suffix(path.suffix + ".manifest.json")
    if not manifest_path.is_file():
        raise RunnerError("test runs require a test_frozen JSONL and its adjacent freeze manifest")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RunnerError("test freeze manifest is unreadable") from exc
    digest = _sha256(path)
    if manifest.get("all_test_items_reviewed") is not True \
            or manifest.get("frozen_test_sha256") != digest:
        raise RunnerError("test freeze manifest does not certify this reviewed test file")
    return manifest, _sha256(manifest_path)


def run_systems(
    benchmark_path: str | Path,
    output_path: str | Path,
    split: str = "development",
    systems: tuple[str, ...] = ("direct", "rag", "agentic_rag"),
    dry_run: bool = False,
    model: str = DEFAULT_MODEL,
    top_k: int = 5,
    max_tool_calls: int = 3,
    max_steps: int = 4,
    max_output_tokens: int = 256,
    reasoning_effort: str = "medium",
    requests_per_minute: float = 60.0,
) -> dict[str, Any]:
    """Run selected architectures over one product split and write JSONL plus manifest."""
    source = Path(benchmark_path)
    output = Path(output_path)
    if source.resolve() == output.resolve():
        raise RunnerError("run output path must differ from benchmark input")
    if split not in {"development", "test"}:
        raise RunnerError("split must be development or test")
    allowed_systems = {"direct", "rag", "agentic_rag"}
    if not systems or set(systems) - allowed_systems:
        raise RunnerError(f"systems must be selected from {sorted(allowed_systems)}")
    if min(top_k, max_tool_calls, max_steps, max_output_tokens) < 1:
        raise RunnerError("top_k, tool/step budgets, and max_output_tokens must be positive")
    if max_tool_calls > max_steps:
        raise RunnerError("max_tool_calls cannot exceed max_steps")

    validation_errors = validate_file(source, require_reviewed_test=(split == "test"))
    if validation_errors:
        raise RunnerError("benchmark validation failed: " + "; ".join(validation_errors[:10]))
    freeze_manifest: dict[str, Any] | None = None
    freeze_manifest_sha256: str | None = None
    if split == "test":
        freeze_manifest, freeze_manifest_sha256 = _test_freeze_manifest(source)

    all_records = [record for _, record in read_jsonl(source)]
    records = [record for record in all_records if record.get("split") == split]
    if not records:
        raise RunnerError(f"no {split} examples found in {source}")
    if split == "test" and any(record.get("split") != "test" for record in all_records):
        raise RunnerError("test runs must use the test-only frozen snapshot")

    config = {
        "provider": "deterministic-fixture" if dry_run else PROVIDER,
        "model": "deterministic-fixture-v1" if dry_run else model,
        "systems": list(systems),
        "split": split,
        "top_k": top_k,
        "max_tool_calls": max_tool_calls,
        "max_steps": max_steps,
        "max_output_tokens": max_output_tokens,
        "reasoning_effort": reasoning_effort,
        "requests_per_minute": requests_per_minute,
        "price_input_usd_per_million_tokens": INPUT_USD_PER_MILLION_TOKENS,
        "price_output_usd_per_million_tokens": OUTPUT_USD_PER_MILLION_TOKENS,
    }
    config_hash = hashlib.sha256(json.dumps(config, sort_keys=True).encode("utf-8")).hexdigest()
    prompt_hash = PROMPT_HASH
    run_id = uuid.uuid4().hex
    started_at = datetime.now(UTC).isoformat()
    catalog = CatalogIndex(records)
    output.parent.mkdir(parents=True, exist_ok=True)
    total_input_tokens = 0
    total_output_tokens = 0
    total_cost = 0.0
    total_api_requests = 0
    total_fixture_calls = 0
    total_retries = 0
    model_ids: set[str] = set()
    success_count = 0
    failure_count = 0
    live_client = None if dry_run else OpenAIResponsesClient(
        model=model,
        max_output_tokens=max_output_tokens,
        reasoning_effort=reasoning_effort,
        requests_per_minute=requests_per_minute,
    )

    with output.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            for architecture in systems:
                started = time.perf_counter()
                client: OpenAIResponsesClient | DryRunClient = (
                    DryRunClient(str(record.get("product_id", "synthetic-product")))
                    if dry_run else live_client  # type: ignore[assignment]
                )
                request_count_before = client.request_count
                retry_count_before = client.retry_count
                response_text: str | None = None
                evidence: list[dict[str, Any]] = []
                trace: list[dict[str, Any]] = []
                completions: list[Completion] = []
                status = "success"
                failure: str | None = None
                try:
                    conversation = _dialogue(record)
                    product_id = str(record.get("product_id", ""))
                    if architecture == "direct":
                        completion = client.complete(
                            BASE_INSTRUCTIONS,
                            f"Product ID: {product_id}\nConversation:\n{conversation}\n"
                            "Answer using only the conversation; no catalog evidence is available.",
                        )
                        completions.append(completion)
                        response_text = completion.text
                    elif architecture == "rag":
                        query = conversation.splitlines()[-1] if conversation else ""
                        evidence = catalog.retrieve(query, top_k)
                        marker = _missing_marker(record, catalog)
                        input_text = (
                            f"Product ID: {product_id}\nConversation:\n{conversation}\n\n"
                            f"Retrieved catalog evidence (top_k={top_k}):\n{_render_evidence(evidence)}"
                        )
                        if marker:
                            input_text += f"\nExplicit missing-field representation: {marker}."
                        completion = client.complete(BASE_INSTRUCTIONS, input_text)
                        completions.append(completion)
                        response_text = completion.text
                    else:
                        (response_text, evidence, trace, completions,
                         status) = _run_agentic(
                            client, record, catalog, max_tool_calls, max_steps, top_k,
                        )
                except Exception as exc:  # noqa: BLE001 - emit per-example failure records.
                    status = "failure"
                    failure = str(exc) if isinstance(exc, RunnerError) else type(exc).__name__
                elapsed_ms = (time.perf_counter() - started) * 1000
                input_values = [item.input_tokens for item in completions]
                output_values = [item.output_tokens for item in completions]
                input_tokens = sum(input_values) if input_values and all(v is not None for v in input_values) else None
                output_tokens = sum(output_values) if output_values and all(v is not None for v in output_values) else None
                cost = None
                returned_model_ids = {item.model for item in completions}
                if input_tokens is not None and output_tokens is not None and not dry_run \
                        and returned_model_ids == {model}:
                    cost = (input_tokens * INPUT_USD_PER_MILLION_TOKENS
                            + output_tokens * OUTPUT_USD_PER_MILLION_TOKENS) / 1_000_000
                returned_model = ",".join(sorted({item.model for item in completions})) or (
                    "deterministic-fixture-v1" if dry_run else model
                )
                model_ids.update(item.model for item in completions)
                row_api_requests = client.request_count - request_count_before
                row_retries = client.retry_count - retry_count_before
                total_api_requests += row_api_requests if not dry_run else 0
                total_fixture_calls += len(completions) if dry_run else 0
                total_retries += row_retries
                if input_tokens is not None:
                    total_input_tokens += input_tokens
                if output_tokens is not None:
                    total_output_tokens += output_tokens
                if cost is not None:
                    total_cost += cost
                if status == "failure":
                    failure_count += 1
                else:
                    success_count += 1
                run_record = _make_run_record(
                    record, architecture, run_id,
                    "deterministic-fixture-v1" if dry_run else model,
                    returned_model, response_text, elapsed_ms, input_tokens, output_tokens,
                    cost, evidence, trace, status, failure,
                    [item.request_id for item in completions if item.request_id],
                    row_api_requests if not dry_run else 0,
                    len(completions), prompt_hash, config_hash,
                )
                stream.write(json.dumps(run_record, ensure_ascii=False, sort_keys=True) + "\n")

    finished_at = datetime.now(UTC).isoformat()
    manifest = {
        "schema_version": RUN_SCHEMA_VERSION,
        "run_id": run_id,
        "started_at_utc": started_at,
        "finished_at_utc": finished_at,
        "provider": "deterministic-fixture" if dry_run else PROVIDER,
        "model_requested": "deterministic-fixture-v1" if dry_run else model,
        "model_ids_returned": sorted(model_ids),
        "model_configuration": {
            "reasoning_effort": reasoning_effort,
            "max_output_tokens": max_output_tokens,
            "model_id_is_exactly_logged_from_each_response": True,
        },
        "pricing": None if dry_run else {
            "currency": "USD",
            "input_usd_per_million_tokens": INPUT_USD_PER_MILLION_TOKENS,
            "output_usd_per_million_tokens": OUTPUT_USD_PER_MILLION_TOKENS,
            "model_id": model,
            "source": PRICE_SOURCE,
            "checked_on": PRICE_CHECKED_ON,
        },
        "cost_estimate_method": "usage tokens multiplied by the recorded requested-model rates; per-record cost is null if usage is missing or the returned model ID differs",
        "split": split,
        "systems": list(systems),
        "system_roles": {
            "direct": "secondary descriptive baseline; no catalog evidence",
            "rag": "primary fixed lexical retrieval",
            "agentic_rag": "primary bounded adaptive retrieval; whole-system comparison",
        },
        "benchmark_sha256": _sha256(source),
        "benchmark_example_count": len(records),
        "test_freeze_manifest_sha256": freeze_manifest_sha256,
        "test_frozen_file_sha256": freeze_manifest.get("frozen_test_sha256") if freeze_manifest else None,
        "output_file": output.name,
        "output_file_sha256": _sha256(output),
        "configuration": config,
        "configuration_sha256": config_hash,
        "prompt_sha256": prompt_hash,
        "retrieval": {"method": "lexical token overlap with exact product-id boost", "top_k": top_k},
        "agentic_budget": {"max_tool_calls": max_tool_calls, "max_steps": max_steps},
        "missing_field_representation": "not provided in source snapshot; unknown, not a negative product fact",
        "api_request_count": total_api_requests,
        "deterministic_fixture_call_count": total_fixture_calls,
        "retry_count": total_retries,
        "success_records": success_count,
        "failure_records": failure_count,
        "total_input_tokens": total_input_tokens if not dry_run else None,
        "total_output_tokens": total_output_tokens if not dry_run else None,
        "estimated_total_cost_usd": round(total_cost, 10) if not dry_run else None,
        "dry_run_fixture_only": dry_run,
        "model_evaluation_started": split == "test" and not dry_run,
        "secret_handling": "API key read from OPENAI_API_KEY; credentials and request bodies are never written to run files",
    }
    manifest_path = output.with_suffix(output.suffix + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
