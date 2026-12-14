"""tests/test_check_price_table_vs_vendor.py — deterministic tests for
scripts/check_price_table_vs_vendor.py against recorded excerpts of what each vendor's page
returned when fetched live on 2026-09-20. No live network in CI.

The checker's contract, tested below: EVERY table entry ends in exactly one status; only VERIFIED
and an explicit, reasoned SKIPPED are non-failures; anything it cannot check (unmapped entry, no
cached rate to check the multiplier against, page not fetched) is UNVERIFIED and fails the run.
Its previous version verified 18 of 22 entries, silently skipped the long-context tiers, never
compared cached rates, and stayed red for three weeks without anyone acting -- so the tests here
pin the behaviours that failure mode needs: cached/tier/promo mismatches are caught, and nothing
is skipped silently.
"""

from __future__ import annotations

import copy
import html
from dataclasses import replace
from datetime import date
from unittest.mock import patch

import pytest
from scripts import check_price_table_vs_vendor as cv
from scripts.check_price_table_vs_vendor import (
    ANTHROPIC_DEPRECATIONS_URL,
    ANTHROPIC_MD_URL,
    GOOGLE_DEPRECATIONS_URL,
    GOOGLE_HTML_URL,
    OPENAI_DEPRECATIONS_URL,
    OPENAI_MD_URL,
    FetchError,
    Rate,
    audit,
    audit_deprecations,
    main,
    parse_anthropic_deprecations,
    parse_anthropic_markdown,
    parse_google_alias_routes,
    parse_google_deprecations,
    parse_google_html,
    parse_openai_deprecations,
    parse_openai_markdown,
)

_ANTHROPIC_MD = """---
title: Pricing
---

## Model pricing

The following table shows pricing for all Claude models:

| Model | Base input tokens | 5m cache writes | 1h cache writes | Cache hits and refreshes | Output tokens |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Claude Opus 5 | $5 / MTok | $6.25 / MTok | $10 / MTok | $0.50 / MTok | $25 / MTok |
| Claude Fable 5.1 | $10 / MTok | $12.50 / MTok | $20 / MTok | $0.25 / MTok<sup>1</sup> | $50 / MTok |
| Claude Opus 4.1 ([retired, except on Bedrock](https://example.invalid)) | $15 / MTok | $18.75 / MTok | $30 / MTok | $1.50 / MTok | $75 / MTok |

## Next section

| Model | Some Other Column |
| --- | --- |
| Claude Opus 5 | $999 / MTok |
"""

_OPENAI_MD = """# Pricing

### Standard pricing data

| Model | Short context input | Short context cached input | Short context cache writes | Short context output | Long context input | Long context cached input | Long context cache writes | Long context output |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-5.6-terra | $2.00 | $0.20 | $2.50 | $12.00 | $4.00 | $0.40 | $5.00 | $18.00 |
| gpt-5.1 | $1.25 | $0.125 | - | $10.00 | - | - | - | - |
| gpt-5.5-pro (<272K context length) | $30.00 | - | - | $180.00 | $60.00 | - | - | $270.00 |

### Batch pricing data

| Model | Short context input | Short context cached input | Short context cache writes | Short context output | Long context input | Long context cached input | Long context cache writes | Long context output |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-5.6-terra | $1.00 | $0.10 | $1.25 | $6.00 | $2.00 | $0.20 | $2.50 | $9.00 |
"""

# Faithful to the live markup: literal "<=" inside a cell, <br> separators, storage price line.
_GOOGLE_HTML = """
<h2 id="gemini-2.5-pro" data-text="Gemini 2.5 Pro">Gemini 2.5 Pro</h2>
<section><table class="pricing-table"><thead><tr><th></th><th>Free Tier</th><th>Paid Tier, per 1M tokens in USD</th></tr></thead><tbody>
<tr><td>Input price</td><td>Free of charge</td><td>$1.25, prompts <= 200k tokens<br>$2.50, prompts > 200k tokens</td></tr>
<tr><td>Output price (including thinking tokens)</td><td>Free of charge</td><td>$10.00, prompts <= 200k tokens<br>$15.00, prompts > 200k</td></tr>
<tr><td>Context caching price</td><td>Not available</td><td>$0.125, prompts <= 200k tokens<br>$0.25, prompts > 200k<br>$4.50 / 1,000,000 tokens per hour (storage price)</td></tr>
</tbody></table></section>
<h2 id="gemini-2.5-flash-lite" data-text="Gemini 2.5 Flash-Lite">Gemini 2.5 Flash-Lite</h2>
<section><table class="pricing-table"><thead><tr><th></th><th>Free Tier</th><th>Paid Tier, per 1M tokens in USD</th></tr></thead><tbody>
<tr><td>Input price (text, image, video)</td><td>Free of charge</td><td>$0.10 (text / image / video)<br>$0.30 (audio)</td></tr>
<tr><td>Output price (including thinking tokens)</td><td>Free of charge</td><td>$0.40</td></tr>
<tr><td>Context caching price</td><td>Not available</td><td>$0.01 (text / image / video)<br>$0.03 (audio)<br>$1.00 / 1,000,000 tokens per hour (storage price)</td></tr>
</tbody></table></section>
<h2 id="gemini-3.6-flash" data-text="Gemini 3.6 Flash">Gemini 3.6 Flash</h2>
<section><table class="pricing-table"><thead><tr><th></th><th>Free Tier</th><th>Paid Tier, per 1M tokens in USD</th></tr></thead><tbody>
<tr><td>Input price</td><td>Free of charge</td><td>$0.75 through December 31, 2026.<br>$1.50 starting January 1, 2027.</td></tr>
<tr><td>Output price (including thinking tokens)</td><td>Free of charge</td><td>$3.75 through December 31, 2026.<br>$7.50 starting January 1, 2027.</td></tr>
<tr><td>Context caching price</td><td>Free of charge</td><td>$0.075 through December 31, 2026.<br>$0.15 starting January 1, 2027.<br>$0.50 / 1,000,000 tokens per hour (storage price) through December 31, 2026.<br>$1.00 / 1,000,000 tokens per hour (storage price) starting January 1, 2027.</td></tr>
</tbody></table></section>
<h2 id="gemini-no-cache" data-text="No cache">No cache model</h2>
<section><table class="pricing-table"><thead><tr><th></th><th>Free Tier</th><th>Paid Tier</th></tr></thead><tbody>
<tr><td>Input price</td><td>-</td><td>$1.00</td></tr>
<tr><td>Output price</td><td>-</td><td>$2.00</td></tr>
<tr><td>Context caching price</td><td>-</td><td>Not available</td></tr>
</tbody></table></section>
"""

_PRICES = {
    "cache_multipliers": {"read": 0.1},
    "models": {
        "claude-opus-5": {"input_usd_per_mtok": 5.0, "output_usd_per_mtok": 25.0},
        "gpt-5.6-terra": {"input_usd_per_mtok": 2.0, "output_usd_per_mtok": 12.0},
        "gpt-5.1": {"input_usd_per_mtok": 1.25, "output_usd_per_mtok": 10.0},
        "gemini-2.5-pro": {"input_usd_per_mtok": 1.25, "output_usd_per_mtok": 10.0},
        "gemini-2.5-pro-long-context": {"input_usd_per_mtok": 2.5, "output_usd_per_mtok": 15.0},
        "gemini-2.5-flash-lite": {
            "input_usd_per_mtok": 0.10,
            "output_usd_per_mtok": 0.40,
            "audio_input_usd_per_mtok": 0.30,
            "audio_cached_input_usd_per_mtok": 0.03,
        },
        "gemini-3.6-flash": {
            "input_usd_per_mtok": 0.75,
            "output_usd_per_mtok": 3.75,
            "promo_until": "2026-12-31",
            "standard_rate": {"input_usd_per_mtok": 1.5, "output_usd_per_mtok": 7.5},
        },
        "gemini-2.0-flash": {
            "input_usd_per_mtok": 0.1,
            "output_usd_per_mtok": 0.4,
            "retired": True,
            "retired_on": "2026-06-01",
        },
        "__local_zero_cost__": {"input_usd_per_mtok": 0.0, "output_usd_per_mtok": 0.0},
    },
}


