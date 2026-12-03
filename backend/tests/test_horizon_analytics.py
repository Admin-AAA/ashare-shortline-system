"""中长线只读分析：交易明细平铺、诊断指标、运行记录、来源分类（不连库、不联网）。"""
import datetime as dt
import json

from app.services import horizon_analytics as ha
from app.services import midterm_service as ms


def _write(d, name, payload):
    (d / name).write_text(json.dumps(payload, ensure_ascii=False))


def _setup(tmp_path, monkeypatch, realized):
    picks = tmp_path / "picks"
    picks.mkdir()
    monkeypatch.setattr(ms, "OUT_DIR", picks)
    _write(picks, "2026-09-01_mid-repurchase-plan-underreact.json", {"strategy_id": "mid-repurchase-plan-underreact", "signal_date": "2026-09-01",
           "origin": "replay", "picks": [{"code": "A", "ratio": 0.01}, {"code": "B", "ratio": 0.01}]})
    _write(picks, "2026-09-04_mid-small-cap-weekly.json", {"strategy_id": "mid-small-cap-weekly", "signal_date": "2026-09-04",
           "picks": [{"code": "C", "total_mv": 1e5}]})
    _write(picks, "2026-10-16_mid-repurchase-plan-underreact.json", {"strategy_id": "mid-repurchase-plan-underreact", "signal_date": "2026-10-16",
           "picks": [{"code": "D", "ratio": 0.01}, {"code": "E", "ratio": 0.01}]})
    _write(picks, "2026-10-16_long-dividend-lowvol.json", {"strategy_id": "long-dividend-lowvol", "signal_date": "2026-10-16",
           "picks": [{"code": "F", "ratio": 0.02}]})
    status = tmp_path / "status"
    status.mkdir()
    _write(status, "2026-10-16.json", {
        "mid-repurchase-plan-underreact": {"status": "ok", "raw": 2, "recorded_at": "2026-10-16T10:00:00Z"},
        "mid-forecast-preincrease-vol": {"status": "slots_full", "raw": {"skipped": "slots_full", "held": 25}},
        "long-dividend-lowvol": {"status": "ok", "raw": 1},
    })
    monkeypatch.setattr(ms, "_realize", lambda db, c, d, h: dict(realized[c]))


REALIZED = {
    "A": {"status": "closed", "ret": 10.0, "days": 20},
    "B": {"status": "closed", "ret": -5.0, "days": 21, "exit_delayed_days": 1},
    "C": {"status": "closed", "ret": 4.0, "days": 20},
    "D": {"status": "holding", "ret": 3.0, "days": 3},
    "E": {"status": "skipped", "cancel_code": "limit_up_open", "reason": "开盘涨停买不进"},
    "F": {"status": "pending"},
}


def test_trades_flatten_and_origin(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, REALIZED)
    rows = ha.trades(None, "mid")
    assert [r["code"] for r in rows] == ["D", "E", "C", "A", "B"]
    origin = {r["code"]: r["origin"] for r in rows}
    # 有 origin=replay → 回放；无 origin 但 status 有当天运行记录 → 实盘；都没有 → 旧文件，不当实盘
    assert origin == {"A": "replay", "B": "replay", "C": "legacy", "D": "live", "E": "live"}
    assert rows[0]["strategy_name"] and rows[0]["hold_days"] == 20 and rows[0]["selection_rank"] == 1
    assert [r["code"] for r in ha.trades(None, "mid", origin="replay")] == ["A", "B"]
    assert [r["code"] for r in ha.trades(None, "long")] == ["F"]


