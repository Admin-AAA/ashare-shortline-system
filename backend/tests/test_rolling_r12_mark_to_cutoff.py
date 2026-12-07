"""R12 截止日盯市口径：把「截止日仍持仓」的笔按 cutoff 收盘折算，与已平仓同口径并列。

背景：midlong_window_stats 的 verdict 只判「卖出日 ≤ cutoff」的已平仓笔。截止日仍持仓的笔被排除，
下跌期里这批往往正是亏损票，排除会让每笔收益系统性偏高（§1069：182 笔 +3.97% → 加 64 笔 -2.20%）。
这里锁住三件事：盯市算法与已平仓同源、verdict 原语义不变、两者结论相反时必须标 divergent。
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.services import midterm_service as ms
from app.services import rolling_r12 as rr

SID = "mid-x"
CUTOFF = "2026-11-02"


def bar(trade_date, open_, close, pct_chg=0.0, up_limit=None, down_limit=None):
    return SimpleNamespace(trade_date=trade_date, open=open_, high=max(open_, close),
                           low=min(open_, close), close=close, pct_chg=pct_chg,
                           up_limit=up_limit, down_limit=down_limit)


class FakeDb:
    """按 (code, signal_date, cutoff) 返回预置日K；记录被查过的参数。"""

    def __init__(self, table):
        self.table = table
        self.calls = []

    def execute(self, stmt, params):
        self.calls.append(dict(params))
        rows = self.table.get((params["c"], params["d"], params["cut"]), [])
        return SimpleNamespace(all=lambda: list(rows))


# ── mark_to_cutoff：算法与 _realize_rows 同源 ────────────────────────────────

def test_mark_to_cutoff_matches_realize_chain():
    """入场日 open=10/close=11，之后两根 pct_chg +2%、+3%：盯市收益 = 1.02*1.03*(11/10) - 1 - 成本。"""
    rows = [bar("2026-10-20", 10.0, 11.0),
            bar("2026-10-21", 11.0, 11.22, pct_chg=2.0),
            bar("2026-10-22", 11.2, 11.5, pct_chg=3.0)]
    db = FakeDb({("000001", "2026-10-19", CUTOFF): rows})

    out = ms.mark_to_cutoff(db, "000001", "2026-10-19", CUTOFF)

    expect = (1.02 * 1.03 * (11.0 / 10.0) - 1 - ms.MIDTERM_ROUND_TRIP_COST) * 100
    assert out["status"] == "mark"
    assert out["ret"] == pytest.approx(round(expect, 2))
    assert out["mark_date"] == "2026-10-22" and out["entry_date"] == "2026-10-20"
    assert out["days"] == 2 and out["entry_price"] == 10.0 and out["mark_price"] == 11.5


def test_mark_to_cutoff_never_reads_bars_after_cutoff():
    """盯市必须只看 cutoff 及之前：SQL 条件带 trade_date<=cutoff，不能把截止日后的价格带进窗口。"""
    rows = [bar("2026-10-20", 10.0, 10.0), bar("2026-11-02", 10.0, 12.0, pct_chg=20.0)]
    db = FakeDb({("000001", "2026-10-19", CUTOFF): rows})

    out = ms.mark_to_cutoff(db, "000001", "2026-10-19", CUTOFF)

    assert db.calls[0]["cut"] == CUTOFF
    assert out["mark_date"] == CUTOFF


def test_mark_to_cutoff_pending_when_not_entered_by_cutoff():
    db = FakeDb({})
    assert ms.mark_to_cutoff(db, "000001", "2026-10-19", CUTOFF)["ret"] is None


def test_mark_to_cutoff_skips_limit_up_open():
    """开盘涨停买不进：与已平仓口径一致，不给收益、不摊 0%。"""
    rows = [bar("2026-10-20", 11.0, 11.0, up_limit=11.0)]
    out = ms.mark_to_cutoff(FakeDb({("000001", "2026-10-19", CUTOFF): rows}), "000001", "2026-10-19", CUTOFF)
    assert out["status"] == "skipped" and out["ret"] is None


# ── midlong_window_stats：mtm 块与分歧标记 ─────────────────────────────────

def _patch_batches(monkeypatch, batches):
    monkeypatch.setattr(ms, "STRATEGIES", {SID: {"name": "测试", "horizon": "mid"}})
    monkeypatch.setattr(ms, "_hold", lambda sid: 20)
    monkeypatch.setattr(ms, "_load_batch", lambda db, f: json.loads(f.read_text(encoding="utf-8")))


def test_held_positions_flip_verdict_and_set_divergent(monkeypatch, tmp_path):
    """已平仓 30 笔 +1% 判 positive；截止日仍持仓 10 笔盯市 -15% → 含持仓转负，必须标 divergent。"""
    _patch_batches(monkeypatch, None)
    batches = {
        "a.json": {"strategy_id": SID, "signal_date": "2026-06-01",
                   "picks": [{"code": "000001", "status": "closed", "ret": 1.0, "exit_date": "2026-07-01"}] * 30},
        "b.json": {"strategy_id": SID, "signal_date": "2026-10-20",
                   "picks": [{"code": "000001", "status": "holding", "ret": 3.0}] * 10},
    }
    for name, b in batches.items():
        (tmp_path / name).write_text(json.dumps(b), encoding="utf-8")
    monkeypatch.setattr(ms, "mark_to_cutoff", lambda db, code, sig, cut: {"status": "mark", "ret": -15.0})

    out = rr.midlong_window_stats(object(), tmp_path, "2025-11-02", CUTOFF)[SID]

    # 原口径不变：只判已平仓
    assert out["n"] == 30 and out["avg"] == 1.0 and out["verdict"] == "positive"
    assert out["open"] == 10
    # 盯市口径：10 笔 -15%
    assert out["mtm"] == {"n": 10, "unpriced": 0, "avg": -15.0, "win_rate": 0.0}
    # 含持仓：40 笔，(30*1 + 10*-15)/40 = -3.0
    assert out["with_held"]["n"] == 40 and out["with_held"]["avg"] == -3.0
    assert out["with_held"]["verdict"] == "negative"
    assert out["verdict_divergent"] is True


def test_no_divergent_when_both_calibers_agree(monkeypatch, tmp_path):
    _patch_batches(monkeypatch, None)
    batches = {
        "a.json": {"strategy_id": SID, "signal_date": "2026-06-01",
                   "picks": [{"code": "000001", "status": "closed", "ret": 2.0, "exit_date": "2026-07-01"}] * 30},
        "b.json": {"strategy_id": SID, "signal_date": "2026-10-20",
                   "picks": [{"code": "000001", "status": "holding", "ret": 3.0}] * 5},
    }
    for name, b in batches.items():
        (tmp_path / name).write_text(json.dumps(b), encoding="utf-8")
    monkeypatch.setattr(ms, "mark_to_cutoff", lambda db, code, sig, cut: {"status": "mark", "ret": 1.5})

    out = rr.midlong_window_stats(object(), tmp_path, "2025-11-02", CUTOFF)[SID]

    assert out["verdict"] == "positive" and out["with_held"]["verdict"] == "positive"
    assert out["verdict_divergent"] is False


def test_sold_after_cutoff_also_gets_marked(monkeypatch, tmp_path):
    """卖出日晚于 cutoff 的笔在 cutoff 时点同样未平仓，必须一起盯市，不能只处理 holding。"""
    _patch_batches(monkeypatch, None)
    batches = {
        "a.json": {"strategy_id": SID, "signal_date": "2026-06-01",
                   "picks": [{"code": "000001", "status": "closed", "ret": 1.0, "exit_date": "2026-07-01"}] * 30},
        "b.json": {"strategy_id": SID, "signal_date": "2026-10-20",
                   "picks": [{"code": "000002", "status": "closed", "ret": -20.0, "exit_date": "2026-11-17"}] * 5},
    }
    for name, b in batches.items():
        (tmp_path / name).write_text(json.dumps(b), encoding="utf-8")
    monkeypatch.setattr(ms, "mark_to_cutoff", lambda db, code, sig, cut: {"status": "mark", "ret": -8.0})

    out = rr.midlong_window_stats(object(), tmp_path, "2025-11-02", CUTOFF)[SID]

    assert out["sold_after_cutoff"] == {"n": 5, "avg": -20.0}  # 原预警字段不变
    assert out["mtm"]["n"] == 5 and out["mtm"]["avg"] == -8.0  # 截止日时点按 -8% 盯市
    assert out["open"] == 5


def test_unpriced_held_positions_are_not_counted_as_zero(monkeypatch, tmp_path):
    """未入场 / 开盘涨停买不进的持仓不能摊 0%：单列 unpriced，不进 with_held。"""
    _patch_batches(monkeypatch, None)
    batches = {"a.json": {"strategy_id": SID, "signal_date": "2026-10-20",
                          "picks": [{"code": "000001", "status": "pending"}] * 4}}
    (tmp_path / "a.json").write_text(json.dumps(batches["a.json"]), encoding="utf-8")
    monkeypatch.setattr(ms, "mark_to_cutoff", lambda db, code, sig, cut: {"status": "pending", "ret": None})

    out = rr.midlong_window_stats(object(), tmp_path, "2025-11-02", CUTOFF)[SID]

    assert out["mtm"] == {"n": 0, "unpriced": 4, "avg": None, "win_rate": None}
    assert out["with_held"]["n"] == 0 and out["with_held"]["verdict"] == "insufficient_sample"


def test_mark_failure_does_not_break_closed_caliber(monkeypatch, tmp_path):
    """盯市查询抛异常时，已平仓口径必须照常产出，只把该笔记为 unpriced。"""
    _patch_batches(monkeypatch, None)
    batches = {"a.json": {"strategy_id": SID, "signal_date": "2026-06-01",
                          "picks": [{"code": "000001", "status": "closed", "ret": 1.0, "exit_date": "2026-07-01"}] * 30
                          + [{"code": "000002", "status": "holding", "ret": 3.0}]}}
    (tmp_path / "a.json").write_text(json.dumps(batches["a.json"]), encoding="utf-8")

    def boom(db, code, sig, cut):
        raise RuntimeError("db down")

    monkeypatch.setattr(ms, "mark_to_cutoff", boom)

    out = rr.midlong_window_stats(object(), tmp_path, "2025-11-02", CUTOFF)[SID]

    assert out["n"] == 30 and out["verdict"] == "positive"
    assert out["mtm"]["unpriced"] == 1 and out["mtm"]["n"] == 0