_OPENAI_DEP_MD = """# Deprecations

### 2026-10-01: Example

| Shutdown date | Model / system | Recommended replacement |
| ------------- | -------------- | ----------------------- |
| Apr 1, 2027   | `gpt-6-sol`    | `gpt-7`                 |
| October 23, 2026 | `o1-2024-12-17` \\| `o1` | `gpt-5.6-sol`        |
"""

_ANTHROPIC_DEP_MD = """## Deprecation history

| Retirement date | Deprecated model | Replacement |
| --- | --- | --- |
| August 5, 2026 | `claude-opus-4-1-20250805` | `claude-opus-4-8` |
"""

_GOOGLE_DEP_HTML = """<table><tr><th>Model</th><th>Release date</th><th>Shutdown date</th><th>Recommended replacement</th></tr>
<tr><td>gemini-2.5-pro</td><td>June 17, 2025</td><td>No shutdown date announced</td><td></td></tr>
<tr><td>gemini-3.1-flash-lite</td><td>May 7, 2026</td><td>May 7, 2027</td><td>gemini-3.5-flash-lite</td></tr></table>"""


def _vendor():
    return (
        parse_anthropic_markdown(_ANTHROPIC_MD),
        parse_openai_markdown(_OPENAI_MD),
        _GOOGLE_HTML,
    )


def _audit(prices=None):
    an, op, g = _vendor()
    return {r.key: r for r in audit(prices or _PRICES, an, op, g)}


def _mutated(mutate):
    p = copy.deepcopy(_PRICES)
    mutate(p)
    return _audit(p)


# --- parsers ---------------------------------------------------------------------------------


def test_anthropic_parses_input_cached_and_output():
    table = parse_anthropic_markdown(_ANTHROPIC_MD)
    assert table["Claude Opus 5"] == Rate(5.0, 25.0, 0.50)


def test_anthropic_cache_hit_footnote_markup_does_not_break_the_cached_rate():
    # "$0.25 / MTok<sup>1</sup>" -- a real cell on the live page (Claude Fable 5.1, 0.025x input).
    assert parse_anthropic_markdown(_ANTHROPIC_MD)["Claude Fable 5.1"] == Rate(10.0, 50.0, 0.25)


def test_anthropic_strips_markdown_link_from_retired_model_name():
    assert "Claude Opus 4.1" in parse_anthropic_markdown(_ANTHROPIC_MD)


def test_anthropic_locates_columns_by_header_text_not_position():
    md = (
        "## Model pricing\n\n"
        "| Model | Output tokens | Cache hits and refreshes | Base input tokens |\n"
        "| --- | --- | --- | --- |\n"
        "| Claude Opus 5 | $25 / MTok | $0.50 / MTok | $5 / MTok |\n"
    )
    assert parse_anthropic_markdown(md)["Claude Opus 5"] == Rate(5.0, 25.0, 0.50)


def test_anthropic_does_not_read_past_the_model_pricing_section():
    assert parse_anthropic_markdown(_ANTHROPIC_MD)["Claude Opus 5"].input == 5.0


def test_anthropic_missing_table_returns_empty_not_raise():
    assert parse_anthropic_markdown("# unrelated page") == {}


def test_openai_parses_standard_short_context_only():
    table = parse_openai_markdown(_OPENAI_MD)
    assert table["gpt-5.6-terra"] == Rate(2.0, 12.0, 0.20)  # NOT the Batch tier's $1/$6


def test_openai_dash_cached_cell_is_none_not_zero():
    assert parse_openai_markdown(_OPENAI_MD)["gpt-5.5-pro (<272K context length)"].cached is None


def test_openai_gpt_5_1_cached_rate():
    assert parse_openai_markdown(_OPENAI_MD)["gpt-5.1"] == Rate(1.25, 10.0, 0.125)


def test_openai_missing_table_returns_empty_not_raise():
    assert parse_openai_markdown("# nothing here") == {}


def test_google_parses_standard_rates_ignoring_audio():
    model = parse_google_html(_GOOGLE_HTML, "gemini-2.5-flash-lite")
    assert model is not None
    assert model.standard == Rate(0.10, 0.40, 0.01)
    assert model.long_context is None and model.promo_until is None
    assert model.storage_usd_per_mtok_hour == 1.00


def test_google_parses_the_long_context_tier_despite_a_literal_less_than_in_the_cell():
    model = parse_google_html(_GOOGLE_HTML, "gemini-2.5-pro")
    assert model is not None
    assert model.standard == Rate(1.25, 10.0, 0.125)
    assert model.long_context == Rate(2.5, 15.0, 0.25)
    assert model.storage_usd_per_mtok_hour == 4.50


def test_google_parses_a_promo_window_and_the_post_promo_rate():
    model = parse_google_html(_GOOGLE_HTML, "gemini-3.6-flash")
    assert model is not None
    assert model.standard == Rate(0.75, 3.75, 0.075)
    assert model.promo_until == date(2026, 12, 31)
    assert model.after_promo == Rate(1.5, 7.5, 0.15)


def test_google_cached_not_available_is_none():
    model = parse_google_html(_GOOGLE_HTML, "gemini-no-cache")
    assert model is not None and model.standard.cached is None


def test_google_missing_slug_returns_none_not_raise():
    assert parse_google_html(_GOOGLE_HTML, "gemini-does-not-exist") is None


def test_google_slug_present_but_no_pricing_table_returns_none():
    assert parse_google_html('<h2 id="gemini-x">x</h2><p>no table</p>', "gemini-x") is None


# --- audit(): every entry gets exactly one status --------------------------------------------


def test_every_entry_gets_exactly_one_row():
    rows = _audit()
    assert set(rows) == set(_PRICES["models"])


def test_clean_table_verifies_every_checkable_entry_and_skips_only_with_a_reason():
    rows = _audit()
    statuses = {k: r.status for k, r in rows.items()}
    assert (
        statuses["gemini-2.0-flash"] == "SKIPPED"
        and "retired" in rows["gemini-2.0-flash"].detail[0]
    )
    assert statuses["__local_zero_cost__"] == "SKIPPED" and rows["__local_zero_cost__"].detail
    assert all(s == "VERIFIED" for k, s in statuses.items() if s != "SKIPPED"), statuses


def test_input_mismatch_is_caught():
    rows = _mutated(lambda p: p["models"]["gpt-5.6-terra"].update(input_usd_per_mtok=2.5))
    assert rows["gpt-5.6-terra"].status == "MISMATCH"
    assert "input: ours $2.5 vs vendor $2" in rows["gpt-5.6-terra"].detail[0]


def test_output_mismatch_is_caught_with_both_numbers():
    rows = _mutated(lambda p: p["models"]["claude-opus-5"].update(output_usd_per_mtok=30.0))
    assert rows["claude-opus-5"].status == "MISMATCH"
    assert "ours $30 vs vendor $25" in rows["claude-opus-5"].detail[0]