def test_stats_definitions():
    s = ha.stats([{"status": "closed", "ret": 10.0, "days": 20}, {"status": "closed", "ret": 6.0, "days": 20},
                  {"status": "closed", "ret": -4.0, "days": 22, "exit_delayed_days": 2},
                  {"status": "holding", "ret": 50.0}, {"status": "skipped"}, {"status": "pending"}])
    assert s["n"] == 3 and s["win_rate"] == 66.7 and s["avg_ret"] == 4.0 and s["median_ret"] == 6.0
    assert s["pl_ratio"] == 2.0          # 平均盈利 8 / 平均亏损 4
    assert s["profit_factor"] == 4.0     # 盈利总和 16 / 亏损总和 4
    assert s["max_loss"] == -4.0 and s["delayed_exit"] == 1
    assert (s["holding"], s["skipped"], s["pending"], s["total_picks"]) == (1, 1, 1, 6)
    empty = ha.stats([])
    assert empty["n"] == 0 and empty["win_rate"] is None and empty["profit_factor"] is None
    # 账户组合口径只走 overlap_portfolio（交易日历）；按信号日为轴的 portfolio_* 不得回到 stats（L-203 2026-11-27 修订）。
    assert not [k for k in s if k.startswith("portfolio_") or k in ("capital_utilization_pct", "max_concurrent_batches")]


def test_metrics_overlap_portfolios_only_for_mid_with_benchmark(monkeypatch):
    """组合视图只在中线、且拿得到 EWALL.A 日历时给出；口径细节见 test_overlap_portfolio。"""
    from app.services import market_benchmark

    cal = [f"2026-03-{d:02d}" for d in range(2, 31)]
    monkeypatch.setattr(market_benchmark, "equal_weight_curve", lambda db: (cal, {d: 0.0 for d in cal}))
    rows = [{"signal_date": cal[0], "code": c, "name": c, "strategy_id": sid, "strategy_name": sid, "status": "closed",
             "entry_date": cal[1], "exit_date": cal[21], "ret": 1.0, "ret_includes_cost": True, "hold_days": 20,
             "origin": "replay", "overlap_count": 2 if c == "A" else 1, "excess_ret": 0.5, "bench_ret": 0.5}
            for c, sid in (("A", "s1"), ("A", "s2"), ("B", "s1"))]
    db = object()
    m = ha.metrics(db, "mid", rows=rows)
    assert m["overlap_portfolios"]["eligible_picks"] == 3 and m["overlap_portfolios"]["eligible_signals"] == 2
    assert m["overlap_portfolios"]["recent_days"][0]["shared"][0]["code"] == "A"
    assert ha.metrics(db, "long", rows=rows)["overlap_portfolios"] is None
    assert ha.metrics(None, "mid", rows=rows)["overlap_portfolios"] is None
    monkeypatch.setattr(market_benchmark, "equal_weight_curve", lambda db: ([], {}))
    assert ha.metrics(db, "mid", rows=rows)["overlap_portfolios"] is None


def test_metrics_breakdowns(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, REALIZED)
    m = ha.metrics(None, "mid")
    assert m["overview"]["n"] == 3 and m["overview"]["holding"] == 1
    assert m["by_origin"]["replay"]["n"] == 2 and m["by_origin"]["legacy"]["n"] == 1 and m["by_origin"]["live"]["n"] == 0
    by = {s["strategy_id"]: s for s in m["by_strategy"]}
    assert set(by) == {k for k, v in ms.STRATEGIES.items() if v["horizon"] == "mid"}
    assert by["mid-repurchase-plan-underreact"]["n"] == 2 and by["mid-dividend-increase"]["n"] == 0
    top = {x["k"]: x for x in m["top_k"]}
    assert top[1]["n"] == 2 and top[10]["n"] == 3    # A(排名1) C(排名1)；B 排名2
    assert [x["month"] for x in m["by_month"]] == ["2026-10", "2026-09"]
    # 同日同票同推策略数：夹具里每只票只被一个策略推；四桶 n 之和 = 已平仓 n；去重信号数 = 全部 pick 数
    assert [b["bucket"] for b in m["by_overlap"]] == ["1 个策略", "2 个策略", "3-4 个策略", "≥5 个策略"]
    assert [b["n"] for b in m["by_overlap"]] == [3, 0, 0, 0] and m["distinct_signals"] == 5  # mid 五只票（F 是长线）
    assert all(r["overlap_count"] == 1 for r in ha.trades(None, "mid"))
    # db=None（纯文件口径）不附基准
    assert m["overview"]["bench_n"] == 0 and m["overview"]["excess_avg_ret"] is None
    assert ha.metrics(None, "mid", origin="replay")["overview"]["n"] == 2
    w = ha.metrics(None, "mid", window_days=30, today=dt.date(2026, 10, 21))
    assert w["window_start"] == "2026-09-21" and w["overview"]["n"] == 0 and w["overview"]["holding"] == 1


