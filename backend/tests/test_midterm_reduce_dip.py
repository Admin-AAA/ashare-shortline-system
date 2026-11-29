"""L-252 mid-reduce-dip（2026-11-29 起暂停日频）：减持窗口与合计、比例与先跌门槛、持有人类型、北交所/已持有剔除、
排序、每日前 5、退出日频后不进现役/每日出票/goal_metrics、指标卡、数据就绪闸门、巡检滞后、21:00 增量拉取
（合并去重、失败与工作日 0 行告警）。不连库（假 db）。"""
import json

import pandas as pd
import pytest

from app.services import data_quality_monitor as dq
from app.services import holdertrade_de_refresh as hr
from app.services import midterm_incentive as mi
from app.services import midterm_service as ms
from app.services import strategy_data_readiness as sdr

AS_OF = "2026-11-16"
PREV = "2026-11-13"
DATES = [AS_OF, PREV] + [f"2025-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}" for i in range(249)]
COLS = ["ts_code", "ann_date", "holder_name", "holder_type", "in_de", "change_vol", "change_ratio",
        "after_share", "after_ratio", "avg_price", "total_share"]


class _Res:
    def __init__(self, rows):
        self._rows = rows

    def __iter__(self):
        return iter(self._rows)

    def all(self):
        return list(self._rows)


class FakeDB:
    def execute(self, stmt, params=None):
        sql = str(stmt)
        if "DISTINCT trade_date" in sql:
            return _Res([(d,) for d in DATES])
        if "FROM stocks" in sql:
            return _Res([(c, f"名{c}") for c in params["codes"]])
        raise AssertionError(sql)


def _row(code, ann, holder, htype, ratio, vol=1e6, in_de="DE"):
    return [f"{code}.SH", ann, holder, htype, in_de, vol, ratio, None, None, 10.0, None]


def _write(tmp_path, rows, year="2026"):
    pd.DataFrame(rows, columns=COLS).to_parquet(tmp_path / f"holdertrade_de_{year}.parquet", index=False)


@pytest.fixture
def patched(monkeypatch, tmp_path):
    r20 = {f"60000{i}": -0.20 for i in range(10)} | {"600003": -0.05}
    monkeypatch.setattr(ms, "EVENTS_DIR", tmp_path)
    monkeypatch.setattr(ms, "_liq_ok", lambda db, as_of, dates, codes: {c: {} for c in codes if c != "600005"})
    monkeypatch.setattr(mi, "_r20", lambda db, as_of, dates, codes: {c: r20[c] for c in codes if c in r20})
    return tmp_path


def test_candidates_window_sum_thresholds_and_order(patched):
    _write(patched, [
        _row("600001", "20261116", "股东甲", "C", 0.6),
        _row("600001", "20261116", "股东甲", "C", 0.6),            # 完全相同的行只算一次
        _row("600001", "20261116", "高管乙", "G", 0.5),            # 同票合计 1.1% → 入选
        _row("600002", "20261114", "股东丙", "P", 3.0),            # 周六公告、周一出信号 → 入选，比例最大排第一
        _row("600003", "20261116", "股东丁", "P", 5.0),            # 公告前没跌够（−5%）→ 剔除
        _row("600004", "20261116", "股东戊", "P", 0.9),            # 合计不足 1% → 剔除
        _row("600005", "20261116", "股东己", "P", 4.0),            # 流动性不达标 → 剔除
        _row("920007", "20261116", "股东庚", "P", 9.0),            # 北交所 → 剔除
        _row("600006", "20261113", "股东辛", "P", 9.0),            # 上一交易日的公告不重复出 → 剔除
        _row("600008", "20261116", "股东壬", "P", 9.0),            # 已持有 → 剔除
        _row("600009", "20261116", "股东癸", "P", 9.0, in_de="IN"),  # 增持不算
    ])
    out = ms.reduce_dip_candidates(FakeDB(), AS_OF, 1.0, -0.10, held={"600008"})
    assert [p["code"] for p in out] == ["600002", "600001"]
    assert out[0]["ann_date"] == "2026-11-14" and out[0]["score"] == out[0]["reduce_ratio"] == 3.0
    assert out[1]["reduce_ratio"] == 1.1 and out[1]["r20"] == -0.20 and out[1]["name"] == "名600001"


def test_candidates_holder_types_only_g_p_c(patched):
    _write(patched, [_row("600001", "20261116", "某机构", "X", 5.0), _row("600002", "20261116", "公司", "C", 1.0)])
    assert [p["code"] for p in ms.reduce_dip_candidates(FakeDB(), AS_OF, 1.0, -0.10, set())] == ["600002"]


def test_candidates_no_data_when_calendar_short(patched):
    class Short(FakeDB):
        def execute(self, stmt, params=None):
            if "DISTINCT trade_date" in str(stmt):
                return _Res([(AS_OF,)])
            return super().execute(stmt, params)

    assert ms.reduce_dip_candidates(Short(), AS_OF, 1.0, -0.10, set()) is None