def test_cached_ratio_mismatch_is_caught_via_the_global_multiplier():
    rows = _mutated(lambda p: p["cache_multipliers"].update(read=0.25))
    assert rows["claude-opus-5"].status == "MISMATCH"
    assert "table assumes 0.25x" in rows["claude-opus-5"].detail[0]


def test_a_model_with_a_different_real_cache_ratio_is_flagged():
    # Claude Fable 5.1's live cache-hit rate is 0.025x input -- a table entry for it under the
    # global 0.1x multiplier would overprice cache hits 4x, and this is exactly how that shows up.
    p = copy.deepcopy(_PRICES)
    p["models"]["claude-fable-5.1"] = {"input_usd_per_mtok": 10.0, "output_usd_per_mtok": 50.0}
    with patch.dict(
        "scripts.check_price_table_vs_vendor.ANTHROPIC_MODEL_NAMES",
        {"claude-fable-5.1": "Claude Fable 5.1"},
    ):
        rows = _audit(p)
    assert rows["claude-fable-5.1"].status == "MISMATCH"
    assert "0.025x" in rows["claude-fable-5.1"].detail[0]


def test_long_context_tier_is_checked_not_silently_skipped():
    rows = _mutated(
        lambda p: p["models"]["gemini-2.5-pro-long-context"].update(output_usd_per_mtok=16.0)
    )
    assert rows["gemini-2.5-pro-long-context"].status == "MISMATCH"


def test_promo_until_mismatch_is_caught():
    rows = _mutated(lambda p: p["models"]["gemini-3.6-flash"].update(promo_until="2026-11-30"))
    assert rows["gemini-3.6-flash"].status == "MISMATCH"
    assert "promo_until" in rows["gemini-3.6-flash"].detail[0]


def test_post_promo_standard_rate_mismatch_is_caught():
    rows = _mutated(
        lambda p: p["models"]["gemini-3.6-flash"]["standard_rate"].update(input_usd_per_mtok=1.6)
    )
    assert rows["gemini-3.6-flash"].status == "MISMATCH"
    assert "standard_rate" in rows["gemini-3.6-flash"].detail[0]


def test_google_parses_the_date_the_post_promo_rate_starts():
    model = parse_google_html(_GOOGLE_HTML, "gemini-3.6-flash")
    assert model is not None
    assert model.after_promo_from == date(2027, 1, 1)


def test_successor_effective_from_mismatch_is_caught():
    # check_price_freshness.py waives the promo-expiry refusal on this date, so it must be the
    # vendor's "starting <date>", not just any date in the table.
    rows = _mutated(
        lambda p: p["models"]["gemini-3.6-flash"]["standard_rate"].update(
            effective_from="2027-01-02"
        )
    )
    assert rows["gemini-3.6-flash"].status == "MISMATCH"
    assert "effective_from: ours 2027-01-02 vs vendor 2027-01-01" in " ".join(
        rows["gemini-3.6-flash"].detail
    )


def test_a_promo_the_vendor_lists_but_the_entry_lacks_is_a_mismatch():
    def drop_promo(p):
        e = p["models"]["gemini-3.6-flash"]
        del e["promo_until"], e["standard_rate"]

    assert _mutated(drop_promo)["gemini-3.6-flash"].status == "MISMATCH"


def test_a_one_percent_price_drift_is_caught():
    rows = _mutated(lambda p: p["models"]["claude-opus-5"].update(input_usd_per_mtok=5.05))
    assert rows["claude-opus-5"].status == "MISMATCH"


def test_unmapped_entry_is_refused_not_skipped():
    rows = _mutated(
        lambda p: p["models"].update(
            {"gemini-9.9-new": {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0}}
        )
    )
    assert rows["gemini-9.9-new"].status == "UNVERIFIED"
    assert "no vendor mapping" in rows["gemini-9.9-new"].detail[0]


def test_entry_missing_from_the_vendor_page_is_unverified():
    rows = _mutated(
        lambda p: p["models"].update(
            {"gpt-9": {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0}}
        )
    )
    assert rows["gpt-9"].status == "UNVERIFIED"


def test_vendor_with_no_published_cached_rate_leaves_the_multiplier_unverified():
    with patch.dict(
        "scripts.check_price_table_vs_vendor.GOOGLE_MODEL_SLUGS",
        {"gemini-no-cache": "gemini-no-cache"},
    ):
        rows = _mutated(
            lambda p: p["models"].update(
                {"gemini-no-cache": {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0}}
            )
        )
    assert rows["gemini-no-cache"].status == "UNVERIFIED"
    assert "cached rate" in rows["gemini-no-cache"].detail[0]


def test_an_unfetched_vendor_page_makes_its_entries_unverified_not_ok():
    an, op, g = _vendor()
    rows = {r.key: r for r in audit(_PRICES, an, None, g)}
    assert (
        rows["gpt-5.6-terra"].status == "UNVERIFIED"
        and "not fetched" in rows["gpt-5.6-terra"].detail[0]
    )


def test_explicit_cache_storage_is_reported_as_not_priced():
    rows = _audit()
    assert any("storage" in d and "NOT priced" in d for d in rows["gemini-2.5-pro"].detail)


# --- main(): exit codes ----------------------------------------------------------------------


def _fake_fetch(url):
    # Exact URL constants, not substring matching (CodeQL py/incomplete-url-substring-sanitization).
    return {
        ANTHROPIC_MD_URL: _ANTHROPIC_MD,
        OPENAI_MD_URL: _OPENAI_MD,
        GOOGLE_HTML_URL: _GOOGLE_HTML,
        OPENAI_DEPRECATIONS_URL: _OPENAI_DEP_MD,
        ANTHROPIC_DEPRECATIONS_URL: _ANTHROPIC_DEP_MD,
        GOOGLE_DEPRECATIONS_URL: _GOOGLE_DEP_HTML,
    }[url]


def test_fetch_raises_fetch_error_not_a_silent_default():
    from scripts.check_price_table_vs_vendor import _fetch

    with pytest.raises(FetchError):
        _fetch("https://example.invalid/pricing")


def test_main_returns_nonzero_when_all_vendor_fetches_fail():
    with patch("scripts.check_price_table_vs_vendor._fetch", side_effect=FetchError("outage")):
        assert main() == 1


def test_main_returns_zero_on_a_clean_table_and_prints_a_row_per_entry(capsys):
    with (
        patch("scripts.check_price_table_vs_vendor._fetch", side_effect=_fake_fetch),
        patch("scripts.check_price_table_vs_vendor.load_gemini_prices", return_value=_PRICES),
    ):
        assert main() == 0
    out = capsys.readouterr().out
    for key in _PRICES["models"]:
        assert key in out
    assert "OK: 9 entries audited (2 SKIPPED, 7 VERIFIED)" in out


def test_main_returns_nonzero_on_a_real_mismatch():
    prices = copy.deepcopy(_PRICES)
    prices["models"]["claude-opus-5"]["output_usd_per_mtok"] = 999.0
    with (
        patch("scripts.check_price_table_vs_vendor._fetch", side_effect=_fake_fetch),
        patch("scripts.check_price_table_vs_vendor.load_gemini_prices", return_value=prices),
    ):
        assert main() == 1


def test_main_returns_nonzero_when_an_entry_cannot_be_verified():
    prices = copy.deepcopy(_PRICES)
    prices["models"]["gemini-9.9-new"] = {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0}
    with (
        patch("scripts.check_price_table_vs_vendor._fetch", side_effect=_fake_fetch),
        patch("scripts.check_price_table_vs_vendor.load_gemini_prices", return_value=prices),
    ):
        assert main() == 1