def test_portrait_realized_12m_drops_older_signal_dates(tmp_path, monkeypatch):
    """画像条窗口按信号日近 365 天；全历史 overview 仍含更早的已平仓。调用方 window_days 不缩小这一块。"""
    _setup(tmp_path, monkeypatch, REALIZED)
    _write(ms.OUT_DIR, "2024-01-02_mid-repurchase-plan-underreact.json", {
        "strategy_id": "mid-repurchase-plan-underreact", "signal_date": "2024-01-02", "origin": "replay",
        "picks": [{"code": "OLD", "ratio": 0.01}],
    })
    realized = {**REALIZED, "OLD": {"status": "closed", "ret": 99.0, "days": 20}}
    monkeypatch.setattr(ms, "_realize", lambda db, c, d, h: dict(realized[c]))
    today = dt.date(2026, 10, 21)
    m = ha.metrics(None, "mid", today=today)
    assert m["overview"]["n"] == 4  # A B C OLD 已平仓；D 持有、E 取消不计入
    full = {s["strategy_id"]: s for s in m["by_strategy"]}
    assert full["mid-repurchase-plan-underreact"]["n"] == 3  # A B + OLD

    p = m["portrait_realized_12m"]
    assert p["window_days"] == 365 and p["window_basis"] == "signal_date"
    assert p["window_start"] == "2025-10-21" and p["window_end"] == "2026-10-21"
    assert "信号日" in p["note"]
    by = {s["strategy_id"]: s for s in p["by_strategy"]}
    assert by["mid-repurchase-plan-underreact"]["n"] == 2  # 2026-09-01 的 A、B；2024-01-02 的 OLD 在窗口外
    assert by["mid-repurchase-plan-underreact"]["avg_ret"] == 2.5
    assert p["by_origin"]["replay"]["n"] == 2 and p["by_origin"]["live"]["n"] == 0

    narrowed = ha.metrics(None, "mid", window_days=30, today=today)
    assert narrowed["overview"]["n"] == 0 and narrowed["window_start"] == "2026-09-21"
    still = {s["strategy_id"]: s for s in narrowed["portrait_realized_12m"]["by_strategy"]}
    assert still["mid-repurchase-plan-underreact"]["n"] == 2
    assert narrowed["portrait_realized_12m"]["window_start"] == "2025-10-21"
    live_only = {s["strategy_id"]: s for s in p["by_strategy_live"]}
    assert live_only["mid-repurchase-plan-underreact"]["n"] == 0


def test_portrait_live_series_excludes_replay(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, REALIZED)
    _write(ms.OUT_DIR, "2026-10-02_mid-repurchase-plan-underreact.json", {
        "strategy_id": "mid-repurchase-plan-underreact", "signal_date": "2026-10-02",
        "picks": [{"code": "LIV", "ratio": 0.01}],
    })
    _write(ms.OUT_DIR.parent / "status", "2026-10-02.json", {
        "mid-repurchase-plan-underreact": {"status": "ok", "raw": 1, "recorded_at": "2026-10-02T10:00:00Z"},
    })
    realized = {**REALIZED, "LIV": {"status": "closed", "ret": 1.0, "days": 20}}
    monkeypatch.setattr(ms, "_realize", lambda db, c, d, h: dict(realized[c]))
    p = ha.metrics(None, "mid", today=dt.date(2026, 10, 21))["portrait_realized_12m"]
    by = {s["strategy_id"]: s for s in p["by_strategy"]}
    live = {s["strategy_id"]: s for s in p["by_strategy_live"]}
    assert p["by_origin"]["live"]["n"] == 1
    assert by["mid-repurchase-plan-underreact"]["n"] == 3  # 回放 A/B + 实盘 LIV
    assert live["mid-repurchase-plan-underreact"]["n"] == 1 and live["mid-repurchase-plan-underreact"]["avg_ret"] == 1.0


