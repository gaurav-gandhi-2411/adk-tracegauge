# Changelog

Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Entries for already-published versions are derived from this repo's actual
git history and GitHub Release notes (`gh release view <tag>`), not
invented — see each entry's linked PRs. Every entry states what changed and,
where relevant, *why* (per this project's honest-documentation convention —
see `CONTRIBUTING.md`).

## [Unreleased]

### Fixed

- **gemini-3.5-flash-lite prices audio input at $0.30 and cached audio at $0.03 per Mtok** instead of leaving them
  out.
  - Google's page publishes one input rate for "text / image / video / audio" ($0.30) and one unlabelled caching rate
    ($0.03), read 2026-12-14.
  - This also covers gemini-2.5-flash, which routes to gemini-3.5-flash-lite from 2026-12-01. 0.11.1 left those audio
    tokens out, flagged, so its total was a declared lower bound.
- The vendor audit reads an all-modality input rate that names audio as the audio rate, and the caching cell's single
  rate as the cached audio rate. An entry without them is a MISMATCH. Promotional cells are not read this way.

## [0.11.1] — 2026-12-14

### Fixed

- **gpt-5.6-sol is priced at $5.00 input / $30.00 output / $0.50 cached per Mtok again, up from $4.00 / $20.00 /
  $0.40 (#184).**
  - OpenAI's pricing page went back to its 2026-08-14 rate between the green weekly audit of 2026-11-30 and the red
    one of 2026-12-07; it was read raw on 2026-12-13.
  - 0.11.0 and earlier under-price this model by 20% on input and cached input and 33% on output.
- **gemini-2.5-pro is priced at its own last published rate, $1.25 input / $10.00 output / $0.125 cached per Mtok
  (>200k tokens: $2.50 / $15.00 / $0.25), and reported retired from 2026-12-01 (#187).**
  - 0.11.0 routed it to gemini-3.8-flash from 2026-12-01, on Google's notice that requests would be routed there.
  - A live request on 2026-12-13T20:27Z instead returned `404 NOT_FOUND ... models/gemini-2.5-pro is no longer
    available to new users`, so the route was the wrong model. Any response that still reports `gemini-2.5-pro`
    comes from a caller Google kept on it.
  - Google's pricing page stopped listing gemini-2.5-pro after 2026-11-28 (`vendor_page_last_listed`). The entry and
    its >200k tier are therefore retired from 2026-12-01 at that last published rate, with the retired-entry note in
    the report.
  - From 2026-12-01, 0.11.0 under-prices a response that reports gemini-2.5-pro by 40% on input and cached input
    and 62.5% on output. It priced it at gemini-3.8-flash's promotional $0.75 / $3.75 / $0.075.
  - gemini-2.5-flash's routing to gemini-3.5-flash-lite is unchanged: a live request returned `model_version`
    `gemini-3.5-flash-lite`.
- **gpt-4o, gpt-4o-mini, gpt-4.1 and gpt-4.1-mini retire on 2027-01-14 (#184)**, the date on OpenAI's deprecations
  page (replacement gpt-6-luna). From that day the report says they are priced at their last published rate. Their
  rates are unchanged.
- **Release gate: an expired promotion whose vendor-verified successor rate is in effect no longer refuses (#188).**
  - `release.yml`'s `preflight-prices` refused every release from 2027-01-01, the day gemini-3.6-flash's and
    gemini-3.8-flash's promotions end. That refusal held even though both entries already switch by date to their
    verified standard rate.
  - The successor rate must pass the same test as inside the 14-day window: `effective_from` the day after
    `promo_until`, and `verified_on` no older than 30 days. An expired promotion without such a rate still refuses.
  - Checked day by day with a frozen clock (2026-12-14..2027-02-15): the gate passes through 2027-01-12, then
    refuses from 2027-01-13. On that day every entry fetched 2026-12-13 is 31 days old, unless the weekly refresh
    has landed.
- **The weekly vendor audit reads Google's pricing and deprecations pages in their current form (#186).** On
  2026-12-14 both pages came as Markdown with escaped HTML tables. The audit failed with 22 entries UNVERIFIED and
  "model rows not found"; it now reports OK, with 36 VERIFIED.

### Changed

- Every vendor-verified price entry re-verified against the raw vendor pages on 2026-12-13 (`fetched_on`).
- Tests that assert what a bundled entry costs now pin the pricing day (#183; `pricing_day_2026_11_30` in
  `tests/conftest.py`).
  - Since 2026-12-01 they had followed the real clock into the gemini-2.5 routing: 33 failures, and the daily canary
    red from 2026-12-02.
  - 11 more would have broken on 2027-01-01, when the gemini-3.6/3.8-flash promotions end.
- CI: every `ci.yml` job has a `timeout-minutes`, 3x its slowest green run with a 5-minute floor (#189). A hung
  `lint-and-test` leg had held main's status for over 20 minutes on 2026-12-13.
- The weekly price refresh can open its PR with a `REFRESH_PR_TOKEN` secret and auto-merge it on a clean audit
  (#177). Until that secret exists, nothing changes.
- The dev/CI lock takes filelock 4.3.0 (#180), google-adk 2.16.0 and ruff 0.17.6 (#181). Package metadata is
  unchanged.

### Tested range

- `>=2.6.0,<2.17.0` (#185): the full suite passes on google-adk 2.16.1, the newest release on 2026-12-13. The CI
  smoke legs gain 2.16.1.

## [0.11.0] — 2026-11-28

### Breaking

- **Python 3.10 is no longer supported: `requires-python = ">=3.11"`.**
  - **Why:** 3.10 reached end of life on 2026-10-01 ([PEP 619](https://peps.python.org/pep-0619/): "As of 2026-10-01,
    3.10 has reached the end-of-life phase of its release cycle"), and google-adk 2.12+ already need 3.11+.
  - **On 3.10:** 0.10.x is the last series that installs there. `requires-python` is in the package metadata, so
    `pip install adk-tracegauge` on 3.10 resolves the newest 0.10.x by itself, with no error. pypistats `python_minor`
    over the ~180 days to 2026-10-30 counted 79 downloads on 3.10, against 220 on 3.11. How many were real users is
    unverified.
  - **Also removed:** the 3.10 classifier and the CI 3.10 leg. Gone too is the lock-only
    `filelock<3.32.6; python_version < '3.11'` constraint added in #146.

### Changed

- **The dev/CI lock is single-version: google-adk 2.15.1, google-cloud-aiplatform 2.10.0, litellm 1.109.5 and filelock
  4.2.4 only.** The 3.10 entries are gone: google-adk 2.11.0, google-cloud-aiplatform 1.165.1, litellm 1.85.7 and
  filelock 3.32.5. They were held there because google-adk 2.12+ declare `requires_python >=3.11`. The pre-2.12 verdict
  path stays covered by the `full-suite-floor (2.6.0)` and `bare-adk` 2.6.0, 2.9.2 and 2.11.0 legs.
  - **Effect on Dependabot (#148):** Dependabot marked 14 of the 16 open alerts fixed on 2026-11-28 at 14:52Z. These
    are filelock #18, #19, #20 and #33-#41 (filelock is now 4.2.4 only), and litellm #6 (`< 1.88.6`) and #25 (`< 1.95.0`)
    (litellm is now 1.109.5 only).
- **The dev/CI lock takes opentelemetry-api and opentelemetry-sdk 1.45.2** (were 1.42.1) and
  opentelemetry-semantic-conventions 0.66b2 (#174). google-adk 2.15.1 allows `opentelemetry-api<=1.45.2`. Dependabot
  marked the last two open alerts, #17 (`<= 1.45.0`) and #54 (`<= 1.45.1`), fixed at 15:03Z. No Dependabot alert is
  open.
- **Release gate: a promotion with a vendor-verified successor rate no longer refuses (#175).**
  - `release.yml`'s `preflight-prices` refused any promotion whose `promo_until` was within 14 days, even when the rate
    replacing it was verified. For gemini-3.6-flash and gemini-3.8-flash (promotions to 2026-12-31), that blocked every
    release from 2026-12-17.
  - It now lets the promotion through only when the entry's `standard_rate` has an `effective_from` equal to the day
    after `promo_until` and a `verified_on` no older than the release's 30-day limit.
  - The weekly vendor audit marks a MISMATCH when `effective_from` is not the vendor page's "starting" date. The weekly
    refresh moves `verified_on` only on a fully VERIFIED row.
  - An already-expired promotion still refuses. Both Gemini entries carry `effective_from` 2027-01-01, verified
    2026-11-28.
- **The weekly price refresh closes older open refresh PRs** when it opens a new one (#172). Three had piled up unmerged.
- ruff's `target-version` is `py311`, matching the new floor. Its UP017 fixes (`datetime.timezone.utc` to
  `datetime.UTC`, in `snapshot.py`, `scripts/refresh_price_fetched_on.py` and one test) are behaviour-preserving.

### Tests

- The gemini-3.6/3.8-flash promotion switch is pinned to its real dates with a frozen clock (#173): the promotional rate
  through 2026-12-31 and the standard rate ($1.50 / $7.50, cached $0.15) from 2027-01-01. gemini-2.5-pro, which routes to
  gemini-3.8-flash, is included.

### Tested range

- Unchanged: `>=2.6.0,<2.16.0` (full suite on google-adk 2.15.1, the newest release on 2026-11-28).

## [0.10.2] — 2026-11-28

### Added

- **`gemini-3.8-flash` is priced.** Google's pricing page lists it ("Our most intelligent Flash model") and the table had
  no entry, so every call served by it was skipped as an unknown model (found 2026-10-20 with a real call). Standard
  tier, read from the raw page 2026-10-20T03:12:44Z (sha256 prefix `7ec651e0cd7d8864`): input $0.75 / output $3.75 per
  1M tokens through 2026-12-31, then $1.50 / $7.50; cached $0.075, then $0.15. The promotional-rate switch is
  automatic like the other 3.x entries. No prefix pattern is registered on purpose: `gemini-3.8-flash-tts`,
  `gemini-3.8-live` and the like are different, differently priced models and stay unknown.

### Fixed

- **No false "PRICE TABLE STALE" warning for local models or retired entries.** The synthetic local-model entry
  (`__local_zero_cost__`) and retired entries such as `gemini-2.0-flash` cannot have their `fetched_on` refreshed (no
  vendor page; no longer listed). They crossed the 90-day threshold on 2026-11-12. From then on, every call priced
  through them (an asserted local model, or an old session on a retired model) warned the user to re-verify a rate
  that cannot be re-verified. Rates were never affected. `ResolvedModel.is_stale` now exempts both, as the release
  freshness gate already did.
- **The `AgentEvaluator.evaluate()` directionality warning is no longer emitted on google-adk 2.13.0 and later, where
  it was false.** google-adk 2.13.0 (PyPI 2026-10-23) is the first release with google/adk-python#6739 (commit
  `5bf7f12`, contained in the `v2.13.0` tag; the published wheel's `agent_evaluator.py` is byte-identical to the tag):
  `_process_metrics_and_get_failures` now infers each metric's direction from its own `eval_status`, so a $2.80 run
  correctly FAILS a $0.01 budget and PASSES a $1000 one. The warning told users that verdict was backward "at ANY real
  threshold" and to never trust it. It now fires only below 2.13.0 (or when the installed version cannot be read), and
  its text says that upgrading google-adk fixes the problem. README "Known limitations" says the same.
- **`adk-tracegauge quickstart`'s closing hint names a README section that exists.** It said "see README, 'Use with
  agent'", a section the README has not had since 0.2.0; it now names "See what your ADK agent costs". A test checks
  that the named section is a heading in the README.

### Changed

- **`gemini-3.5-flash` and `gemini-3.7-flash` are routed aliases with no price of their own.** Google dropped their
  pricing sections; its deprecations page says each endpoint "is not shutting down and automatically routes API
  requests to" `gemini-3.6-flash` and `gemini-3.8-flash`. One real ADK call per alias (2026-10-20, free-tier key):
  the response's `model_version` named the served model (`gemini-3.6-flash`, `gemini-3.8-flash`), with
  `usage_metadata` of prompt 24, candidates 1, thoughts 111 / 113 tokens. adk-tracegauge prices by `model_version`, so
  real responses were already priced under the served model, and still are ($0.000438 for the 3.5 call, $0.0004455
  for the 3.7 call, hand-checked in `tests/test_routed_aliases.py`). The two table entries now say `routed_to`
  instead of carrying rates, so the string `gemini-3.5-flash` resolves to `gemini-3.6-flash`'s entry and rates (it
  was $1.50 / $9.00, which no Google page publishes any more). Effect: only a response whose `model_version` is
  literally `gemini-3.5-flash` changes price, and none has been seen since the routing began. The 3.7 entry's rates
  were already `gemini-3.8-flash`'s.
- **Calls served by `gemini-3.8-flash` were skipped and are now priced.** That includes every call sent to the
  `gemini-3.7-flash` alias, whose `model_version` is `gemini-3.8-flash`.
- **The tested google-adk range moves to `>=2.6.0,<2.14.0`**, with `bare-adk (2.12.0)` (#129) and
  `bare-adk (2.13.0)` (#141) CI legs, so the soft "newer than tested" line no longer prints for 2.12 or 2.13. The four
  `tests/test_agent_evaluator_integration.py` tests that pinned the old backward verdict now check the verdict of the
  installed release: the old one below 2.13.0 and the correct one from 2.13.0. The first-call-gap subprocess test is
  skipped from 2.13.0, where the warning it checks no longer exists. They had turned the daily canary red since
  2026-10-24 (4 failed on google-adk 2.13.0).
- **`gpt-5` and `o3` retire on 2026-12-11.** OpenAI's deprecations page lists both for removal on that date
  (replacement `gpt-5.6-sol`; raw page fetched 2026-10-30T13:01:16Z, sha256 prefix `3fddf4c625d689e4`, section
  "2026-06-11: GPT-5 and o3 model deprecations"). Both entries now carry the `deprecation` block plus `retired_on`, as
  `o1` does, so from that day the report marks them as priced at their last published rate. Their rates are unchanged
  and verified (gpt-5 $1.25 / $10 / cached $0.125, o3 $2 / $8 / $0.5). The weekly vendor check had been red since
  2026-10-26 on the missing date (2 MISMATCH).
- **`gemini-2.5-pro` and `gemini-2.5-flash` shut down on 2026-12-01.** Google's deprecations page (read raw
  2026-11-02T18:46Z, six fetches, all the same text) now lists both with that shutdown date: "Effective December 1,
  2026, all API requests to `gemini-2.5-pro` will automatically route to `gemini-3.8-flash` and be billed at Gemini
  3.8 Flash rates", and `gemini-2.5-flash` the same with `gemini-3.5-flash-lite`. Both entries now carry the
  `deprecation` block (replacement = the routed model). Their rates are unchanged and verified.
- **From 2026-12-01, `gemini-2.5-pro` and `gemini-2.5-flash` are priced as routed aliases of their successors.**
  Each entry now says `routed_to` (`gemini-3.8-flash` / `gemini-3.5-flash-lite`) and a new `routed_from: 2026-12-01`.
  Until 2026-11-30 a call is priced at the entry's own verified rates, as before (`gemini-2.5-pro` keeps its >200k
  long-context tier). From 2026-12-01 the model resolves to the successor and is priced at its rates, the way
  `gemini-3.5-flash` and `gemini-3.7-flash` already are. The switch is the date itself, with no table edit. They
  are not given `retired_on`, which would keep pricing later calls at their own last rates while Google bills the
  successor's. For `gemini-2.5-flash` nothing changes in text-token cost, because `gemini-3.5-flash-lite` has the
  same rates ($0.30 / $2.50, cached $0.03); `gemini-2.5-pro` calls drop from $1.25 / $10 to `gemini-3.8-flash`'s
  rates (promotional until 2026-12-31). An entry with a `routed_to` and no `routed_from` behaves exactly as before.
  `gemini-2.5-flash-lite` is "not deprecated" on the same page and is unchanged.
- **Every priced entry re-verified on 2026-10-30.** All six vendor pages were re-read raw (curl and the checker's own
  fetch, no summarizer). Every rate matched, so the 30 verifiable entries' `fetched_on` (and the deprecation blocks'
  `checked_on`) move to 2026-10-30, and `vendor_pages` records the new page hashes. No rate changed. The retired
  `gemini-2.0-flash` and the synthetic local entry are not vendor-verifiable and keep their dates. Live check:
  `OK: 40 entries audited (2 SKIPPED, 38 VERIFIED)`.

### Internal

- `scripts/check_price_table_vs_vendor.py` (the weekly vendor check) verifies a `routed_to` entry by checking that
  Google's deprecations page still says the endpoint routes to that model, and compares any priced entry whose
  pricing section has disappeared with the model Google routes it to. A live run reads
  `OK: 38 entries audited (2 SKIPPED, 36 VERIFIED)`.
- The vendor check also reads Google's announced form ("API requests to X will automatically route to Y"). Before
  an entry's `routed_from` date it verifies the entry's own rates *and* that the announced route still names the same
  model; from that date it verifies the route. `routed_from` must equal the shutdown date Google lists, and a routed
  entry is not flagged by the "shutdown has passed" rule. Live run with "today" frozen at 2026-11-03, 11-30, 12-01 and
  12-02: `OK: 42 entries audited (6 SKIPPED, 36 VERIFIED)` each time.
- The weekly `Price table freshness` workflow gains a `refresh-fetched-on` job
  (`scripts/refresh_price_fetched_on.py`). It re-runs the live vendor audit and opens a PR that moves `fetched_on` to
  that day for every entry that re-verified, plus the `vendor_pages` hashes when the whole audit is clean. It never
  changes a rate: a MISMATCH or UNVERIFIED entry keeps its date and is listed in the PR body. Why: the release gate
  allows a `fetched_on` at most 30 days old, so with every entry fetched 2026-10-30 releases (and the test suite)
  would have failed from 2026-11-30 with no price changed. The workflow now declares `permissions: {}` at the top and
  `contents: read` on the audit job; only the new job can write (`contents`, `pull-requests`).

## [0.10.1] — 2026-10-08

### Added

- **`adk-tracegauge --version`** prints `adk-tracegauge <version>` (and works without a subcommand). No published
  version had it: the CLI exited 2 with "the following arguments are required: command".
- **The package is typed (PEP 561).** `py.typed` ships in the wheel and the `Typing :: Typed` classifier is set, so a
  consumer's `mypy`/`pyright` checks calls into `TraceGaugeUsagePlugin`, `CostEfficiencyEvaluator` and the rest of the
  public API instead of reading them as untyped (before, `mypy` reported `module is installed, but missing library
  stubs or py.typed marker`). `src/` was already `mypy --strict` clean in CI, so no annotations had to change.

### Changed

- **A vendor shutdown takes effect on its announced day, without a table edit.** `gpt-4.1-nano`, `o1`, `o3-mini` and
  `o4-mini` are shut down by OpenAI on 2026-10-23; their entries now carry `retired_on` and
  `vendor_page_last_listed` (the last date the vendor page showed the rate), and a new `is_retired(entry, today)` treats
  an entry as retired from `retired_on`. From that date `adk-tracegauge report` marks their invocations as "priced at
  last published rate" (the figure is unchanged), the weekly vendor check SKIPs a row the page has dropped instead of
  failing it, and the 30-day freshness gate stops counting their `fetched_on`. While the page still lists a retired
  model, or lists a moved shutdown date, it is still verified and a mismatch still fails, so a postponed shutdown is not
  hidden. The hand-set `"retired": true` flag works as before.

## [0.10.0] — 2026-10-07

Closes five pricing gaps in the cost figure, each only where a vendor publishes the price: per-model cached rates (and the older OpenAI families they unblock), audio input, the Google Search grounding fee on the Gemini API (reported as an upper bound), and vendor shutdown tracking. On the 15-case cost-correctness suite the candidate scored 11 PASS / 4 INCOMPLETE / 0 FAIL against 6 / 9 / 0 for 0.9.1, matching the outcome pre-registered before implementation (suite scorecard `2026-10-07_adk-tracegauge_main-921ac68_0.10.0-candidate_15cases.md`; the suite harness change made while scoring is disclosed there and in #106).

### Added (0.10.0 pricing gaps)

- **Per-entry cached-input rates replace the one global 0.1x multiplier.** Every priced entry now carries
  `cached_input_usd_per_mtok`, read from the raw vendor page (2026-10-07) and re-checked weekly. The old global
  multiplier was right for Gemini, Claude and GPT-5.x and wrong for the older OpenAI families, which is why they were
  absent. Added `gpt-4o`, `gpt-4o-mini`, `o1`, `o3-mini` (0.5x cached), `gpt-4.1`, `gpt-4.1-mini`, `gpt-4.1-nano`, `o3`,
  `o4-mini` (0.25x). A custom price table without the field falls back to the multiplier as before. The weekly vendor
  check now compares each entry's own cached rate and maps the o-series keys, which a `gpt-` prefix test had left
  unmapped.
- **Vendor deprecation tracking.** Entries record `deprecation` {shutdown_on, replacement, source_url, checked_on}
  (gpt-4.1-nano, o1, o3-mini, o4-mini: 2026-10-23; gpt-5.1: 2027-04-01; gemini-3.1-flash-lite: 2027-05-07). The weekly
  checker compares them to the OpenAI, Anthropic and Gemini deprecation pages by exact model name and fails once a
  recorded shutdown has passed on an entry not marked retired.
- **Audio input is priced** where the page publishes both an audio and an audio-cached rate (gemini-2.5-flash,
  2.5-flash-lite, 3.1-flash-lite); every other model keeps the `audio_input_tokens` flag. Suite case A1: $0.001310.
  The weekly check verifies the audio rates and reports MISMATCH if a page publishes one the entry lacks.
- **Backend capture and the grounding rate rows.** The plugin records which backend served a grounded call
  (`api_client.vertexai`, or `traffic_type` for Vertex) and the price table carries the Google Search grounding row
  ($35 / 1,000 grounded prompts on Gemini 2.5; $14 / 1,000 requests on 3.x, which is not priced), re-verified weekly.
  Nothing is priced from this yet: it is the groundwork for the grounding fee.
- **Google Search grounding fee, Gemini API only, Gemini 2.5 models.** One $35/1,000 fee per grounded model call,
  attributed to the calling agent. Totals that include it are marked as an upper bound
  (`upper bound (grounding priced at paid rate; free allowance not observable)`, `~` rows, `total_is_upper_bound`,
  `grounding_fee_usd`, `total_excluding_grounding_usd` in `--json`); the call's tool-use tokens are priced at the input
  rate on that path only, and the assumption is printed. `ADK_TRACEGAUGE_GROUNDING_FREE_ALLOWANCE=1` prices the fee at
  $0 and says so. Unreadable or Vertex backends, Gemini 3.x, Maps and Vertex AI Search stay flagged (fail closed).
  Snapshot schema 4 -> 5 (additive; v1-v4 files still read).

### What did not work / limits (0.10.0)

- The cost-correctness suite's replay model was a bare `BaseLlm` with no `api_client`, so a tool that fails closed on an
  unreadable backend could not be scored on grounding at all. The suite now replays `gemini-*` models through ADK's
  `Gemini` class (suite commit `72ca8da`); results of older tool versions did not move.
- Gemini 3.x grounding (per query, $14/1,000), Maps and Vertex are not priced: no captures exist for 3.x (it needs a
  paid tier) and Vertex's billing condition is unverified.

### Changed

- **CI runs the full test suite on the google-adk floor.** New `full-suite-floor (2.6.0)` job: locked environment with the `[eval]` extra, then `google-adk[eval]==2.6.0` pinned in it, then all of `tests/` (656 passed, 4 skipped that need `EvalStatus.INFORMATIONAL`, 0 failed when run this way on 2026-10-05). Until now the floor only had the `bare-adk` smoke test; the full suite ran only on the lockfile's google-adk.

### Added

- **`examples/mixed_run.py`, the fixture behind a published `report` table.** The `adk-tracegauge report --entrypoint
  mixed_run:run` output in a public reply on google/adk-python Discussion #97 (2026-09-20) came from a fixture that
  no longer existed. This reconstructs it from the figures that reply printed (two priced `gemini-2.5-flash` calls,
  one unpriced `acme-llm-7b`), and `tests/test_mixed_run_example.py` asserts the published table: $0.005600 and
  $0.002100 priced, $0.007700 total excluding the unknown invocation, 15,500 in / 1,220 out. The third call's token
  counts and the invocation ids were not in the reply, so those are chosen, not recovered.

## [0.9.3] — 2026-10-05

Removes the `google-adk` upper bound (`google-adk>=2.6.0`), so a newer google-adk can never again be silently downgraded by installing adk-tracegauge. Tested range: `>=2.6.0,<2.12.0`; newer versions log one soft line at first use (#100). No pricing changed.

### Changed

- **The `google-adk` upper bound is removed: `google-adk>=2.6.0` (base and `[eval]`).** The `<2.12.0` cap of 0.9.2
  would have bitten again within weeks (ADK shipped 2.10.0 and 2.11.0 in about three weeks), and the cap's only
  observed effect was pip silently *downgrading* google-adk for anyone already on a newer release (0.9.1, reproduced
  with real pip). What guards compatibility is not the cap: the daily `pypi-canary` already ran the full suite
  against the newest, uncapped google-adk and was green on 2.11.0 the whole time. `uv.lock` regenerated; only the
  two project `requires-dist` specifiers changed. **Tested range for 0.9.3: `>=2.6.0,<2.12.0`** (full suite on 2.9.2,
  2.10.0, 2.11.0; `bare-adk` smoke on 2.6.0, 2.9.2, 2.11.0).
- **A soft untested-version notice replaces the hard cap.** `_compat.warn_once_if_adk_untested()` logs exactly one
  line per process (logger `adk_tracegauge`) when the installed google-adk is outside the tested range, from the
  first use of `TraceGaugeUsagePlugin`, `CostEfficiencyEvaluator` or the CLI. It uses `logging`, not `warnings`, so
  `python -W error` cannot turn it into a failure, and it never raises. It is not called from per-LLM-call callbacks
  or at import time. `tests/test_adk_tested_range.py` fails if `_KNOWN_TESTED_MAX_EXCLUSIVE` drifts from the newest
  `bare-adk` CI matrix leg, so widening the tested range requires a CI leg that exercises it.

## [0.9.2] — 2026-10-05

Fixes an install break: with google-adk 2.10.0 and 2.11.0 out, `pip install adk-tracegauge` 0.9.1 into an environment that already had a current google-adk silently downgraded it to 2.9.2. The pin is now `>=2.6.0,<2.12.0`, verified on 2.9.2, 2.10.0 and 2.11.0 (#95). No pricing changed.

### Changed

- **`google-adk` pin widened from `>=2.6.0,<2.10.0` to `>=2.6.0,<2.12.0`.** 0.9.1 capped google-adk below 2.10.0, so
  with 2.10.0 (2026-09-25) and 2.11.0 (2026-10-02) out, `pip install adk-tracegauge` into an environment that already
  had google-adk 2.11.0 silently *downgraded* it to 2.9.2 (reproduced with real pip, 2026-10-05) and reported success.
  Verified before widening, each in its own venv: the full suite (644 tests, [eval] extra) passes on 2.10.0 and
  2.11.0 and 640 pass with 4 skipped on 2.9.2 (those 4 need `EvalStatus.INFORMATIONAL`), and the bare-adk smoke
  passes on 2.6.0, 2.9.2 and 2.11.0. Nothing alerted because the pypi-canary and
  the release preflight install the newest google-adk past the cap on purpose, so they stayed green. `_compat._KNOWN_TESTED_MAX_EXCLUSIVE`, a second
  hand-synced copy of the cap that drives the runtime out-of-range warning, was widened with it and is now guarded by
  a test that fails if it drifts from `pyproject.toml`.
- **`EvalStatus.INFORMATIONAL` (new in google-adk 2.10.0) is handled explicitly** in the evaluator's per-case
  aggregate: it never overrides a real PASSED/FAILED, and a case whose invocations are all informational reports
  INFORMATIONAL instead of NOT_EVALUATED. This evaluator never emits INFORMATIONAL itself, so this is defensive, not
  a behavior change for any current result. Loading an `adk eval` history file that contains the new status already
  worked and is now covered by a test.
- **CI:** the `bare-adk` matrix gains a `2.11.0` leg (the newest allowed release). `2.9.2` stays because branch
  protection requires the `bare-adk (2.9.2)` check by name.

- **Image and video input are now verified against the raw vendor pages, and the weekly check guards it.** 0.9.1
  priced image and video input at the text input rate on the strength of an earlier read through a summarizing
  fetch tool. Read directly (raw HTML / markdown, 2026-09-21) for every table model: where a Gemini page labels the
  modalities (gemini-2.5-flash, 2.5-flash-lite, 3.1-flash-lite, 3.5-flash-lite, and the archived 2.0-flash) image and
  video share the text rate and only audio differs; the other Gemini entries list one input price with no
  per-modality rate; Claude's and OpenAI's docs bill image tokens at the model's input price; no table model lists a
  separate video rate. So nothing changes in pricing. The evidence is recorded per model in
  `input_modality_verification` in the price table (cell text, source, date, raw-page hash), and
  `scripts/check_price_table_vs_vendor.py` now reports MISMATCH if a Gemini input row ever prices image or video apart
  from text (which would make the text-rate pricing silently wrong).

## [0.9.1] — 2026-09-21

Real Google Search grounded calls were reported `unknown` in 0.9.0 (every real Gemini 2.5 grounded response carries tool-use tokens); they now price normally and carry two flags. Nothing new is priced.

### Changed

- **The "grounding fee not included in total" flag now names the grounding source.** It said only
  "grounding". `report` and `--json` now say which one the response used: Google Search (web or image
  search queries, a search entry point, web/image chunks), Vertex AI Search (retrieval queries or
  retrieved-context chunks), Google Maps (a Maps token or Maps chunks) or an unrecognised source type
  (grounding signals with none of those; nothing is priced and the message says the billing is
  unknown). Each flagged component in `--json` gains a `source` key and the top-level
  `unpriced_components` summary is one entry per component and source. Only Google Search reports a
  query count. Still flagged, not priced. (#89)
- **A call with server-side tool-use tokens is now priced for everything else and flagged, not dropped as
  unknown.** Real Gemini 2.5 Google Search responses always carry `tool_use_prompt_token_count` (115-148
  tokens in all six captured calls), and any such call used to make the whole invocation `unknown`, which
  also hid the grounding flag above. Those tokens are now an unpriced component
  (`tool_use_prompt_tokens`) with a message naming them and why (vendors treat them differently: Vertex
  states Google Search grounding input tokens are not charged), exactly like audio input: the rest of the
  invocation prices normally, the row is marked `*`, the total says INCOMPLETE, and the source-named
  grounding flag appears next to it. They are not priced. The `adk eval` metric still returns
  `NOT_EVALUATED` for such an invocation. Tests replay the real captured responses in
  `docs/design/data/real_grounding_2026-09-21.jsonl`. (#91)

## [0.9.0] — 2026-09-21

This release folds in the never-published 0.8.2 (its items are under "Added", "Fixed" and "Changed"
below) and makes the base install much lighter.

### Changed

- **`pip install adk-tracegauge` no longer installs `google-adk[eval]`; the base install is bare
  `google-adk`.** Measured 2026-09-21 from PyPI on 0.9.0 (cold: `pip --no-cache-dir` / `uv --no-cache`,
  a fresh venv per run, Windows, Python 3.11.15, google-adk 2.9.2; 3 runs each, median [min-max]; package
  counts and sizes exclude the 2 packages / 24.0 MB a bare venv already holds): the base install is
  49 packages / 84 MB, pip 78.5 s [76.2-86.3], uv 12.1 s [12.0-15.0]; the `[eval]` tier, which is what
  the plain install pulled in before this release, is 110 packages / 760 MB, pip 393.9 s [374.8-499.4],
  uv 83.7 s [80.1-86.7]. (Sizes are of `site-packages`; uv does not compile bytecode, so its sizes are
  smaller: 54 MB and 492 MB.) The other 61 packages came from google-adk's `[eval]` extra (pandas, the Vertex AI eval
  stack, ...) and were needed for one thing: google-adk's metric registry imports them at import time,
  and this package imported that registry in `__init__.py` to register the cost metric for `adk eval`.
  Everything else works on the bare install: the plugin, `report`, `snapshot`, `check`, `quickstart`
  and `CostEfficiencyEvaluator`. Verified on google-adk 2.6.0 (the supported floor) and 2.9.2 by a new
  `bare-adk` CI job that runs all of it with pandas absent. (#82)
  - **If you use the metric inside `adk eval` or `AgentEvaluator`, install the extra:
    `pip install "adk-tracegauge[eval]"`.** Without it, `adk eval` stops on its own with "Eval module
    is not installed" (before this package is imported), and `AgentEvaluator.evaluate()` prints one
    line saying to install `adk-tracegauge[eval]`.
  - Only `ModuleNotFoundError`, only around the registry import, is tolerated; an `AttributeError`
    from a changed ADK registry API or an `ImportError` for a moved symbol still fails the import
    loudly (both tested). `adk_tracegauge.EVAL_REGISTRATION_SKIPPED_REASON` records why registration
    was skipped.
- **The vendor price checker (`scripts/check_price_table_vs_vendor.py`) was rewritten.** The old
  version verified input and output rates for 18 of 22 entries and silently skipped the rest: both
  Gemini long-context tiers, cached rates (the table's 0.1× cache multiplier was only a dated manual
  note), promo windows, and any entry with no vendor mapping. Every entry now ends in exactly one
  status (`VERIFIED`, `SKIPPED` with a stated reason, `MISMATCH`, `UNVERIFIED`); only `VERIFIED` and
  a reasoned `SKIPPED` pass, and an unmapped entry, an unfetched page, or a vendor that publishes no
  cached rate to check the multiplier against is `UNVERIFIED` and fails. Cached rates, both `> 200k`
  tiers and the `gemini-3.6/3.7-flash` promo windows are now compared; the explicit-cache storage fee
  is reported as not priced instead of ignored. Live run at release: 22 entries, 20 `VERIFIED`,
  2 `SKIPPED`. (#74, #75)
- **`gemini-2.0-flash` provenance is now checkable.** Its `fetched_on` (2026-08-14) postdates its
  `retired_on` (2026-06-01), which looked like a fetch that could not have happened. It was real:
  Google's pricing page kept a "deprecated and shut down" section listing $0.10 / $0.40 until
  2026-08-26 (Wayback captures). The entry now carries `vendor_page_last_listed`, `archive_url` and a
  `provenance_note`, and a test rejects any `fetched_on` in the future or later than the date the
  vendor page last listed the rate. No rate or date changed. (#79)

### Added

- **`adk-tracegauge report` prints cost by agent.** With two or more agents in the run, a "Cost by
  agent (priced invocations)" block lists each agent's cost and share of the priced total, most
  expensive first; cost with no agent name recorded is shown as its own line so the block always adds
  up. The text output only; `--json` is unchanged. (#83)
- **`report` says which priced entries no vendor page can verify.** Two of the price table's 22
  entries are not checked against any live vendor page: `gemini-2.0-flash` (retired 2026-06-01;
  Google's page dropped its section on about 2026-08-27, so the table holds the last rate it
  published) and the `__local_zero_cost__` policy (a $0.00 rate for models you assert are local, not a
  vendor rate). When `report` prices an invocation with either, its text output adds a "Priced, but
  NOT verifiable against a live vendor page" block naming the model and the reason, and `--json`
  gains an `unverifiable_pricing` list (empty for every vendor-verified model). (#77)

### Fixed

- **A Google Search grounded call was reported at a fraction of its true cost with no flag.** The grounding fee is billed per prompt or per query, not per token, so it was never in the total (a cost-correctness case measured a grounded call at 4% of its true cost). An invocation whose response carries grounding metadata is now marked incomplete: `report` marks the row `*` and lists "grounding fee not included in total", `report --json` gets `total_is_complete: false`, `n_incomplete`, `unpriced_components` and a per-invocation `is_complete`, and the `adk eval` metric returns `NOT_EVALUATED` instead of a score on a lower bound. Covers the built-in `google_search` tool on Gemini 2.5 and 3.x and `GoogleSearchAgentTool`. The fee itself is still not priced. Snapshot files are now schema version 4 (additive; version 1-3 files still read). (#86)
- **Audio input tokens were priced at the text rate, and non-text output tokens at the text output rate.** Audio input has its own published rate on several models (gemini-2.5-flash: $1.00/M vs $0.30/M text, so a call measured at 0.47x of its true cost), and image/audio/video output is published at a much higher rate than text; a prefix-matched model id such as `gemini-2.5-flash-image` resolved to the text entry. Both are now taken out of the priced tokens and reported as unpriced, with the invocation marked incomplete exactly as for grounding. Image, video and document input is unchanged: every Gemini entry in the table publishes one rate for text/image/video input. The README limitation that said audio was priced at the text rate is replaced. (#87)
- **The README said every price entry was "re-verified against each model's live published rate".
  That was true of 20 of the 22.** It now says 20 of 22 and names the other two. The price table
  itself is unchanged. (#77)
- **`tests/test_version_consistency.py` failed in a dev venv after every version bump.** It compared
  the installed metadata with `__version__`, but an editable install's metadata (and the
  `src/adk_tracegauge.egg-info` that pytest's `pythonpath` puts ahead of it) is frozen until the venv
  is refreshed. The comparison now skips for that stale development metadata and still runs against a
  real install; a separate test keeps the single-source `dynamic` version in `pyproject.toml`. A
  plain `uv sync` does not refresh it; `uv sync --reinstall-package adk-tracegauge` does. (#82)

### Release process (not part of the wheel)

- **The release workflow now refuses to publish** while the price table is unverified or older than
  30 days, while the code fails its tests against the latest `google-adk`, or while the latest
  *scheduled* `pypi-canary` run on `main` is red or older than 8 days (a manual re-run cannot mask a
  red scheduled run). This was added because the weekly vendor check and the canary were both red
  and both ignored while 0.7.0 and 0.8.0 shipped. (#72)
- **`pypi-canary` now tests the release it installs**: it resolves the version PyPI serves as
  latest and checks out that release's tag, so red means a real `google-adk` incompatibility rather
  than "main has a tested feature that is not released yet". (#78)

## [0.8.1] — 2026-09-20

### Fixed

- **`gpt-5.6-sol` was priced 25% over on input and 50% over on output in 0.7.0 and 0.8.0.** The
  table said $5.00 / $30.00 per Mtok; OpenAI's page now lists **$4.00 / $20.00** (cached input
  $0.40, still exactly 0.1×). The vendor price check first flagged it on 2026-08-24 (last green
  2026-08-21, so the cut landed 7–10 days after our 2026-08-14 fetch) and stayed red for four
  consecutive scheduled runs with nobody acting; it shipped in two releases. **If you priced
  `gpt-5.6-sol` with 0.7.0 or 0.8.0, your figures were too high by those percentages.** No other
  entry differed. (#67)
- **Docs claimed `adk eval` ignores `plugins=`.** True on google-adk 2.6.x, false from 2.7.0 (commit
  `73ecb5b5`): `adk eval`/`AgentEvaluator` apply an `App`'s plugins when the agent module exposes
  `app`. Verified with the real `adk eval` CLI on 2.9.2, 2.7.0 (plugin captured the call) and 2.6.3
  (it did not); `after_model_callback=` works on all three. README and docstrings corrected. (#68)

### Changed

- **The whole price table was re-verified against all three vendors' live pages on 2026-09-20**: 20
  of 22 entries on input, output, cached-read ratio (every one is 0.1× its input rate on the
  vendor's page, to within a 0.005 tolerance), the two Gemini `> 200k` tiers, and the `gemini-3.6/3.7-flash` promo windows; the
  other 2 are the retired `gemini-2.0-flash` and the synthetic local-model entry. `fetched_on` is
  advanced for those 20. (#70)
- **README "Known limitations" now states what is not priced:** explicit-cache **storage** (Gemini
  bills it per token per hour, $0.50–$4.50 per 1M tokens per hour; it cannot be derived from
  per-call usage), cache-**write** surcharges, and non-standard tiers (OpenAI/Anthropic long
  context, Batch/Flex/Priority). A workload that creates explicit caches costs more than this tool
  reports. (#69)

### Tests

- A freshness test fails the suite when any price entry's `fetched_on` is more than 30 days old, so
  a table nobody re-verified blocks CI instead of turning one weekly job red. (#70)

## [0.8.0] — 2026-09-20

### Added

- **`adk-tracegauge report`: what did my ADK agent cost?** Prints per-invocation model(s),
  calls, tokens in/out, and USD cost, plus a total — from a snapshot file
  (`report snapshot.json`) or straight from a live run with no file in between
  (`report --entrypoint MODULE:CALLABLE`, the same zero-arg callable `snapshot` takes);
  `--json` for machines. An invocation that cannot be priced is shown as `UNKNOWN` with the
  reason — never omitted, never guessed — and the total is labelled "priced total … EXCLUDES N
  unknown" (`--json`: `total_is_complete: false`). Exit `0` with data, `3` when nothing was
  captured. Answers google/adk-python Discussions #97 and #3273 ("how do I turn tokens into
  dollars"). (#63)

### Changed — BEHAVIOR CHANGE, read before upgrading

- **`TraceGaugeUsagePlugin` now refuses to be registered twice.** Wiring it both as
  `after_model_callback=` on the agent AND as `plugins=[...]` on the runner recorded every
  model call twice — every dollar figure exactly 2x wrong, with no error (the 0.6.1 quickstart
  did this until 0.7.0). It now raises `DoubleRegistrationError` on the second delivery of the
  same response, with a message naming the fix (register it exactly once). **If your code
  wired both paths, it will now stop instead of silently reporting doubled costs** — that is
  the point. Two plugin instances sharing one store are caught too; instances with separate
  stores are not affected. `snapshot`/`report --entrypoint` show it as one line. (#64)
- **README leads with cost visibility**; the regression-gate methodology moved below the
  plugin wiring, and every link is now absolute so the README renders on PyPI (relative links
  404 there, and in-page `#anchors` do not work — verified with the renderer PyPI uses). (#65)
- **PyPI metadata**: a summary that says what the package does (166 chars, was a 226-char
  "what it is NOT"), 10 new search keywords (`llm-cost`, `token-usage`, `cost-tracking`, … —
  replacing the bare `cost`), 3 more classifiers, and Homepage/Documentation/Changelog/Issues
  project URLs.

## [0.7.0] — 2026-09-20

### Added

- **`adk-tracegauge snapshot --eval-set-file` sample-completeness check** (with
  `--requested-cases` and `--num-runs`; requires `--eval-history`). Reconciles the captured
  sample against the eval set's own definition and exits `5` (`incomplete_capture`) or `6`
  (`wrong_eval_set`) instead of letting `check` report a confident verdict over a silently
  shortened `n`. **This feature was documented in the README on `main` but absent from the
  published `0.6.1` wheel — anyone following the docs got an argparse error.** `0.7.0` is the
  release that actually ships it. See README, "Sample completeness", and
  `examples/06_partial_capture_completeness_demo.py`. (#52–#56)

### Changed

- **`google-adk[eval]` pin widened from `>=2.6.0,<2.8.0` to `>=2.6.0,<2.10.0`.** Upstream was
  at 2.9.2; four releases (2.8.0, 2.9.0, 2.9.1, 2.9.2) were unreachable. The full 470-test
  suite passes on 2.6.3, 2.7.1, 2.8.0, 2.9.0, 2.9.1 and 2.9.2, no source change required. The
  weekly `pypi-canary` had been red since 2026-08-17 (a `pythonpath` override that dropped the
  repo root, plus wheel/tests version skew) and so had validated none of them; repaired.
  (#60)
- **CLI input errors are one actionable line, not a ~24-line traceback**: a missing or
  truncated snapshot for `check --baseline/--current`, a missing/unparseable `--eval-history`
  or `--eval-set-file`, an unwritable `--output`. Library callers of `read_snapshot` still get
  the typed exceptions. (#58)
- **README: the quickstart wall-clock claim was wrong and is corrected.** It said 78.2s from a
  fresh install to the verdict; three clean-venv re-measurements gave 468.7s / 438.5s / 372.0s
  (median 438.5s), ~88% of it pip resolving `google-adk[eval]`'s dependency tree. The old
  figure could not be reproduced and its origin is unverified. Also notes the Windows
  `MAX_PATH` install failure. Raw logs: `reports/quickstart_wall_clock_2026-09-20/`. (#57)

### Fixed

- **`adk-tracegauge quickstart` (and `examples/05`) printed exactly 2x the true dollar cost.**
  The demo wired the plugin twice (agent-level `after_model_callback` *and* `plugins=[...]`),
  and both paths capture every model call, so each call was recorded twice: the 0.6.1
  quickstart printed `mean_baseline=$0.010611` for calls whose true mean is `$0.005306`. The
  regression verdict was unaffected (both runs doubled equally), and the test suite pinned the
  doubled figure, so nothing failed. **If you copied the demo's wiring, wire the plugin exactly
  once** -- the plugin itself does not yet guard against double registration. (#62)

### Tests

- `python -m adk_tracegauge` (`__main__.py`, the README-recommended PATH-independent fallback)
  had 0% coverage; now 100%, including a real-subprocess exit-status test. (#59)

## [0.6.1] — 2026-08-22

### Fixed

- **`_cost.py`'s model-resolution fallback silently priced an unresolved model at a guessed
  default rate instead of failing closed.** This code was ported from `tracegauge==0.10.0`
  and kept that version's pre-fix behavior even after `tracegauge` itself fixed the identical
  overcharge/undercharge bug upstream in `0.10.2`. **Not reachable via this package's own
  production path** — `_adapter.build_session_digest` already refuses to build a `TurnDigest`
  for any model `_pricing.resolve_model_for_call` can't resolve, so no real ADK-plugin
  invocation could ever trigger the buggy branch — **but `compute_turn_cost` and
  `_resolve_model_key` are both exported (`__all__`) and directly importable**, and this
  repo's own test suite exercised the buggy path exactly that way. Anyone who imported
  `adk_tracegauge._cost.compute_turn_cost` directly and called it with an unresolved model
  string got back a confidently-priced, wrong dollar figure. Fixed to return an honest
  `$0.00`/flagged result instead, matching `tracegauge`'s current behavior. Added a
  property-test guard so this can't regress silently. (#36)

## [0.6.0] — 2026-08-21

### Changed — BREAKING CI BEHAVIOR CHANGE, read before upgrading

- **`EXIT_UNDERPOWERED_PASS` (exit code 4) now fires for PAIRED mode too, not
  only two-sample.** Real hosted-model measurement
  (`docs/audit/AD2_REAL_CV_MEASUREMENT.md`, AN1) found the shipped `--mode
  auto` DEFAULT — paired mode — returns a clean `status="pass"` at only
  **37.85% power** to detect a true 10% cost regression at `n=30` (real
  measured within-case CV=0.1307 on a real `gemini-3.5-flash-lite` call, not
  a synthetic worst case), far below the 80%-power bar this exact exit code
  already existed to flag for two-sample mode since `0.5.0`. The
  `power_warning`/`min_detectable_effect_usd` mechanism was already computed
  identically for both modes (`evaluate_regression`/`evaluate_regression_paired`
  share `_below_floor_warning`) — only `RegressionCheckResult.underpowered_pass`
  restricted the exit-code escalation to `method == "two_sample"`, silently
  withholding this signal from the mode most users actually run.
  **If your CI treats `exit code == 0` as "safe, no regression" for a
  `check` run in paired mode (the default whenever a pairing key resolves),
  a run that previously exited `0` under low-power conditions will now exit
  `4`.** This is intentional — see `EXIT_UNDERPOWERED_PASS`'s and
  `underpowered_pass`'s docstrings (`_cli.py`/`_regression.py`) for the full
  reasoning, and `README.md`'s power section for what `n` paired mode
  actually needs at realistic hosted-model variance to clear 80% power.
  No fix is required if you're already treating exit code 4 as "pass with a
  caveat, read the log" per `0.5.0`'s original design — this is a widening
  of an existing, already-adopted convention, not a new one.

### Added
- **Real hosted-model CV/skew measurement**, closing the AD2.3 gap left open
  when the package's power tables were only ever validated against local
  Ollama (`docs/audit/AD2_REAL_CV_MEASUREMENT.md`, §2.6/2.7). Measured
  against a real `gemini-3.5-flash-lite` call on the identical 36-case
  evalset: across-case CV **1.2326** (+25.4% vs. Ollama's 0.9831 — worse for
  the two-sample fallback path) and within-case CV **0.1307** (-16.6% vs.
  Ollama's 0.1566 — better for the shipped paired default). The two moved in
  *opposite* directions from Ollama, not uniformly one way.
- **README's Regime B CV-sweep tables extended to CV ∈ {1.5, 2.0}** (both
  two-sample and paired), since the real measured across-case CV (1.2326)
  exceeded the table's original top row (1.0). Both modes collapse to
  near-random-chance power (2–5%) at CV≥1.5 regardless of `n` — the
  extension confirms there's no recoverable regime at high variance, not
  that one exists.
- **The `n` paired mode actually needs at real measured variance, published
  plainly**: swept `n` ∈ {50,75,100,150,200} at CV=0.1307 — 10%-effect power
  crosses 80% between `n=75` (74.75%) and `n=100` (87.20%); 25%-effect power
  is ≥98% at every swept `n`, including the shipped `min_n=30`. `min_n=30`
  re-examined again against this and kept unchanged — raising it would
  refuse every real 30–99-invocation eval set outright; the runtime
  achieved-power signal (now firing in both modes, this release) carries
  that burden instead.
- **README's power section reframed to lead with what the gate reliably
  catches** (98.00% detection of a 25% regression at `n=30`, the class of
  regression that actually happens — a model swap, a new tool call) before
  the 10%-effect limitation, and states once, plainly, that no competitor
  publishes a power number for its own gate at all.
- **Model retirement tracking** for the bundled price table
  (`src/adk_tracegauge/data/gemini_prices.json`). Two distinct classes, not
  one: full removal (`gemini-2.0-flash`, confirmed absent from Gemini's free
  `models.list()` catalog — a new automated check,
  `scripts/check_model_retirement_gemini.py`, catches this class for free,
  wired into the weekly `price-freshness.yml` workflow behind a
  `GOOGLE_API_KEY` secret that does not exist yet, so it currently SKIPS
  with a visible `::warning::` annotation rather than passing silently) and
  account-eligibility gating (`gemini-2.5-flash-lite`'s "no longer available
  to new users" 404 — genuinely not free-verifiable; documented via a new
  `new_user_availability_warning` field instead of a blanket `retired: true`,
  since an existing key predating the cutoff may still work).

## [0.5.1] — 2026-08-18

### Fixed
- **The published `0.5.0` PyPI page's README never mentioned exit code `4`
  (`EXIT_UNDERPOWERED_PASS`)** — a real, breaking CI behavior change shipped in that
  same release (see `[0.5.0]`'s own "Changed" entry below). The headline exit-code
  summary only listed `0`/`1`/`3`, and "Known limitations" never mentioned the exit-code
  consequence of the achieved-power WARNING it documents in detail. Docs-only release,
  shipped promptly rather than bundled with the next functional change: a PyPI page
  permanently missing documentation of a breaking CI-behavior change is exactly the
  failure this project's own `RELEASING.md` incident note (the `0.11.0`/`tes cost` gap
  in the sibling `tracegauge` package) warns against, and PyPI does not allow
  re-uploading a version's metadata once published — the `0.5.0` page's gap is
  permanent regardless of when this ships, so shipping it now rather than later closes
  it for every user who installs from this point forward.

## [0.5.0] — 2026-08-18

### Changed — real exit-code behavior change, read this before upgrading in CI
- **`adk-tracegauge check` can now exit `4`, a code that did not exist before this
  release.** New exit code `EXIT_UNDERPOWERED_PASS=4`: fires for two-sample mode
  specifically, when `status="pass"` AND this run's own observed variance/`n` means the
  configured practical-significance floor could not be reliably (80% power) detected —
  the exact condition the existing `WARNING` line already reported in text, now also
  visible to a CI job that only checks the exit code. **If your CI treats "any nonzero
  exit code" as failure (not just `exit != 0` meaning "no regression"), a real-variance
  two-sample run that previously exited `0` cleanly may now exit `4` and fail your
  build** — even though nothing about your workload changed and no regression was
  found. This is intentional (a "pass" at 5% power was misleading by omission — see
  below), not a bug, but it is a real behavior change worth checking your own CI
  config against before upgrading. Paired mode is unaffected (never returns exit `4`,
  even though the same underlying `power_warning` mechanism also applies to it — see
  `RegressionCheckResult.underpowered_pass`'s docstring in `_regression.py` for why
  this was deliberately scoped to two-sample only). Full exit-code table in `_cli.py`'s
  module docstring.

### Added
- **The published power grid was found to depend heavily on an assumed cost-variance
  level nobody had ever measured against real data** — replaced with a series of real
  measurements instead of one more assumption:
  - **CV-swept power table** (`scripts/measure_power_by_cv_grid.py`): both modes,
    CV ∈ {0.1, 0.2, 0.4, 0.6, 1.0} × `n` ∈ {30, 50, 100}, confidence=0.98, ≥2,000
    trials/cell, Wilson 95% CIs — replaces the single "99.22% at n=30" figure this
    README used to publish as if it applied universally.
  - **A real (not assumed) across-case CV**, measured zero-cost via a 36-case evalset
    run against local Ollama (`ollama_chat/qwen2.5:7b`) through the shipped capture
    pipeline: CV=0.983, skewness=0.742 — landing at the high end of the swept grid
    (two-sample power only 4-9% at that CV across n=30-100).
  - **A real within-case CV** (the quantity that actually governs paired mode, the
    shipped default — not the across-case CV above), measured by running the same
    36 cases TWICE: CV=0.1566. Located directly on the paired-mode power grid at
    n=30/36: **28.45%/32.25% power to detect a true 10% regression** — both far below
    80%, and about 1/3 of the previously-published unqualified figure.
  - **The above finding was independently reconciled against the originally-published
    grid, not left as an unexplained contradiction**: the two figures describe two
    different, both-legitimate noise regimes (fixed absolute dollar noise vs.
    proportional CV), not a bug in either measurement. README now publishes BOTH
    regimes' power tables side by side, labeled, with a one-sentence test for which
    applies to a given evalset. See `docs/audit/Q1A_RECONCILIATION.md`.
  - The runtime "achieved power" line (unchanged, already shipped) is correct under
    either regime, since it is computed from the caller's own real observed data every
    time, never from an assumed constant.
- Local-model representativeness (does `qwen2.5:7b`'s output-length distribution
  resemble a real hosted model's?) is flagged UNVERIFIED, with exact steps and a
  sub-cent cost estimate for a small paid flash-tier validation run, not run —
  see `docs/audit/AD2_REAL_CV_MEASUREMENT.md`.

### Not changed
- `DEFAULT_CONFIDENCE=0.98` and `MIN_N_DEFAULT=30` stay as shipped. Every finding above
  is a measurement-and-transparency change, not a new tuning decision.

Full investigation: `docs/audit/AC1_SKEW_SENSITIVITY.md`, `docs/audit/AD2_REAL_CV_MEASUREMENT.md`,
`docs/audit/Q1_WITHIN_CASE_CV.md`, `docs/audit/Q1A_RECONCILIATION.md`.

## [0.4.1] — 2026-08-17

### Fixed (documentation only)
- **`0.4.0` shipped with zero README mentions of `--agent`, `cost_by_agent`,
  or `agent_name`, despite a correct CHANGELOG entry** — permanently baked
  into `0.4.0`'s published PyPI page, since PyPI does not allow re-uploading
  a version's metadata. Added a "Scoping the gate to one agent (`check
  --agent`)" README section with real captured output from the published
  `0.4.0` artifact (a genuine two-agent regression, the correctly-passing
  flat agent, and the schema-2 `insufficient_data` backward-compat case).
- Added a short README note that Python 3.14 support (shipped `0.3.1`) was
  explicitly tested (full suite + all `examples/` clean on 3.14.4), not
  just admitted by the open-ended `requires-python` bound.
- `RELEASING.md` gained a new release-checklist step: README must document
  any user-facing command/flag before a release ships — CHANGELOG alone is
  insufficient, since it tells existing users what changed, not
  prospective users what exists. This exact incident is recorded as the
  reason the step exists.

No code changes in this release.

## [0.4.0] — 2026-08-17

### Added
- **Sub-agent cost attribution (`agent_name`).** `CapturedCall` now records
  which ADK agent made each priced call (sourced from
  `callback_context.agent_name` inside `after_model_callback` — the one hook
  proven to fire through every integration path this package supports,
  including `adk eval`; deliberately not `invocation_context.agent.name`,
  which never fires there). Surfaced in three places:
  - the `check`/eval rationale text now prefixes each call line with
    `agent=<name>`;
  - `adk-tracegauge snapshot` records a new `cost_by_agent: dict[str, float]`
    field per invocation;
  - `adk-tracegauge check --agent <name>` scopes the regression gate to one
    agent's own cost (works in both two-sample and paired mode).

  Tested against the real two-agent `AgentTool` delegation case, agents
  sharing a name (documented collapsed behavior, not a crash), a
  three-level nested delegation chain, and the single-agent backward-compat
  case. Verified from a fresh wheel install against google-adk 2.7.0.

### Changed
- **Snapshot `schema_version` bumped 2→3** for the new `cost_by_agent`
  field. **Backward compatible, plainly stated:** every snapshot file
  written by 0.3.x (`schema_version` 1 or 2) still reads correctly under
  0.4.0 — `cost_by_agent` simply defaults to `{}` for every record in an
  old file (the same additive-field pattern this package has used for every
  prior schema bump: `session_id` and `eval_case_id` before it). The
  concrete effect for someone mid-comparison across the upgrade: a baseline
  snapshot captured on 0.3.x and a current snapshot captured on 0.4.0 still
  compare correctly under plain `adk-tracegauge check` (unscoped) — nothing
  changes there. The one thing that does NOT work across that mix is
  `check --agent <name>` against the OLDER (0.3.x-captured) side: since that
  snapshot has no `cost_by_agent` data at all, every record reports zero
  cost for any agent, which `--agent` correctly reports as
  `insufficient_data` rather than fabricating a comparison against absent
  data (see `tests/test_sub_agent_attribution.py::test_cli_check_agent_flag_on_old_schema_file_reports_zero_cost_not_a_crash`).
  Re-running `adk-tracegauge snapshot` on 0.4.0 for BOTH sides resolves
  this — a one-time re-capture, not a required migration for anyone not
  using `--agent`.

## [0.3.2] — 2026-08-16

### Added
- **`adk-tracegauge quickstart`**: a zero-config, one-command demo. No ADK app of
  your own, no API key, no live model call, no files to create. Runs a
  deterministic, in-memory demo agent (bundled with the package — nothing
  read from the user's machine) through a real `InMemoryRunner`, twice, with
  a deliberate cost regression injected into the second run, then fires the
  real `adk-tracegauge check` gate against it. Reuses the exact,
  already-proven mechanism `examples/05_hand_rolled_session_id_pairing.py`
  demonstrates (a deterministic fake `BaseLlm` + `TraceGaugeUsagePlugin` via
  the documented `after_model_callback` wiring), packaged as an installed
  console subcommand instead of a script requiring the repo cloned. Measured
  live from a genuine fresh Windows user-site install: 78.2s wall-clock,
  well under the 5-minute target. README now leads with this command.

  This release exists specifically to get the command onto PyPI:
  `0.3.1`'s published wheel (verified by downloading and inspecting the
  actual artifact from `files.pythonhosted.org`, not the repo) does not
  contain it — the command was merged into `main` after `0.3.1` was already
  tagged and published.

## [0.3.1] — 2026-08-16

### Fixed
- **GG's first-run failure: `adk-tracegauge --help` raised `CommandNotFoundException` on
  Windows.** Root cause: a default (non-venv) `pip install` performs a user-site install,
  and the console script lands in a per-user `Scripts` directory Windows does not add to
  PATH by default. Added `src/adk_tracegauge/__main__.py` so `python -m adk_tracegauge`
  always works regardless of PATH (only needs `python` itself on PATH, which every Python
  install guarantees). README and the adk-docs integration page now state this fix and the
  PATH workaround directly in the install step, not buried in troubleshooting.
- **Python 3.14 support**: `requires-python` had no upper bound but was untested past 3.13.
  Verified clean on Python 3.14.4 in an isolated venv — full 395-test suite and all 5
  `examples/` scripts pass, against both `google-adk==2.6.3` and `google-adk==2.7.0` (the
  two versions the unpinned `>=2.6.0,<2.8.0` range admits). No code changes required. Added
  to the CI matrix and `Programming Language :: Python :: 3.14` classifier.
- **Corrected a published-but-never-significance-tested claim: paired mode's FPR was
  reported as exceeding two-sample's at 4 of 6 grid cells (Phase 7 U2,
  `reports/confidence_grid_u2.json`) — an audit found this comparison was never actually
  tested for significance before being written up, and does not hold up when tested: a
  two-proportion z-test on the ORIGINAL grid's own counts finds no cell significant
  (largest z=1.80, p=0.07), and an independent 5,000-trial re-measurement with a new seed
  base confirms the ranking does not reproduce (largest z=1.29, p=0.20). No code defect
  was found in either mode's bootstrap implementation or null-data generator — both
  modes instead show the SAME already-documented small-`n` percentile-bootstrap
  anti-conservatism, at comparable magnitude, not a paired-specific issue.
  `scripts/measure_regression_confidence_grid.py`'s `N_TRIALS` raised 2,000 → 5,000
  (demonstrated, not assumed, to stabilize the cross-mode comparison) and a
  `two_proportion_z_test` significance check added to the harness so this gap can't
  recur silently. Corrected figures in `README.md` and
  `_regression.py`'s `DEFAULT_CONFIDENCE` docstring. See `docs/audit/FPR_ANOMALY.md` for
  the full investigation. No shipped default (`DEFAULT_CONFIDENCE`, `min_n`, mode
  auto-selection) was changed — this is a documentation/measurement-methodology
  correction, not a behavior change.

## [0.3.0] — 2026-08-15

Phases 2–7 combined (`feat/cost-regression-gate` branch), merged into
`main` via PR #6, with PR #7 fixing a version-single-source bug found
pre-release (see that PR's own entry below and `docs/audit/RELEASE_0_3_0.md`
for the full incident). `src/adk_tracegauge/__init__.py`'s `__version__` is
now the single source of truth for the package version (Phase 6 bumped it;
`pyproject.toml` derives its version dynamically from it since PR #7). This
entry consolidates the full branch, not just whatever happened to still be
sitting under `[Unreleased]` at the end — cross-checked against
`git log main..HEAD` and all phase reports
(`docs/audit/PHASE{1,2,3,4,5,6,7}_REPORT.md`) so nothing significant is
missing.

### Changed (Phase 7 U1)
- **Behavior-affecting: `adk-tracegauge check`'s default `--mode auto` now
  PREFERS `paired` over `two-sample`.** Previously, `auto` picked paired only
  as an opt-in bonus once enough pairing keys happened to overlap; paired is
  now the preferred path whenever a pairing key (`eval_case_id`, preferred,
  via `--eval-history`; else `session_id`) resolves with overlap `>=
  --min-n` — `two-sample` is the fallback, used only when no key resolves or
  the overlap is below that bar. The auto-selection threshold itself is
  UNCHANGED (`--min-n`, default 30) — re-examined explicitly, not lowered:
  a full 20-cell paired-mode power grid (`scripts/measure_paired_power_grid.py`,
  `n` ∈ {10, 25, 50, 100} × effect ∈ {0, 5, 10, 25, 50}%, 1,000 trials/cell,
  confidence=0.98) found paired mode's own false-positive rate is *higher*,
  not lower, than two-sample's at every measured `n` (e.g. 4.1% vs. 2.2% at
  `n=10`) — paired is dramatically more powerful at a given `n` (97.8% vs.
  51.4% detection at `n=25`/10%-effect), not more reliable, so there is no
  statistical basis for trusting it at a smaller `n` than two-sample itself
  requires. `--mode paired` requested explicitly with insufficient overlap
  still fails loud (`SystemExit`, unchanged, Phase 4 R2) rather than
  silently downgrading. The resolved mode and key (or the specific reason
  two-sample was used instead — "no pairing key available" vs. "a key
  resolved but too few pairs", now distinguished in the printed message) are
  always printed on every run. See `PLAN.md`'s Phase 7 U1 entry for the full
  grid, measured overlap rate on a real evalset, and the fresh-wheel
  end-to-end proof.

### Verified unchanged (Phase 7 U2)
- **`DEFAULT_CONFIDENCE` re-examined now that paired mode is the DEFAULT
  `--mode auto` preference (U1), and CONFIRMED to stay at `0.98`** — Phase 5
  S4's original tuning used two-sample data only, before paired-by-default
  existed. Re-measured the deciding cells (confidence ∈ {0.95, 0.98, 0.99} ×
  `n` ∈ {30, 50} × true effect ∈ {0%, 10%, 25%}) at 2,000 trials/cell (vs.
  S4/T4's 500) with real Wilson score CIs on every cell, for BOTH modes side
  by side (`scripts/measure_regression_confidence_grid.py`, 72,000 total
  simulated bootstrap evaluations, 902.8s wall-clock). Finding: paired
  mode's power for a 10% effect is already near-ceiling at 0.98 and barely
  moves at 0.99 (99.45% → 98.80% at n=30; 100.00% → 100.00% at n=50) — no
  real headroom to buy by tightening further on the now-default path.
  Two-sample's power drops sharply over the same tightening (57.80% →
  49.10% at n=30; 81.25% → 74.20% at n=50) and crosses BELOW the project's
  own 80%-power "reliable detection" bar at n=50 — reproducing S4's original
  criterion-2 rejection of 0.99, on the fallback path that is still real and
  live whenever no pairing key resolves. Since one `DEFAULT_CONFIDENCE` is
  shared by both modes, tightening it would optimize for the path that needs
  it least at the expense of the path that needs it most — value unchanged,
  reasoning now paired-mode-aware. See `_regression.py`'s `DEFAULT_CONFIDENCE`
  docstring ("Phase 7 U2, 2.3") and `PLAN.md`'s Phase 7 U2 entry for the
  full 18+18-cell grid and reasoning; `README.md`'s "Known limitations"
  audited so every power/FPR/detection-rate figure in the doc now states its
  trial count and a Wilson 95% CI, not a bare point estimate.

Per this project's own 0.x convention (established at the 0.1.0 → 0.2.0
"honest repositioning" bump): the middle number is where a breaking API
change lands while still pre-1.0, not the first (SemVer's major-version-zero
clause: "anything MAY change at any time," but this project still signals
intent through the middle digit rather than treating every 0.x release as
equally unstable). Not `1.0.0` — the public API is still young and marked
Alpha.

### Added
- `CostThresholdCriterion(BaseCriterion)` — a real, required max-USD-per-invocation
  threshold for `CostEfficiencyEvaluator`, with the opposite comparison
  direction from ADK's built-in `>=` convention (`PASSED` iff `cost <= threshold`).
- Claude and current-generation GPT price-table entries (`claude-opus-5`,
  `claude-sonnet-5`, `claude-haiku-4-5`, `claude-opus-4-8`, `gpt-5.6-sol`,
  `gpt-5.6-terra`, `gpt-5.6-luna`, `gpt-5.1`, `gpt-5`), reached through
  ADK's `LiteLlm` integration.
- Local/self-hosted model support (Ollama, vLLM prefixes) — resolves to a
  real, explicit zero-cost price-table entry, not a bypass, but **only
  after an explicit `ADK_TRACEGAUGE_ASSUME_LOCAL` opt-in** (Phase 3 B1):
  Ollama Cloud, a real paid product, shares the identical `ollama_chat/`/
  `ollama/` LiteLlm prefix with local Ollama, and nothing this package
  captures can tell the two apart, so a recognized prefix alone is no
  longer sufficient — without the opt-in, a local-prefixed call reports
  `NOT_EVALUATED` with an actionable message, never a silently-possibly-wrong
  `$0.00`.
- `ADK_TRACEGAUGE_PRICE_TABLE` environment variable for registering a
  custom/override price table.
- Promotional/introductory pricing now expires automatically, not silently
  (Phase 3 B2): price-table entries can carry `promo_until` (ISO date) and
  a published `standard_rate`; the resolver switches to `standard_rate` on
  its own once `promo_until` passes, and the per-call rationale states
  plainly whether a promo is still active (with its expiry date) or has
  already ended. If a promotional entry's post-promo rate isn't published
  yet, this package now warns loudly starting 14 days before expiry rather
  than silently freezing at a rate that may no longer apply.
- `.github/workflows/price-freshness.yml` — a weekly, schedule-triggered CI
  job (not just push-triggered) that fails if any price entry is stale
  (`is_stale`, `STALE_THRESHOLD_DAYS`) or has a promotional rate expiring
  within 14 days / already expired (Phase 2 W1, extended Phase 3 B2.4).
- `adk-tracegauge check --mode {auto,two-sample,paired}` (Phase 3 B4,
  re-keyed Phase 4 R2): a paired-comparison bootstrap, keyed on
  `EvalCase.eval_id` (recovered post-hoc via `adk-tracegauge snapshot
  --eval-history <path>`, joining ADK's own persisted
  `*.evalset_result.json`) with a fallback chain to `session_id` then
  plain `two-sample` — measured dramatically more sensitive than
  two-sample at the same `n` whenever real per-case cost variance exists
  (0/200 vs. 200/200 detection on a case-correlated +10%-effect fixture at
  `n=25`). `auto` (the default) picks paired automatically whenever enough
  pairing keys overlap; the resolved mode and key are always printed, never
  silently chosen. See README "Known limitations" for the full measured
  power comparison and honest caveats (paired's own FPR at this `n`, 5.5%,
  is flagged as worth a larger confirmatory run).
- Real-time "achieved statistical power" reporting on every
  `adk-tracegauge check` run (Phase 4 R4): the minimum effect size the
  bootstrap test could reliably (80% power) detect given THIS run's own
  observed variance and `n` — printed unconditionally, pass or fail or
  insufficient-data — plus an explicit `WARNING` whenever the configured
  `--min-effect-usd`/`--min-effect-pct` floor is smaller than that
  achievable floor. A normal-approximation to the (closed-form-free)
  bootstrap CI power, validated against a real measured power grid to
  within 2–8 percentage points; see `_regression.py`'s "Achieved
  statistical power" section for the full derivation and accuracy table.
- A real runtime `warnings.warn` (Phase 3 B3) firing when this metric is
  evaluated under a real `AgentEvaluator.evaluate()` call — names the
  known ADK-side polarity bug (see "Known limitations" below) and the
  installed `google-adk` version, so the caveat isn't documentation-only.
  Known gap, documented: the very first `AgentEvaluator.evaluate()` call in
  a process can miss the warning if `adk_tracegauge` is imported for the
  first time as a side effect of that same call.
- `.github/workflows/ci.yml` gained a wheel-only install smoke-test job
  (Phase 4 R7): builds the real wheel, installs it into a fresh venv with
  no repo on `sys.path`, and runs the literal installed `adk-tracegauge`
  console script from a directory outside the repo — catches the class of
  bug ("works in my editable dev checkout, breaks for a real user") that a
  test suite run against the repo checkout alone cannot.
- `adk-tracegauge` console script with two subcommands: `adk-tracegauge snapshot`
  (persist a `UsageStore`'s priced invocations to JSON) and `adk-tracegauge check`
  (percentile-bootstrap cost-regression gate against a baseline, real exit
  codes 0/1/3) — the CI differentiator this package is now positioned
  around. See `docs/ci-snippet.md` for a full GitHub Actions workflow. Named
  `adk-tracegauge`, not the bare `tracegauge` originally used during
  development (Phase 6 T3): the sibling `tracegauge` PyPI package
  (`token-efficiency-scorer`) already installs a console script under that
  exact name, and whichever package installed second would silently
  clobber the other's executable. `0.2.0` (the last published release)
  shipped no console script at all, so this is a new capability, not a
  breaking rename of anything a real user ever depended on.
- `adk_tracegauge._compat.convert_events_to_eval_invocations` — a
  version-guarded wrapper around ADK's private
  `EvaluationGenerator.convert_events_to_eval_invocations` internal, used
  only by the optional hand-rolled sub-agent-rollup harness (not the
  primary `adk eval` quickstart path, which never calls it).
- `examples/` directory: four runnable, independently-verified scripts
  covering the quickstart, sub-agent cost rollup, the CI regression gate
  end to end, and paired-mode against the real `adk eval` CLI (Phase 4 R2).
- `CHANGELOG.md`, `CONTRIBUTING.md`, `docs/troubleshooting.md`, and GitHub
  issue templates (bug report, price-table correction).
- CI test matrix across Python 3.10–3.13 (previously only 3.11 was
  exercised despite `requires-python = ">=3.10"` claiming broader support).
- A GitHub Release is now created automatically after every successful
  PyPI publish (previously: tags only, no Release notes).

### Changed
- **Behavior-affecting: `adk-tracegauge check`'s default `--confidence` tightened `0.95` → `0.98`
  (one-sided alpha `0.025` → `0.01`), Phase 5 S4.** Measured, not guessed: the real
  shipped-configuration false-positive rate at `min_n=30` under the OLD default was
  ~4.4% (combined across two independent 500-trial runs, real `n_boot=10,000`,
  real practical-significance floors) — well above the ~2.5% nominal one-sided
  expectation and too high for a CI gate whose whole value proposition is being
  trustworthy (a ~1-in-23 false-alarm rate on every clean run trains users to
  ignore or disable it). A full 90-cell grid (one-sided alpha × `n` × true effect,
  ≥500 trials/cell, `scripts/measure_regression_alpha_grid.py`) was measured to
  choose the new default: `confidence=0.98` cuts the real shipped FPR to ~2.3%
  combined (within sampling noise of the ~2% target) while keeping detection
  power for a realistic 10% cost regression at `n=50` at 83.4% — still above this
  project's own 80%-power "reliable detection" bar (`ACHIEVED_POWER_TARGET`).
  `confidence=0.99` was considered and rejected — it drives FPR even lower (1.6%)
  but drops that same `n=50`/10%-effect power to 76.2%, below the 80% bar. Any
  caller not overriding `--confidence` explicitly will see a real change in
  behavior: slightly wider bootstrap CIs, slightly fewer false-positive
  `status="regression"` verdicts, and slightly lower detection power at small
  effect sizes. Callers who want the old behavior back can pass `--confidence
  0.95` explicitly. See `_regression.py`'s `DEFAULT_CONFIDENCE` docstring and
  `PLAN.md`'s Phase 5 S4 entry for the complete 90-cell grid and rationale.
- **Breaking:** `CostEfficiencyEvaluator` now requires a max-USD-per-invocation
  threshold at construction time (`criterion=CostThresholdCriterion(...)`,
  preferred, or the deprecated `EvalMetric.threshold=`) — raises `ValueError`
  if neither is set. Previously, constructing it without a threshold
  succeeded, but the metric always reported `NOT_EVALUATED` regardless
  (the Phase 1 P0 finding: `AgentEvaluator.evaluate()` raised
  `AssertionError` unconditionally whenever this metric was registered).
  Any caller relying on the old always-`NOT_EVALUATED` behavior must now
  supply a real threshold.
- Long-context tiering (>200k token prompts) is now modeled for
  `gemini-2.5-pro` and `gemini-3.1-pro-preview` (price-table
  `schema_version` 2) — previously unmodeled, a real undercount for
  long-context calls.
- `thoughts_token_count` (Gemini "thinking" tokens) is now billed as
  output — previously silently dropped, undercounting reasoning-heavy
  calls.
- `tool_use_prompt_token_count` (server-side built-in tool tokens, e.g.
  Google Search grounding) now refuses to price a call rather than
  silently ignore billed tokens — no verified billing rate exists for
  this category.
- `gemini-3.6-flash`'s price corrected from the post-promotion rate to the
  actual rate in effect through 2026-12-31 (was mispriced by 2x).
- `STALE_THRESHOLD_DAYS` tightened from 180 to 90, after a live finding
  that a promotional rate on a fixed calendar-date schedule was
  stale-by-construction under the old window.
- `google-adk[eval]` pin widened `<2.7.0` → `<2.8.0`, after confirming the
  full test suite passes clean against the live `2.7.0` release with zero
  code changes required.
- `unknown_model_message` rewritten to name the exact failing model,
  distinguish "should have auto-resolved as local" from "routed through a
  platform whose pricing can diverge" from "genuinely unknown," and point
  at the `ADK_TRACEGAUGE_PRICE_TABLE` mechanism.
- **(Phase 4 R5) The `tracegauge` PyPI dependency is removed entirely.**
  An audit found it was used for exactly one thing across this whole
  package (~55 lines of dollar-cost arithmetic plus two internal-only
  dataclasses, grep-confirmed — none of `tracegauge`'s own actual
  differentiators were ever touched); that arithmetic is now ported
  in-house at `src/adk_tracegauge/_cost.py` (behavior-preserving — proven
  via the full existing test suite plus hand-computed spot checks). No
  observable behavior change for any caller. See `_cost.py`'s module
  docstring for the full audit and license-attribution note.

### Fixed
- 3 Gemini models missing from the price table entirely
  (`gemini-3.7-flash`, `gemini-3.1-flash-lite`, `gemini-3.1-pro-preview`)
  — invocations on these models previously reported `score=None`
  unconditionally.
- `datetime.UTC` (Python 3.11+-only) replaced with `timezone.utc`
  (stdlib since 3.2) in `snapshot.py` — a real `ImportError` on Python
  3.10 despite `requires-python = ">=3.10"`, caught by adding the 3.10 CI
  leg in this same work item.
- `[tool.ruff] target-version` corrected `"py311"` → `"py310"`, so ruff's
  pyupgrade rules stop suggesting 3.11+-only syntax on a package that
  claims 3.10 support.
- 2 shallow `is not None` test assertions in `test_registration.py`
  strengthened to real identity/type checks.
- **(PR #7) Version single-source bug, caught pre-release by a release gate.**
  PR #6's squash-merge bumped only `pyproject.toml`'s `version = "0.3.0"`,
  leaving `src/adk_tracegauge/__init__.py`'s `__version__` stale at
  `0.2.0` — two independently hand-maintained literals with no mechanism
  keeping them in sync. `0.3.0` had not been tagged/published yet, so this
  was fixable pre-release. Fix: `pyproject.toml` now declares
  `dynamic = ["version"]`, resolved from `__init__.py`'s `__version__` via
  setuptools' static-AST `attr =` reader at build time — `__init__.py` is
  now the single source of truth. New guard test
  `tests/test_version_consistency.py` asserts installed distribution
  metadata and the runtime `__version__` attribute always agree. See
  `docs/audit/RELEASE_0_3_0.md` for the full incident writeup.

## [0.2.0] — 2026-08-14

["Honest repositioning plus two correctness fixes"](https://github.com/gaurav-gandhi-2411/adk-tracegauge/releases/tag/v0.2.0)
([PR #4](https://github.com/gaurav-gandhi-2411/adk-tracegauge/pull/4),
[PR #5](https://github.com/gaurav-gandhi-2411/adk-tracegauge/pull/5)).

### Changed
- README repositioned to lead with the package's real, honest limitation
  (`AgentEvaluator.evaluate()`/`adk eval` could not surface this metric's
  output — the P0 defect Phase 2 W2 later fixed) instead of overstating
  zero-config integration.
- Two correctness fixes to the cost-computation path (see the release's
  linked PR for specifics).

### Added
- `RELEASING.md`, documenting the `0.1.0rc1`/`0.1.0` automated release
  process end to end.

## [0.1.0] — 2026-08-13

[Version bump from `0.1.0rc1`](https://github.com/gaurav-gandhi-2411/adk-tracegauge/releases/tag/v0.1.0)
([PR #3](https://github.com/gaurav-gandhi-2411/adk-tracegauge/pull/3)) — no
functional changes from `0.1.0rc1`, dropping the release-candidate suffix
after the RC was confirmed working.

## [0.1.0rc1] — 2026-08-13

[Initial release](https://github.com/gaurav-gandhi-2411/adk-tracegauge/releases/tag/v0.1.0rc1)
([PR #1](https://github.com/gaurav-gandhi-2411/adk-tracegauge/pull/1),
[PR #2](https://github.com/gaurav-gandhi-2411/adk-tracegauge/pull/2)).

### Added
- `TraceGaugeUsagePlugin` and `CostEfficiencyEvaluator` — the initial
  per-invocation cost-in-USD evaluator for custom Google ADK eval
  harnesses, built on `tracegauge`'s `tes.cost` engine.
- Bundled Gemini price table (`src/adk_tracegauge/data/gemini_prices.json`).
- PyPI Trusted Publishing (OIDC) via `release.yml` — no API token/password
  in any workflow.
- Structural pricing guard (`tests/test_pricing_call_site.py`, asserting
  `compute_session_cost` has exactly one sanctioned call site), staleness
  detection, and a real end-to-end test.