# --- image / video input must stay at the text rate, or the check says so ---------------------


@pytest.mark.parametrize(
    ("cell", "split"),
    [
        (
            "$0.30 (text / image / video) $1.00 (audio)",
            False,
        ),  # gemini-2.5-flash: only audio differs
        ("$0.10 (text / image / video) $0.30 (audio)", False),
        ("$0.30 (text / image / video / audio)", False),  # gemini-3.5-flash-lite
        ("$1.50", False),  # a single price, no modality labels
        ("$1.25, prompts <= 200k tokens $2.50, prompts > 200k tokens", False),
        ("$0.30 (text) $0.60 (image) $1.00 (audio)", True),  # image priced apart from text
        ("$0.30 (text / video) $0.45 (image)", True),
        ("$0.30 (text / image) $0.90 (video)", True),
        ("$0.30 (text) $2.00 (video)", True),
    ],
)
def test_image_video_split_detection(cell: str, split: bool):
    from scripts.check_price_table_vs_vendor import _image_video_split

    assert _image_video_split(cell) is split


def test_a_page_that_prices_image_input_apart_from_text_is_a_mismatch():
    html = _GOOGLE_HTML.replace(
        "$0.10 (text / image / video)<br>$0.30 (audio)</td></tr>\n<tr><td>Output price (including thinking tokens)</td><td>Free of charge</td><td>$0.40",
        "$0.10 (text)<br>$0.25 (image)<br>$0.30 (audio)</td></tr>\n<tr><td>Output price (including thinking tokens)</td><td>Free of charge</td><td>$0.40",
    )
    assert html != _GOOGLE_HTML
    an, op, _ = _vendor()
    rows = {r.key: r for r in audit(_PRICES, an, op, html)}
    row = rows["gemini-2.5-flash-lite"]
    assert row.status == "MISMATCH"
    assert "image or video input apart from text" in row.detail[0]


def test_the_recorded_pages_still_verify_with_the_split_guard_in_place():
    rows = _audit()
    assert rows["gemini-2.5-flash-lite"].status == "VERIFIED"
    assert rows["gemini-2.5-pro"].status == "VERIFIED"


# --- 0.10.0: per-entry cached rate, audio, grounding, deprecations ---------------------------


def test_the_entrys_own_cached_rate_must_equal_the_vendors():
    ok = _mutated(lambda p: p["models"]["gpt-5.1"].update(cached_input_usd_per_mtok=0.125))
    assert ok["gpt-5.1"].status == "VERIFIED"
    bad = _mutated(lambda p: p["models"]["gpt-5.1"].update(cached_input_usd_per_mtok=0.25))
    assert bad["gpt-5.1"].status == "MISMATCH"
    assert any("cached: ours $0.25 vs vendor $0.125" in d for d in bad["gpt-5.1"].detail)


def test_a_per_entry_cached_rate_off_the_global_multiplier_is_checked_against_the_page():
    # gpt-4o-style 0.5x entry: the page says 0.125 (0.1x) for gpt-5.1, so 0.625 is a mismatch even
    # though it is a "valid" ratio for some other model.
    bad = _mutated(lambda p: p["models"]["gpt-5.1"].update(cached_input_usd_per_mtok=0.625))
    assert bad["gpt-5.1"].status == "MISMATCH"


def test_google_audio_rates_are_parsed_and_an_all_modality_cell_is_the_audio_rate():
    model = parse_google_html(_GOOGLE_HTML, "gemini-2.5-flash-lite")
    assert model is not None and (model.audio_input, model.audio_cached) == (0.30, 0.03)
    pro = parse_google_html(_GOOGLE_HTML, "gemini-2.5-pro")
    assert pro is not None and pro.audio_input is None
    # gemini-3.5-flash-lite's shape (read 2026-12-14): one input rate naming audio among the
    # modalities, and one unlabelled caching rate. Both are the audio rates (changed 2026-12-14; until
    # then a flat cell was read as "no audio rate" and audio stayed flagged for this model).
    flat_html = _GOOGLE_HTML.replace(
        "$0.10 (text / image / video)<br>$0.30 (audio)", "$0.10 (text / image / video / audio)"
    ).replace("$0.01 (text / image / video)<br>$0.03 (audio)<br>", "$0.01<br>")
    flat = parse_google_html(flat_html, "gemini-2.5-flash-lite")
    assert flat is not None and (flat.audio_input, flat.audio_cached) == (0.10, 0.01)
    assert flat.standard.input == 0.10 and flat.standard.cached == 0.01


def test_a_flat_input_rate_without_audio_or_a_labelled_cache_cell_gives_no_audio_cached_rate():
    # "(text / image / video)" names no audio: no audio rate at all.
    no_audio = _GOOGLE_HTML.replace(
        "$0.10 (text / image / video)<br>$0.30 (audio)", "$0.10 (text / image / video)"
    )
    no_audio = no_audio.replace("$0.01 (text / image / video)<br>$0.03 (audio)<br>", "$0.01<br>")
    model = parse_google_html(no_audio, "gemini-2.5-flash-lite")
    assert model is not None and (model.audio_input, model.audio_cached) == (None, None)
    # flat input including audio, but a caching cell split by modality without an audio group: the
    # cached audio rate is not guessed from the text group.
    split_cache = _GOOGLE_HTML.replace(
        "$0.10 (text / image / video)<br>$0.30 (audio)", "$0.10 (text / image / video / audio)"
    ).replace(
        "$0.01 (text / image / video)<br>$0.03 (audio)<br>", "$0.01 (text / image / video)<br>"
    )
    model = parse_google_html(split_cache, "gemini-2.5-flash-lite")
    assert model is not None and (model.audio_input, model.audio_cached) == (0.10, None)


def test_a_promotional_all_modality_cell_is_not_read_as_an_audio_rate():
    # gemini-3.6/3.8-flash's cells on 2026-12-14 carry the modality label inside a promotion; the schema
    # has no audio field for a promotion's successor, so the audit does not demand one.
    assert (
        cv._flat_audio_rate(
            "$0.75 (text / image / video / audio) through December 31, 2026. "
            "$1.50 (text / image / video / audio) starting January 1, 2027."
        )
        is None
    )
    assert cv._flat_audio_rate("$0.30 (text / image / video / audio)") == 0.30
    assert cv._flat_audio_rate("$0.30 (text / image / video)") is None
    assert cv._flat_audio_rate("$0.30 (text / audiobook)") is None


def test_an_audio_rate_the_page_publishes_but_the_entry_lacks_is_a_mismatch():
    def drop(p):
        del p["models"]["gemini-2.5-flash-lite"]["audio_input_usd_per_mtok"]

    row = _mutated(drop)["gemini-2.5-flash-lite"]
    assert row.status == "MISMATCH" and "audio input" in row.detail[0]


def test_a_wrong_audio_rate_is_a_mismatch():
    row = _mutated(
        lambda p: p["models"]["gemini-2.5-flash-lite"].update(audio_input_usd_per_mtok=0.10)
    )["gemini-2.5-flash-lite"]
    assert row.status == "MISMATCH"


_GROUNDING_ROW = (
    "<tr><td>Grounding with Google Search</td><td>1,500 RPD (free)</td>"
    "<td>1,500 RPD (free), then $35 / 1,000 grounded prompts</td></tr>"
)


