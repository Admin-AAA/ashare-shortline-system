"""画像前瞻格的当前收益：已卖出 + 持有中浮动，待买入不进样本，窗口外和未入场不进。不连库。"""

import datetime as dt
from types import SimpleNamespace

from app.engine.trading_costs import ADDITIONAL_COST_PCT, net_return_after_cost
from app.services.live_current_return import horizon_live_mark, short_live_mark_fields


TODAY = dt.date(2026, 12, 3)


def _short(**kwargs):
    base = dict(
        trade_date="2026-06-01",
        outcome_label="success",
        entry_triggered=True,
        executed_return=1.0,
        close_return=1.0,
    )
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_short_live_mark_mixes_settled_net_and_floating_close_excludes_pending():
    rows = [
        _short(
            trade_date="2026-06-01",
            outcome_label="success",
            executed_return=2.0,
            close_return=9.0,
        ),
        _short(
            trade_date="2026-07-01",
            outcome_label="failed",
            executed_return=-1.0,
            close_return=-9.0,
        ),
        # 持有中：用 close_return（入场到最新收盘），不用带出场滑点的 executed_return，也不扣税费
        _short(
            trade_date="2026-11-01",
            outcome_label="provisional",
            executed_return=4.8,
            close_return=5.0,
        ),
        # close_return 缺失时退回已写入的临时标记，仍不扣税费
        _short(
            trade_date="2026-11-15",
            outcome_label="provisional",
            executed_return=1.5,
            close_return=None,
        ),
        # 待买入：即使库里记了 0，也不进样本
        _short(
            trade_date="2026-12-01",
            outcome_label="pending",
            entry_triggered=False,
            executed_return=0.0,
            close_return=0.0,
        ),
        # 没买进：不进样本，也不算待买入
        _short(
            trade_date="2026-08-01",
            outcome_label="missed",
            entry_triggered=False,
            executed_return=0.0,
            close_return=0.0,
        ),
        # 窗口外的已卖出不进这一格（sold_* 仍可统计全历史，这里不负责）
        _short(
            trade_date="2024-01-02",
            outcome_label="success",
            executed_return=80.0,
            close_return=80.0,
        ),
        # 未入场的 success 标签不当收益
        _short(
            trade_date="2026-09-01",
            outcome_label="success",
            entry_triggered=False,
            executed_return=3.0,
        ),
    ]
    out = short_live_mark_fields(rows, today=TODAY)
    closed = [net_return_after_cost(2.0), net_return_after_cost(-1.0)]
    floating = [5.0, 1.5]
    sample = closed + floating
    assert out["mark_window_start"] == "2025-12-03"
    assert out["mark_window_end"] == "2026-12-03"
    assert out["mark_window_basis"] == "trade_date"
    assert out["mark_closed_n"] == 2
    assert out["mark_floating_n"] == 2
    assert out["mark_pending_n"] == 1
    assert out["mark_n"] == 4
    assert out["mark_avg_net_return"] == round(sum(sample) / 4, 3)
    assert out["mark_median_net_return"] == round(
        float(sorted(sample)[1] + sorted(sample)[2]) / 2, 3
    )
    assert ADDITIONAL_COST_PCT > 0
    assert out["mark_avg_net_return"] != round(sum([2.0, -1.0, 5.0, 1.5]) / 4, 3)


def test_short_pending_with_entry_is_floating_not_a_zero():
    rows = [
        _short(
            trade_date="2026-12-02",
            outcome_label="pending",
            entry_triggered=True,
            close_return=2.5,
            executed_return=2.4,
        ),
        _short(
            trade_date="2026-12-02",
            outcome_label="pending",
            entry_triggered=False,
            close_return=0.0,
            executed_return=0.0,
        ),
    ]
    out = short_live_mark_fields(rows, today=TODAY)
    assert (
        out["mark_n"] == 1
        and out["mark_floating_n"] == 1
        and out["mark_pending_n"] == 1
    )
    assert out["mark_avg_net_return"] == 2.5


def test_short_live_mark_ignores_rows_without_a_date_and_compact_dates():
    rows = [
        _short(
            trade_date="20261120",
            outcome_label="provisional",
            close_return=-3.25,
            executed_return=-3.4,
        ),
        _short(trade_date=None, outcome_label="success", executed_return=20.0),
    ]
    out = short_live_mark_fields(rows, today=TODAY)
    assert out["mark_n"] == 1
    assert out["mark_floating_n"] == 1
    assert out["mark_avg_net_return"] == -3.25
    assert out["mark_pending_n"] == 0


def test_horizon_live_mark_keeps_settlement_ret_and_skips_pending_and_cancels():
    rows = [
        {"status": "closed", "ret": -8.0},
        {"status": "closed", "ret": -2.0},
        {"status": "holding", "ret": 4.0},
        {"status": "pending", "ret": 0.0},
        {"status": "skipped", "ret": 0.0},
        {"status": "holding", "ret": None},
        {"status": "closed", "ret": None},
    ]
    mark = horizon_live_mark(rows)
    assert mark == {
        "n": 3,
        "avg_ret": -2.0,
        "median_ret": -2.0,
        "closed_n": 2,
        "floating_n": 1,
        "pending_n": 1,
    }
