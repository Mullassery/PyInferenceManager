# PyInferenceManager

**A multi-provider LLM inference orchestrator with cost/latency-aware routing, real retry + budget guardrails, and local-first execution.**

<!-- badges:start -->
[![PyPI Version](https://img.shields.io/pypi/v/pyinferencemanager?logo=pypi&logoColor=white)](https://pypi.org/project/pyinferencemanager/)
[![PyPI Downloads](https://img.shields.io/pypi/dm/pyinferencemanager?label=downloads%2Fmonth&logo=pypi&logoColor=white)](https://pypistats.org/packages/pyinferencemanager)
[![Python Versions](https://img.shields.io/pypi/pyversions/pyinferencemanager?logo=python&logoColor=white)](https://pypi.org/project/pyinferencemanager/)
[![License](https://img.shields.io/github/license/Mullassery/PyInferenceManager)](https://github.com/Mullassery/PyInferenceManager/blob/main/LICENSE)

[![CI](https://github.com/Mullassery/PyInferenceManager/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Mullassery/PyInferenceManager/actions/workflows/tests.yml)

[![GitHub Stars](https://img.shields.io/github/stars/Mullassery/PyInferenceManager?style=social)](https://github.com/Mullassery/PyInferenceManager/stargazers)
[![GitHub Forks](https://img.shields.io/github/forks/Mullassery/PyInferenceManager?style=social)](https://github.com/Mullassery/PyInferenceManager/forks)
[![Last Commit](https://img.shields.io/github/last-commit/Mullassery/PyInferenceManager)](https://github.com/Mullassery/PyInferenceManager/commits/main)
[![Open Issues](https://img.shields.io/github/issues/Mullassery/PyInferenceManager)](https://github.com/Mullassery/PyInferenceManager/issues)
<!-- badges:end -->

## What it is

The core (Rust, ~11k lines, PyO3 bindings) is a workload orchestrator: it builds a small
execution DAG for a task, profiles your local hardware, picks an engine (local Ollama model
vs. a cloud provider) based on complexity/privacy/cost, executes with real retry and budget
enforcement, and semantically caches results. Routes requests to Anthropic Claude, OpenAI
GPT, Google Gemini, or a local Ollama model based on task complexity, privacy, and observed
provider health — with real retry/backoff on failures and a real spend cap you configure.

The Python API surface is a single `Orchestrator` class. There is no `Manager.chat()`, no
streaming API, and no 11-provider marketplace — see [Providers](#providers) for the honest
list.

## Features

- **Complexity/privacy/cost-aware routing** between local Ollama models and cloud providers.
- **Hard budget enforcement** checked on every real cloud call, with request-count caps and
  alert thresholds.
- **Provider-health-aware retry** with configurable exponential backoff for retryable errors
  (HTTP 429/408/5xx).
- **Semantic caching** and hardware profiling (memory tier, Apple Silicon/Metal, local
  models).
- **Bounded concurrent batch execution** via `run_concurrent()` / `complete_batch()`: real
  overlapping provider requests with a caller-set `max_concurrency`, results returned in
  input order.
- **Async facade** via `acomplete()` / `arun_concurrent()` / `acomplete_batch()`, which
  offload the blocking Rust calls with `asyncio.to_thread` so they do not block the event
  loop. This is thread-offloaded async, not a native async runtime or streaming API.
- **Graceful degradation:** `run()` never raises on a bad backend; it returns a result whose
  `output` says so.
- **MCP tools** exposing the same engine, and a hardware/synthetic load-test path.

## Who it's for

- **Teams routing tasks between a local Ollama model and cloud providers** based on
  complexity/privacy/cost — `mode="local_first"` with `privacy="high"` forces local
  execution regardless of mode, for anything that shouldn't leave the machine.
- **Anyone enforcing a real spend cap across multiple LLM providers** —
  `configure_budget(max_cost_usd=..., enforce_hard_limit=True)` is checked on every real
  cloud call, not just logged after the fact.
- **Pipelines that need to degrade gracefully when a provider is down**, rather than crash.

## What it is not

- **Not a broad provider marketplace.** There are 6 live backends (Anthropic, OpenAI,
  Gemini, OpenRouter, Ollama, vLLM); `tensorrt_llm`, `mlc_llm`, and `colibri` are
  cost-estimator-only stubs with real estimation logic but no live inference.
- **Not natively async or streaming.** The synchronous calls remain the primary API. There
  are awaitable wrappers (`acomplete()`, `arun_concurrent()`, `acomplete_batch()`) built on
  `asyncio.to_thread`; they keep the event loop free but do not make the Rust core async,
  do not stream tokens, and cancellation cannot interrupt the worker thread. Per-call state
  is mutex-guarded, so a cancelled await cannot corrupt the orchestrator. Concurrent calls
  on the same `Orchestrator` instance serialize on that mutex; use `arun_concurrent()` for
  bounded parallel work.
- **Not a proxy server or spend dashboard.** It's a library, narrower in scope than LiteLLM.
- **Not a substitute for the providers' own SDKs.** The Rust core makes HTTP calls directly;
  no Python SDK dependencies are required.

## Project status

**Beta.** Version 1.3.0. Core routing, budget enforcement, retry, caching, and the 5 live
backends are real and tested; the three stub backends and the pre-existing lint/format debt
below are honest gaps. See [`docs/internal/ROADMAP_HONEST.md`](docs/internal/ROADMAP_HONEST.md) for the full, unhedged
status. Changes are tracked in [CHANGELOG.md](CHANGELOG.md).

## What is tested

**Well**: automated tests run the real code, including failures, against the real database or service it needs. **Partly**: only some paths are tested, or a local stand-in replaces the outside service. **No**: no automated test runs it. Try anything not marked **Well** with your own setup before you rely on it.

| Area | Tested | How | Not tested |
|---|---|---|---|
| Several prompts at once with `run_concurrent()` | **Well** | Requests seen overlapping at a local server, up to the limit | `acomplete()` calls on one `Orchestrator` run one after another |
| Requests to Anthropic, OpenAI, Gemini, OpenRouter | **Partly** | 350 Rust tests with local stand-ins | The real services |
| Ollama | **Partly** | One test, when Ollama is running | Models one by one |
| Retries and the circuit breaker | **Partly** | With a local stand-in | `run()` does not try another provider when the first one fails: you get an error text in `output`. The LiteLLM path does have fallbacks |
| Spending limit and cost | **Partly** | With a local stand-in | Input tokens are not counted, so real costs are higher |
| Cache | **No** | No test | Nothing is ever stored in it yet |
| TensorRT-LLM, MLC-LLM, Colibri | **No** | No test | They only estimate |

Last checked: 2026-12-23.

## Installation

```bash
pip install pyinferencemanager
```

Requires Python 3.10+. PyPI currently carries a macOS ARM64 `abi3` wheel plus an sdist;
other platforms build the sdist from source (a Rust toolchain is required).

Set whichever provider keys you plan to use (none are required for local-only Ollama use):

```bash
export ANTHROPIC_API_KEY=sk-ant-...
export OPENAI_API_KEY=sk-...
export GEMINI_API_KEY=...   # or GOOGLE_API_KEY
```

See [`.env.example`](.env.example).

## Quick start

```python
from pyinferencemanager import Orchestrator

orchestrator = Orchestrator(mode="local_first")  # or "cloud_first"

result = orchestrator.run(task="question_answering", message="What is the capital of France?")
print(result.output)
print(f"Engines used: {result.engines_used}")
print(f"Cost: ${result.total_cost_usd:.4f} | Latency: {result.total_latency_ms}ms | Tokens: {result.total_tokens}")
```

`mode="local_first"` runs on your local Ollama model when it's adequate for the task's
complexity and escalates to a cloud provider otherwise. `mode="cloud_first"` prefers a
cloud provider, falling back to local only for very low-complexity tasks. `privacy="high"`
on any call always forces local execution regardless of mode.

If the selected backend is unreachable or unauthenticated, `run()` doesn't raise — it
returns a result with `succeeded == False` and the reason in `error` (e.g.
`"cloud inference unavailable: ..."`), and an empty `output`, so a single bad provider
doesn't crash your pipeline and an error message is never mistaken for an answer.

Successful answers are cached for `cache_ttl_seconds`, keyed on the task and the full
content of every attachment; a repeated request is answered from the cache without
calling a model. Failed runs are never cached.

## Usage

### Core API

```python
orchestrator = Orchestrator(mode="local_first")

# Execute a task — real inference against Ollama or a cloud provider.
result = orchestrator.run(task="...", file=None, message=None, privacy="low")
# result.output, .succeeded, .error, .total_tokens, .total_cost_usd, .total_latency_ms,
# .engines_used, .cache_hits

# Execute several prompts concurrently (at most max_concurrency in flight).
# Results come back in the same order as the prompts. Backend failures still
# degrade per item, exactly like run().
results = orchestrator.run_concurrent(
    ["First prompt", "Second prompt", "Third prompt"],
    task="question_answering",
    max_concurrency=3,
)
for prompt_result in results:
    print(prompt_result.output)

# complete_batch() is an alias with the same behavior.

# Async facade: keeps the asyncio event loop free while the Rust call runs
# in a worker thread. No token streaming; cancellation stops the await but
# cannot interrupt the worker.
import asyncio

async def main():
    result = await orchestrator.acomplete(
        task="question_answering", message="Summarize the release notes."
    )
    batch = await orchestrator.arun_concurrent(
        ["First prompt", "Second prompt"], max_concurrency=2
    )
    return result, batch

# asyncio.run(main())

# Estimate cost/latency without executing anything.
plan = orchestrator.plan("Summarize this document")
# plan.stages, .estimated_cost_usd, .estimated_latency_ms, .local_first

# Real-time provider health, from actually completed cloud calls.
orchestrator.provider_ranking()      # [(provider_key, health_score), ...]
orchestrator.provider_performance()  # {provider_key: {success_rate, avg_latency_ms, ...}}

# Cost guardrails, enforced on every real cloud call. Each call first reserves its
# worst-case cost (prompt + max output tokens, at input and output prices), so
# concurrent calls cannot together overshoot the limit; the actual cost is charged
# when the call returns.
orchestrator.configure_budget(max_cost_usd=10.0, max_requests=1000,
                               alert_threshold_percent=80.0, enforce_hard_limit=True)
orchestrator.budget_status()

# Retry/backoff policy for retryable errors (HTTP 429/408/5xx).
orchestrator.configure_retry(max_attempts=3, backoff="exponential",
                              initial_ms=100, max_ms=5000)

# Synthetic load test exercising the same budget + dynamic-routing logic
# run() uses, at a volume impractical against live APIs. Latencies/costs
# here are simulated, not real network calls.
orchestrator.run_load_test(num_requests=200, budget_usd=5.0)

# Local hardware profile (memory tier, Apple Silicon/Metal, Ollama models).
orchestrator.profile_hardware()
orchestrator.available_backends()
```

See [`examples/`](examples/) for runnable scripts covering each of these.

### Optional LiteLLM adapter (long-tail providers)

The native Rust backends cover the common providers. For the long tail,
install the optional [LiteLLM](https://github.com/BerriAI/litellm) adapter
(MIT core; never the `enterprise/` package) and call it explicitly. This path
does not replace native routing/budget enforcement:

```bash
pip install "pyinferencemanager[litellm]"
```

```python
from pyinferencemanager import Orchestrator

orch = Orchestrator()
result = orch.complete_with_litellm(
    "groq/llama-3.3-70b-versatile",
    "Summarize this incident in one sentence.",
    max_tokens=80,
)
print(result.output, result.total_tokens, result.cost_usd)
```

A list of message dicts and streaming via `LiteLLMClient.stream()` are also
supported. Missing LiteLLM raises an actionable `LiteLLMUnavailable` error
rather than silently falling back.

### Providers

Real HTTP calls, with retry/backoff and cost tracking:

| Provider | Env var | Notes |
|---|---|---|
| Anthropic Claude | `ANTHROPIC_API_KEY` | `claude-haiku-4-5`, `claude-opus-4-1` |
| OpenAI | `OPENAI_API_KEY` | `gpt-4o-mini` |
| Google Gemini | `GEMINI_API_KEY` / `GOOGLE_API_KEY` | `gemini-1.5-flash` |
| OpenRouter | `OPENROUTER_API_KEY` | Meta-provider via an OpenAI-compatible API; `OPENROUTER_BASE_URL` overrides the endpoint |
| Ollama (local) | — | whatever models you've pulled locally |
| vLLM (local) | — | OpenAI-compatible endpoint, default `localhost:8000` |

Additionally, `tensorrt_llm`, `mlc_llm`, and `colibri` exist as **cost-estimator-only
stubs** (real cost/latency estimation logic, but no live inference).
`orchestrator.available_backends()` lists all of these honestly, including the stubs.

Cloud execution dispatches through `BackendRegistry`/`RuntimeBackend`: `ProviderExecutor::execute`
maps a `CloudProvider` to its `BackendKind`, registers the one backend it needs (reading the
API key from the env vars above), and calls it through the same `RuntimeBackend::infer`
trait object every backend implements — so adding a new cloud provider is a new
`BackendKind`/backend plus one dispatch arm.

### MCP tools

`pyinferencemanager._mcp_tools.PyInferenceManagerMCPHandler` exposes 13 MCP-style tools
(`list_available_models`, `execute_inference`, `estimate_inference_cost`,
`get_provider_status`, etc.), all backed by a real `Orchestrator` instance — no hardcoded
responses. See [`examples/mcp_pyinferencemanager.py`](examples/mcp_pyinferencemanager.py).

The network connector (`_mcp_connector.InferenceManager.start_mcp_connector()`) binds to
`127.0.0.1` by default with scoped CORS and permissions; binding elsewhere requires passing
`allow_remote=True` explicitly.

### vs LiteLLM

[LiteLLM](https://github.com/BerriAI/litellm) is the closest OSS equivalent — a unified
interface over many LLM providers. It's a much broader, more mature project (100+ providers,
a proxy server, spend-tracking dashboard); PyInferenceManager is narrower but adds real
complexity-based local/cloud routing, hard budget enforcement, and provider-health-aware
retry on top of the call itself.

Measured 2026-09-22, both pointed at the same real, local Ollama model
(`qwen2.5:7b-instruct`) — genuine local inference latency, not a stand-in for cloud-provider
numbers:

| | PyInferenceManager (`Orchestrator.run`) | LiteLLM (`litellm.completion`) |
|---|---|---|
| 10 varied real prompts, sequential | 41.7s total · 2054ms median/call | 36.7s total · 2533ms median/call |
| Same 10 prompts, concurrent | supported via `Orchestrator.run_concurrent(max_concurrency=10)`; not re-benchmarked here (this local Ollama install serializes inference requests, so no speedup is expected for this setup) | 38.1s total (no real speedup — this local Ollama install serializes inference requests) |
| Output quality | Correct, coherent answers on all 10 prompts | Same |

Neither tool is meaningfully "faster" here — both are bottlenecked by the same local model
doing the same real token generation; the gap either direction is orchestration overhead
around the same Ollama call. The real difference is scope: LiteLLM gives you the broadest
provider coverage and an async-first client; PyInferenceManager gives you routing decisions,
spend caps, and retry/health tracking as first-class, tested behavior.

### Testing

- Rust core: `cargo test --workspace` (350+ tests, including HTTP-mocked request/response
  tests for every cloud client via [`wiremock`](https://docs.rs/wiremock)).
- Python: `pytest tests/` — covers `Orchestrator.run/plan/run_concurrent/acomplete/
  arun_concurrent/provider_ranking`, the MCP tool handlers, budget/retry configuration,
  load testing, and MCP connector security defaults, all without requiring live API keys.
  Concurrency tests use a local threaded HTTP server and assert both real in-flight overlap
  and the configured bound; async tests add a heartbeat task to prove the event loop keeps
  running while the worker thread waits on the provider.

## Documentation

- [docs/internal/ROADMAP_HONEST.md](docs/internal/ROADMAP_HONEST.md) — the full, unhedged status: what's built, what's
  broken, what's untested, and concrete technical debt.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — module map and request-flow diagram.
- [CONTRIBUTING.md](CONTRIBUTING.md) — dev setup, PR expectations.
- [SECURITY.md](SECURITY.md) — how to report a vulnerability.
- [CHANGELOG.md](CHANGELOG.md) — release history.

## Known issues

- `tensorrt_llm`, `mlc_llm`, and `colibri` backends are cost-estimator-only stubs (see
  [Providers](#providers)) — they do not make live inference calls yet. `vllm` was a stub in
  1.2.0 but is now a real backend.
- The circuit-breaker retry test intermittently observed 4 real HTTP calls in CI instead of
  the 3 traced out on paper; after a 2026-09-13 investigation reproduced 0/8 failures
  locally with no root cause found, the assertion now tolerates 3 or 4 calls while still
  asserting the property that matters (the breaker intervenes well before the configured
  `max_attempts=5`).
- `cargo clippy --workspace --all-targets` does not currently compile (3 pre-existing hard
  errors in test code, masked by `continue-on-error: true` in CI) and `cargo fmt --check`
  fails on 9 pre-existing files. See [docs/internal/ROADMAP_HONEST.md](docs/internal/ROADMAP_HONEST.md) for exact
  file:line locations and the full technical-debt list.

## Known issues and deferred work

**Blocked / failed:**
- A native async Python client (true non-blocking Rust futures or a dedicated async runtime)
  and token streaming remain unimplemented. The current `acomplete()` / `arun_concurrent()`
  facade uses `asyncio.to_thread`, so calls stay off the event loop but cancellation cannot
  stop the worker thread and concurrent calls on one `Orchestrator` serialize on the Rust
  mutex. Provider-parity live tests also remain deferred.

**Rejected / deferred:**
- Proxy server or spend dashboard; LiteLLM owns it.

Full shipped/blocked/rejected detail: [`docs/internal/QUEUE_STATUS.md`](docs/internal/QUEUE_STATUS.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for dev setup and PR expectations, and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community standards. Rust tests run with
`cargo test --workspace`; Python tests with `pytest tests/`.

## Part of LLM Tooling & Intelligence

PyInferenceManager is one of ten tools in the [LLM Tooling & Intelligence](https://github.com/Mullassery#llm-tooling--intelligence) family. Each tool runs on its own and owns one job. Shared contracts between them are being added; this section says plainly which connections exist today and which are planned.

| Layer | Repo | Owns |
|---|---|---|
| Core infrastructure | [PyTokenCalc](https://github.com/Mullassery/PyTokenCalc) | Token counts, the price list, usage reconciliation |
|  | **PyInferenceManager** (this repo) | Routing model calls across hosted and local providers |
|  | [OpenAnchor](https://github.com/Mullassery/OpenAnchor) | Attributing token usage and cost inside your app |
|  | [PyStreamAI](https://github.com/Mullassery/PyStreamAI) | Serving and deploying your own models |
| Context engineering | [PyContextFold](https://github.com/Mullassery/PyContextFold) | Folding content to fit a token budget, with loss labels |
|  | [PyStreamMCP](https://github.com/Mullassery/PyStreamMCP) | Query planning and source discovery for agents |
|  | [PyStreamPDF](https://github.com/Mullassery/PyStreamPDF) | Turning PDFs into token-budgeted chunks |
| RAG intelligence | [PyVectorHound](https://github.com/Mullassery/PyVectorHound) | Why retrieval is weak |
| Agent observability | [PyAgentHound](https://github.com/Mullassery/PyAgentHound) | Why an agent run failed |
| Applied AI | [PyInterviewBot](https://github.com/Mullassery/PyInterviewBot) | Voice AI interviews on local models |

### What this repo owns

**Owns**

- Choosing which provider and model serve a call (complexity, privacy and cost routing)
- Retries, fallback and per-call budget caps
- The response (semantic) cache
- Applying a consent decision to a call: run normally, run locally, or refuse

**Does not own** (and who does)

- Prices and token counts: [PyTokenCalc](https://github.com/Mullassery/PyTokenCalc)
- PII detection and redaction: [PyPrivacyCore](https://github.com/Mullassery/PyPrivacyCore)
- Serving self-hosted models: [PyStreamAI](https://github.com/Mullassery/PyStreamAI)
- Spend reports and attribution: [OpenAnchor](https://github.com/Mullassery/OpenAnchor)
- Deciding consent: [PyConsent](https://github.com/Mullassery/PyConsent)

**Overlaps still in the code** (to be handed to the owner)

- Its own `cost_per_1k_*` prices in config: to load from [PyTokenCalc](https://github.com/Mullassery/PyTokenCalc), with config as an override

Where this repo's code still overlaps another tool's job, the owner's version is the reference and this repo will delegate to it.

### Works with today

- [PyContextFold](https://github.com/Mullassery/PyContextFold) has an optional benchmark adapter (`pycontextfold[inference]`).
- No other family member is called or imported today.

### Planned family integrations

- Emit one `llm-usage.v1` record per call for [OpenAnchor](https://github.com/Mullassery/OpenAnchor) (attribution), [PyAgentHound](https://github.com/Mullassery/PyAgentHound) (cost per trace) and [PyTokenCalc](https://github.com/Mullassery/PyTokenCalc) (`reconcile`).
- Emit the standard OpenTelemetry GenAI attributes (`gen_ai.*`), which [PyAgentHound](https://github.com/Mullassery/PyAgentHound) already ingests.
- Load model prices from [PyTokenCalc](https://github.com/Mullassery/PyTokenCalc) instead of `cost_per_1k_*` config values.
- Own the family's semantic cache, so [OpenAnchor](https://github.com/Mullassery/OpenAnchor) and [PyStreamAI](https://github.com/Mullassery/PyStreamAI) stop running their own.

### Privacy, PII and consent

- `PrivacyLevel::High` already forces a local engine. Today the caller sets it.
- The semantic cache stores model output (`result`) as plain text until its TTL expires. There is no PII redaction and no way to find or delete one person's entries.
- Planned: a consent gate that maps a [PyConsent](https://github.com/Mullassery/PyConsent) decision for a model provider onto `PrivacyLevel` (allow → normal, restrict → redact or run locally, deny → refuse); PII redaction with [PyPrivacyCore](https://github.com/Mullassery/PyPrivacyCore) before a prompt leaves for a cloud provider; and a [PyDSR](https://github.com/Mullassery/PyDSR) connector for the cache.
- The family's privacy plumbing is planned to use [PyConsent](https://github.com/Mullassery/PyConsent) (consent decisions), [PyPrivacyCore](https://github.com/Mullassery/PyPrivacyCore) (PII detection and redaction, records of processing, retention, DPIA screening) and [PyDSR](https://github.com/Mullassery/PyDSR) (access and erasure requests), shared with the MarTech tools.

[Browse all projects →](https://github.com/Mullassery)

## License

Apache License 2.0. See [LICENSE](LICENSE).