def _with_grounding(html: str, row: str = _GROUNDING_ROW) -> str:
    marker = "<tr><td>Context caching price</td><td>Not available</td><td>$0.125"
    return html.replace(marker, row + marker, 1)


def test_the_grounding_row_is_parsed_unit_rate_and_allowance():
    model = parse_google_html(_with_grounding(_GOOGLE_HTML), "gemini-2.5-pro")
    assert model is not None and model.grounding == ("per_grounded_prompt", 35.0, "1,500")
    per_query = _GROUNDING_ROW.replace(
        "then $35 / 1,000 grounded prompts", "then $14 per 1,000 requests."
    ).replace("1,500 RPD (free)", "5,000 free search requests per month")
    model = parse_google_html(_with_grounding(_GOOGLE_HTML, per_query), "gemini-2.5-pro")
    assert model is not None and model.grounding == ("per_search_query", 14.0, "5,000")


_GROUNDING_OURS = {
    "unit": "per_grounded_prompt",
    "usd_per_1k": 35.0,
    "free_allowance": "1,500 RPD free, then $35 / 1,000 grounded prompts",
}


def test_grounding_verifies_mismatches_and_must_be_carried():
    html = _with_grounding(_GOOGLE_HTML)
    an, op, _ = _vendor()

    def run(mutate):
        prices = copy.deepcopy(_PRICES)
        mutate(prices)
        return {r.key: r for r in audit(prices, an, op, html)}["gemini-2.5-pro"]

    ok = run(
        lambda p: p["models"]["gemini-2.5-pro"].update(grounding={"google_search": _GROUNDING_OURS})
    )
    assert ok.status == "VERIFIED"
    wrong_rate = run(
        lambda p: p["models"]["gemini-2.5-pro"].update(
            grounding={"google_search": {**_GROUNDING_OURS, "usd_per_1k": 25.0}}
        )
    )
    assert wrong_rate.status == "MISMATCH"
    wrong_unit = run(
        lambda p: p["models"]["gemini-2.5-pro"].update(
            grounding={"google_search": {**_GROUNDING_OURS, "unit": "per_search_query"}}
        )
    )
    assert wrong_unit.status == "MISMATCH"
    missing = run(lambda p: None)  # the page lists a fee the entry does not carry
    assert missing.status == "MISMATCH" and "no grounding block" in missing.detail[0]


def test_a_grounding_block_the_page_no_longer_has_is_a_mismatch():
    row = _mutated(
        lambda p: p["models"]["gemini-2.5-pro"].update(grounding={"google_search": _GROUNDING_OURS})
    )["gemini-2.5-pro"]
    assert row.status == "MISMATCH"


def test_o_series_keys_are_mapped_to_openai_not_refused_as_unmapped():
    openai_md = _OPENAI_MD.replace(
        "| gpt-5.1 | $1.25 | $0.125 | - | $10.00 | - | - | - | - |",
        "| gpt-5.1 | $1.25 | $0.125 | - | $10.00 | - | - | - | - |\n"
        "| o3 | $2.00 | $0.50 | - | $8.00 | - | - | - | - |",
        1,
    )
    prices = copy.deepcopy(_PRICES)
    prices["models"]["o3"] = {
        "input_usd_per_mtok": 2.0,
        "output_usd_per_mtok": 8.0,
        "cached_input_usd_per_mtok": 0.5,
    }
    an, _, g = _vendor()
    rows = {r.key: r for r in audit(prices, an, parse_openai_markdown(openai_md), g)}
    assert rows["o3"].status == "VERIFIED"


def test_deprecation_parsers_read_exact_names_and_the_shutdown_column_only():
    openai = parse_openai_deprecations(_OPENAI_DEP_MD)
    assert openai["gpt-6-sol"] == date(2027, 4, 1)
    assert openai["o1"] == date(2026, 10, 23) and openai["o1-2024-12-17"] == date(2026, 10, 23)
    assert parse_anthropic_deprecations(_ANTHROPIC_DEP_MD) == {
        "claude-opus-4-1-20250805": date(2026, 8, 5)
    }
    google = parse_google_deprecations(_GOOGLE_DEP_HTML)
    assert google == {"gemini-2.5-pro": None, "gemini-3.1-flash-lite": date(2027, 5, 7)}


def test_openai_deprecations_parse_bold_dates():
    # The live page bolded its dates in Nov 2026 (`**Dec 11, 2026**`); unparsed, every row was
    # dropped and 11 deprecation rows went UNVERIFIED on the 11-16 and 11-23 weekly refreshes.
    md = (
        "| Shutdown date    | Affected model         | Status     | Recommended replacement |\n"
        "| ---------------- | ---------------------- | ---------- | ----------------------- |\n"
        "| **Dec 11, 2026** | `gpt-5`, `gpt-5-2025-08-07` | Deprecated | `gpt-6.1-sol` |\n"
        "| __Apr 1, 2027__  | `gpt-5.1`              | Deprecated | `gpt-6-sol`             |\n"
    )
    assert parse_openai_deprecations(md) == {
        "gpt-5": date(2026, 12, 11),
        "gpt-5-2025-08-07": date(2026, 12, 11),
        "gpt-5.1": date(2027, 4, 1),
    }


def _dep_audit(prices, today=date(2026, 10, 7)):
    return {
        r.key: r
        for r in audit_deprecations(
            prices,
            parse_openai_deprecations(_OPENAI_DEP_MD),
            parse_anthropic_deprecations(_ANTHROPIC_DEP_MD),
            parse_google_deprecations(_GOOGLE_DEP_HTML),
            today=today,
        )
    }


def test_a_vendor_listed_shutdown_the_entry_does_not_carry_is_a_mismatch():
    prices = copy.deepcopy(_PRICES)
    prices["models"]["o1"] = {"input_usd_per_mtok": 15.0, "output_usd_per_mtok": 60.0}
    rows = _dep_audit(prices)
    assert rows["o1 (deprecation)"].status == "MISMATCH"
    prices["models"]["o1"]["deprecation"] = {"shutdown_on": "2026-10-23"}
    assert _dep_audit(prices)["o1 (deprecation)"].status == "VERIFIED"


def test_a_passed_shutdown_on_a_non_retired_entry_is_a_mismatch_until_marked_retired():
    prices = copy.deepcopy(_PRICES)
    prices["models"]["o1"] = {
        "input_usd_per_mtok": 15.0,
        "output_usd_per_mtok": 60.0,
        "deprecation": {"shutdown_on": "2026-10-23"},
    }
    rows = _dep_audit(prices, today=date(2026, 10, 24))
    assert rows["o1 (deprecation)"].status == "MISMATCH"
    assert "has passed" in rows["o1 (deprecation)"].detail[-1]
    prices["models"]["o1"]["retired"] = True
    assert "o1 (deprecation)" not in _dep_audit(prices, today=date(2026, 10, 24))


def test_a_recorded_deprecation_the_page_no_longer_lists_is_a_mismatch():
    prices = copy.deepcopy(_PRICES)
    prices["models"]["gemini-2.5-pro"]["deprecation"] = {"shutdown_on": "2027-01-01"}
    # the page lists gemini-2.5-pro with "No shutdown date announced"
    assert _dep_audit(prices)["gemini-2.5-pro (deprecation)"].status == "MISMATCH"


def test_an_unfetched_deprecation_page_is_unverified_for_entries_of_that_vendor():
    rows = audit_deprecations(_PRICES, None, {}, {}, today=date(2026, 10, 7))
    assert {r.status for r in rows} == {"UNVERIFIED"}