def test_portrait_live_mark_is_entered_current_return_without_replay():
    """前瞻格把持有中浮动算进均值和中位数；待买入、取消、回放、窗口外都不进这个样本。已平仓 n 仍不含浮动。"""
    plan = "mid-repurchase-plan"
    name = "回购预案事件（金额≥市值0.5%，持20日）"

    def row(origin, status, ret, signal_date, code):
        return {
            "origin": origin, "status": status, "ret": ret, "signal_date": signal_date, "code": code,
            "strategy_id": plan, "strategy_name": name, "hold_days": 20,
        }

    rows = [
        row("live", "closed", -8.0, "2026-06-01", "A"),
        row("live", "closed", -2.0, "2026-07-01", "B"),
        row("live", "holding", 4.0, "2026-11-20", "D"),
        row("live", "pending", 0.0, "2026-12-01", "E"),
        row("live", "skipped", 0.0, "2026-08-01", "S"),
        row("replay", "closed", 99.0, "2026-05-01", "F"),
        row("replay", "holding", 50.0, "2026-11-01", "G"),
        row("live", "closed", 100.0, "2024-01-02", "OLD"),
    ]
    p = ha.portrait_realized_12m(rows, "mid", today=dt.date(2026, 12, 3))
    live = {s["strategy_id"]: s for s in p["by_strategy_live"]}
    mark = live[plan]["mark"]
    assert mark["n"] == 3 and mark["closed_n"] == 2 and mark["floating_n"] == 1 and mark["pending_n"] == 1
    assert mark["avg_ret"] == -2.0 and mark["median_ret"] == -2.0
    assert live[plan]["n"] == 2 and live[plan]["avg_ret"] == -5.0
    mixed = {s["strategy_id"]: s for s in p["by_strategy"]}
    assert "mark" not in mixed[plan]
    assert mixed[plan]["n"] == 3  # 两笔实盘已平仓 + 回放已平仓；浮动和待买入仍不在已平仓 n 里
    assert p["by_origin"]["live"]["n"] == 2 and p["by_origin"]["live"]["holding"] == 1
    assert "浮动" in p["note"] and "回放不进 mark" in p["note"]


