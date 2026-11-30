"""L-256 加 ma60_below_1 行情闸门的 4 条中线：按闸门后的逐笔重写 midterm_backtest_metrics.json 的指标卡。

逐笔（全部笔，不是独有）：
- 研究段 2022-04～2025-09：data/midterm/fullhist_research_trades.parquet 里该策略的行（已按闸门过滤；mid-repurchase-plan 来自
  output/halfyear_20261129/rp_rebuild.parquet），net 已扣 0.07%，bench 为同持有期 EWALL.A。
- 生产段 2025-10-20 起：生产 picks 目录（带闸门的 replay + 落在闸门开着日子的 live）按 _realize 结算，net 为生产 0.27% 成本口径，
  为与研究段同口径，每笔加回 0.20 后按 0.07% 计。
2022-04 之前没有闸门后的逐笔，卡片只有 W0 起 5 段 + N3。回撤口径同 unlock_dip_onboard_metrics（每笔 1/20 仓位、平仓日累加、不复利）。

用法：python market_gate_onboard_metrics.py [--dry]
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.db.session import SessionLocal  # noqa: E402
from app.services import horizon_analytics as ha  # noqa: E402
from app.services import midterm_service as ms  # noqa: E402
from s282_quality import overall_label, tail_metrics, verdict  # noqa: E402
from s309_excess_hs300 import idx_returns, load_hs300, summarize  # noqa: E402

GATED = ["mid-repurchase-plan", "mid-repurchase-plan-underreact", "mid-unlock-dip", "mid-smallcap-reversal-weekly"]
RESEARCH = ROOT / "data/midterm/fullhist_research_trades.parquet"
PROD_START = "2025-10-01"
PROD_EXTRA_COST = 0.20  # 生产 0.27% − 研究 0.07%
PHASES = {
    "W0 2022-04~2023-03": ("2022-04-01", "2023-03-31"),
    "W00 2023-04~12": ("2023-04-01", "2023-12-31"),
    "W1 2024": ("2024-01-01", "2024-12-31"),
    "W2 2025-01~09": ("2025-01-01", "2025-09-30"),
    "R12 2025-10~2026-10": ("2025-10-01", "2026-10-31"),
    "N3 2024-01~2026-10": ("2024-01-01", "2026-10-31"),
}


def _mdd(d: pd.DataFrame) -> float:
    eq = 1 + d.groupby("exit")["net"].sum().sort_index().cumsum() / 100 / 20
    return round(float((eq / eq.cummax() - 1).min() * 100), 1) if len(d) else 0.0


def _stats(d: pd.DataFrame, hold: int) -> dict:
    r = d["net"]
    if not len(r):
        return {"n": 0.0, "win": None, "avg": None, "pf": None, "days": float(hold), "tot": 0.0, "mdd": 0.0,
                "bench": None, "excess": None, "ex_win": None}
    pos, neg = r[r > 0].sum(), -r[r <= 0].sum()
    # tot 与其它中线策略同口径：每笔 1/20 仓位、平仓日累加（无复利），即逐笔收益和 /20。
    # 直接写 r.sum() 会让页面「组合收益」虚高 20 倍（228 笔 sum 902.9 实为约 45%），并污染综合分排名。
    return {"n": float(len(d)), "win": round(float((r > 0).mean() * 100), 1), "avg": round(float(r.mean()), 2),
            "pf": round(float(pos / neg), 2) if neg > 0 else None, "days": float(hold),
            "tot": round(float(r.sum()) / 20, 1), "mdd": _mdd(d),
            "bench": round(float(d["bench"].mean()), 2), "excess": round(float((d["net"] - d["bench"]).mean()), 2),
            "ex_win": round(float(((d["net"] - d["bench"]) > 0).mean() * 100), 1)}


def trades(db, sid: str) -> pd.DataFrame:
    hold = ms._hold(sid)
    res = pd.read_parquet(RESEARCH)
    res = res[(res.strategy_id == sid) & (res.signal_date < PROD_START)][["signal_date", "code", "net", "bench"]].copy()
    rows = []
    for b in ms._load_batches(db, ms._pick_files(sid, None)):
        for p in b["picks"]:
            rows.append({"strategy_id": sid, "signal_date": b["signal_date"], "hold_days": b["hold_days"], **p})
    ha._attach_benchmark(db, rows)
    prod = pd.DataFrame([{"signal_date": r["signal_date"], "code": r["code"], "net": r["ret"] + PROD_EXTRA_COST,
                          "bench": r["bench_ret"] + PROD_EXTRA_COST, "exit": r["exit_date"]}
                         for r in rows if r.get("status") == "closed" and r.get("bench_ret") is not None
                         and r["signal_date"] >= PROD_START])
    ix = load_hs300()
    days = list(ix.index)
    # 研究段没有卖出日：卖出日 = 信号日后第 hold+1 个交易日（次日买入、持 hold 日，近似不含跌停顺延）
    res["exit"] = [days[min(len(days) - 1, next(i for i, x in enumerate(days) if x > s) + hold)] for s in res["signal_date"]]
    t = pd.concat([res, prod], ignore_index=True).rename(columns={"signal_date": "sd"})
    t["entry"] = [days[next(i for i, x in enumerate(days) if x > s)] for s in t["sd"]]
    return t.sort_values(["sd", "code"]).reset_index(drop=True)


def card(db, sid: str, old: dict) -> dict:
    hold = ms._hold(sid)
    t = trades(db, sid)
    phases = {k: _stats(t[t["sd"].between(a, b)], hold) for k, (a, b) in PHASES.items()}
    ix = load_hs300()
    q = {"standard": "§282", "basis": f"L-256：{ms.STRATEGIES[sid]['name']}，加 ma60_below_1 行情闸门后的逐笔；扣0.07%税费"}
    for w, pk in (("R12", "R12 2025-10~2026-10"), ("N3", "N3 2024-01~2026-10")):
        a, b = PHASES[pk]
        d = t[t["sd"].between(a, b)]
        tm = tail_metrics(d["net"].tolist())
        m = phases[pk]
        q[w] = {"n": tm["n"], "avg": m["avg"], "pf": m["pf"], "mdd": m["mdd"], "win": m["win"], "streak": tm["streak"],
                "median": round(tm["median"], 2), "trim5": round(tm["trim5"], 2), "trim_both5": round(tm["trim_both5"], 2),
                "top10_share": None if tm["top10_share"] is None else round(tm["top10_share"], 3),
                "top10_red": tm["top10_red"], "label": tm["label"], "robust": tm["robust"], "excess": m["excess"],
                **summarize(d["net"].tolist(), idx_returns(ix, d["entry"], d["exit"], "open"))}
    p = {k.split()[0]: v["avg"] for k, v in phases.items() if not k.startswith("N3")}
    pv = {k: (v if v is not None else 0.0) for k, v in p.items()}
    v = verdict("mid", q["R12"], q["N3"], pv)
    q.update({"label": overall_label(q["R12"], q["N3"]), "pass": v["pass"], "fail": v["fail"],
              "pos_phases": v["pos_phases"], "n_phases": v["n_phases"], "bear": {"W0": p["W0"], "W00": p["W00"]},
              "phase_avg": p, "label_rule": "§285：两头各去5%后均值>0 且 中位数>0（R12、N3 都满足才是稳健型）",
              "hs300_basis": "逐笔：策略净收益(已扣0.07%) − 同持有期沪深300（买入日开盘→卖出日开盘，不扣成本）；§309，只展示"})
    r12, n3 = phases["R12 2025-10~2026-10"], phases["N3 2024-01~2026-10"]
    ex = " / ".join(f"{k.split()[0]} {v['excess']:+.2f}" for k, v in phases.items()
                    if not k.startswith("N3") and v["excess"] is not None)
    entry = {k: v for k, v in old.items() if k == "backtest_position_caps"}
    entry.update({
        "recent_12m": r12, "phases": phases,
        "config": ("L-256 行情闸门 ma60_below_1（信号日全市场等权指数收盘/MA60<1 才出票）。研究段 2022-04～2025-09 取 "
                   "fullhist_research_trades.parquet 按闸门过滤的逐笔；2025-10 起取带闸门的 replay 与闸门开着日子的实盘批次。"
                   f"闸门前的旧卡：{old.get('config', '')[:120]}"),
        "window": "2022-04~2026-10 分阶段（闸门后的逐笔从 2022-04 起，无 P19~P21）",
        "generated": "2026-11-29",
        "note": (f"成本0.07%/笔；开盘涨停不买、跌停封死顺延卖出；回撤按每笔 1/20 仓位、平仓日累加。对全市场等权 EWALL.A 超额 {ex}。"
                 f"最近12个月 {int(r12['n'])} 笔 {r12['avg']:+.2f}%/笔；近3年 {int(n3['n'])} 笔 {n3['avg']:+.2f}%/笔。"
                 "只在全市场等权指数低于 60 日均线的信号日出票（L-256），其余日子不出票；闸门是看了逐年结果后决定加在这一族上的，"
                 f"2027 年起的实盘单独跟踪。§282 绝对收益卡{'达标' if v['pass'] else '不达标（' + '、'.join(v['fail']) + '）'}，如实保留。"),
        "quality": q,
    })
    return entry


def main(dry: bool) -> None:
    db = SessionLocal()
    mt = json.loads(ms.METRICS_FILE.read_text())
    for sid in GATED:
        e = card(db, sid, mt.get(sid, {}))
        print(sid, json.dumps({"R12": e["recent_12m"], "N3": e["phases"]["N3 2024-01~2026-10"],
                               "phase_avg": e["quality"]["phase_avg"], "fail": e["quality"]["fail"]}, ensure_ascii=False))
        mt[sid] = e
    if not dry:
        ms.METRICS_FILE.write_text(json.dumps(mt, ensure_ascii=False, indent=1))
        print("written", ms.METRICS_FILE)


if __name__ == "__main__":
    main(dry="--dry" in sys.argv[1:])