# --- endpoints Google routes to a successor and no longer prices itself (2026-10-19) -----------

# Faithful to the live deprecations markup for gemini-3.5-flash / gemini-3.7-flash.
_GOOGLE_DEP_ALIAS_HTML = """<table><tr><th>Model</th><th>Release date</th><th>Shutdown date</th><th>Recommended replacement</th></tr>
<tr><td>gemini-3.7-flash</td><td>August 13, 2026</td><td>N/A</td><td>gemini-3.6-flash (not available to select in Google AI Studio; the endpoint is not shutting down and automatically routes API requests to gemini-3.6-flash )</td></tr>
<tr><td>gemini-2.5-pro</td><td>June 17, 2025</td><td>No shutdown date announced</td><td></td></tr>
<tr><td>gemini-3.1-flash-lite</td><td>May 7, 2026</td><td>May 7, 2027</td><td>gemini-3.5-flash-lite</td></tr></table>"""


def _alias_prices(**overrides):
    p = copy.deepcopy(_PRICES)
    p["models"]["gemini-3.7-flash"] = {**p["models"]["gemini-3.6-flash"], **overrides}
    return p


def _alias_audit(prices, routes):
    an, op, g = _vendor()
    return {r.key: r for r in audit(prices, an, op, g, google_routes=routes)}


def test_alias_routes_are_read_from_the_replacement_cell_only_when_it_says_so():
    routes = parse_google_alias_routes(_GOOGLE_DEP_ALIAS_HTML)
    assert routes == {"gemini-3.7-flash": "gemini-3.6-flash"}  # a plain replacement is not a route


def test_a_priceless_alias_equal_to_its_routed_model_verifies_and_says_why():
    rows = _alias_audit(_alias_prices(), parse_google_alias_routes(_GOOGLE_DEP_ALIAS_HTML))
    row = rows["gemini-3.7-flash"]
    assert row.status == "VERIFIED"
    assert any("routes API requests to 'gemini-3.6-flash'" in d for d in row.detail)


def test_a_priceless_alias_that_differs_from_its_routed_model_is_unverified_not_mismatch():
    rows = _alias_audit(
        _alias_prices(
            input_usd_per_mtok=1.5, output_usd_per_mtok=9.0, promo_until=None, standard_rate=None
        ),
        parse_google_alias_routes(_GOOGLE_DEP_ALIAS_HTML),
    )
    row = rows["gemini-3.7-flash"]
    # The billed rate of the alias is not published, so this is "cannot verify", not "the entry is wrong";
    # it still fails the check, and both differences are listed.
    assert row.status == "UNVERIFIED"
    assert "not published" in row.detail[0]
    assert any("input: ours $1.5 vs vendor $0.75" in d for d in row.detail)
    assert any("output: ours $9 vs vendor $3.75" in d for d in row.detail)


def test_without_a_documented_route_a_missing_slug_is_still_unverified_as_before():
    for routes in (None, {}, {"gemini-3.7-flash": "gemini-9.9-nowhere"}):
        row = _alias_audit(_alias_prices(), routes)["gemini-3.7-flash"]
        assert row.status == "UNVERIFIED" and "not found/parseable" in row.detail[0]


def test_an_entry_the_page_still_prices_ignores_a_route():
    # gemini-3.6-flash has its own section here; a route entry for it must not redirect the check
    row = _alias_audit(_PRICES, {"gemini-3.6-flash": "gemini-2.5-pro"})["gemini-3.6-flash"]
    assert row.status == "VERIFIED" and not any("routes API" in d for d in row.detail)


# --- entries marked `routed_to`: the route is what gets verified (2026-10-20) --------------------


def _routed_audit(routes, target="gemini-3.6-flash", extra=None):
    p = copy.deepcopy(_PRICES)
    p["models"]["gemini-3.7-flash"] = {"routed_to": target}
    p["models"].update(extra or {})
    an, op, g = _vendor()
    return {r.key: r for r in audit(p, an, op, g, google_routes=routes)}["gemini-3.7-flash"]


def test_a_routed_alias_is_verified_when_google_still_says_it_routes_there():
    row = _routed_audit({"gemini-3.7-flash": "gemini-3.6-flash"})
    assert row.status == "VERIFIED" and "routes API requests to 'gemini-3.6-flash'" in row.detail[0]


def test_a_routed_alias_google_no_longer_documents_is_unverified():
    for routes in (None, {}, {"gemini-3.5-flash": "gemini-3.6-flash"}):
        assert _routed_audit(routes).status == "UNVERIFIED"


def test_a_routed_alias_whose_route_changed_is_a_mismatch():
    row = _routed_audit({"gemini-3.7-flash": "gemini-3.8-flash"})
    assert row.status == "MISMATCH" and "now says 'gemini-3.8-flash'" in row.detail[0]


def test_a_route_to_a_missing_or_aliased_target_is_a_mismatch():
    assert (
        _routed_audit({"gemini-3.7-flash": "gemini-9.9"}, target="gemini-9.9").status == "MISMATCH"
    )
    chained = _routed_audit(
        {"gemini-3.7-flash": "gemini-x"},
        target="gemini-x",
        extra={"gemini-x": {"routed_to": "gemini-3.6-flash"}},
    )
    assert chained.status == "MISMATCH"


# --- Google's Markdoc pages (aistudio.google.com/docs, seen 2026-11-02) ------------------------
# The ai.google.dev pages now redirect to aistudio.google.com/docs, which ships HTML-escaped
# Markdoc source and renders it client-side. With only the HTML parser, every Gemini row went
# UNVERIFIED ("slug not found") and every Gemini deprecation row "page not fetched", which fails
# the weekly check and release.yml's preflight-prices. Excerpts below keep the live escaping
# (&quot;, &lt;=, &gt;), {% sup %} tags, links, backticks and the Standard tab before Batch.