def test_live_closed_coverage_is_the_closed_live_sample_only():
    """诊断页并排的实盘已平仓要带上实际覆盖：信号日只取已平仓实盘，持有中另计，回放/补跑/盘中浮动都不混进来。"""
    plan = "回购预案事件（金额≥市值0.5%，持20日）"
    rows = [
        {"origin": "live", "status": "closed", "ret": -8.0, "signal_date": "2026-10-16", "code": "A",
         "strategy_id": "mid-repurchase-plan", "strategy_name": plan, "hold_days": 20},
        {"origin": "live", "status": "closed", "ret": -2.0, "signal_date": "2026-11-12", "code": "B",
         "strategy_id": "mid-repurchase-plan", "strategy_name": plan, "hold_days": 20},
        {"origin": "live", "status": "closed", "ret": 1.0, "signal_date": "2026-10-20", "code": "C",
         "strategy_id": "mid-repurchase-underreact", "strategy_name": "回购预案弱反应（金额≥市值0.5%，持5日）", "hold_days": 5},
        {"origin": "live", "status": "closed", "ret": None, "signal_date": "2026-10-01", "code": "Z",
         "strategy_id": "mid-repurchase-plan", "strategy_name": plan, "hold_days": 20},
        {"origin": "live", "status": "holding", "ret": 40.0, "signal_date": "2026-11-20", "code": "D", "mark_price": 99.0,
         "strategy_id": "mid-repurchase-plan", "strategy_name": plan, "hold_days": 20},
        {"origin": "live", "status": "pending", "signal_date": "2026-11-28", "code": "E",
         "strategy_id": "mid-reduce-dip", "strategy_name": "大比例减持公告×公告前已跌（持20日）", "hold_days": 20},
        {"origin": "replay", "status": "closed", "ret": 9.0, "signal_date": "2024-01-02", "code": "F",
         "strategy_id": "mid-small-cap-weekly", "strategy_name": "小市值周度分批（小盘趋势过滤）", "hold_days": 20},
        {"origin": "late", "status": "closed", "ret": 4.0, "signal_date": "2026-10-18", "code": "G",
         "strategy_id": "mid-repurchase-plan", "strategy_name": plan, "hold_days": 20},
    ]
    m = ha.metrics(None, "mid", rows=rows)
    c = m["live_closed_coverage"]
    assert c["n"] == 3 == m["by_origin"]["live"]["n"]
    assert c["open_count"] == 1 == m["by_origin"]["live"]["holding"]
    assert c["basis"] == "signal_date"
    assert c["first_signal"] == "2026-10-16" and c["last_signal"] == "2026-11-12"
    assert [s["strategy_id"] for s in c["strategies"]] == ["mid-repurchase-plan", "mid-repurchase-underreact"]
    assert [s["n"] for s in c["strategies"]] == [2, 1]
    assert "avg_ret" not in c and "mark_price" not in c
    # 持有中的浮动收益不进入已平仓均值
    assert m["by_origin"]["live"]["avg_ret"] == round((-8.0 + -2.0 + 1.0) / 3, 2)

    narrowed = ha.metrics(None, "mid", rows=rows, window_days=20, today=dt.date(2026, 11, 30))
    assert narrowed["window_start"] == "2026-11-10"
    cw = narrowed["live_closed_coverage"]
    assert cw["n"] == 1 and cw["first_signal"] == "2026-11-12" and cw["last_signal"] == "2026-11-12"
    assert cw["open_count"] == 1 and cw["strategies"][0]["strategy_id"] == "mid-repurchase-plan"
    # origin 查询只改总览，不改并排用的实盘覆盖
    replay_view = ha.metrics(None, "mid", rows=rows, origin="replay")
    assert replay_view["overview"]["n"] == 1
    assert replay_view["live_closed_coverage"]["n"] == 3

    empty = ha.live_closed_coverage([])
    assert empty["n"] == 0 and empty["open_count"] == 0 and empty["first_signal"] is None and empty["strategies"] == []


def test_runs(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, REALIZED)
    days = ha.runs("mid")
    assert len(days) == 1 and days[0]["date"] == "2026-10-16"
    items = {i["strategy_id"]: i for i in days[0]["items"]}
    assert items["mid-repurchase-plan-underreact"]["picks"] == 2 and items["mid-forecast-preincrease-vol"]["detail"] == "slots_full"
    assert "long-dividend-lowvol" not in items
    assert [i["strategy_id"] for i in ha.runs("long")[0]["items"]] == ["long-dividend-lowvol"]


def test_trades_result_is_cached_and_cache_can_be_cleared(tmp_path, monkeypatch):
    """复盘页同时打 /trades 与 /metrics，后者内部又调一次 trades；1728 个 pick 文件
    全量解析不该在一次页面加载里做两遍。"""
    calls = {"n": 0}
    original = ms._load_batches

    def counting(db, files):
        calls["n"] += 1
        return original(db, files)

    monkeypatch.setattr(ms, "_load_batches", counting)
    ha.clear_trades_cache()
    _setup(tmp_path, monkeypatch, REALIZED)

    first = ha.trades(None, "mid")
    second = ha.trades(None, "mid")
    assert calls["n"] == 1          # 第二次走缓存
    assert first == second

    ha.clear_trades_cache()          # 新批次落盘 / 口径变更后必须能失效
    ha.trades(None, "mid")
    assert calls["n"] == 2
