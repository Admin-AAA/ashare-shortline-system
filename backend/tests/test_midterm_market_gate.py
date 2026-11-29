"""L-256 中线行情闸门 ma60_below_1：定义参数、开/关/取不到三种情况、取值与 market_trend.trend_by_dates 同源、
名单变更（mid-repurchase-plan 恢复、mid-dividend-increase-vol 暂停）。不连库。"""
import pytest

from app.services import market_trend as mt
from app.services import midterm_service as ms

GATED = {"mid-repurchase-plan", "mid-repurchase-plan-underreact", "mid-unlock-dip", "mid-smallcap-reversal-weekly"}
AS_OF = "2026-11-16"


def test_gate_declared_only_on_four_strategies_with_summary():
    gated = {sid for sid, m in ms.STRATEGIES.items() if m.get("market_gate")}
    assert gated == GATED
    for sid in GATED:
        assert ms.STRATEGIES[sid]["market_gate"] == "ma60_below_1"
        assert "60日均线" in ms.STRATEGIES[sid]["summary"] and "L-256" in ms.STRATEGIES[sid]["summary"]
    assert ms.MARKET_GATES["ma60_below_1"]["field"] == "mkt_eqw_ma60_ratio"
    assert ms.MARKET_GATES["ma60_below_1"]["below"] == 1.0


def test_roster_changes():
    live = {sid for sid, m in ms.STRATEGIES.items() if m["horizon"] == "mid"}
    assert "mid-repurchase-plan" in live and "mid-repurchase-plan" in ms.NON_SUE_CULL_PROTECTED
    assert "mid-dividend-increase-vol" not in live and "mid-dividend-increase-vol" in ms.RETIRED_STRATEGIES
    assert "−86.8" in ms.NON_SUE_NEAR_DUP_DEMOTE_REASONS["mid-dividend-increase-vol"]
    assert "[−130.8, −42.2]" in ms.NON_SUE_NEAR_DUP_DEMOTE_REASONS["mid-dividend-increase-vol"]
    assert "mid-repurchase-plan" not in ms.NON_SUE_NEAR_DUP_DEMOTE_REASONS
    overview = {s["id"] for s in ms.strategies_overview("mid", db=None)}
    assert "mid-repurchase-plan" in overview and "mid-dividend-increase-vol" not in overview


def test_gate_value_comes_from_trend_by_dates(monkeypatch):
    seen = []

    def fake(db, dates):
        seen.append(list(dates))
        return {AS_OF: {"mkt_eqw_ma60_ratio": 0.97, "mkt_eqw_ma20_ratio": 1.2}}

    monkeypatch.setattr(mt, "trend_by_dates", fake)
    st = ms.market_gate_state(object(), AS_OF, "ma60_below_1")
    assert seen == [[AS_OF]] and st == {"gate": "ma60_below_1", "field": "mkt_eqw_ma60_ratio", "value": 0.97, "open": True}


def test_gate_matches_market_trend_on_returns(monkeypatch):
    """同一份按日均值：闸门读到的值等于 ratios_from_returns 的 T 收盘值。"""
    import datetime as dt

    days = [(dt.date(2026, 1, 1) + dt.timedelta(days=i)).isoformat() for i in range(120)]
    rets = {d: (0.5 if i < 90 else -1.0) for i, d in enumerate(days)}
    monkeypatch.setattr(mt, "daily_mean_returns", lambda s, a, b: {d: r for d, r in rets.items() if a <= d <= b})
    monkeypatch.setattr(mt, "qvix_chg5_by_dates", lambda s, a, b: {})
    d = days[-1]
    expect = mt.ratios_from_returns({k: v for k, v in rets.items() if k <= d})[d]["mkt_eqw_ma60_ratio"]
    st = ms.market_gate_state(object(), d, "ma60_below_1")
    assert st["value"] == round(expect, 6) and expect < 1 and st["open"]


class _DB:
    """generate_picks 前段只需要 daily_basic 新鲜度检查；闸门关着时不应走到任何选股 SQL。"""

    def execute(self, stmt, params=None):
        raise AssertionError(f"闸门关着不应查库：{stmt}")


@pytest.mark.parametrize("ratio,expect", [
    (1.02, {"skipped": "market_gate"}),
    (0.0, {"error": "market_gate_unavailable"}),
])
def test_generate_picks_skips_when_gate_closed_or_unavailable(monkeypatch, tmp_path, ratio, expect):
    monkeypatch.setattr(ms, "OUT_DIR", tmp_path / "picks")
    monkeypatch.setattr(ms, "check_daily_basic_staleness", lambda db, as_of: None)
    monkeypatch.setattr(mt, "trend_by_dates", lambda db, dates: {AS_OF: {"mkt_eqw_ma60_ratio": ratio}})
    res = ms.generate_picks(_DB(), AS_OF, strategy_ids=["mid-unlock-dip"], apply_daily_cap=True)
    raw = res["mid-unlock-dip"]
    assert {k: raw[k] for k in expect} == expect and raw["value"] == ratio
    assert ms.classify_daily_status(raw) == ("no_signal" if "skipped" in expect else "data_error")
    assert not (tmp_path / "picks").exists()


def test_generate_picks_runs_selection_when_gate_open(monkeypatch, tmp_path):
    monkeypatch.setattr(ms, "OUT_DIR", tmp_path / "picks")
    monkeypatch.setattr(ms, "check_daily_basic_staleness", lambda db, as_of: None)
    monkeypatch.setattr(mt, "trend_by_dates", lambda db, dates: {AS_OF: {"mkt_eqw_ma60_ratio": 0.95}})
    monkeypatch.setattr(ms, "_held_codes", lambda db, sid, as_of: set())
    calls = []
    monkeypatch.setattr(ms, "unlock_dip_candidates", lambda db, as_of, r, m, held: calls.append(as_of) or [
        {"code": "600001", "float_ratio": 6.0, "r20": -0.2, "score": 6.0}])
    res = ms.generate_picks(object(), AS_OF, strategy_ids=["mid-unlock-dip"], apply_daily_cap=True)
    assert calls == [AS_OF] and res["mid-unlock-dip"] == 1
    assert (tmp_path / "picks" / f"{AS_OF}_mid-unlock-dip.json").exists()


def test_ungated_strategy_does_not_query_gate(monkeypatch, tmp_path):
    monkeypatch.setattr(ms, "OUT_DIR", tmp_path / "picks")
    monkeypatch.setattr(ms, "check_daily_basic_staleness", lambda db, as_of: None)
    monkeypatch.setattr(mt, "trend_by_dates", lambda db, dates: pytest.fail("未加闸门的策略不应读行情闸门"))
    monkeypatch.setattr(ms, "_held_codes", lambda db, sid, as_of: set())
    monkeypatch.setattr(ms, "_filter_event_dip", lambda db, as_of, pool, m: [])
    monkeypatch.setattr("app.services.midterm_fina_events.divplan_candidates", lambda db, as_of: [])
    res = ms.generate_picks(object(), AS_OF, strategy_ids=["mid-divplan-dip"], apply_daily_cap=True)
    assert res["mid-divplan-dip"] == 0