_GOOGLE_MARKDOC = """<div>
## Gemini 2.5 Pro  {% id=&quot;gemini-2.5-pro&quot; %}
  *[`gemini-2.5-pro`](/docs/models/gemini-2.5-pro)*
{% tabs %}
  {% tab title=&quot;Standard&quot; %}
  {% table %}
  * Feature
  * Free Tier
  * Paid Tier, per 1M tokens in USD
  ---
  * Input price
  * Free of charge
  * $1.25, prompts &lt;= 200k tokens
  $2.50, prompts &gt; 200k tokens
  ---
  * Output price (including thinking tokens)
  * Free of charge
  * $10.00, prompts &lt;= 200k tokens
  $15.00, prompts &gt; 200k
  ---
  * Context caching price
  * Not available
  * $0.125, prompts &lt;= 200k tokens
  $0.25, prompts &gt; 200k
  $4.50 / 1,000,000 tokens per hour (storage price)
  ---
  * Grounding with Google Search
  * Not available
  * 1,500 RPD (free), then $35 / 1,000 grounded prompts
  ---
  * Used to improve our products
  * [Yes](/docs/terms)
  * [No](/docs/terms)
  {% /table %}
  {% /tab %}
  {% tab title=&quot;Batch&quot; %}
  {% table %}
  * Input price
  * Not available
  * $0.625, prompts &lt;= 200k tokens
  ---
  * Output price (including thinking tokens)
  * Not available
  * $5.00, prompts &lt;= 200k tokens
  {% /table %}
  {% /tab %}
{% /tabs %}

## Gemini Without Table  {% id=&quot;gemini-without-table&quot; %}
A model whose section has prose only.

## Gemini 2.5 Flash-Lite  {% id=&quot;gemini-2.5-flash-lite&quot; %}
{% table %}
  * Input price (text, image, video)
  * Free of charge
  * $0.10 (text / image / video)
  $0.30 (audio)
  ---
  * Output price (including thinking tokens)
  * Free of charge
  * $0.40
  ---
  * Context caching price
  * Not available
  * $0.01 (text / image / video)
  $0.03 (audio)
  $1.00 / 1,000,000 tokens per hour (storage price)
{% /table %}

## Gemini 3.6 Flash  {% id=&quot;gemini-3.6-flash&quot; %}
{% table %}
  * Input price
  * Free of charge
  * $0.75 through December 31, 2026.
  $1.50 starting January 1, 2027.
  ---
  * Output price (including thinking tokens)
  * Free of charge
  * $3.75 through December 31, 2026.
  $7.50 starting January 1, 2027.
  ---
  * Context caching price
  * Free of charge
  * $0.075 through December 31, 2026.
  $0.15 starting January 1, 2027.
  $0.50 / 1,000,000 tokens per hour (storage price) through December 31, 2026.
  $1.00 / 1,000,000 tokens per hour (storage price) starting January 1, 2027.
  ---
  * Grounding with Google Search{% sup %}*{% /sup %}
  * Not available{% sup %}**{% /sup %}
  * 5,000 free search requests per month (shared across all Gemini 3 and newer models),
  then $14 per 1,000 requests (subject to a [daily cap](/docs/pricing#pricing-for-tools)).
{% /table %}

## Gemini No Cache  {% id=&quot;gemini-no-cache&quot; %}
{% table %}
  * Input price
  * -
  * $1.00
  ---
  * Output price
  * -
  * $2.00
  ---
  * Context caching price
  * -
  * Not available
{% /table %}
</div>"""

_GOOGLE_DEP_MARKDOC = """<div>
{% table %}
  * Model
  * Release date
  * Shutdown date
  * Recommended replacement
  ---
  * `gemini-3.7-flash`
  * August 13, 2026
  * N/A
  * `gemini-3.6-flash` (not available to select in Google AI Studio; the endpoint is not shutting down and automatically routes API requests to `gemini-3.6-flash`)
  ---
  * `gemini-2.5-pro`
  * June 17, 2025
  * No shutdown date announced
  *
  ---
  * `gemini-3.1-flash-lite`
  * May 7, 2026
  * May 7, 2027
  * `gemini-3.5-flash-lite`
{% /table %}
</div>"""


@pytest.mark.parametrize(
    "slug", ["gemini-2.5-pro", "gemini-2.5-flash-lite", "gemini-3.6-flash", "gemini-no-cache"]
)
def test_google_markdoc_page_parses_to_the_same_model_as_the_html_page(slug):
    # Every rate class the HTML path reads (standard, long-context tier, promo window and
    # post-promo rate, storage, audio, image/video split) must come out identical, so nothing the
    # audit compares depends on which form Google served. Grounding is compared in its own test:
    # the HTML excerpt has no grounding row and this one does.
    html_model = parse_google_html(_GOOGLE_HTML, slug)
    markdoc_model = parse_google_html(_GOOGLE_MARKDOC, slug)
    assert html_model is not None and markdoc_model is not None
    assert replace(markdoc_model, grounding=None) == html_model


def test_google_markdoc_reads_the_standard_tab_not_batch():
    model = parse_google_html(_GOOGLE_MARKDOC, "gemini-2.5-pro")
    assert model is not None
    assert model.standard == Rate(1.25, 10.0, 0.125)  # NOT Batch's $0.625 / $5.00


def test_google_markdoc_grounding_rows_keep_their_footnote_and_allowance():
    pro = parse_google_html(_GOOGLE_MARKDOC, "gemini-2.5-pro")
    flash = parse_google_html(_GOOGLE_MARKDOC, "gemini-3.6-flash")
    assert pro is not None and pro.grounding == ("per_grounded_prompt", 35.0, "1,500")
    assert flash is not None and flash.grounding == ("per_search_query", 14.0, "5,000")


def test_google_markdoc_section_without_a_table_does_not_borrow_the_next_models_table():
    assert parse_google_html(_GOOGLE_MARKDOC, "gemini-without-table") is None
    assert parse_google_html(_GOOGLE_MARKDOC, "gemini-2.5-flash-lite") is not None


def test_google_markdoc_missing_slug_or_unknown_page_form_returns_none():
    assert parse_google_html(_GOOGLE_MARKDOC, "gemini-does-not-exist") is None
    # a page in a third form (neither <h2 id> nor Markdoc tables) is a parse failure, not a guess
    assert (
        parse_google_html("<div id='app'></div><script>render()</script>", "gemini-2.5-pro") is None
    )
    assert parse_google_deprecations("<div id='app'></div>") == {}
    assert parse_google_alias_routes("<div id='app'></div>") == {}


def test_google_markdoc_deprecations_and_routes_match_the_html_page():
    assert parse_google_deprecations(_GOOGLE_DEP_MARKDOC) == {
        "gemini-3.7-flash": None,
        "gemini-2.5-pro": None,
        "gemini-3.1-flash-lite": date(2027, 5, 7),
    }
    assert parse_google_alias_routes(_GOOGLE_DEP_MARKDOC) == parse_google_alias_routes(
        _GOOGLE_DEP_ALIAS_HTML
    )


def _run_main_on_markdoc(prices, capsys):
    pages = {GOOGLE_HTML_URL: _GOOGLE_MARKDOC, GOOGLE_DEPRECATIONS_URL: _GOOGLE_DEP_MARKDOC}
    with (
        patch(
            "scripts.check_price_table_vs_vendor._fetch",
            side_effect=lambda url: pages.get(url) or _fake_fetch(url),
        ),
        patch("scripts.check_price_table_vs_vendor.load_gemini_prices", return_value=prices),
    ):
        code = main()
    captured = capsys.readouterr()
    return code, captured.out + captured.err  # the table is on stdout, the verdict lines on stderr


def test_main_is_green_when_google_serves_markdoc(capsys):
    prices = copy.deepcopy(_PRICES)
    per_prompt = {"unit": "per_grounded_prompt", "usd_per_1k": 35.0, "free_allowance": "1,500 RPD"}
    per_query = {"unit": "per_search_query", "usd_per_1k": 14.0, "free_allowance": "5,000/month"}
    for key in ("gemini-2.5-pro", "gemini-2.5-pro-long-context"):
        prices["models"][key]["grounding"] = {"google_search": per_prompt}
    prices["models"]["gemini-3.6-flash"]["grounding"] = {"google_search": per_query}
    code, out = _run_main_on_markdoc(prices, capsys)
    assert code == 0, out
    assert "OK: 9 entries audited (2 SKIPPED, 7 VERIFIED)" in out


def test_main_catches_a_real_mismatch_on_a_markdoc_page(capsys):
    # The Markdoc path feeds the same audit: grounding the page lists and the entry lacks still
    # fails, so a green run on Markdoc is not an artefact of rows being silently dropped.
    code, out = _run_main_on_markdoc(_PRICES, capsys)
    assert code == 1
    assert "gemini-3.6-flash: grounding: page lists $14/1k (per_search_query)" in out


