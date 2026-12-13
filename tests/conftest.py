"""Session-wide pytest hooks."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from _checkout_guard import enforce

_REPO_ROOT = Path(__file__).resolve().parent.parent

# The bundled table prices by date: gemini-2.5-pro/-flash route to their successors from 2026-12-01
# (``routed_from``), and the gemini-3.6/3.8-flash promotions end 2026-12-31 (``promo_until``). A test
# that asserts what a bundled entry costs "now" therefore breaks on those days (33 tests did on
# 2026-12-01, which turned the daily canary red; 11 more would on 2027-01-01). Such tests pin the
# pricing day with this fixture; the date switches themselves are tested on their real dates in
# test_routed_from_date.py and test_gemini_promo_switch_dated.py.
_PRICING_DAY = date(2026, 11, 30)


@pytest.fixture
def pricing_day_2026_11_30(monkeypatch: pytest.MonkeyPatch) -> date:
    """Freezes both clocks ``_pricing`` reads, ``date.today()`` (promotions, staleness) and
    ``_today()`` (``routed_from``, ``retired_on``), at 2026-11-30: the last day gemini-2.5-pro/-flash
    had their own rates, inside the gemini-3.x promotion."""
    from adk_tracegauge import _pricing  # imported here, after the checkout guard has run

    class _FrozenDate(date):
        @classmethod
        def today(cls) -> date:  # type: ignore[override]
            return _PRICING_DAY

    monkeypatch.setattr(_pricing, "date", _FrozenDate)
    monkeypatch.setattr(_pricing, "_today", lambda: _PRICING_DAY)
    return _PRICING_DAY


def pytest_sessionstart(session: pytest.Session) -> None:
    # Fail fast, once, before any test runs -- see tests/_checkout_guard.py for why.
    enforce(_REPO_ROOT)
