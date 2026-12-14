"""gemini-2.5-pro is retired on 2026-12-01 at its last published rate, not routed (0.11.1).

Google's deprecations page says requests to gemini-2.5-pro "automatically route to the replacement model,
gemini-3.8-flash", and 0.11.0 priced it that way from 2026-12-01. A live call on 2026-12-13T20:27Z
(free-tier key, google-adk 2.16.1) got instead: "404 NOT_FOUND ... models/gemini-2.5-pro is no longer
available to new users. Please update your code to use models/gemini-3.8-flash". Decision (GG, 2026-12-14):
price what served. A response that reports model_version gemini-2.5-pro was served by gemini-2.5-pro, so it is
priced at that model's last published rate (Google's pricing page no longer lists it); a response a route
served reports gemini-3.8-flash and is priced by that entry. gemini-2.5-flash keeps its route: the same day's
live call reported model_version gemini-3.5-flash-lite.

Every date below is passed in or monkeypatched, never read from the clock.
"""

from __future__ import annotations

from datetime import date

import pytest
from google.adk.models.llm_response import LlmResponse
from google.genai import types as genai_types
from scripts.check_price_table_vs_vendor import audit, audit_deprecations

from adk_tracegauge import _pricing
from adk_tracegauge._plugin import TraceGaugeUsagePlugin
from adk_tracegauge._pricing import is_retired, is_routed, load_gemini_prices, resolve_model
from adk_tracegauge._store import UsageStore
from adk_tracegauge.snapshot import build_snapshot

_PRO = "gemini-2.5-pro"
_TIER = "gemini-2.5-pro-long-context"
_LAST_LISTED_RATES = (1.25, 10.00)  # input, output per Mtok; Google's page, last listed 2026-11-28
_DAYS = (date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 14), date(2027, 1, 1))


@pytest.fixture
def frozen(monkeypatch: pytest.MonkeyPatch):
    """Freezes both clocks _pricing reads: ``date.today()`` (promotions, staleness) and ``_today()``
    (routed_from, retired_on)."""

    def _freeze(day: date) -> None:
        class _FrozenDate(date):
            @classmethod
            def today(cls) -> date:  # type: ignore[override]
                return day

        monkeypatch.setattr(_pricing, "date", _FrozenDate)
        monkeypatch.setattr(_pricing, "_today", lambda: day)

    return _freeze


# --- the table ----------------------------------------------------------------------------------


def test_the_entry_is_retired_on_the_shutdown_date_and_carries_no_route():
    entry = load_gemini_prices()["models"][_PRO]
    assert "routed_to" not in entry and "routed_from" not in entry
    assert entry["retired_on"] == entry["deprecation"]["shutdown_on"] == "2026-12-01"
    assert entry["vendor_page_last_listed"] == "2026-11-28"
    assert (entry["input_usd_per_mtok"], entry["output_usd_per_mtok"]) == _LAST_LISTED_RATES
    assert entry["cached_input_usd_per_mtok"] == 0.125
    assert is_retired(entry, date(2026, 11, 30)) is False
    assert is_retired(entry, date(2026, 12, 1)) is True
    assert is_routed(entry, date(2027, 1, 1)) is False


def test_the_404_evidence_is_recorded_in_the_table_notes():
    entry = load_gemini_prices()["models"][_PRO]
    for words in (
        "404 NOT_FOUND",
        "no longer available to new users",
        "2026-12-13T20:27Z",
        "alias_probe_2026-12-14_gemini-2.5.json",
    ):
        assert words in entry["note"], words
    assert "404" in entry["deprecation"]["note"]


# --- path 1: a response that reports gemini-2.5-pro ---------------------------------------------


@pytest.mark.parametrize("day", _DAYS)
def test_gemini_2_5_pro_prices_at_its_last_published_rate_on_every_day(frozen, day):
    frozen(day)
    resolved = resolve_model(_PRO)
    assert resolved is not None and resolved.model_key == _PRO
    assert (resolved.input_usd_per_mtok, resolved.output_usd_per_mtok) == _LAST_LISTED_RATES
    # exempt from staleness from the retirement day, since the rate can no longer be re-read
    assert resolved.staleness_exempt is (day >= date(2026, 12, 1))


