"""复盘行最高浮盈 / 最高浮亏：与中长线 _realize_rows 同一入场价、同一复权链、同一扣费。"""
from __future__ import annotations

from types import SimpleNamespace

from app.services.midterm_service import MIDTERM_ROUND_TRIP_COST, _realize_rows


def _bar(day, open_, high, low, close, pct, up=None, down=None):
    return SimpleNamespace(
        trade_date=day, open=open_, high=high, low=low, close=close, pct_chg=pct,
        up_limit=up, down_limit=down,
    )


def _pct(gross: float, *, cost: bool) -> float:
    net = gross - (MIDTERM_ROUND_TRIP_COST if cost else 0.0)
    return round(net * 100, 2)


def test_closed_excursion_matches_entry_open_and_round_trip_cost():
    """持有 2 日，卖在第 3 根开盘。浮盈看窗口内最高价，浮亏看最低价，两端都扣与 ret 相同的成本。"""
    rows = [
        _bar("2026-11-02", 10, 11, 9.5, 10.5, 0),
        _bar("2026-11-03", 10.6, 12, 10, 11, (11 / 10.5 - 1) * 100),
        _bar("2026-11-04", 11.2, 11.5, 10.8, 11.3, (11.3 / 11 - 1) * 100),
        # 卖出日之后的暴跌不能算进浮亏
        _bar("2026-11-05", 8, 8, 4, 5, (5 / 11.3 - 1) * 100),
    ]
    out = _realize_rows(rows, hold=2)
    assert out["status"] == "closed"
    assert out["exit_date"] == "2026-11-04"
    assert out["ret"] == round((11.2 / 10 - 1 - MIDTERM_ROUND_TRIP_COST) * 100, 2)
    assert out["max_return"] == _pct(0.20, cost=True)  # 12 / 10 - 1
    assert out["min_return"] == _pct(-0.05, cost=True)  # 9.5 / 10 - 1
    assert out["max_return"] > out["ret"] > out["min_return"]


def test_holding_excursion_stops_at_latest_bar_without_cost():
    rows = [
        _bar("2026-11-02", 10, 11, 9.5, 10.5, 0),
        _bar("2026-11-03", 10.6, 12, 10, 11, (11 / 10.5 - 1) * 100),
    ]
    out = _realize_rows(rows, hold=2)
    assert out["status"] == "holding"
    assert out["mark_price"] == 11
    assert out["ret"] == round((11 / 10 - 1) * 100, 2)
    assert out["max_return"] == _pct(0.20, cost=False)
    assert out["min_return"] == _pct(-0.05, cost=False)


def test_pending_and_limit_up_skip_do_not_invent_excursions():
    assert _realize_rows([], hold=20)["max_return"] is None
    assert _realize_rows([], hold=20)["min_return"] is None
    skipped = _realize_rows([
        _bar("2026-11-02", 11, 11, 11, 11, 10, up=11, down=9),
    ], hold=20)
    assert skipped["status"] == "skipped"
    assert skipped["max_return"] is None
    assert skipped["min_return"] is None


def test_missing_low_does_not_become_minus_100():
    rows = [
        _bar("2026-11-02", 10, 11, None, 10.5, 0),
        _bar("2026-11-03", 10.6, 12, 0, 11, (11 / 10.5 - 1) * 100),
    ]
    out = _realize_rows(rows, hold=5)
    assert out["status"] == "holding"
    assert out["max_return"] == _pct(0.20, cost=False)
    assert out["min_return"] is None


def test_ex_right_uses_pct_chg_chain_not_raw_high():
    """除权后裸最高价 6 元，相对 10 元入场会看成 -40%。涨跌幅链应还原成 +20%。"""
    rows = [
        _bar("2026-11-02", 10, 10.5, 9.8, 10, 0),
        _bar("2026-11-03", 5.2, 6, 5, 5.5, 10),
    ]
    out = _realize_rows(rows, hold=5)
    assert out["status"] == "holding"
    assert out["max_return"] == _pct(0.20, cost=False)
    assert out["max_return"] > 0


def test_limit_down_delay_includes_the_locked_day_and_stops_at_exit():
    rows = [
        _bar("2026-11-02", 10, 10.2, 9.7, 10, 0, up=11, down=9),
        _bar("2026-11-03", 9, 9, 9, 9, -10, up=11, down=9),  # 跌停封死，卖不掉
        _bar("2026-11-04", 9.5, 10.4, 9.2, 9.6, (9.6 / 9 - 1) * 100, up=9.9, down=8.1),
        _bar("2026-11-05", 6, 6, 1, 2, -50),  # 已经卖出，不再计入
    ]
    out = _realize_rows(rows, hold=1)
    assert out["status"] == "closed"
    assert out["exit_date"] == "2026-11-04"
    assert out["exit_delayed_days"] == 1
    assert out["max_return"] == _pct(0.04, cost=True)  # 10.4 / 10 - 1
    assert out["min_return"] == _pct(-0.10, cost=True)  # 跌停日 9 / 10 - 1