# --- Google's Markdown pages with embedded HTML tables (seen 2026-12-14) ---------------------------
# Overnight 12-13 -> 12-14 both Google pages switched to a third form: Markdown source, escaped once,
# whose tables are HTML (`&lt;table&gt;`, header-style `<th>` cells in some body rows) and whose
# headings carry `{#slug}` anchors. No live <tr>, no Markdoc, so every Gemini row went UNVERIFIED
# ("slug not found") and the deprecations page "model rows not found": the weekly check and
# release.yml's preflight-prices failed. The excerpts below are written readable and escaped the
# way the live pages are (html.escape, quote=False); cell texts, `<th>` rows, backticks, links and the
# Standard table before Batch follow the live pages read 2026-12-14T04:05Z.

_GOOGLE_EMBEDDED_SOURCE = """## Gemini 2.5 Pro {#gemini-2.5-pro}

*[`gemini-2.5-pro`](/docs/models/gemini-2.5-pro)*

Standard

<table>
<thead>
<tr><th>Feature</th><th>Free Tier</th><th>Paid Tier, per 1M tokens in USD</th></tr>
</thead>
<tbody>
<tr>
<th>

Input price

</th>
<th>

Free of charge

</th>
<th>

$1.25, prompts <= 200k tokens
$2.50, prompts > 200k tokens

</th>
</tr>
<tr><td>Output price (including thinking tokens)</td><td>Free of charge</td>
<td>$10.00, prompts <= 200k tokens
$15.00, prompts > 200k</td></tr>
<tr><td>Context caching price</td><td>Not available</td>
<td>$0.125, prompts <= 200k tokens
$0.25, prompts > 200k
$4.50 / 1,000,000 tokens per hour (storage price)</td></tr>
<tr><td>Used to improve our products</td><td>[Yes](/docs/terms)</td><td>[No](/docs/terms)</td></tr>
</tbody>
</table>

Batch

<table>
<tbody>
<tr><td>Input price</td><td>Not available</td><td>$0.625, prompts <= 200k tokens</td></tr>
<tr><td>Output price (including thinking tokens)</td><td>Not available</td><td>$5.00</td></tr>
</tbody>
</table>

## Gemini Without Table {#gemini-without-table}

A model whose section has prose only.

## Gemini 3.6 Flash {#gemini-3.6-flash}

Standard

<table>
<tbody>
<tr><th>Input price</th><th>Free of charge</th>
<th>$0.75 through December 31, 2026.
$1.50 starting January 1, 2027.</th></tr>
<tr><td>Output price (including thinking tokens)</td><td>Free of charge</td>
<td>$3.75 through December 31, 2026.
$7.50 starting January 1, 2027.</td></tr>
<tr><td>Context caching price</td><td>Free of charge</td>
<td>$0.075 through December 31, 2026.
$0.15 starting January 1, 2027.
$0.50 / 1,000,000 tokens per hour (storage price) through December 31, 2026.
$1.00 / 1,000,000 tokens per hour (storage price) starting January 1, 2027.</td></tr>
<tr><td>Grounding with Google Search</td><td>Not available</td>
<td>5,000 free search requests per month (shared across all Gemini 3 and newer models),
then $14 per 1,000 requests (subject to a [daily cap](/docs/pricing#pricing-for-tools)).</td></tr>
</tbody>
</table>
"""

_GOOGLE_DEP_EMBEDDED_SOURCE = """### Deprecated models {#gemini-3-deprecated-models}

<table>
<thead>
<tr><th>Model</th><th>Release date</th><th>Shutdown date</th><th>Recommended replacement</th></tr>
</thead>
<tbody>
<tr><th>`gemini-3.7-flash`</th><th>August 13, 2026</th><th>N/A</th>
<th>`gemini-3.6-flash` (`gemini-3.7-flash` is no longer available in Google AI Studio; the endpoint
is not shutting down and automatically routes API requests to `gemini-3.6-flash`)</th></tr>
<tr><td>`gemini-2.5-pro`</td><td>June 17, 2025</td><td>No shutdown date announced</td><td></td></tr>
<tr><td>`gemini-3.1-flash-lite`</td><td>May 7, 2026</td><td>May 7, 2027</td>
<td>`gemini-3.5-flash-lite`</td></tr>
</tbody>
</table>
"""


def _escaped_page(source: str) -> str:
    return f"<div>{html.escape(source, quote=False)}</div>"


_GOOGLE_EMBEDDED = _escaped_page(_GOOGLE_EMBEDDED_SOURCE)
_GOOGLE_DEP_EMBEDDED = _escaped_page(_GOOGLE_DEP_EMBEDDED_SOURCE)


@pytest.mark.parametrize("slug", ["gemini-2.5-pro", "gemini-3.6-flash"])
def test_google_embedded_html_page_parses_to_the_same_model_as_the_html_page(slug):
    embedded = parse_google_html(_GOOGLE_EMBEDDED, slug)
    assert embedded is not None
    assert replace(embedded, grounding=None) == parse_google_html(_GOOGLE_HTML, slug)


def test_google_embedded_html_reads_the_standard_table_not_batch():
    model = parse_google_html(_GOOGLE_EMBEDDED, "gemini-2.5-pro")
    assert model is not None
    assert model.standard == Rate(1.25, 10.0, 0.125)  # NOT Batch's $0.625 / $5.00
    assert model.long_context == Rate(2.50, 15.0, 0.25)


def test_google_embedded_html_grounding_row_keeps_its_allowance():
    model = parse_google_html(_GOOGLE_EMBEDDED, "gemini-3.6-flash")
    assert model is not None and model.grounding == ("per_search_query", 14.0, "5,000")


def test_google_embedded_html_section_without_a_table_does_not_borrow_the_next_models_table():
    assert parse_google_html(_GOOGLE_EMBEDDED, "gemini-without-table") is None
    assert parse_google_html(_GOOGLE_EMBEDDED, "gemini-does-not-exist") is None
    # the anchor must match the whole slug: "{#gemini-3.6-flash}" is not gemini-3.6
    assert parse_google_html(_GOOGLE_EMBEDDED, "gemini-3.6") is None


def test_google_embedded_html_deprecations_and_routes_match_the_html_page():
    assert parse_google_deprecations(_GOOGLE_DEP_EMBEDDED) == {
        "gemini-3.7-flash": None,
        "gemini-2.5-pro": None,
        "gemini-3.1-flash-lite": date(2027, 5, 7),
    }
    assert parse_google_alias_routes(_GOOGLE_DEP_EMBEDDED) == parse_google_alias_routes(
        _GOOGLE_DEP_ALIAS_HTML
    )


def test_main_is_green_when_google_serves_embedded_html(capsys):
    prices = copy.deepcopy(_PRICES)
    per_query = {"unit": "per_search_query", "usd_per_1k": 14.0, "free_allowance": "5,000/month"}
    prices["models"]["gemini-3.6-flash"]["grounding"] = {"google_search": per_query}
    # the excerpt covers 2.5-pro and 3.6-flash only; the entries it does not list stay out of the run
    for key in ("gemini-2.5-flash-lite", "gemini-no-cache"):
        prices["models"].pop(key, None)
    pages = {GOOGLE_HTML_URL: _GOOGLE_EMBEDDED, GOOGLE_DEPRECATIONS_URL: _GOOGLE_DEP_EMBEDDED}
    with (
        patch(
            "scripts.check_price_table_vs_vendor._fetch",
            side_effect=lambda url: pages.get(url) or _fake_fetch(url),
        ),
        patch("scripts.check_price_table_vs_vendor.load_gemini_prices", return_value=prices),
    ):
        code = main()
    captured = capsys.readouterr()
    out = captured.out + captured.err
    assert code == 0, out
    assert "COULD NOT FETCH/PARSE" not in out