def test_generate_picks_excludes_held_and_caps_at_five(patched, monkeypatch):
    _write(patched, [_row(f"60000{i}", "20261116", f"股东{i}", "P", 1.0 + i) for i in range(9)])
    monkeypatch.setattr(ms, "OUT_DIR", patched / "picks")
    monkeypatch.setattr(ms, "_held_codes", lambda db, sid, as_of: {"600008"})
    monkeypatch.setattr(ms, "check_daily_basic_staleness", lambda db, as_of: None)
    monkeypatch.setattr("app.services.daily_pick_cap.daily_pick_cap", lambda: 5)
    # 已退出日频：只验证复核恢复时的出票分支，临时放回 STRATEGIES
    monkeypatch.setitem(ms.STRATEGIES, "mid-reduce-dip", ms.RETIRED_STRATEGIES["mid-reduce-dip"])
    res = ms.generate_picks(FakeDB(), AS_OF, strategy_ids=["mid-reduce-dip"], apply_daily_cap=True)
    assert res["mid-reduce-dip"] == 5
    doc = json.loads((patched / "picks" / f"{AS_OF}_mid-reduce-dip.json").read_text())
    # 600008 已持有剔除；600005 流动性剔除；600003 没跌够剔除；其余按比例降序取前 5
    assert [p["code"] for p in doc["picks"]] == ["600007", "600006", "600004", "600002", "600001"]
    assert doc["daily_cap"]["kept_count"] == 5 and doc["daily_cap"]["truncated_codes"] == ["600000"]


def test_paused_from_daily_keeps_definition_card_and_reason(tmp_path, monkeypatch):
    """用户 2026-11-29 决定暂停日频（L-252）：不在现役与每日出票里，定义、指标卡、退出理由保留。"""
    assert "mid-reduce-dip" not in ms.STRATEGIES and "mid-reduce-dip" not in ms.NON_SUE_CULL_PROTECTED
    assert "mid-reduce-dip" in ms.NON_SUE_NEAR_DUP_DEMOTE_REASONS
    assert "暂停日频" in ms.NON_SUE_NEAR_DUP_DEMOTE_REASONS["mid-reduce-dip"]
    assert "mid-reduce-dip" not in {s["id"] for s in ms.strategies_overview("mid", db=None)}
    monkeypatch.setattr(ms, "OUT_DIR", tmp_path / "picks")
    assert ms.generate_picks(None, AS_OF, strategy_ids=["mid-reduce-dip"]) == {}
    meta = ms.RETIRED_STRATEGIES["mid-reduce-dip"]
    assert (meta["kind"], meta["min_reduce_ratio"], meta["max_r20"], meta["hold_days"], meta["schedule"]) == \
        ("reduce_dip", 1.0, -0.10, 20, "daily")
    q = json.loads(ms.METRICS_FILE.read_text())["mid-reduce-dip"]["quality"]
    assert q["standard"] == "§282" and q["R12"]["n"] >= 30 and q["N3"]["n"] >= 30
    p = ms.annotate_pick("mid-reduce-dip", {"code": "600001", "ann_date": "2026-11-16", "reduce_ratio": 1.5, "r20": -0.2})
    assert p["rule_score"] == 1.5 and p["rule_score_better"] == "higher"
    assert "减持" in p["selection_reason"] and "-20.00%" in p["selection_reason"]


def test_paused_strategy_not_expected_in_daily_output_or_goal_metrics():
    from app.services import daily_output_check as doc
    from app.services import goal_metrics as gm

    assert "mid-reduce-dip" not in doc.expected_midlong_strategies()
    assert "mid-reduce-dip" not in doc.expected_midlong_strategies("2026-11-30")
    live = [s for s, m in ms.STRATEGIES.items() if m["horizon"] == "mid"]
    rows = [{"strategy_id": "mid-reduce-dip", "signal_date": "2026-09-01", "code": "600001", "status": "closed",
             "ret": -10.0, "bench_ret": -1.0, "origin": "replay"}]
    g = gm.compute(rows, live, today=__import__("datetime").date(2026, 11, 29),
                   research_rows=[{"strategy_id": "mid-reduce-dip", "signal_date": "2023-01-03", "code": "600001",
                                   "net": 1.0, "bench": 0.0}])
    assert "mid-reduce-dip" not in {p["strategy_id"] for p in g["per_strategy"]} and g["dedup_n"] == 0


def test_readiness_blocks_when_today_not_ingested(tmp_path):
    assert ("holdertrade_de", 0) in sdr.deps_for("mid-reduce-dip")
    _write(tmp_path, [_row("600001", "20261113", "甲", "P", 1.0)])
    bad = sdr.check_holdertrade_de(AS_OF, tmp_path)
    assert not bad["ok"] and bad["latest"] == "2026-11-13" and "11-13" in bad["reason"] and "11-16" in bad["reason"]
    _write(tmp_path, [_row("600001", "20261116", "甲", "P", 1.0), _row("600002", "20261120", "乙", "P", 1.0)])
    ok = sdr.check_holdertrade_de(AS_OF, tmp_path)
    assert ok["ok"] and ok["latest"] == "2026-11-16"  # as_of 之后的公告不算


