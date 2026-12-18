# adk-tracegauge

See what your [Google ADK](https://github.com/google/adk-python) agent costs — per invocation, in real USD — and fail CI when it quietly gets more expensive. Priced from a dated, sourced table (Gemini, Claude, GPT, local); a model it can't price is reported as unknown, never guessed at. Built on [tracegauge](https://github.com/gaurav-gandhi-2411/token-efficiency-scorer)'s cost engine.

[![PyPI](https://img.shields.io/pypi/v/adk-tracegauge.svg)](https://pypi.org/project/adk-tracegauge/)
[![CI](https://github.com/gaurav-gandhi-2411/adk-tracegauge/actions/workflows/ci.yml/badge.svg)](https://github.com/gaurav-gandhi-2411/adk-tracegauge/actions/workflows/ci.yml)
[![Python](https://img.shields.io/pypi/pyversions/adk-tracegauge.svg)](https://pypi.org/project/adk-tracegauge/)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/LICENSE)

---

## See what your ADK agent costs

```bash
pip install adk-tracegauge
```

That installs bare `google-adk` plus this package (49 packages, about 79 s cold with pip or 12 s with uv, median of 3; the plugin, `report`, `snapshot`, `check` and `quickstart` all work on it). You only need the extra, `pip install "adk-tracegauge[eval]"`, if you want the cost metric inside `adk eval` / `AgentEvaluator` — see [that section](https://github.com/gaurav-gandhi-2411/adk-tracegauge#also-a-real-passfail-cost-metric-inside-adk-eval).

Wire the plugin into the runner you already use (`App(..., plugins=[...])` works the same way) and put your usual run in a zero-argument function:

```python
# my_run.py
from adk_tracegauge import TraceGaugeUsagePlugin

runner = InMemoryRunner(agent=root_agent, app_name="my_app", plugins=[TraceGaugeUsagePlugin()])


def run() -> None:
    # your usual `async for event in runner.run_async(...)` loop, e.g. via asyncio.run(...)
    ...
```

```bash
adk-tracegauge report --entrypoint my_run:run
```

```
adk-tracegauge report: 2 invocation(s) (2 priced, 0 unknown) -- live run of my_run:run
  invocation      model(s)          calls  tokens in  tokens out  cost (USD)
  --------------  ----------------  -----  ---------  ----------  ----------
  e-a4e8926d-a40  gemini-2.5-flash      1     12,000         800   $0.005600
  e-ad9b8e20-220  gemini-2.5-flash      1     12,000         800   $0.005600

  total: $0.011200 across 2 invocation(s)
  tokens (priced invocations): 24,000 in / 1,600 out
```

Real output from a deterministic fake model (no API key), hand-checked: 12,000 × $0.30/M + 800 × $2.50/M = $0.0056 per call at `gemini-2.5-flash` rates. A model the price table doesn't know is shown as `UNKNOWN` — never omitted, never guessed — and the total says it excludes it. Already have a snapshot file from CI? `adk-tracegauge report snapshot.json`; add `--json` for machines. **Register the plugin exactly once** — `plugins=[...]` *or* `after_model_callback=`, not both: both would count every call twice, so the plugin refuses with an error instead. `adk eval` applies an `App`'s `plugins=` from google-adk 2.7 when your agent module exposes `app` (on 2.6.x it does not); `after_model_callback=` works on every version — see ["Also: a real PASS/FAIL cost metric inside `adk eval`"](https://github.com/gaurav-gandhi-2411/adk-tracegauge#also-a-real-passfail-cost-metric-inside-adk-eval). Prices change without notice — see [Pricing](https://github.com/gaurav-gandhi-2411/adk-tracegauge#pricing-gemini-claude-gpt-and-local-models) before trusting a number for a budget. Once you can see the cost, [gate it in CI](https://github.com/gaurav-gandhi-2411/adk-tracegauge#quickstart-the-ci-cost-regression-gate).

## Also: a real PASS/FAIL cost metric inside `adk eval`

**Needs the extra: `pip install "adk-tracegauge[eval]"`** (adds google-adk's own `[eval]` extra: 61 more packages, about 676 MB with pip or 439 MB with uv, and about 394 s cold with pip or 84 s with uv, median of 3). Without it, `adk eval` stops with ADK's own message, printed before it imports your agent (so before this package is loaded):

```
Error: Eval module is not installed, please install via `pip install "google-adk[eval]"`.
```

That message names `google-adk[eval]`; for this package the fix is the same and one step shorter: `pip install "adk-tracegauge[eval]"`. `AgentEvaluator.evaluate()` does reach this package first, and prints one line telling you to install `adk-tracegauge[eval]`. Everything else in this README works without the extra.

Register the metric with a threshold, wire the plugin into your agent, and `adk eval` itself prints a real dollar score and PASSED/FAILED verdict per invocation — useful for inline cost visibility while iterating on an eval set, complementary to (not a replacement for) the CI gate above.

```python
from google.adk.agents.llm_agent import LlmAgent

import adk_tracegauge  # registers the metric as an import side effect
from adk_tracegauge import TraceGaugeUsagePlugin

_usage_plugin = TraceGaugeUsagePlugin()

root_agent = LlmAgent(
    name="my_agent",
    model="gemini-2.5-flash",
    instruction="...",
    after_model_callback=_usage_plugin.after_model_callback,  # <- the only wiring adk eval needs
)
```

```json
// test_config.json — the threshold this run must stay under, per invocation
{"criteria": {"adk_tracegauge_cost_usd": 0.05}}
```

```bash
adk eval my_agent_module my_eval_set.json --config_file_path test_config.json --print_detailed_results
```

Below is the actual, unedited output of the two runs in `examples/01_minimal_cost_gate.py`, re-run fresh this session (same fixture, once with a threshold above the real cost and once below it):

```
Overall Eval Status: PASSED
Metric: adk_tracegauge_cost_usd, Status: PASSED, Score: 2.8, Threshold: 5.0
```

```
Overall Eval Status: FAILED
Metric: adk_tracegauge_cost_usd, Status: FAILED, Score: 2.8, Threshold: 1.0
```

That's it — no hand-rolled `Runner`, no private ADK internals, no `EvaluationGenerator` call. **4 lines of adk-tracegauge-specific Python code** (`import adk_tracegauge`, `from adk_tracegauge import TraceGaugeUsagePlugin`, `_usage_plugin = TraceGaugeUsagePlugin()`, and the `after_model_callback=` wiring) **plus 1 line of threshold config**; the full two-run proof above took **31.4s wall-clock** re-measured fresh this session (`google-adk==2.6.3`, cold `uv`/ADK import overhead included; Phase 2 W5's original measurement was 31.6s — consistent). No API key, no live network call, no paid usage — the example's model is a deterministic fake double so the number reproduces exactly on every run; swap in a real `model="gemini-2.5-flash"` string, or a `LiteLlm`-wrapped local Ollama model, to price a real call the same way.

**One real thing worth knowing before you rely on this path for anything CI-shaped:** `adk eval`'s own *process exit code* does not reflect PASSED/FAILED — verified live, it's `0` in both runs above, regardless of the printed verdict. The real result lives in `adk eval`'s stdout table and the persisted `eval_history/*.evalset_result.json`, not in `$?`. Use this path for inline visibility during eval iteration; use `adk-tracegauge check` (below) for CI gating.

## What this actually is

A `TraceGaugeUsagePlugin` that captures real per-call token usage during inference (via `BasePlugin.after_model_callback`, the only place ADK exposes `usage_metadata`+`model_version` together), plus a `CostEfficiencyEvaluator` that turns captured usage into a priced, real `PASSED`/`FAILED` `PerInvocationResult` against a required max-USD-per-invocation threshold, and `adk-tracegauge snapshot`/`adk-tracegauge check` (the `_cli.py` console entry point) which turn a populated `UsageStore` into a versioned JSON snapshot and a bootstrap-CI regression verdict between two snapshots. Usage capture requires either the `after_model_callback` wiring above (works with `adk eval`/`AgentEvaluator` directly) or a hand-rolled `App`+plugin harness (below — needed only for full sub-agent cost rollup or calling `evaluate_invocations()` yourself, outside `adk eval`); either way, `adk-tracegauge snapshot`'s `--entrypoint` calls whatever function you write to drive that capture and reads the resulting `UsageStore`.

### `DEFAULT_USAGE_STORE`

`TraceGaugeUsagePlugin()` and `CostEfficiencyEvaluator(...)` both default to sharing one process-wide `UsageStore` singleton, exported as `adk_tracegauge.DEFAULT_USAGE_STORE`, because ADK's `MetricEvaluatorRegistry` only ever instantiates a registered evaluator as `EvaluatorClass(eval_metric=eval_metric)` — there is no channel for `adk eval`/`AgentEvaluator` to hand it a custom store at construction time (see `_store.py`'s module docstring). This is why the quickstart above needs no explicit store wiring at all: the plugin writes to the default store, the registry-constructed evaluator reads from the same default store, automatically. It's also what `adk-tracegauge snapshot --entrypoint`'s "returns nothing, just populates the default store as a side effect" pattern relies on (see `docs/ci-snippet.md`).

Construct your own `UsageStore()` and pass `store=` explicitly to both the plugin and the evaluator (or `snapshot.build_snapshot(store=...)`) when you need isolation instead — e.g. running two agents' evals concurrently in the same process without their usage data mixing, or in a test that must not leak state into other tests (every test in this repo's own suite does this). See `examples/02_subagent_rollup.py` and `examples/03_ci_regression_gate.py` for real, working examples of the explicit-store pattern.

### Sub-agent delegation (`AgentTool`)

`AgentTool` (agent-as-a-tool delegation) builds a brand-new `Runner` internally, so a delegated sub-agent's real model calls land under a different `invocation_id` than the parent's. `TraceGaugeUsagePlugin` implements `before_run_callback`/`after_run_callback`, which fire once each around every `Runner.run_async()` call and bracket that invocation's whole lifetime — because `AgentTool.run_async` reuses the *same plugin instances* from the parent Runner by default (`include_plugins=True`), the plugin directly observes the real parent/child nesting (a `contextvars.ContextVar`-backed stack, safe under concurrent sibling invocations). `CostEfficiencyEvaluator` sums the parent's own calls plus every recorded descendant's calls (recursively, so nested delegation aggregates too) into one total. See `examples/02_subagent_rollup.py` for a real, run-and-verified two-agent proof: root ($0.525 across two turns) + delegated sub-agent ($0.04) = **$0.565 combined**, not just the root's own $0.525.

**This requires the hand-rolled `App`+plugin harness, not the `after_model_callback` quickstart above** — `before_run_callback`/`after_run_callback` are plugin-lifecycle hooks, invoked only through a Runner's `PluginManager`; a bare `after_model_callback` bypasses that lifecycle entirely, capturing individual model calls but never correlating delegated sub-agent calls back to the parent.

```python
from google.adk.agents.llm_agent import LlmAgent
from google.adk.apps.app import App
from google.adk.runners import InMemoryRunner
from adk_tracegauge import TraceGaugeUsagePlugin

root_agent = LlmAgent(name="my_agent", model="gemini-2.5-flash", instruction="...", tools=[...])
app = App(name="my_app", root_agent=root_agent, plugins=[TraceGaugeUsagePlugin()])
runner = InMemoryRunner(app=app)
```

Drive it yourself (session → `runner.run_async()` → collect `Event`s), then convert those events into `Invocation` objects via `adk_tracegauge._compat.convert_events_to_eval_invocations` — a version-guarded wrapper (see "Compatibility risk" below) around the same internal `LocalEvalService` uses — and score them directly:

```python
from adk_tracegauge._compat import convert_events_to_eval_invocations
from adk_tracegauge.evaluator import METRIC_NAME, CostEfficiencyEvaluator, CostThresholdCriterion
from google.adk.evaluation.eval_metrics import EvalMetric

invocations = convert_events_to_eval_invocations(events)
evaluator = CostEfficiencyEvaluator(
    eval_metric=EvalMetric(
        metric_name=METRIC_NAME, criterion=CostThresholdCriterion(threshold=0.05)
    )
)
result = evaluator.evaluate_invocations(invocations)
for pir in result.per_invocation_results:
    print(pir.score, pir.eval_status, pir.rubric_scores[0].rationale)
```

What you trade away versus `adk eval`/`AgentEvaluator`: every other built-in metric, persistence to `eval_history/`, `num_runs` repetition, and parallelism across eval cases. See `examples/02_subagent_rollup.py` for the complete, runnable version.

**What sub-agent rollup doesn't cover:** if a delegation pattern doesn't share the plugin instance with the parent (`AgentTool(..., include_plugins=False)`, or any sub-Runner construction this package doesn't know about), there's no lifecycle signal to observe the nesting from, and that sub-portion's cost is invisible to this package — the same as any other "plugin never wired in" gap, not a new failure mode.

### Scoping the gate to one agent (`check --agent`)

Every `CapturedCall` now records which ADK agent made it — `agent_name`, sourced from `callback_context.agent_name` inside `after_model_callback` (the one hook proven to fire through every integration path this package supports, including `adk eval`). `adk-tracegauge snapshot` writes this out as a per-invocation `cost_by_agent: dict[str, float]` field, and `adk-tracegauge check --agent <name>` scopes the whole regression gate to just that agent's own cost — in both `--mode two-sample` and `--mode paired`/`auto`.

`<name>` matches the agent's own `name=` (e.g. `LlmAgent(name="capital_finder", ...)`). For the common `AgentTool`-delegation case this is the *delegated* sub-agent's name, not the parent's — see `examples/02_subagent_rollup.py`'s `capital_finder` agent.

Real output, from the published `adk-tracegauge==0.4.0` artifact, a real two-agent `AgentTool` run, and a genuine regression injected into just the sub-agent's cost:

```
adk-tracegauge check: mode=two-sample [agent=capital_finder]
adk-tracegauge check [method=two_sample]: n_baseline=35 n_current=35 (min_n=30)
  mean_baseline=$0.040000  mean_current=$0.120000
  achieved power: minimum reliably-detectable effect at 80% power, given this run's observed variance/n, is ~$0.000000 (+0.00% of mean baseline) [normal approximation to the bootstrap CI -- see _regression.py module docstring for validated accuracy]
  observed effect: +0.080000 USD (+200.00%), 98% CI [+0.080000, +0.080000] (n_boot=10000, seed=42)
  statistically_significant=True practically_significant=True (floors: min_effect_usd=0.000100 OR min_effect_pct=5.00%)
  REGRESSION: cost increased significantly (CI excludes zero) AND the increase clears the configured practical-significance floor.
```

The root agent's own cost was unaffected — scoping the gate to it separately correctly passes, same baseline/current files:

```
adk-tracegauge check: mode=two-sample [agent=root_agent]
adk-tracegauge check [method=two_sample]: n_baseline=35 n_current=35 (min_n=30)
  mean_baseline=$0.925000  mean_current=$0.925000
  observed effect: +0.000000 USD (+0.00%), 98% CI [+0.000000, +0.000000] (n_boot=10000, seed=42)
  statistically_significant=False practically_significant=False (floors: min_effect_usd=0.000100 OR min_effect_pct=5.00%)
  PASS: no regression clearing both the statistical and practical bars.
```

**Snapshot format, backward compatibility (schema_version 2→3):** `cost_by_agent` is additive — a snapshot written by `adk-tracegauge<0.4.0` (`schema_version` 1 or 2) still reads correctly under `0.4.0`; `cost_by_agent` just defaults to `{}` for every record in an old file, the same pattern this package has used for every prior schema bump. `check --agent` against such a file doesn't crash or fabricate a comparison — every record reports zero cost for any agent name, which correctly resolves to `insufficient_data` (exit code `3`), not a wrong verdict. Real output, same published `0.4.0` artifact, against a real `schema_version=2` file with no `cost_by_agent` data at all:

```
adk-tracegauge check: mode=two-sample [agent=root_agent]
adk-tracegauge check [method=two_sample]: n_baseline=0 n_current=0 (min_n=30)
  mean_baseline=$0.000000  mean_current=$0.000000
  achieved power: cannot be estimated this run (fewer than 2 samples in at least one group -- no variance estimate available).
  INSUFFICIENT DATA: each group needs >= 30 invocations for a statistically meaningful bootstrap CI (see adk_tracegauge._regression module docstring for the n>=30 rationale) -- refusing to emit a verdict.
```

If you're mid-comparison across the 0.3.x → 0.4.0 upgrade: `adk-tracegauge check` (unscoped) works identically across old and new snapshots — nothing changes there. Re-run `adk-tracegauge snapshot` on `0.4.0` for both baseline and current once you want `--agent` to actually work; this is a one-time re-capture, not a required migration for anyone not using `--agent`.

## What it reports, and what it deliberately doesn't

- **`score`**: raw cost in USD for the invocation, summed across every real model call within it (tool loops and sub-agent delegation can mean more than one model call per invocation). Not normalized, not calibrated, not a 0–1 quality score.
- **`rationale`**: a per-call breakdown — model, fresh/cached/output token counts, and their individual dollar costs, plus `price_as_of=<date>` so the number's provenance travels with it.
- **No calibrated efficiency bands.** tracegauge's own token-economy axis compares your numbers against a baseline built from 71 Claude Code sessions. That baseline is not used here, on purpose — applying a Claude-Code-derived baseline to ADK agent behavior would be an unvalidated transfer. This package reports raw counts and dollars only; set your own thresholds for what "too expensive" means for your agent, and let `adk-tracegauge check`'s bootstrap test decide what counts as a real regression rather than eyeballing a delta.
- **No trajectory-quality judging.** Out of scope — CC-specific tooling, unrelated to the cost story.

## Pricing: Gemini, Claude, GPT, and local models

`tracegauge`'s bundled price table covers Claude models only (its own domain — Claude Code sessions). This package ships and owns its own multi-provider price table (`src/adk_tracegauge/data/gemini_prices.json` — historically Gemini-only, hence the name; kept as-is rather than renamed, see `_pricing.py`'s module docstring), covering:

- **Gemini** (ADK's native backend): `gemini-2.5-pro` (+ long-context tier) and `gemini-2.5-flash` (both routed by Google from 2026-12-01 to `gemini-3.8-flash` / `gemini-3.5-flash-lite`, and priced at those models' rates from that day), `gemini-2.5-flash-lite`, `gemini-2.0-flash` (deprecated, kept for historical sessions), `gemini-3.5-flash` and `gemini-3.7-flash` (routed aliases: Google no longer prices them and serves them with `gemini-3.6-flash` / `gemini-3.8-flash`, which is what the API reports and what is priced), `gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-3.8-flash`, `gemini-3.1-flash-lite`, `gemini-3.1-pro-preview` (+ long-context tier).
- **Claude and GPT**, reached through ADK's `LiteLlm` integration (`model="anthropic/claude-opus-5"`, `model="openai/gpt-5.1"`, etc.): `claude-opus-5`, `claude-sonnet-5`, `claude-haiku-4-5`, `claude-opus-4-8`, `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna`, `gpt-5.1`, `gpt-5`, and (0.10.0) the older OpenAI families `gpt-4o`, `gpt-4o-mini`, `o1`, `o3-mini`, `gpt-4.1`, `gpt-4.1-mini`, `gpt-4.1-nano`, `o3`, `o4-mini`. Cached input is priced from each entry's own vendor-published cached rate (`cached_input_usd_per_mtok`), not one global multiplier: gpt-4o, gpt-4o-mini, o1 and o3-mini are 0.5x of input, gpt-4.1*, o3 and o4-mini 0.25x, everything else 0.1x (raw pages read 2026-10-07). The price table also records vendor shutdown dates; `gpt-4.1-nano`, `o1`, `o3-mini` and `o4-mini` shut down on 2026-10-23 (OpenAI), `gpt-5` and `o3` on 2026-12-11, `gemini-2.5-pro` and `gemini-2.5-flash` on 2026-12-01 (Google then routes them to `gemini-3.8-flash` and `gemini-3.5-flash-lite`), `gpt-5.1` on 2027-04-01, `gemini-3.1-flash-lite` on 2027-05-07, and the weekly vendor check fails once a recorded shutdown date has passed on an entry not marked retired.
- **Local/self-hosted models** (Ollama, vLLM — `ollama_chat/...`, `ollama/...`, `vllm/...`) resolve to a real, explicit zero-cost table entry — `cost_usd=0.000000`, trivially PASSED against any positive threshold, with a rationale line stating "local model, zero marginal cost, asserted via ADK_TRACEGAUGE_ASSUME_LOCAL" — **but only after an explicit opt-in.** Ollama Cloud is a real paid product routed through the *identical* `ollama_chat/`/`ollama/` LiteLlm prefix as local Ollama, and only the `api_base`/host (not visible anywhere adk-tracegauge captures usage — confirmed by reading google-adk's `models/lite_llm.py` and `models/llm_response.py` directly) tells the two apart. Set `ADK_TRACEGAUGE_ASSUME_LOCAL=1` (asserts every recognized local prefix) or `ADK_TRACEGAUGE_ASSUME_LOCAL=vllm/` (comma-separated, to assert only specific prefixes) before running your eval. Without it, a local-prefixed call reports `NOT_EVALUATED` with an actionable message naming the exact remedy — never a silent, possibly-wrong $0.00.
- **A custom-price extension mechanism**: set `ADK_TRACEGAUGE_PRICE_TABLE` to the path of a JSON file with the same schema (mirrors tracegauge's own `TRACEGAUGE_PRICE_TABLE` pattern, `TES_PRICE_TABLE` before tracegauge 0.16) to add or override entries — e.g. a model behind a paid gateway, or a Bedrock/Vertex AI/Azure-routed Claude/GPT model whose pricing differs from the first-party rate (deliberately not auto-resolved, since it can diverge).
- **Promotional/introductory pricing expires automatically, not silently.** An entry can carry `promo_until` (ISO date) and a published `standard_rate` — once `promo_until` passes, the resolver switches to `standard_rate` on its own, no manual table edit required, and the rationale states plainly whether the promo is still active (with its expiry date) or has already ended. `gemini-3.6-flash`/`gemini-3.7-flash` currently carry this (promotional through 2026-12-31, standard rate $1.50/$7.50 after). If a promotional entry's post-promo rate isn't published anywhere yet, adk-tracegauge warns loudly starting 14 days before expiry rather than silently freezing at a rate that may no longer apply — see `.github/workflows/price-freshness.yml`, which fails CI on the same 14-day window.

**An invocation whose model isn't in the table is never priced with a fallback rate.** `score` reports `None` with a rationale/warning naming exactly which model string didn't resolve and every model this package knows how to price — a cost number for the wrong model is worse than no number.

Every entry carries its own `source_url` and `fetched_on` date. 20 of the 22 entries are re-verified against the vendor's own live pricing page by `scripts/check_price_table_vs_vendor.py` (weekly, and before every release); the other 2 cannot be, and `report` says so whenever it prices with one: `gemini-2.0-flash` (retired 2026-06-01, no longer on Google's page — the rate is the last one published, kept for historical sessions) and `__local_zero_cost__` (a $0.00 policy for models you assert are local, not a vendor rate; its `source_url`/`fetched_on` are placeholders). **Prices change without notice** — verify against the source before relying on a number for a real budget decision. Two independent freshness guards: a per-entry `is_stale` check (past `STALE_THRESHOLD_DAYS=90`, warns loudly but still reports the number) at use time, and `.github/workflows/price-freshness.yml` running weekly in CI regardless of whether anyone's pushed a commit. See `_pricing.py`'s module docstring for the full detail (long-context tiering, cache-read discount verification, thinking-token billing, and the server-side built-in-tool tokens this package deliberately refuses to price rather than guess at).

## Correctness

A cost number is only useful if it is right, and a tool's own tests only check what its author thought of. [adk-cost-correctness](https://github.com/gaurav-gandhi-2411/adk-cost-correctness) is a separate, public suite of 15 deterministic cases with hand-computed expected costs and vendor-sourced prices; each case ends PASS, INCOMPLETE (the tool says it left out a component that has a published price) or FAIL (a wrong figure, or a guess). adk-tracegauge 0.11.0 scores **7 PASS / 8 INCOMPLETE / 0 FAIL** on google-adk 2.15.1 ([latest scorecard](https://github.com/gaurav-gandhi-2411/adk-cost-correctness/blob/main/scorecards/2026-12-14_adk-tracegauge_0.11.0_adk-2.15.1_15cases_2.5-cases-updated.md), 2026-12-14). Since 2026-12-01 Google serves requests for gemini-2.5-flash with gemini-3.5-flash-lite, and the suite's gemini-2.5-flash cases now say so; on the cases as they were before, 0.10.0 through 0.11.0 scored 11 / 4 / 0. The eight INCOMPLETE cases are the Gemini 3.x Google Search grounding fee (G1, G1r, G2, G2r, G3, G3r), tokens fetched by a built-in tool (T1) and audio input on gemini-3.5-flash-lite (A1): this package reports them as left out rather than pricing them.

The author of this package also wrote that suite, which is a conflict of interest. Its README opens with that disclosure, explains how the cases were chosen and what that choice does not fix, and lists every scored version, including a competing tool's, in the same table. Contest a case or an adapter by opening an issue on the suite with the arithmetic.

## Try it right now — no ADK app, no API key, no network call

```bash
pip install adk-tracegauge
adk-tracegauge quickstart
```

Two commands, no files to create. This runs a deterministic, in-memory demo agent (bundled with the package — nothing is read from your machine) through a real `InMemoryRunner`, twice, with a deliberate cost regression injected into the second run, then fires the real `adk-tracegauge check` gate against it. **Measured, not estimated — and slower than an earlier version of this README claimed (78.2s, which could not be reproduced): median 438.5s (7.3 min) from an empty virtualenv to the printed regression verdict** (3 runs: 468.7s, 438.5s, 372.0s; Windows 11, Ryzen 7 6800H, Python 3.13.5, cold pip cache, home network, `google-adk==2.7.1`). **About 88% of that was pip installing `google-adk[eval]`'s 108-package dependency tree (329.4s of a 373.5s run); this package's own install is 5.5s and the demo itself ~30s.** Those numbers are for releases up to 0.8.x, which pulled that extra. From 0.9.0 the base install is bare `google-adk` (49 distributions, not 110): measured 2026-09-21 on the equivalent composition (bare `google-adk` 2.9.2 + adk-tracegauge 0.8.1 with `--no-deps`, Windows, Python 3.11, cold pip, single run each) at 68s versus 386s for the full tree, and 92 MB versus 737 MB installed; a re-measurement of the published 0.9.0 wheel is recorded in the CHANGELOG. Same exact output every run — see `examples/` for the full script this reuses. Raw logs and harness: [`reports/quickstart_wall_clock_2026-09-20/`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/reports/quickstart_wall_clock_2026-09-20/SUMMARY.md). **Re-measured on the published 0.10.1 wheel (2026-10-22, single run, Windows 11, Python 3.13, cold pip cache, resolved `google-adk==2.12.0`): 89.5s from an empty virtualenv to the printed verdict, 83.2s of it `pip install` and 6.4s the demo** ([`reports/quickstart_wall_clock_2026-10-22/`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/reports/quickstart_wall_clock_2026-10-22/SUMMARY.md)).

`adk-tracegauge quickstart` **exits with code 1**: that is the gate's `REGRESSION` verdict on the regression the demo injects, so it is the expected result, not a failure of the install. Its closing line points to [See what your ADK agent costs](https://github.com/gaurav-gandhi-2411/adk-tracegauge#see-what-your-adk-agent-costs) above (0.10.1 and earlier name it "Use with agent", a section that no longer exists). On Windows, if `pip install` fails with `No such file or directory` under `site-packages\google\adk\...`, the path is over the Windows 260-character limit: install from a shorter directory or [enable long paths](https://pip.pypa.io/warnings/enable-long-paths).

`adk-tracegauge --version` prints the installed version (`adk-tracegauge <version>`). The package ships `py.typed` (PEP 561), so `mypy` and `pyright` check your calls into `TraceGaugeUsagePlugin`, `CostEfficiencyEvaluator` and the rest of the public API instead of reading them as untyped.

## Quickstart: the CI cost-regression gate

```bash
pip install adk-tracegauge
adk-tracegauge snapshot --entrypoint my_eval_suite:run_and_return_store --output baseline.json
adk-tracegauge snapshot --entrypoint my_eval_suite:run_and_return_store --output current.json
adk-tracegauge check --baseline baseline.json --current current.json
```

**If `adk-tracegauge` isn't found right after installing** (`CommandNotFoundException` in PowerShell, "not recognized" in cmd), this is a PATH issue, not a broken install — `pip install --user` (the default outcome of `pip install` outside a venv) puts the console script in a per-user directory Windows doesn't add to PATH automatically. Two fixes, either works:
1. Use `python -m adk_tracegauge` in place of `adk-tracegauge` everywhere in this README — always works, since it only needs `python` itself on PATH (available from `adk-tracegauge>=0.3.1`).
2. Add the script directory Windows already installed to (printed as a `WARNING` during `pip install`, typically `%APPDATA%\Python\PythonXYZ\Scripts` on Windows) to your PATH.

Installing into a virtual environment (`python -m venv`/`uv venv` + activate, then `pip install adk-tracegauge`) avoids this entirely, since an activated venv's `Scripts`/`bin` directory is already on PATH.

**Windows only: install into a short path.** `google-adk`'s dependency tree ships very deeply nested files (the reproduced case was `litellm`'s packaged assets), and an environment created under a long directory can exceed Windows' 260-character `MAX_PATH` — the install fails even though nothing is wrong with the package. Reproduced at a 280-character environment path; succeeded at 152. Create the venv somewhere short, e.g. `python -m venv C:	g-env`.

`my_eval_suite:run_and_return_store` is a zero-argument callable you already have (it runs your ADK eval — `AgentEvaluator.evaluate()` or your own `Runner` harness — with `TraceGaugeUsagePlugin` wired in; see "What this actually is" above). `adk-tracegauge check` runs a percentile bootstrap on the difference in mean cost and exits with a **real, distinguishable exit code**: `0` pass, `1` regression, `3` insufficient data, `4` pass but underpowered (either mode — see "Known limitations" below; a real, non-zero exit code your CI should distinguish from a hard failure if it treats any non-zero exit as build-failing). Real output, from a genuine +20%-mean injected regression measured fresh this session (`examples/03_ci_regression_gate.py`, both `snapshot` calls plus `check` itself run as real subprocesses, `google-adk==2.6.3`):

```
adk-tracegauge check [method=two_sample]: n_baseline=40 n_current=40 (min_n=30)
  mean_baseline=$0.008583  mean_current=$0.009998
  achieved power: minimum reliably-detectable effect at 80% power, given this run's observed variance/n, is ~$0.000536 (+6.25% of mean baseline) [normal approximation to the bootstrap CI -- see _regression.py module docstring for validated accuracy]
  observed effect: +0.001415 USD (+16.49%), 98% CI [+0.001019, +0.001801] (n_boot=10000, seed=42)
  statistically_significant=True practically_significant=True (floors: min_effect_usd=0.000100 OR min_effect_pct=5.00%)
  WARNING: the configured practical-significance floor (effectively $0.000100, from min_effect_usd=$0.000100 OR min_effect_pct=5.00%) is BELOW this run's minimum reliably-detectable effect at 80% power (~$0.000536, given the observed variance and n) -- the statistical test cannot reliably catch a real regression as small as your configured floor at this sample size. A clean/passing result here should NOT be read as strong evidence of no regression at your configured floor -- consider a larger eval set, a lower-variance cost metric, or an explicitly higher floor.
  REGRESSION: cost increased significantly (CI excludes zero) AND the increase clears the configured practical-significance floor.
```
```
$ echo $?
1
```

**Every `adk-tracegauge check` run prints its own "achieved power" figure (Phase 4 R4)** — the minimum effect size the bootstrap test could reliably (80% power) detect given THIS run's actual observed variance and `n`, plus (as shown above) an explicit `WARNING` whenever your configured `--min-effect-usd`/`--min-effect-pct` floor is smaller than that achievable floor — i.e. the gate is telling you, with real numbers from your own run, that it cannot reliably catch a regression as small as what you configured it to care about. See "Known limitations" below.

**Measured this session, not estimated:** the 3 `adk-tracegauge`-specific command lines above took **35.3s wall-clock combined** (11.75s + 11.85s + 11.75s, each dominated by cold `google-adk` import overhead, not by the actual comparison — the bootstrap itself runs in well under a second). A full copy-pasteable GitHub Actions workflow lives at [`docs/ci-snippet.md`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/docs/ci-snippet.md).

**Why the CI gate is `adk-tracegauge check`, not the `adk eval` metric above:** `adk eval`'s own process exit code does not reflect PASSED/FAILED (verified live — see "Also: a real PASS/FAIL cost metric inside `adk eval`" above), so it cannot gate a CI job on its own; and `AgentEvaluator.evaluate()`, ADK's pytest-style harness, had a real, source-confirmed polarity bug before google-adk 2.13.0 that can invert pass/fail for a lower-is-better metric like cost (see "Known limitations"). `adk-tracegauge check` is this package's own code, with its own real exit codes, proven to work standalone — that's the actual, statistically-measured differentiator (see "Known limitations" for the honest caveats on detection power at small `n`, and how `--mode paired` fixes them).

## Shipped default, stated plainly

`adk-tracegauge check` defaults to `--mode auto`, and — as of Phase 7 U1 — that default now **prefers a paired comparison**: whenever a stable per-eval-case key resolves (`eval_case_id` first, recovered via `--eval-history`; `session_id` as a fallback) with at least `--min-n` (30) overlapping cases between baseline and current, paired mode runs. **Only when no such key resolves, or fewer than `min_n` cases overlap, does it automatically fall back to an unpaired two-sample comparison** using the full baseline/current cost distributions — never a mix of the matched subset and the rest. The resolved mode and key are printed on every single run, unconditionally, never silently assumed.

**Which harness yields which key — verified live against the published package, both paths, not assumed:**
| Harness | Key that resolves | How |
|---|---|---|
| `adk eval` CLI (this package's documented quickstart) | `eval_case_id` | `adk-tracegauge snapshot --eval-history <path-to-adk-eval's-.evalset_result.json>` |
| Hand-rolled `Runner`/`InMemoryRunner`, `session_id` pinned by hand (`runner.run_async(session_id=...)`), no `adk eval` involved | `session_id` | Live-captured directly, no `--eval-history` needed |

A hand-rolled harness resolving `key=session_id` is the *expected*, correct outcome for that harness — it is not the `adk eval` path, and does not indicate `eval_case_id` resolution failing there. See `examples/04_paired_mode_via_adk_eval_cli.py` (the real `adk eval` CLI path) and `examples/05_hand_rolled_session_id_pairing.py` (the hand-rolled path) for both, runnable end to end.

At the shipped configuration — `confidence=0.98`, `min_n=30` — here is what that default actually detects, measured by Phase 7 U2's grid (`scripts/measure_regression_confidence_grid.py`, Wilson 95% CIs on every cell; full 18+18-cell table in "Known limitations" below and `reports/confidence_grid_u2.json`), corrected to **5,000 trials/cell** during the Phase 8 FPR-anomaly audit (`docs/audit/FPR_ANOMALY.md`) — trials 0–1,999 are byte-identical to the original 2,000-trial run, extended rather than replaced:

**Paired mode — the default, whenever a pairing key resolves:**
- False-positive rate: **1.46% [1.16%, 1.83%] (73/5,000 trials)**

**Two-sample fallback — what you get when no pairing key resolves, stated separately and not blended into the paired numbers above:**
- False-positive rate: **1.30% [1.02%, 1.65%] (65/5,000 trials)**

**On the two FPR figures above**: an earlier (2,000-trial) measurement reported paired mode's FPR as higher than two-sample's here — an audit (`docs/audit/FPR_ANOMALY.md`) found that comparison was never significance-tested and does not hold up when tested (a two-proportion z-test on this exact cell: z=0.69, p=0.49, not significant); see "Known limitations" below for the full corrected grid and investigation.

### Power depends on your own cost variance — there is no single number

**What this gate reliably catches, stated first, not buried under the caveats below:** at real measured hosted-model variance (`gemini-3.5-flash-lite`, a genuine 36-case evalset — see the real-hosted-model section further down), the shipped paired default catches a **25% cost regression 98.00% of the time at `n=30`, the shipped minimum eval-set size** [97.29%, 98.53%] — a model swap, a new tool call added to every turn, a prompt-template change that meaningfully bloats context: the class of regression that actually happens in practice, not a constructed edge case. **No other cost-regression tool publishes a power number for its own gate at all** — stated once, plainly, not as a recurring comparison: this isn't a claim of being better than a specific named competitor, it's a claim that this number existing, measured and citable, is itself unusual for the category. The rest of this section is about the part that's genuinely harder — a fine-grained 10% drift needs a substantially larger eval set to catch reliably (below) — stated with the same rigor, not softened to protect the headline above.

A previous version of this README stated one power figure ("99.22% at n=30") as if it applied universally. It doesn't: that figure assumed one specific cost-variance level, and Phase 9 AC1/AD1 (`docs/audit/AC1_SKEW_SENSITIVITY.md`) found power is highly sensitive to that assumption — a plausible, equally-unmeasured alternative assumption put the same n=30 cell at ~5% power, not 99%. **Replacing one assumed number with another isn't a fix — the honest fix is showing power as a function of the one variable that actually determines it: how much your own per-invocation cost varies.**

**What "CV" means, in plain terms**: the coefficient of variation is your per-invocation cost's standard deviation divided by its mean — in short, how much cost varies from one invocation to the next across your eval set. A CV of 0.1 means invocation costs cluster tightly around the mean (low variability, e.g. near-identical prompts hitting a fixed-length response); a CV of 1.0 means costs vary about as much as the mean itself (high variability, e.g. eval cases spanning very different task complexity or output length). Compute your own: `stdev(costs) / mean(costs)` over a snapshot's `cost_usd` values.

**The two modes need a different CV measured against your data, because pairing cancels a different noise source than two-sample sees.** Two-sample mode's power depends on the raw CV of your per-invocation costs (what you'd compute directly from a `snapshot`'s `cost_usd` values — includes both case-to-case cost differences and run-to-run noise). Paired mode cancels out case-to-case cost differences entirely (that's the whole mechanism pairing relies on — see "Shipped default" above), so its power depends instead on the **within-case** CV — how much cost varies for the *same* eval case across independent runs, a narrower, harder-to-observe-directly quantity.

**Paired mode's own within-case noise has two DIFFERENT plausible shapes, not one — and this README shows both, not a pick.** `docs/audit/Q1A_RECONCILIATION.md` traced an apparent 3.5x gap between this package's own originally-published paired grid (99.22%/99.45% at n=30) and a later real measurement (28.45%/32.25%, same n) back to a genuine difference in what each assumes about how within-case cost noise behaves — not a bug in either:

- **Regime A — fixed absolute dollar noise.** The originally-published grid's own generator: every case gets the SAME dollar amount of noise regardless of that case's own cost level. **This approximates an evalset of near-identical cases** — the same prompt run repeatedly, where response-length noise is roughly constant in dollar terms whether the case is cheap or expensive.
- **Regime B — proportional (CV-scaled) noise.** This package's own CV-sweep table (below): noise scales WITH each case's cost level, so a $0.01 case is not expected to have the same absolute dollar noise as a $0.001 case. **This approximates an evalset of genuinely varying task complexity** — a mix of short factual questions and long-form generation, where cost itself varies a lot case to case and so does the noise around it.

**How to tell which regime your evalset is in, in one sentence**: if your eval cases are variations on essentially one task (same prompt shape, similar expected response length), you're closer to Regime A; if your cases span genuinely different task complexity (some short, some long, different tool-call depth), you're closer to Regime B — and real measurement (below) found a genuinely mixed-complexity evalset lands solidly in Regime B, not Regime A, even though its raw CV number technically fell inside Regime A's own quoted "3-20%" band.

**Regime A — fixed absolute dollar noise, power to detect a true 10% cost regression, confidence=0.98, >=2,000 trials/cell, Wilson 95% CIs** (`scripts/measure_absolute_sd_grid.py`, full grid in `reports/absolute_sd_grid.json`; `$0.0008` is the originally-published grid's own constant, reproduced here at 99.00% vs. the original 99.22% — within sampling noise, confirming this table's harness matches the historical one):

| Absolute SD \ n | 30 | 50 | 100 |
|---|---|---|---|
| $0.0002 | 100.00% [99.81%, 100%] | 100.00% [99.81%, 100%] | 100.00% [99.81%, 100%] |
| $0.0004 | 100.00% [99.81%, 100%] | 100.00% [99.81%, 100%] | 100.00% [99.81%, 100%] |
| $0.0008 (original) | 99.00% [98.46%, 99.35%] | 100.00% [99.81%, 100%] | 100.00% [99.81%, 100%] |
| $0.0016 | 55.80% [53.61%, 57.96%] | 78.30% [76.44%, 80.05%] | 97.90% [97.17%, 98.44%] |
| $0.0032 | 15.35% [13.84%, 17.00%] | 24.05% [22.23%, 25.97%] | 46.35% [44.17%, 48.54%] |

**Regime B — proportional CV, power to detect a true 10% cost regression, confidence=0.98, >=2,000 trials/cell, Wilson 95% CIs** (`scripts/measure_power_by_cv_grid.py`, full grid with CIs in `reports/power_by_cv_grid.json`):

**Two-sample (CV = raw per-invocation cost CV — always this regime, two-sample has no absolute-SD analogue since it doesn't use a case-level structure at all):**

| CV \ n | 30 | 50 | 100 |
|---|---|---|---|
| 0.1 | 91.65% [90.36%, 92.78%] | 99.35% [98.89%, 99.62%] | 100.00% [99.81%, 100%] |
| 0.2 | 35.30% [33.24%, 37.42%] | 55.75% [53.56%, 57.91%] | 85.00% [83.37%, 86.50%] |
| 0.4 | 9.85% [8.62%, 11.23%] | 14.05% [12.60%, 15.64%] | 27.85% [25.93%, 29.86%] |
| 0.6 | 5.65% [4.72%, 6.75%] | 7.60% [6.52%, 8.84%] | 14.50% [13.02%, 16.11%] |
| 1.0 | 4.15% [3.36%, 5.12%] | 4.50% [3.68%, 5.50%] | 8.55% [7.40%, 9.86%] |
| 1.5 | 2.50% [1.90%, 3.28%] | 4.55% [3.72%, 5.55%] | 4.90% [4.04%, 5.94%] |
| 2.0 | 3.30% [2.60%, 4.18%] | 3.40% [2.69%, 4.29%] | 4.20% [3.41%, 5.17%] |

**Paired (CV = within-case cost CV across independent runs of the same eval case):**

| CV \ n | 30 | 50 | 100 |
|---|---|---|---|
| 0.1 | 58.35% [56.18%, 60.49%] | 83.20% [81.50%, 84.77%] | 98.05% [97.35%, 98.57%] |
| 0.2 | 18.55% [16.91%, 20.31%] | 27.35% [25.44%, 29.35%] | 49.45% [47.26%, 51.64%] |
| 0.4 | 8.15% [7.03%, 9.43%] | 8.85% [7.68%, 10.17%] | 13.85% [12.41%, 15.43%] |
| 0.6 | 4.20% [3.41%, 5.17%] | 5.05% [4.17%, 6.10%] | 6.65% [5.64%, 7.83%] |
| 1.0 | 2.60% [1.99%, 3.39%] | 3.60% [2.87%, 4.51%] | 5.00% [4.13%, 6.04%] |
| 1.5 | 3.10% [2.43%, 3.95%] | 3.00% [2.34%, 3.84%] | 3.65% [2.91%, 4.56%] |
| 2.0 | 3.10% [2.43%, 3.95%] | 2.30% [1.73%, 3.05%] | 3.90% [3.14%, 4.84%] |

**CV rows 1.5/2.0 added because a real measurement now exceeds the table's original top row (1.0)** — see the real-hosted-model paragraph below. At CV≥1.5, BOTH modes collapse to near-random-chance power (2–5%) regardless of `n` — extending the table doesn't reveal a recoverable regime at high variance, it confirms there isn't one; `n` alone cannot buy back power once variance dominates the effect size this badly.

**Neither regime table replaces the other — read whichever matches your own evalset's shape, per the one-sentence test above.** They are not competing estimates of the same thing; they are honest answers to two different questions ("what if my noise is a constant dollar amount" vs. "what if my noise scales with cost"), and a workload can genuinely sit in either.

**The strongest thing in this whole section: `adk-tracegauge check`'s own "achieved power" line is correct under EITHER regime, with no regime-guessing required.** It is computed directly from THIS run's own observed variance and `n` (`_regression.py`'s `minimum_detectable_effect_usd`, a normal approximation to the bootstrap CI) — never from an assumed constant, an assumed CV, or a choice between Regime A and B. The two tables above exist to explain the SHAPE of the tradeoff and help you sanity-check whether a given `n` is remotely enough before you run anything; your own run's printed line is the one number that actually applies to you, and it doesn't care which regime you're in because it was never computed from either — it's computed from your real data every time.

**A real, measured within-case CV — Regime B, the shipped default's real-world case.** `scripts/measure_within_case_cv_ollama.py` ran the same 36-case evalset TWICE (real repeats of the SAME cases, not two different evalsets) against `ollama_chat/qwen2.5:7b`, and measured **within-case CV = 0.1566** (pooled duplicate-measurement estimator; bias check t-stat=-0.189, not significant — the two runs are exchangeable). Locating this on the Regime B table above (measured directly at n=30 and n=36, not interpolated — `scripts/measure_q1_within_case_power.py`): **power to detect a true 10% cost regression is 28.45% [26.52%, 30.47%] at n=30 (the shipped `min_n`), and 32.25% [30.24%, 34.33%] at n=36 (this evalset's actual size)** — both far below the 80%-power bar, and roughly 1/3 of a previous, unqualified "99.22%" figure this README used to publish (that original figure was Regime A's own $0.0008 point, not wrong for Regime A, just not universal). 25%-effect power stays strong (92.25%/96.35%). Domain of validity: one evalset, one local model, two repeats per case — see `docs/audit/Q1_WITHIN_CASE_CV.md` for the full investigation, including why skewness could not be estimated from two repeats and what sampling temperature Ollama used. Full reconciliation, including a scale-mismatch false start caught and discarded before publication, in `docs/audit/Q1A_RECONCILIATION.md`.

**The same measurement, repeated against a real hosted model, not just local Ollama.** Measured on the identical 36-case evalset against `gemini-3.5-flash-lite` (a real, paid Gemini API call — `scripts/measure_real_cv_gemini.py`/`measure_within_case_cv_gemini.py`, full detail in `docs/audit/AD2_REAL_CV_MEASUREMENT.md`): **across-case CV 1.2326** (governs the two-sample fallback path) and **within-case CV 0.1307** (governs the shipped paired default). One evalset, one real hosted model — not a general claim about ADK cost variance across workloads, the same caveat as the Ollama measurement above.

The two real-model CVs move in OPPOSITE directions relative to Ollama: across-case is 25.4% HIGHER (worse for two-sample), within-case is 16.6% LOWER (better for paired). **Two-sample is not a usable regression gate at the real measured across-case CV, stated plainly, not softened**: 1.2326 exceeds this table's original top row (1.0), where power was already 4.15–8.55%; the newly-added 1.5/2.0 rows above show it only gets worse, not better, at higher n. A workload whose two-sample fallback is actually exercised (no pairing key resolves) at real-world variance this high will not reliably catch a 10% regression at any evalset size in this table — pairing is required, not merely preferred, for such a workload.

**Paired mode's real-world number, computed directly at CV=0.1307 (not interpolated — `scripts/measure_al1_al2_extended_grids.py`), is the actual deliverable:** power to detect a true 10% cost regression is **37.85% [35.75%, 40.00%] at n=30** (the shipped `min_n`) and **43.50% [41.34%, 45.68%] at n=36** (this evalset's size) — meaningfully higher than Ollama's own real-CV figures (28.45%/32.25%) since the real hosted model is more consistent run-to-run, but still well below the 80%-power bar. At a 25% effect, power is strong either way: **98.00% [97.29%, 98.53%] at n=30**, **99.35% [98.89%, 99.62%] at n=36**. **Stated plainly: at n=30, the shipped default does NOT reliably detect a true 10% cost regression, even at the real, favorable, measured hosted-model variance** — it detects one about 2 times in 5, not 4 times in 5. It reliably detects a 25% regression at any evalset size in this table.

Sampling was not deterministic in either hosted measurement (a temperature=0 setup would understate real run-to-run variance and make the within-case figure a floor — this was checked, not assumed): no client-side `generate_content_config` override was set in either script, and Gemini's own listed default for this model (`temperature=1.0`, confirmed via the free `models.list()` metadata endpoint) is non-zero. This is also directly confirmed empirically — 24 of the 36 within-case cost deltas were genuinely nonzero (dominated by the longer-form B/C task tiers); the trivial-recall tier's near-total run-to-run determinism (10/12 cases byte-identical cost) is a property of those specific short-factual-answer prompts having very low output entropy, not a suppressed-sampling artifact.

**No shipped default changed as a result of this table.** `confidence=0.98` and `min_n=30` stay as shipped — this section replaces a misleading single number with an honest, regime-labeled range, not a new tuning decision. See `docs/audit/AC1_SKEW_SENSITIVITY.md`, `docs/audit/AD2_REAL_CV_MEASUREMENT.md`, `docs/audit/Q1_WITHIN_CASE_CV.md`, and `docs/audit/Q1A_RECONCILIATION.md` for the investigation and real (not assumed) CV measurements from actual local-model runs.

## What this gate can and cannot detect

No competitor found in this project's Phase 1 competitive research reports statistical power at all — only pass/fail. This honest breakdown of what the test can and can't actually see, at the sizes real ADK eval sets run at, is the differentiator.

**CV caveat on all three bullets below**: the 25%/5% figures here (unlike the 10% case above) have not been re-swept across CV — they come from the same original, low-assumed-CV generator the "Power depends on your own cost variance" section above found unrepresentative. Treat the DIRECTION as informative (large regressions are easy, small ones are hard, at any CV) but not the exact percentages, which are specific to that one assumed variance level:

- **Large regressions (25%+): reliably detected at any realistic `n`, either mode, AT THE ORIGINAL ASSUMED (LOW) CV.** Both modes saturate to ≥99.95% detection at every measured `n`/confidence combination (Phase 7 U2's grid; full data in `reports/confidence_grid_u2.json`) — likely to stay robust at higher real-world CV too, since the CV-swept 10% table above shows even the harder 10% case still detects reasonably at low `n`/high CV in two-sample mode, but this has not been directly re-measured at 25% effect.
- **Moderate regressions (10%): measured across CV, see "Power depends on your own cost variance" above.** A single "near-ceiling" claim at this effect size was found to hold only under one, unmeasured, assumed variance level — read the CV x `n` table above instead of trusting one number here.
- **Small regressions (5%): not reliably detected at small `n` under the original assumed CV, and CV-sensitivity means this is a floor, not a fixed number.** At the shipped `confidence=0.98`, two-sample at `n=30` (`min_n` itself) detects a true 5% regression only **16.20% [13.23%, 19.69%] (81/500 trials)** of the time (Phase 5 S4's grid) at that original assumed CV, rising to **24.80% [21.22%, 28.77%] (124/500 trials)** at `n=50` — already nowhere near the project's own 80%-power "reliable" bar, and the CV-sweep above shows 10%-effect power only gets worse at higher CV, so a real-world 5%-effect detection rate at realistic cost variance is very likely lower than these figures, not higher. Pairing helps but does not fix this at small `n`: Phase 7 U1's paired-mode grid measured **49.80% [46.71%, 52.89%] (498/1,000 trials)** at `n=25` under the same original assumed CV, still well under 80%. A 5% regression at a realistic ADK eval-set size is a real blind spot of this gate, in both modes — not something the paired-mode default quietly papers over, and probably a worse blind spot than these specific numbers suggest.

This honest framing — stating where the gate is weak, in numbers, rather than only where it's strong — **is the actual value proposition**: a cost gate that silently pass/fails with no power information gives you false confidence exactly where this one tells you, on every run (the "achieved power" line above), that it can't reliably see what you configured it to catch.

## Sample completeness: is `n` what you actually asked for?

**This is not a bug-detection feature.** It is a validity precondition on this
package's own statistical output. `adk-tracegauge check`'s "achieved power" line
(above) is a real, honest statement about what the gate could reliably detect
— but only over the sample it actually ran. Until this feature, nothing in
this package could tell a genuinely complete `n` apart from one silently
shortened somewhere upstream: a dropped eval case looks, from `adk-tracegauge`'s
own vantage point, exactly like an eval set that legitimately has fewer
cases. `adk-tracegauge snapshot --eval-set-file <path>` (used alongside
`--eval-history`, required together — see below) closes that specific gap: it
checks the captured sample against the eval set's own definition, before you
ever get to `check`.

```bash
adk-tracegauge snapshot \
  --entrypoint my_eval_suite:run_and_return_store \
  --output current.json \
  --eval-history <path-to-adk-eval's-.evalset_result.json> \
  --eval-set-file <path-to-the-original-.evalset.json> \
  [--requested-cases case_1,case_2] [--num-runs N]
```

**Real, end-to-end, verbatim output — a PARTIAL drop, not a synthetic
example.** A total capture failure (0 of 1 case) is one a user notices from
an empty snapshot regardless of this feature — this check's real value is a
*partial* drop that still produces a confident, nothing-looks-wrong
regression verdict. `examples/06_partial_capture_completeness_demo.py` builds
a real 10-case eval set (`case_0`..`case_9`) and runs it twice through the
REAL `adk eval` CLI (`cli_eval`, in-process via `click.testing.CliRunner`) —
verified against BOTH this repo's own pinned dependency range
(`google-adk==2.6.3`, PyPI) and, separately, a dedicated venv built directly
from a pinned `google/adk-python` `origin/main` checkout (`c506ddf3`,
`google.adk.__version__ == 2.8.0` — same checkout used elsewhere in this
project's own verification work), with byte-for-byte identical numeric
output (mean costs, achieved power, CI bounds, missing case IDs) on both:
a `baseline` agent where all 10 cases succeed,
and a `current` agent where `case_3` and `case_7` raise inside
`generate_content_async` — a real crashed inference, caught exactly the way
`LocalEvalService._perform_inference_single_eval_item` catches any exception
per-case (`except Exception: inference_result.status =
InferenceStatus.FAILURE`, confirmed by reading `local_eval_service.py`
directly): the case still gets a `FAILED` entry in ADK's own
`.evalset_result.json`, with the `session_id` that was allocated before
inference ran — but `after_model_callback` never fires for it, so
`adk-tracegauge` captures literally nothing. 8 of 10 cases capture normally,
plus a real, deterministic +6,000-prompt-token regression baked into every
surviving `current` case:

```
=== WITHOUT --eval-set-file (current behavior): `adk-tracegauge check` on the silently-shortened n=8 ===
adk-tracegauge snapshot: wrote 8 record(s) to current_snapshot_no_completeness.json
adk-tracegauge check: mode=paired (key=eval_case_id, 8 overlapping eval_case_ids matched between baseline and current)
adk-tracegauge check [method=paired]: n_baseline=8 n_current=8 (min_n=8)
  mean_baseline=$0.005001  mean_current=$0.006808
  achieved power: minimum reliably-detectable effect at 80% power, given this run's observed variance/n, is ~$0.000113 (+2.26% of mean baseline) [normal approximation to the bootstrap CI -- see _regression.py module docstring for validated accuracy]
  observed effect: +0.001807 USD (+36.13%), 98% CI [+0.001732, +0.001885] (n_boot=10000, seed=42)
  statistically_significant=True practically_significant=True (floors: min_effect_usd=0.000100 OR min_effect_pct=5.00%)
  WARNING: the configured practical-significance floor (effectively $0.000100, from min_effect_usd=$0.000100 OR min_effect_pct=5.00%) is BELOW this run's minimum reliably-detectable effect at 80% power (~$0.000113, given the observed variance and n) -- the statistical test cannot reliably catch a real regression as small as your configured floor at this sample size. A clean/passing result here should NOT be read as strong evidence of no regression at your configured floor -- consider a larger eval set, a lower-variance cost metric, or an explicitly higher floor.
  REGRESSION: cost increased significantly (CI excludes zero) AND the increase clears the configured practical-significance floor.

adk-tracegauge check exit code: 1
```

```
=== WITH --eval-set-file (this feature): the SAME current-run capture, completeness-checked ===
adk-tracegauge snapshot: wrote 8 record(s) to current_snapshot_with_completeness.json, 8/8 record(s) resolved to a real eval_case_id via --eval-history
adk-tracegauge completeness: INCOMPLETE_CAPTURE -- 8/10 expected invocation(s) captured across 8/10 expected eval case(s); Missing entirely: case_3, case_7. Sample is shorter than the eval set defines, so any regression-gate result is computed on this incomplete n -- not a claim about why.

exit_code: 5
```

**Same underlying capture, same run — the point this demonstrates:** without
`--eval-set-file`, `adk-tracegauge check` runs to completion on the
silently-shortened `n=8`, reports a real `REGRESSION` verdict, a non-degenerate
achieved-power figure (~$0.000113, a real minimum-detectable-effect estimate
from actual bootstrap resampling of 8 non-identical paired deltas — this
fixture adds real per-case Gaussian noise, std=350 tokens, independently drawn
for baseline and current, specifically so this number isn't a degenerate
zero-variance artifact), and a CI with real, non-zero width
(`[+0.001732, +0.001885]`), then exits `1` — nothing anywhere in that output
signals that the eval set actually defines 10 cases, not 8. It reads exactly
like a genuinely complete 8-case run, because from `check`'s own vantage point
it is one — the information that 2 cases silently dropped is only visible via
`--eval-history`/`.evalset_result.json`'s bookkeeping, which `check` never
sees. With `--eval-set-file`, the SAME captured data resolves `8/8` records to
a real `eval_case_id`, correctly names `case_3` and `case_7` as missing, and
exits `5` before the misleadingly-complete-looking regression verdict above is
ever the only signal you get.

A total-capture example (`num_runs=0` on a 1-case eval set — a shorter, more
obvious failure a user would notice from an empty snapshot even without this
feature) previously served as this section's lead; it reproduced
[#6951](https://github.com/google/adk-python/issues/6951)'s own confirmed
`evaluate_eval_set(..., num_runs=0)` mechanism directly. It is not reproduced
here — the partial-drop case above is the one this feature actually earns its
keep on — but the mechanism itself is real and still applies: `num_runs=0`
means no `Runner.run_async` call happens for any case at all, so
`after_model_callback` never fires and `adk-tracegauge` captures nothing,
indistinguishable (without this feature) from a genuinely empty eval set.

**Why `--eval-history` is required alongside `--eval-set-file`, not optional
— verified, not assumed, against the real mechanism above:** an expected case
ID from the eval-set file can only be matched against an observed captured
record/skip via the same `session_id` join `--eval-history` already performs
to resolve `eval_case_id` (see "What this actually is," above); without that
join, EVERY record's `eval_case_id` is `None`, and `evaluate_completeness` has
no way to attribute an observed invocation back to an expected case ID at all.
A weaker, decoupled design was considered — an aggregate `--eval-set-file`-only
check comparing just total observed vs. total expected invocation counts,
with no `--eval-history` and no per-case IDs — and rejected: it cannot
distinguish a real dropped case from a wrong/stale `--eval-set-file` (the
`wrong_eval_set` guard below fundamentally needs the same case-level join),
so a caller pointed at the wrong file would get a plausible-looking but
meaningless count mismatch instead of `wrong_eval_set`'s explicit refusal.
`adk-tracegauge snapshot --eval-set-file <path>` therefore refuses outright
with `SystemExit` when `--eval-history` is omitted, rather than degrade into
either a check where every expected case looks unmatched regardless of
whether the run was actually complete, or a strictly weaker count-only check
that reintroduces the exact wrong-file ambiguity `wrong_eval_set` exists to
close. **This coupling is not circular** — see "Why the original eval-set
file..." below for the reason `--eval-history`'s role here (resolving *which*
observed record belongs to *which* case) is a different, non-circular use
than treating it as ground truth for *how many* cases were expected (which
this package never does). A dedicated test
(`test_cmd_snapshot_eval_history_resolves_zero_records_still_reports_wrong_eval_set`,
`tests/test_cli.py`) proves the check still degrades correctly — to
`wrong_eval_set`, not a false `incomplete_capture` claiming every case
dropped — even when `--eval-history` itself resolves zero records against
real captured data (a stale/mismatched history file, not a dropped case).

**A second, distinct failure mode, and why it's a separate status/exit code:**
`--eval-set-file` introduces a failure mode `--eval-history` alone doesn't
have — pointing it at the wrong file (or a stale one from a different eval
set) yields confident nonsense: every real case looks "missing," even though
the run itself was fine. `evaluate_completeness` checks for this explicitly —
if **zero** expected case IDs match **any** observed record or skip, despite
real data having been captured, that's reported as `wrong_eval_set` (exit
code `6`), never `incomplete_capture` (exit code `5`). Conflating the two
would make a file mistake indistinguishable from a real dropped case; an
empty snapshot (nothing captured at all — e.g. the `num_runs=0` total-capture
mechanism above) does NOT trigger `wrong_eval_set` — with no observed data at
all, there is no basis to conclude the file is wrong rather than the run
having genuinely produced nothing, so that case correctly falls through to
`incomplete_capture` instead (see
`test_evaluate_completeness_empty_snapshot_is_incomplete_not_wrong_file`,
`tests/test_snapshot.py`).

**Why the original eval-set file, and not ADK's own `.evalset_result.json`,
is the source of "expected"** — the most defensible part of this design, worth
stating plainly: `.evalset_result.json` (what `--eval-history` already reads,
for `eval_case_id` pairing) is *produced by the same pipeline this check
exists to verify*. A case silently dropped before producing any result is,
by construction, also absent from that file — treating it as ground truth
for "how many cases were expected" would be circular: it would agree with a
run that dropped a case just as readily as one that didn't, because it only
ever reflects what the pipeline *claims* it ran, never what it was *asked*
to run. The eval-set file is authored before any run happens and isn't
produced by anything this mechanism checks — it's the one independent source
of truth available.

**Scope, stated honestly against [`eval-defect-bench`](https://github.com/gaurav-gandhi-2411/eval-defect-bench)**,
the benchmark this workspace built from real, historical `google/adk-python`
bug-fix commits in this same subsystem: its `SILENT_ACCUMULATION_LOSS` shape
(`TAXONOMY.md`, n=6) covers exactly this class — "something that should have
contributed to the final verdict silently didn't, and nothing in the return
value signals that anything is missing." Completeness reconciliation covers
**2 of those 6** (`#3`, `#5` — the empty-collection-guard-non-execution
sub-mechanism in `AgentEvaluator.evaluate_eval_set`, the exact mechanism
reproduced above and the one `#6951` itself was filed against), not the
other 4, for two distinct reasons — not rounded up to "most of the shape":

- **`#18`, `#20`, `#27`** (the zip-truncation/`num_samples=0` sub-mechanism in
  `LlmAsJudge.evaluate_invocations`) are **structurally out of reach at this
  package's integration point.** Every registered `Evaluator` — including
  `adk-tracegauge`'s own `CostEfficiencyEvaluator` — receives the *same* full
  `actual_invocations` list from `LocalEvalService` for a given eval case.
  When a *sibling* metric silently drops an invocation from its own
  per-invocation results internally, `adk-tracegauge`'s own invocation count
  for that case is completely unaffected — it still receives, captures, and
  prices every real invocation normally. There is no API surface exposing
  another registered metric's own result count to this one; catching this
  sub-mechanism would need `LocalEvalService`-level introspection ADK doesn't
  expose, not a runtime signal reachable from a plugin/evaluator's own
  position in the pipeline.
- **`#23`** (unconditional overwrite in
  `EvaluationGenerator.convert_events_to_eval_invocations`, `user_content =
  event.content` silently discarding a valid earlier value) is out of reach
  for a *different* reason: it doesn't reduce invocation or case **count** at
  all. The invocation still exists, still reaches every registered
  evaluator, still gets counted correctly by this check — it just carries
  wrong *content*. A pure count/ID reconciliation, by construction, has
  nothing to say about per-invocation content correctness, regardless of
  integration point.

## Examples

Three runnable, independently-verified scripts under [`examples/`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/tree/main/examples/) — all three re-run fresh this session, byte-identical to their documented output (deterministic seeds throughout):

1. [`03_ci_regression_gate.py`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/examples/03_ci_regression_gate.py) — the CI gate above, end to end (`adk-tracegauge snapshot` + `adk-tracegauge check` as real subprocesses). 53.4s (includes 3 separate cold `google-adk` import subprocesses via the demo wrapper itself, not just the 3 CLI calls timed standalone above).
2. [`01_minimal_cost_gate.py`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/examples/01_minimal_cost_gate.py) — the `adk eval` metric quickstart above, as a standalone script. 31.4s.
3. [`02_subagent_rollup.py`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/examples/02_subagent_rollup.py) — a real two-agent `AgentTool` delegation, showing the parent+child dollar rollup (`$0.565` combined, verified against the price table by hand). 14.0s.

Each has a header comment stating exactly how to run it and what output to expect.

## Compatibility risk

Registration uses `google.adk.evaluation.metric_evaluator_registry`, which google-adk marks `@experimental`. This package declares `google-adk>=2.6.0` with **no upper bound** (same for the `[eval]` extra): a cap goes stale within weeks of an ADK release and its only observed effect was pip silently *downgrading* users already on a newer google-adk (0.9.1 against ADK 2.10/2.11, fixed in 0.9.2 and removed in 0.9.3). **Tested range: `>=2.6.0` and `<2.18.0`** (CI smoke-tests 2.6.0, 2.9.2, 2.11.0, 2.12.0, 2.13.0, 2.15.1, 2.16.1 and 2.17.1; the full suite passes on 2.9.2, 2.10.0, 2.11.0, 2.12.0, 2.13.0, 2.15.1, 2.16.1 and 2.17.1). If the installed google-adk is newer than that, the first use logs one line saying so and carries on — it never fails. **How compatibility is monitored:** the daily `pypi-canary` job installs the *newest* google-adk and runs the whole suite, and the owner's weekly check alerts when a newer google-adk exists than this release was tested against. See `CHANGELOG.md` for each release's tested range. If the registry API breaks in a future release, registration happens at import time as a side effect, so the failure mode is a loud, immediate error on `import adk_tracegauge`, not a silent no-op. The one thing that is tolerated is the registry module being *missing* (no `[eval]` extra, so no pandas): registration is then skipped, `adk_tracegauge.EVAL_REGISTRATION_SKIPPED_REASON` says why, and only `ModuleNotFoundError` is caught — an `AttributeError` or a moved symbol still fails the import. A CI job (`bare-adk`) runs the whole base surface on bare google-adk 2.6.0, 2.9.2, 2.11.0, 2.12.0, 2.13.0, 2.15.1, 2.16.1 and 2.17.1.

**Python 3.14 is supported and verified, not just admitted by an open-ended `requires-python`.** `requires-python = ">=3.11"` carries no upper bound, so nothing stops a 3.14 install by accident — this package explicitly tested that case rather than leaving it untested-but-technically-allowed: the full test suite and all `examples/` scripts pass clean on Python 3.14.4 in an isolated venv, no code changes required. `Programming Language :: Python :: 3.14` is a real classifier, in CI's test matrix, not aspirational.

**Python 3.10 is not supported from 0.11.0.** It reached end of life on 2026-10-01 ([PEP 619](https://peps.python.org/pep-0619/)), and google-adk 2.12+ need 3.11+ anyway. **0.10.x is the last series that installs on 3.10.** Because `requires-python` is in the package metadata, `pip install adk-tracegauge` on 3.10 picks the newest 0.10.x by itself, with no error.

The hand-rolled sub-agent-rollup harness additionally depends on `EvaluationGenerator.convert_events_to_eval_invocations` — a non-public ADK internal with no `@experimental` marker at all (no stated breakage discipline whatsoever). **This package's own primary paths (`adk-tracegauge check`, and `after_model_callback` + `adk eval`) never call this function** — confirmed by grep, nothing under `src/adk_tracegauge/` touches it outside `_compat.py`; only the optional sub-agent-rollup harness pattern does. Because it's still needed for that one path, it's wrapped behind `adk_tracegauge._compat.convert_events_to_eval_invocations`, which runs a version check against this package's known-tested `google-adk` range and raises a clear, actionable `RuntimeError` — naming the installed version and exactly which integration path is affected — instead of a bare, unexplained `AttributeError`/`ImportError` if the internal has moved. See `_compat.py`'s module docstring and `tests/test_compat.py` for the version-guard tests, including a simulated unsupported-version case.

A scheduled CI job (`.github/workflows/pypi-canary.yml`) installs the *latest* `google-adk[eval]` release (there is no upper bound to ignore) and runs the full test suite daily, so a break surfaces on a schedule rather than via a user bug report.

## Troubleshooting

Real, live-triggered errors and their fixes — see [`docs/troubleshooting.md`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/docs/troubleshooting.md) for the full text and context:

- **Wrong `google-adk` version installed** (below the `>=2.6.0` floor, or an ADK release whose internals moved) → a loud `ModuleNotFoundError`/`RuntimeError` at import time, not a silent wrong answer. Newer than the tested range alone only logs one line.
- **Unknown/unresolvable model** → `score=None` plus an actionable warning naming every model this package can price.
- **Missing threshold** → a `ValueError` at construction time; this package never falls back to a permissive always-PASSED default.
- **A local model (Ollama/vLLM) reports `NOT_EVALUATED` instead of `$0.00`** (Phase 3 B1) → expected, fail-closed behavior since Ollama Cloud (paid) shares the same prefix as local Ollama — set `ADK_TRACEGAUGE_ASSUME_LOCAL` to opt in.
- **`adk-tracegauge check` refuses to run at all (`exit code 3`)** at a smaller eval-set size than expected → this is `--min-n`'s refusal, not a bug; see "Known limitations" below for the measured detection-power reason `min_n=30` exists and why `--mode paired` may still work below it.

## Known limitations

These are real, current, and worth knowing before you rely on this package — not hidden, just not the first thing you read.

- **Plain two-sample comparison does not reliably detect a realistic-magnitude cost regression at a realistic ADK eval-set size — measured, not assumed (Phase 3 B4).** At `n=25` (a realistic ADK eval-set size — this repo's own `examples/03_ci_regression_gate.py` uses `n=40`, deliberately just above `min_n=30`, because real ADK eval cases can involve real/expensive model calls, so teams keep eval sets to tens of cases, not hundreds), **the two-sample method detects a true 10% cost regression only 51.40% of the time (257/500 trials, Wilson 95% CI [47.03%, 55.75%]) at the shipped `confidence=0.98`** (Phase 5 S4's own 90-cell grid), **and refuses to run at all below `n=30`'s own `min_n` floor.** This is exactly why **`adk-tracegauge check`'s `auto` mode (the default) PREFERS a paired comparison, not two-sample (Phase 7 U1)**: whenever a stable per-eval-case key resolves with enough overlap, `--mode paired` (`evaluate_regression_paired`) is used instead, and it is dramatically more sensitive at the same `n` whenever real per-case cost variance exists — a real, fresh, dedicated power grid (`scripts/measure_paired_power_grid.py`, `n` ∈ {10, 25, 50, 100} × effect ∈ {0, 5, 10, 25, 50}%, 1,000 trials/cell, confidence=0.98, 20,000 simulated `check` calls) measured **97.80% detection at `n=25`/10%-effect (978/1,000 trials, Wilson 95% CI [96.69%, 98.54%])** versus two-sample's 51.40% [47.03%, 55.75%] on the same `n`/confidence — see `PLAN.md`'s Phase 7 U1 entry for the full 20-cell grid laid out against the two-sample grid. The pairing key is resolved automatically: `eval_case_id` (Phase 4 R2's primary key, recovered via `adk-tracegauge snapshot --eval-history <path-to-adk-eval's-own-.evalset_result.json>` — works with the default `adk eval` CLI flow, no `.evalset.json` changes needed) first, then `session_id` (if a hand-rolled harness pins `runner.run_async(session_id=...)` itself) as a fallback, then two-sample if neither resolves enough overlap — the resolved mode and key are always printed, never silently assumed. **The trade-off, stated honestly, not hidden by making paired the default:** the SAME dedicated grid found paired mode's own false-positive rate is *higher*, not lower, than two-sample's at every measured `n` (e.g. 4.10% [3.04%, 5.51%] vs. 2.20% [1.23%, 3.90%] at `n=10`, 41/1,000 vs. 11/500; 2.40% [1.62%, 3.55%] vs. 1.20% [0.55%, 2.59%] at `n=25`, 24/1,000 vs. 6/500) — paired is more POWERFUL at a given `n`, not more RELIABLE, which is why `--mode auto`'s threshold for preferring paired stays at the same `min_n=30` bar two-sample itself requires, not a lower one (see `_paired_mode_viable`'s docstring in `_cli.py`). `--mode two-sample` (ignoring pairing entirely) and explicit `--mode paired` (fails loud, not silently, if too few keys overlap) remain available for any caller who wants either method by name. **A dedicated, higher-rigor (2,000 trials/cell, Wilson CIs on every cell) re-measurement of BOTH modes at `n=30`/`n=50` — the sizes closest to the shipped `min_n` floor — was done Phase 7 U2; see two bullets below for the full head-to-head numbers.**
- **The above limitation is now surfaced at RUNTIME, every `adk-tracegauge check` run, not only in this doc (Phase 4 R4).** Every run prints an `achieved power` line — the minimum effect size the bootstrap test could reliably (80% power, the same bar B4 used above) detect given THIS run's own observed variance and `n` — and an explicit `WARNING` whenever your configured `--min-effect-usd`/`--min-effect-pct` floor is smaller than that achievable floor (see the Quickstart output above for a real example: at `n=40`, `BASE_SD≈$0.0015`/mean≈$0.0086, the achievable floor is ~$0.000536/6.25%, ABOVE the default `$0.0001` floor, so the WARNING fires). The achieved-power figure is a normal-approximation to the bootstrap CI (bootstrap power has no closed form) — validated against B4/R2's own measured grid at 7 points, accurate to within 2–8 percentage points, worst at `n=25` (see `_regression.py`'s "Achieved statistical power" section for the full accuracy table and derivation). **As of `0.5.0`, the same condition that fires the WARNING line above also sets a distinct process exit code, `4` (`EXIT_UNDERPOWERED_PASS`)** — `status="pass"` AND this run's own observed variance/`n` means the configured practical-significance floor could not reliably (80% power) be detected. **As of the release after `0.5.1`, this applies to BOTH modes, not two-sample only.** It was originally scoped to two-sample alone, on the reasoning that two-sample power at realistic variance could be as low as 4–9% (see the CV-sensitivity tables above). That scoping turned out to be the gap: real hosted-model measurement (`docs/audit/AD2_REAL_CV_MEASUREMENT.md`) found the shipped `--mode auto` DEFAULT — paired — returns a clean `status="pass"` at only **37.85% power** for a 10% regression at `n=30` (real measured within-case CV=0.1307 on a real `gemini-3.5-flash-lite` call), the exact low-resolution "pass" this exit code exists to flag, silently un-flagged because it happened in the mode most users actually run. The mechanism (`power_warning`) was already computed identically for both modes before this fix; only the exit-code escalation was mode-restricted. This is a real behavior change: **a CI config that treats any non-zero exit code as a build failure may see a previously-`0`-exiting, real-variance run now exit `4` in EITHER mode**, even with no regression found and no workload change — intentional (a "pass" at low power was misleading by omission), not a bug, but worth checking your own CI config against, especially if you rely on paired mode (the default). Full exit-code table in `_cli.py`'s module docstring.

**What `n` does paired mode actually need, at real measured hosted-model variance?** Swept `n` ∈ {50, 75, 100, 150, 200} at the real measured within-case CV (0.1307), same 2,000-trial/cell + Wilson-CI convention (`scripts/measure_ap2_n_sweep.py`, `reports/ap2_n_sweep.json`):

| n | 10% effect | 25% effect |
|---|---|---|
| 30 (shipped `min_n`) | 37.85% [35.75%, 40.00%] (from the point measurement above) | 98.00% [97.29%, 98.53%] |
| 50 | 58.50% [56.33%, 60.64%] | 99.90% [99.64%, 99.97%] |
| 75 | 74.75% [72.80%, 76.61%] | 100.00% [99.81%, 100%] |
| 100 | **87.20% [85.66%, 88.59%]** | 100.00% [99.81%, 100%] |
| 150 | 97.00% [96.16%, 97.66%] | 100.00% [99.81%, 100%] |
| 200 | 99.25% [98.77%, 99.54%] | 100.00% [99.81%, 100%] |

**Stated plainly: at real measured hosted-model variance, reliably (80% power) detecting a 10% cost regression needs roughly `n=100`** — the first swept value clearing 80% (74.75% at `n=75` still falls short). **A 25% regression is reliably caught at any `n` in this table, including the shipped `min_n=30` (98.00%).** This is the honest contrast AP2 asked for: the gate's real strength is catching regressions of the size that actually happen in practice (a model swap, a new tool call added to every turn — typically far more than 10%), not detecting a fine-grained 10% drift at a small eval set.

**`min_n=30` re-examined again against this real data — kept at 30, not raised.** Raising it to ~100 (what 10%-effect power would actually need) would refuse every real 30–99-invocation eval set outright — this project's own `examples/03_ci_regression_gate.py` deliberately uses `n=40`, just above the current floor, precisely because real ADK eval cases can involve real/expensive model calls, so teams keep eval sets to tens of cases, not hundreds (see "What this gate can and cannot detect" below). The same reasoning the original two-sample `min_n` re-examination already reached applies with more force here, now backed by real hosted-model data instead of only a synthetic grid: no single `min_n` generically solves "80% power for the regression size YOU care about" for every user's own variance and threshold. **The runtime signal — now firing in both modes as of this fix — carries that burden instead**: a real `n=30` paired run at real variance still computes a valid result and reports its own achieved power honestly (37.85% for a 10% floor, in the measurement above), with exit code 4 making that visible to CI without reading logs. Refusing to run below a much higher floor would trade a real, honestly-labeled low-power result for no result at all on eval sets that exist for a real reason (call cost) — worse, not better. **`min_n=30` was explicitly re-examined (4.3), not left unchanged by default** — real measurement at n∈{30,35,40,45} (10% effect, B4's generator, 200 trials/cell) showed 71.50% [64.88%, 77.30%] (143/200), 79.00% [72.84%, 84.07%] (158/200), 77.50% [71.23%, 82.74%] (155/200), 83.00% [77.18%, 87.57%] (166/200) detection, i.e. `n=30` genuinely doesn't clear 80% for this scenario either — but **kept at 30 anyway**: no single `min_n` generically solves "80% power for the regression size YOU care about" (that depends on your own cost variance and threshold, which this package cannot know in advance — B4's own grid shows even `n=100` only clears 64.50% [57.65%, 70.80%] (129/200 trials) for a 5% effect), so raising it would just trade real signal on legitimate 30–44-invocation eval sets for a false sense of a "fixed" problem. The runtime achieved-power/warning mechanism above is the actually-general fix. **(Superseded by Phase 5 S4, next bullet) False-positive rate at `n=30` under the ORIGINAL 0.95-confidence default measured at 500 trials: 4.60% [3.08%, 6.81%] (23/500); independent re-check, different seed, 500 trials: 4.20% [2.76%, 6.34%] (21/500)** — both well above the ~2.5% nominal expectation, because at this variance level the 5%-relative practical floor is only ~1.3 sampling standard errors from zero at `n=30` and doesn't meaningfully suppress noise-driven false positives on its own. **A BCa (bias-corrected/accelerated) bootstrap was implemented as an experiment and empirically measured (4.5)**: no measurable improvement (percentile vs. BCa FPR: 6.00% [3.83%, 9.28%] (18/300) vs. 5.33% [3.31%, 8.49%] (16/300) at `n=10`, 3.00% [1.59%, 5.60%] (9/300) vs. 3.33% [1.82%, 6.03%] (10/300) at `n=25`) — expected, since BCa's corrections target bias/skew in the bootstrap distribution, near-zero for a near-symmetric mean statistic on this project's cost data; NOT shipped. A studentized bootstrap was assessed but not built or tested — it needs a per-resample SE estimate that is known to be unstable at `n<20-30`, exactly the regime it would need to help in; see `_regression.py`'s "Anti-conservatism at small n" section for the full reasoning. This remains a real, honest, unresolved limitation at small `n`.
- **The shipped default `--confidence` was RETUNED, Phase 5 S4, specifically because a ~4.4% false-positive rate is not acceptable for a tool whose entire value proposition is being a trustworthy CI gate** — a gate that cries wolf roughly 1 run in 23 trains users to ignore or disable it, a real product-credibility failure, not only a statistics one. A full one-sided-alpha × `n` × true-effect grid was measured (90 cells: alpha ∈ {0.025, 0.01, 0.005} ⟷ `--confidence` ∈ {0.95, 0.98, 0.99} via `confidence = 1 - 2·alpha`; `n` ∈ {10, 25, 30, 50, 100, 250}; effect ∈ {0%, 5%, 10%, 25%, 50%}; ≥500 trials/cell, `scripts/measure_regression_alpha_grid.py`) — see `PLAN.md`'s Phase 5 S4 entry for the full 90-cell tables. **Default changed `0.95` → `0.98`** (one-sided alpha 0.025 → 0.01): real shipped-configuration FPR at `n=30` (real floors, real `n_boot=10,000`, 500 trials × 2 seeds) drops from **4.40% [3.29%, 5.86%] combined (44/1,000)** to **2.30% [1.54%, 3.43%] combined (23/1,000)** — a >45% real reduction, landing within sampling noise of the ~2% target this project set (a defensible margin below the originally-intended 2.5% nominal figure). **The cost**: detection power for a realistic 10% true regression at `n=50` drops from 91.20% [88.39%, 93.38%] (456/500, old default) to 83.40% [79.89%, 86.40%] (417/500, new default) — still clears the project's own 80%-power "reliable detection" bar (`ACHIEVED_POWER_TARGET`), which is exactly why `0.98`, not the even-tighter `0.99` (FPR 1.60% [0.99%, 2.58%] combined (16/1,000), but `n=50`/10%-effect power falls to 76.20% [72.28%, 79.72%] (381/500), BELOW the 80% bar — a real collapse, and why `0.99` was rejected), was chosen. At `n=30` (`min_n` itself), 10%-effect power drops from 72.80% [68.74%, 76.52%] (364/500) to 58.40% [54.03%, 62.64%] (292/500) — already below 80% at the OLD default too, so this is not a newly-introduced weakness, just a number worth knowing. 25%/50%-effect detection stays at 100% under every alpha tested — the power cost is concentrated entirely in the 5–10%-effect range. **The practical-significance floor's own, independent contribution was also measured (4.5)**: at `n=30`/the new default, the false-positive rate with the practical floor DISABLED (pure statistical test) is IDENTICAL to the real, floor-enabled rate (13/500, Wilson 95% CI [1.53%, 4.40%], and 10/500, [1.09%, 3.64%], both branches, both seeds) — the floor is still a real, independently-AND'd gate (confirmed by re-reading `evaluate_regression`'s `is_regression = statistically_significant and practically_significant`, unchanged), it simply isn't the thing suppressing false alarms at this particular `n`/variance combination; see `_regression.py`'s `DEFAULT_CONFIDENCE` docstring for the complete numbers and reasoning.
- **At the SHIPPED MINIMUM `n=30`, under the SHIPPED default `--confidence 0.98` — the two headline numbers, same configuration, stated together: false-positive rate 2.30% [1.54%, 3.43%] combined (23/1,000, real floors, real `n_boot=10,000` — the bullet above), and detection power for a true 10% cost regression 58.40% [54.03%, 62.64%] (292/500, statistical ceiling, floors disabled, same `n`/confidence — S4's own 90-cell grid), i.e. well below the 80% "reliable" bar.** A clean `check` result at `n=30` should be read as "no cost increase that both cleared a ~2%-FPR statistical bar and the practical floor was found" — NOT as "regressions this size were reliably ruled out"; the achieved-power line printed on every run (previous bullet) says which of the two your own run actually got. **Phase 6 T4 re-examined whether `min_n` should be RAISED instead, now that S4 changed the default confidence** (the original 4.3 min_n-vs-raise decision, cited two bullets up, was measured at the OLD `confidence=0.95` and needed re-validation, not an assumption it still held): re-measured n ∈ {30, 35, 40, 45, 50} at confidence=0.98 for a 10% effect, 500 trials/cell, two independent seed bases at n=30/45/50 — 56.60% [52.22%, 60.88%] (283/500) / 57.20% [52.82%, 61.47%] (286/500) (n=30, confirms the 58.40% grid figure), 64.40% [60.11%, 68.47%] (322/500) (n=35), 68.80% [64.61%, 72.70%] (344/500) (n=40), 72.80% [68.74%, 76.52%] (364/500) / 77.20% [73.32%, 80.66%] (386/500) (n=45), **79.60% [75.85%, 82.90%] (398/500) / 81.00% [77.33%, 84.20%] (405/500) (n=50, two independent measurements)** vs. S4's own single-measurement 83.40% [79.89%, 86.40%] (417/500) for that cell — three independent 500-trial measurements of `n=50` averaging ~81.3%, i.e. `n=50` sits right AT the 80% line, not robustly above it, once measured more than once. **DECISION: `min_n` stays at 30, not raised** — no n up to 50 reliably clears 80% for a 10% effect either, so raising the floor would definitely refuse every real 30–49-invocation eval set while only maybe buying reliable detection, a bad trade given this package's own honesty-over-usability precedent (Phase 5 S1's "no silent guess," the achieved-power reporting itself). The runtime achieved-power/floor-warning mechanism (4.1/4.2 above) remains the general fix — it reports the truth for YOUR run's actual variance and `n`, rather than this package implying a fixed `n` clears a reliability bar it provably does not, at any confidence level tested. See `_regression.py`'s `MIN_N_DEFAULT` docstring ("Phase 6 T4 re-validation") and `PLAN.md`'s Phase 6 T4 entry for the full measurement.
- **Phase 7 U2 — re-measured the deciding cells (confidence ∈ {0.95, 0.98, 0.99} × `n` ∈ {30, 50} × true effect ∈ {0%, 10%, 25%}) with real Wilson score CIs on every cell, for BOTH modes side by side, once paired mode became the DEFAULT `--mode auto` preference (Phase 7 U1) — `scripts/measure_regression_confidence_grid.py`.** **Corrected to 5,000 trials/cell during the Phase 8 FPR-anomaly audit** (`docs/audit/FPR_ANOMALY.md`; originally 2,000 trials/cell, 902.8s wall-clock — trials 0–1,999 are byte-identical to that original run, extended to 5,000 rather than replaced, 2,318.0s wall-clock for the extension). This refines, not overturns, the power numbers: two-sample `n=50`/10%-effect/`confidence=0.98` lands at **80.38% [79.26%, 81.46%] (4,019/5,000)**, consistent with Phase 6 T4's independent finding that S4's original single-run 83.40% reading was on the high side of noise. FULL grid (statistical-only, floors disabled, same convention as S4):

  | mode | confidence | n | FPR (0% effect) | power (10% effect) |
  |---|---|---|---|---|
  | two-sample | 0.95 | 30 | 3.18% [2.73%, 3.70%] (159/5,000) | 70.40% [69.12%, 71.65%] (3,520/5,000) |
  | two-sample | 0.95 | 50 | 3.16% [2.71%, 3.68%] (158/5,000) | 88.24% [87.32%, 89.10%] (4,412/5,000) |
  | two-sample | 0.98 | 30 | 1.30% [1.02%, 1.65%] (65/5,000) | 57.46% [56.08%, 58.82%] (2,873/5,000) |
  | two-sample | 0.98 | 50 | 1.42% [1.13%, 1.79%] (71/5,000) | 80.38% [79.26%, 81.46%] (4,019/5,000) |
  | two-sample | 0.99 | 30 | 0.74% [0.54%, 1.02%] (37/5,000) | 49.30% [47.92%, 50.69%] (2,465/5,000) |
  | two-sample | 0.99 | 50 | 0.84% [0.62%, 1.13%] (42/5,000) | 73.84% [72.60%, 75.04%] (3,692/5,000) |
  | paired | 0.95 | 30 | 2.98% [2.54%, 3.49%] (149/5,000) | 99.60% [99.38%, 99.74%] (4,980/5,000) |
  | paired | 0.95 | 50 | 3.48% [3.01%, 4.02%] (174/5,000) | 100.00% [99.92%, 100%] (5,000/5,000) |
  | paired | 0.98 | 30 | 1.46% [1.16%, 1.83%] (73/5,000) | 99.22% [98.94%, 99.43%] (4,961/5,000) |
  | paired | 0.98 | 50 | 1.66% [1.34%, 2.05%] (83/5,000) | 100.00% [99.92%, 100%] (5,000/5,000) |
  | paired | 0.99 | 30 | 0.86% [0.64%, 1.16%] (43/5,000) | 98.36% [97.97%, 98.68%] (4,918/5,000) |
  | paired | 0.99 | 50 | 0.92% [0.69%, 1.22%] (46/5,000) | 100.00% [99.92%, 100%] (5,000/5,000) |

  (25%-effect column omitted: ≥99.96% at every cell, both modes, all three confidence levels — saturated, no decision-relevant information. Full 18+18-cell raw data, including the 25% column and the FPR cross-mode significance table below, in `reports/confidence_grid_u2.json`.) **Re-decision (2.3): `DEFAULT_CONFIDENCE` STAYS at 0.98** — the value does not change, but the reasoning is now paired-mode-aware rather than two-sample-only. Paired mode's power for a 10% effect is already near-ceiling at 0.98 and barely moves at 0.99 (99.22%→98.36% at n=30; 100.00%→100.00% at n=50) — there is no real headroom to buy by tightening further on the now-default path. Two-sample's power, by contrast, drops sharply over the same tightening (57.46%→49.30% at n=30; 80.38%→73.84% at n=50) and crosses BELOW the 80%-power bar at n=50 — reproducing the exact criterion-2 failure that got 0.99 rejected by S4 in the first place, on a path (two-sample) that remains real and live whenever no pairing key resolves. Since this package ships one `DEFAULT_CONFIDENCE` shared by both modes, tightening it to 0.99 would optimize for the path that needs it least at the direct expense of the path that needs it most — so the shared constant stays put. See `_regression.py`'s `DEFAULT_CONFIDENCE` docstring ("Phase 7 U2, 2.3") for the full reasoning, including a noted-but-not-implemented future option (a paired-mode-specific, tighter confidence default).
- **Note on paired-mode FPR (Phase 8 audit, `docs/audit/FPR_ANOMALY.md`): the ORIGINAL 2,000-trial version of the table above showed paired mode's rate exceeding two-sample's at 4 of the 6 shared cells — that comparison was published without ever being significance-tested, and does not hold up when tested.** A two-proportion z-test on the original grid's own counts found NO cell significant (largest z=1.80, p=0.07 at confidence=0.98/n=30); the 5,000-trial corrected grid above confirms this directly — the ranking does not reproduce at any of the 6 cells (largest z=0.97, p=0.33 at confidence=0.98/n=50; full z/p per cell in `reports/confidence_grid_u2.json`'s `fpr_cross_mode_significance` key), and at `confidence=0.95/n=30` the ranking actually flips (paired 2.98% < two-sample 3.18%). A second, independent 5,000-trial re-measurement with a wholly different seed base (`scripts/measure_fpr_anomaly_reproducibility.py`) reaches the same conclusion (largest z=1.29, p=0.20). No code defect was found in either mode's bootstrap implementation (`_regression.py`'s resampling loops, read in full) or null-data generator. Both modes DO independently show significant elevation above their OWN nominal one-sided alpha at most cells — real, but the SAME generic small-`n` percentile-bootstrap anti-conservatism this doc already documents above (BCa/studentized-bootstrap discussion), present at comparable magnitude in both modes, not a paired-specific defect. A structural one-sample-vs-two-sample hypothesis (paired's CI relying on one empirical variance estimate vs two-sample's averaging two) was tested directly on matched-total-variance synthetic Gaussian data using the real production bootstrap functions and refuted (5/6 cells not significant, `scripts/measure_fpr_anomaly_h1_discriminant.py`). No shipped default changed as a result of this audit.
- **CV caveat on every power figure in this section (Phase 9 AD1, added retroactively — does not overturn any decision above): all `n`/confidence/`min_n` decisions documented in this "Known limitations" section were made using ONE assumed per-invocation cost variance level (the original generator's, never independently measured against real ADK data), the same one AD1/AD2 found the published headline power figure was not robust to.** FPR figures throughout this section are unaffected (AC1/AD1 measured FPR directly under realistic-magnitude variance and skew and found it holds — `docs/audit/AC1_SKEW_SENSITIVITY.md`). Power figures — every percentage above tied to a specific `n`/effect/confidence cell — are NOT independently re-verified at other variance levels; read them as "what this generator measured," not as a claim that generalizes to your own workload's actual cost variance. See "Power depends on your own cost variance" above for the CV-swept 10%-effect table, and `docs/audit/AD2_REAL_CV_MEASUREMENT.md` for a real (if narrow-domain) measured CV. No `DEFAULT_CONFIDENCE`/`MIN_N_DEFAULT` decision recorded above is reopened by this caveat — those stay as decided pending real-data-driven re-evaluation, not as an unstated assumption.
- **On google-adk < 2.13.0, `AgentEvaluator.evaluate()`'s own pytest-style pass/fail exit is directionally unreliable for this metric, at any threshold. google-adk 2.13.0 fixed it** ([google/adk-python#6739](https://github.com/google/adk-python/pull/6739), first released in 2.13.0): the harness now takes each metric's direction from its own `eval_status`, so on 2.13.0 and later `AgentEvaluator.evaluate()` raises for an over-budget run and completes for an under-budget one, and adk-tracegauge no longer warns. If you use `AgentEvaluator`, upgrading google-adk is the fix. The rest of this item describes the older releases. `agent_evaluator.py::_process_metrics_and_get_failures` (google-adk 2.6.3, lines ~713-719) recomputes PASSED/FAILED itself from raw scores and the *deprecated* `EvalMetric.threshold` scalar via `mean(scores) >= threshold` — hardcoded higher-is-better, ignoring this evaluator's own correct `eval_status` entirely. `adk eval`/`LocalEvalService` are **unaffected** — they read this evaluator's real `eval_status` directly, always correctly. Trust `adk eval`/`LocalEvalService`, `adk-tracegauge check`, or this evaluator's own `eval_status` (call `evaluate_invocations()` directly), for real pass/fail — never `AgentEvaluator.evaluate()`'s own assert/no-assert outcome for this metric. See `evaluator.py`'s module docstring for the full source-confirmed detail, and `tests/test_agent_evaluator_integration.py` for the permanent regression test documenting this.
  **As of Phase 3 B3, this is also a real runtime `warnings.warn`** (not only documentation; on google-adk < 2.13.0 only) — it fires when this metric is actually evaluated under a real `AgentEvaluator.evaluate()` call, naming this exact behavior and the installed `google-adk` version. Detection uses a `contextvars.ContextVar` set for the duration of the call (installed as an `adk_tracegauge` import side effect), not a call-stack check — a stack walk was tried first and empirically fails, because `LocalEvalService.evaluate()` forks each eval case into its own `asyncio.Task`, which erases the physical call stack back to whichever caller awaited it, identically for `AgentEvaluator.evaluate()` and `adk eval`. **Known gap:** the very first `AgentEvaluator.evaluate()` call in a process won't trigger the warning if `adk_tracegauge` is imported for the first time as a side effect of *that same call* loading your agent module (the "Also" quickstart's own pattern) — the wrap installs a moment too late for a call already in progress. Workaround: `import adk_tracegauge` explicitly at the top of your eval driver script or `conftest.py`, ahead of any `AgentEvaluator.evaluate()` call — every call after the wrap is installed is detected correctly. See `evaluator.py`'s `_install_agent_evaluator_marker` docstring for the full mechanism and `tests/test_agent_evaluator_integration.py` for a subprocess-based regression test proving both the detection and the gap are real.
- **`adk eval`'s own process exit code doesn't reflect PASSED/FAILED** (see "Also" section above) — this is exactly why `adk-tracegauge check`, not `adk eval`, is this README's hero path; use its exit code for CI gating, not `adk eval`'s.
- **`is_local_model()`'s Ollama Cloud gap requires an explicit opt-in, or a local model reports `NOT_EVALUATED`, not `$0.00`.** (Phase 3 B1.) Ollama Cloud is a real paid product sharing the identical `ollama_chat/`/`ollama/` LiteLlm prefix as local Ollama, and google-adk's `LlmResponse` schema carries no host/endpoint field to distinguish them — confirmed by reading `models/lite_llm.py` and `models/llm_response.py` directly. Set `ADK_TRACEGAUGE_ASSUME_LOCAL` (see "Pricing" above) to opt in explicitly; without it, this is fail-closed, not a silent $0.00.
- **Pricing scope is Gemini + Claude + GPT + local models only.** Bedrock/Vertex AI/Azure-routed Claude/GPT and any other vendor are not built in — register a custom price via `ADK_TRACEGAUGE_PRICE_TABLE` or open an issue.
- **Standard (interactive/online) tier pricing only** — no Batch API support (ADK's live-agent plugin path never observes a Batch API call at all, confirmed by source grep).
- **What is priced, what is an upper bound, what is flagged (0.10.0).** **Audio input is priced** on models whose page publishes a separate audio rate AND audio cached rate (gemini-2.5-flash $1.00/$0.10 per M vs $0.30 text, gemini-2.5-flash-lite $0.30/$0.03, gemini-3.1-flash-lite $0.50/$0.05); any other model keeps the flag. **Google Search grounding is priced on the Gemini API for Gemini 2.5 models**: one fee per grounded prompt ($35 per 1,000 grounded prompts, one fee per model call however many queries ran), added to the call's cost and attributed to the calling agent. A plugin cannot see Google's free allowance (1,500 requests a day), so such a total is an **upper bound**: `report` prints `upper bound (grounding priced at paid rate; free allowance not observable)`, rows carry `~`, and `report --json` has `total_is_upper_bound: true` (independent of `total_is_complete`), `grounding_fee_usd` and `total_excluding_grounding_usd`. On that path only, the call's tool-use prompt tokens are priced at the input rate (an upper-bound choice; whether Google bills them is not documented) and the assumption is printed. Set `ADK_TRACEGAUGE_GROUNDING_FREE_ALLOWANCE=1` to assert you are inside the free allowance: the fee is then $0 and the assertion is printed. The fee is priced only when ADK's own client positively reports the Gemini API (`api_client.vertexai` is False); an unreadable backend, a Vertex backend (including any `traffic_type`), a Gemini 3.x model (billed per query, unverified), Maps and Vertex AI Search grounding all stay flagged. The remaining flags are unchanged: each is billed by the vendor on a basis the token arithmetic does not have, so the invocation's tokens are priced, the invocation is marked `*` in `report`, listed under "NOT included in the total", and `report --json` gets `total_is_complete: false` (the total is a lower bound; the `adk eval` metric reports `NOT_EVALUATED` for it instead of a score). They are: (0) **tool-use tokens and the grounding fee outside the priced path above**; (1) **audio input on models with no published audio rate**; (2) **non-text output** (image, audio, video tokens in `candidates_tokens_details`), published at a different, much higher output rate than text (e.g. Gemini image models $30-$60/M vs $1.50-$3 text), which a prefix-matching model id such as `gemini-2.5-flash-image` would otherwise price at the text output rate. Image, video and document **input** is priced at the text rate and not flagged. This was checked against the RAW vendor pages (recorded per model in `input_modality_verification` in the price table): where a Gemini page labels the modalities image and video share the text rate and only audio differs; for the other Gemini entries the page lists one input price; for Claude and GPT the vendor docs bill image tokens at the model's input price. The weekly vendor check reports MISMATCH if a Gemini input row ever prices image or video apart from text, if the page publishes an audio or grounding rate an entry does not carry, or if any carried rate differs. Calls made through LiteLlm (Claude, GPT, local) carry no modality breakdown in ADK's usage object, so audio or image tokens there cannot be told apart and are priced as ordinary input tokens.
- **Cache storage and cache writes are not priced.** A cached *read* is priced (each entry's own vendor-published cached rate, verified against the raw vendor page on 2026-10-07; 0.1× for most models, 0.5× or 0.25× for the older OpenAI families). Two other cache costs are not: **explicit-cache storage** (Gemini bills it per token per *hour* the cache exists — $0.50–$4.50 per 1M tokens per hour on the current page — and neither `usage_metadata` nor any per-call field carries a cache lifetime, so it cannot be derived from a run) and **cache-write surcharges** (Anthropic, and the OpenAI models that list a cache-write price, bill writes above the base input rate; ADK surfaces no cache-write token count). A workload that creates explicit caches will therefore cost more than this tool reports; treat its figure as the per-call token cost, not the whole bill.
- **Other pricing tiers are not modelled**: OpenAI's and Anthropic's long-context tiers, and every vendor's Batch/Flex/Priority tiers. Each price entry is the standard, short-context tier (plus Gemini's `> 200k` tier, which the table does model).
- **Dependency security note: the `[eval]` extra pulls `litellm` and `nltk`; the versions it resolves today have no published advisory.** Resolved 2026-11-28 with `uv pip compile` (uv 0.13.6) for `adk-tracegauge[eval]` on Python 3.11, 3.13 and 3.14. All three give google-adk 2.15.1, google-cloud-aiplatform 2.10.0, litellm 1.109.5 and nltk 3.10.4. The GitHub advisory database listed no advisory affecting litellm 1.109.5 or nltk 3.10.4 that day. A plain `adk-tracegauge` (no extra) resolves neither package.
  - **The litellm chain:** `adk-tracegauge[eval]` -> `google-adk[eval]` -> `google-cloud-aiplatform[evaluation]` -> `litellm`. google-cloud-aiplatform 2.10.0 requires `litellm>=1.106.5,<1.110.0` (read from its package metadata), so a litellm fix released above that cap cannot be selected while that extra is in use. `nltk` comes from `google-adk[eval]` itself and from `rouge-score`.
  - **Earlier states:** on 2026-10-07, on Python 3.11 with google-adk 2.11.0, the extra installed litellm 1.85.7 (inside GHSA-3cv6-jpf6-8222 and GHSA-g5ff-637f-6q2m) and nltk 3.10.3 (inside GHSA-8mgp-746c-j5xp), because google-cloud-aiplatform 1.x capped litellm below 1.86.0. Python 3.10 is held at google-adk 2.11.0 and that aiplatform line, which is one reason 0.11.0 drops it.
  - **What adk-tracegauge uses:** it does not import litellm or nltk. The litellm advisories above describe the LiteLLM **proxy server**; google-cloud-aiplatform's evaluation code imports litellm as a client library and calls `litellm.completion` (read from `vertexai/_genai/_evals_common.py`). If you run a LiteLLM proxy yourself, upgrade it independently of this package.
- **Streaming behavior is documentation-corroborated, not independently confirmed against a live API call** (no Gemini API key was available when this was implemented) — see `_adapter.py`'s module docstring for the monotonicity check that makes this gap largely moot: a stream whose reported totals ever decrease, or that never reaches a final chunk, is refused pricing rather than trusted under a possibly-wrong assumption.
- **No calibrated efficiency bands, no trajectory-quality judging, no OTel span export** — see "What it reports" above and Roadmap/Phase 3 notes in `PLAN.md`.

## How PASSED/FAILED is computed (and why not ADK's built-in `>=`)

ADK's built-in pass/fail convention is `PASSED if score >= threshold else FAILED` — hardcoded, higher-is-better. Cost is lower-is-better, and there is no lower-is-better/inverted-metric convention anywhere in `google.adk.evaluation` (checked directly against the source). So `CostEfficiencyEvaluator` computes PASSED/FAILED itself: `PASSED` when `cost <= threshold`, `FAILED` when `cost > threshold` (`threshold` from `CostThresholdCriterion`, preferred, or the deprecated `EvalMetric.threshold`). A `ValueError` is raised at construction time if neither is set — this package never falls back to a permissive always-PASSED default. An invocation whose cost couldn't be verified at all (no usage captured, unresolved model, a streaming anomaly, an unpriced token category) reports `NOT_EVALUATED`, not a fabricated pass/fail. `adk-tracegauge check`'s own PASS/regression/insufficient-data verdict is a separate, statistical question — see "Quickstart" above and `_regression.py`'s module docstring.

## Relationship to tracegauge

Through Phase 3, this package depended on `tracegauge`'s cost module (`compute_session_cost` and its digest types; imported as `tes.cost` through tracegauge 0.15, `tracegauge.cost` since 0.16, when tracegauge renamed its import package) as a library. **As of Phase 4 R5, it no longer does** — an audit found that arithmetic (~55 lines total) plus two internal-only dataclasses were the *only* things this package ever used from `tracegauge` anywhere in `src/` (nothing from its actual differentiators: the token-economy/trajectory/waste axes, the CLI, the dashboard), so the dollar-cost computation was ported in-house (`src/adk_tracegauge/_cost.py`, behavior-preserving — proven via the full test suite plus hand-computed spot checks) and the `tracegauge` PyPI dependency was removed from `pyproject.toml` entirely.

The ported code originates from `tracegauge`'s `tes/cost.py`/`tes/_digest.py` (named `tracegauge/cost.py` and `tracegauge/_digest.py` since tracegauge 0.16; Copyright Gaurav Gandhi, same author as this package; [tracegauge](https://github.com/gaurav-gandhi-2411/tracegauge), formerly `token-efficiency-scorer`). When it was ported (tracegauge 0.10.x) tracegauge was AGPL-3.0-only except those two files, which carried an AGPL-3.0-only OR Apache-2.0 header at the licensor's option; this package's copy exercises the Apache-2.0 option, consistent with adk-tracegauge's own license, and carries its own attribution note (see `_cost.py`'s module docstring). tracegauge itself has been Apache-2.0 since 0.16.0 (2026-10-17), so that option is now tracegauge's only license. One finding from this audit worth recording: the dual-license grant is confirmed present (an SPDX header in both files) as of `tracegauge==0.10.1` and the current upstream source, but genuinely *absent* as a per-file header in `tracegauge==0.10.0` — the older of the two versions previously admitted by this package's own pin — though the upstream repository's README license note covers that release too, at the repository level.

## What this is not

Not a general ADK observability/tracing tool — it has no span export, no trace viewer, no OTel integration (see `traceAI-google-adk` or ADK's own native OTel support for that). Not a statistics/confidence-interval layer for ADK *evaluation quality* results — that's a separate, harder problem ([agentgauge](https://github.com/gaurav-gandhi-2411/agentgauge)'s domain); the bootstrap-CI machinery here is specifically about *cost* regression, not eval-score regression. Not a replacement for any of ADK's quality metrics — this reports cost alongside them, not instead of them. Not a guaranteed-sensitive regression detector at any eval-set size — see "Known limitations" above for the measured, honest power caveats and the `--mode paired` mitigation.

## License

[Apache-2.0](https://github.com/gaurav-gandhi-2411/adk-tracegauge/blob/main/LICENSE).