@pytest.mark.parametrize("day", _DAYS)
def test_the_long_context_tier_still_prices_a_prompt_over_200k(frozen, day):
    frozen(day)
    at_threshold = _pricing.resolve_model_for_call(_PRO, 200_000)
    over = _pricing.resolve_model_for_call(_PRO, 200_001)
    assert at_threshold is not None and at_threshold.model_key == _PRO
    assert over is not None and over.model_key == _TIER
    assert (over.input_usd_per_mtok, over.output_usd_per_mtok) == (2.50, 15.00)


def _response(model_version: str, prompt: int, output: int) -> LlmResponse:
    usage = genai_types.GenerateContentResponseUsageMetadata(
        prompt_token_count=prompt,
        candidates_token_count=output,
        total_token_count=prompt + output,
        prompt_tokens_details=[genai_types.ModalityTokenCount(modality="TEXT", token_count=prompt)],
    )
    return LlmResponse(model_version=model_version, usage_metadata=usage)


async def _priced(mocker, response: LlmResponse) -> tuple[str, float]:
    store = UsageStore()
    plugin = TraceGaugeUsagePlugin(store=store)
    ctx = mocker.MagicMock()
    ctx.invocation_id, ctx.session.id, ctx.agent_name = "e-inv-1", "s-1", "root_agent"
    await plugin.after_model_callback(callback_context=ctx, llm_response=response)
    snap = build_snapshot(store)
    assert snap.skipped == []
    (record,) = snap.records
    (model,) = record.models
    return model, record.cost_usd


@pytest.mark.asyncio
async def test_a_call_served_by_gemini_2_5_pro_after_the_shutdown_is_priced_as_gemini_2_5_pro(
    mocker, frozen
):
    frozen(date(2026, 12, 14))
    model, cost = await _priced(mocker, _response(_PRO, 1_000, 100))
    # 1,000 x $1.25/Mtok + 100 x $10.00/Mtok = $0.00125 + $0.00100 (0.11.0 routed it: $0.001125)
    assert model == _PRO
    assert cost == pytest.approx(0.00225)


# --- path 2: a response a route served reports its own model ------------------------------------


@pytest.mark.asyncio
async def test_a_call_served_by_gemini_3_8_flash_is_priced_by_that_entry(mocker, frozen):
    frozen(date(2026, 12, 14))
    model, cost = await _priced(mocker, _response("gemini-3.8-flash", 1_000, 100))
    # promotional rate through 2026-12-31: 1,000 x $0.75/Mtok + 100 x $3.75/Mtok
    assert model == "gemini-3.8-flash"
    assert cost == pytest.approx(0.001125)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model_version", ["gemini-2.5-flash", "gemini-3.5-flash-lite"], ids=["requested", "served"]
)
async def test_gemini_2_5_flash_keeps_its_route(mocker, frozen, model_version):
    """Verified live 2026-12-13: a gemini-2.5-flash request reported model_version gemini-3.5-flash-lite.
    Either string is priced as gemini-3.5-flash-lite."""
    frozen(date(2026, 12, 14))
    served = resolve_model("gemini-3.5-flash-lite")
    assert served is not None
    model, cost = await _priced(mocker, _response(model_version, 1_000, 100))
    assert model == "gemini-3.5-flash-lite"
    assert cost == pytest.approx(
        (1_000 * served.input_usd_per_mtok + 100 * served.output_usd_per_mtok) / 1e6
    )


# --- the weekly vendor check ----------------------------------------------------------------------


def test_the_vendor_check_skips_the_delisted_rate_even_though_a_route_is_still_announced():
    """Google's deprecations page still announces the route (read 2026-12-14). The retired entry must not
    be compared with gemini-3.8-flash's rates on the strength of it."""
    models = load_gemini_prices()["models"]
    prices = {"models": {k: models[k] for k in (_PRO, _TIER)}, "cache_multipliers": {"read": 0.1}}
    rows = audit(
        prices,
        None,
        None,
        "<html><body><p>no gemini-2.5-pro row</p></body></html>",
        today=date(2026, 12, 14),
        google_routes={_PRO: "gemini-3.8-flash"},
    )
    by_key = {r.key: r for r in rows}
    for key in (_PRO, _TIER):
        assert by_key[key].status == "SKIPPED", by_key[key].detail
        assert "retired 2026-12-01, no longer on the vendor's page" in by_key[key].detail[0]
        assert "(last listed 2026-11-28)" in by_key[key].detail[0]
    deprecation_rows = audit_deprecations(
        {"models": {_PRO: models[_PRO]}},
        {},
        {},
        {_PRO: date(2026, 12, 1)},
        today=date(2026, 12, 14),
    )
    assert [r.status for r in deprecation_rows] == ["VERIFIED"]