def test_inspection_reports_lag(tmp_path):
    spec = next(s for s in dq.FILE_DATASETS if s["key"] == "file:midterm/events/holdertrade_de")
    # 暂停日频后没有线上策略读它：仍按交易日查每晚拉取有没有停（计入健康分），最高报黄
    assert spec["mode"] == "daily" and spec["max"] == dq.YELLOW
    assert spec["key"] not in dq.RESEARCH_ONLY_FILE_KEYS
    (tmp_path / "midterm" / "events").mkdir(parents=True)
    open_days = ["2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17"]
    _write(tmp_path / "midterm" / "events", [_row("600001", "20261117", "甲", "P", 1.0)])
    assert dq.check_file_dataset(spec, open_days, "2026-11-17", base=tmp_path)["severity"] == dq.GREEN
    _write(tmp_path / "midterm" / "events", [_row("600001", "20261116", "甲", "P", 1.0)])
    assert dq.check_file_dataset(spec, open_days, "2026-11-17", base=tmp_path)["severity"] == dq.YELLOW
    _write(tmp_path / "midterm" / "events", [_row("600001", "20261113", "甲", "P", 1.0)])
    assert dq.check_file_dataset(spec, open_days, "2026-11-17", base=tmp_path)["severity"] == dq.YELLOW


@pytest.fixture
def alerts(monkeypatch):
    got = []
    monkeypatch.setattr("app.core.alerts.emit_alert", lambda kind, key, msg, **kw: got.append((kind, key, msg)) or True)
    return got


def test_refresh_merges_dedupes_and_counts_today(tmp_path, monkeypatch, alerts):
    _write(tmp_path, [_row("600001", "20261113", "甲", "P", 1.0)])
    new = pd.DataFrame([_row("600001", "20261113", "甲", "P", 1.0), _row("600002", "20261116", "乙", "C", 2.0)], columns=COLS)
    calls = []
    monkeypatch.setattr("app.services.midterm_service._pro_fetch_with_wait",
                        lambda api, label, **kw: calls.append((api, kw)) or new)
    out = hr.refresh(AS_OF, True, events_dir=tmp_path)
    assert calls == [("stk_holdertrade", {"start_date": "20261106", "end_date": "20261116", "trade_type": "DE"})]
    assert out["status"] == "completed" and out["today_rows"] == 1 and out["added"] == {"2026": 1}
    assert len(pd.read_parquet(tmp_path / "holdertrade_de_2026.parquet")) == 2
    assert not alerts


def test_refresh_alerts_on_failure_and_empty_open_day(tmp_path, monkeypatch, alerts):
    monkeypatch.setattr("app.services.midterm_service._pro_fetch_with_wait", lambda api, label, **kw: None)
    assert hr.refresh(AS_OF, True, events_dir=tmp_path)["status"] == "failed"
    assert alerts[-1][0] == "holdertrade_de_refresh_failed"
    old = pd.DataFrame([_row("600001", "20261113", "甲", "P", 1.0)], columns=COLS)
    monkeypatch.setattr("app.services.midterm_service._pro_fetch_with_wait", lambda api, label, **kw: old)
    assert hr.refresh(AS_OF, True, events_dir=tmp_path)["status"] == "empty"
    assert alerts[-1][0] == "holdertrade_de_refresh_empty" and "0 行" in alerts[-1][2]
    n = len(alerts)
    assert hr.refresh(AS_OF, False, events_dir=tmp_path)["status"] == "completed"  # 非交易日 0 行不告警
    assert len(alerts) == n


def test_refresh_splits_window_near_row_cap(tmp_path, monkeypatch, alerts):
    monkeypatch.setattr(hr, "ROW_CAP", 2)
    monkeypatch.setattr(hr, "SPLIT_SLEEP_SECONDS", 0)
    seen = []

    def fake(api, label, **kw):
        seen.append((kw["start_date"], kw["end_date"]))
        if kw["start_date"] == kw["end_date"] or len(seen) > 1:
            return pd.DataFrame([_row("600001", kw["end_date"], "甲", "P", 1.0)], columns=COLS)
        return pd.DataFrame([_row("600001", "20261116", "甲", "P", 1.0)] * 2, columns=COLS)

    monkeypatch.setattr("app.services.midterm_service._pro_fetch_with_wait", fake)
    out = hr.refresh(AS_OF, True, events_dir=tmp_path, lookback_days=2)
    assert seen[0] == ("20261114", "20261116") and len(seen) == 3 and out["status"] == "completed"


def test_scheduler_runs_refresh_before_late_repick():
    import inspect

    from app.services import scheduler_service as ss

    src = inspect.getsource(ss)
    i_ref = src.index('result["holdertrade_de_refresh"] = _refresh_holdertrade_de(db, task_id)')
    i_rep = src.index('result["late_repick"] = asyncio.run(_late_repair_repick(db, task_id))')
    assert i_ref < i_rep
