"""给短线上线但未进 §282 抽样的两条（rsi6-capitulation、volume-platform-breakout）算近12个月风格标签。

只有 12m 面板可用（EXT/W0/W00 面板未生成），所以只给 R12 段的 robust/label，页面标注「仅近12个月」。
不编造 N3：N3 需要 2024 起回放面板，等补齐后再由 research_s282_short_quality.py 统一算。
"""
from __future__ import annotations
import gc, json, os, statistics, sys
from collections import defaultdict
from pathlib import Path
os.environ.pop("ASHARE_RESEARCH_EXTRA_SKILLS", None)
B = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(B)); sys.path.insert(0, str(B / "scripts/midterm"))
import app.services.backtest.policy_experiment as PE
from app.db.session import SessionLocal
from app.engine.production_policy import SelectionPolicyContext, evaluate_selection_policy, load_production_selection_policy
from app.services.standalone_strategies import standalone_selection_policy
from scripts.research_entry_rule_panel import RULES
from scripts.research_round2_single_skill_eval import _register_only
from scripts.research_stability_gates import panels
from scripts.research_exit_resim import fetch_bars, variant, Day
from scripts.research_tiebreak import LIVE_DAY, tiebreak

_LIVE = dict(LIVE_DAY)
_LIVE.setdefault("rsi6-capitulation", lambda ms: False)
_LIVE.setdefault("volume-platform-breakout", lambda ms: False)
from scripts.research_trend_regime_gate import CARD
from scripts.midterm.s282_quality import tail_metrics

SIDS = ("rsi6-capitulation", "volume-platform-breakout")
NSEED = 20
OUT = B / "output/research/s282/short_quality_r12_extra.json"


def _d(x): return str(x)[:10].replace("-", "")


def one(rows):
    seq = [r["net"] for r in sorted(rows, key=lambda r: (r["ex"] or "", r["dt"], r["code"]))]
    if not seq:
        return None
    t = tail_metrics(seq)
    return {"n": len(seq), "avg": round(statistics.fmean(seq), 3), "median": round(t["median"], 3),
            "trim_both5": round(t["trim_both5"], 3) if t["trim_both5"] is not None else None,
            "trim5": round(t["trim5"], 3) if t["trim5"] is not None else None,
            "top10_share": t["top10_share"], "robust": t["robust"], "label": t["label"]}


def main():
    base_pol = load_production_selection_policy()
    assert base_pol.version == 27, base_pol.version
    ep = variant()
    lim = ep.entry_lookahead_days + ep.horizon_days + 2
    names = ["base"] + [f"rnd{i}" for i in range(NSEED)]
    out = {}
    with SessionLocal() as db:
        for sid in SIDS:
            pw = panels(sid)
            if "12m" not in pw:
                print("MISSING 12m", sid, flush=True); continue
            pol = standalone_selection_policy(base_pol, sid, 3)
            p = json.loads(pw["12m"].read_text())
            _register_only(p)
            days = [d["signal_date"] for d in p["days"]]
            cards = {(d["signal_date"], c["code"]): c for d in p["days"] for c in d["cards"]}
            base = RULES[f"only:{sid}"]
            rows_by = {}
            for v in names:
                rows = []
                for day in p["days"]:
                    if _LIVE[sid](day["market_snapshot"]):
                        continue
                    cs = base([dict(c) for c in day["cards"]], day)
                    if sid in CARD:
                        cs = [c for c in cs if CARD[sid](c)]
                    cs = tiebreak(cs, v, day["signal_date"])
                    if not cs:
                        continue
                    r = evaluate_selection_policy(cs, SelectionPolicyContext(
                        score_line=72.0, output_count=3, market_snapshot=dict(day["market_snapshot"]),
                        risk_template="balanced", same_day_industry_counts=day["same_day_industry_counts"],
                        same_day_recommendation_count=day["same_day_recommendation_count"]), pol)
                    for c in r.recommendations:
                        code = str(c.get("code"))
                        if day["net_by_code"].get(code) is None:
                            continue
                        rows.append({"sid": sid, "dt": day["signal_date"], "code": code})
                rows_by[v] = rows
            need = defaultdict(set)
            for rows in rows_by.values():
                for r in rows:
                    need[r["dt"]].add(r["code"])
            bars = fetch_bars(db, need)
            del p
            sim = {}
            picks = {v: [] for v in names}
            for v in names:
                for r in rows_by[v]:
                    k = (r["dt"], r["code"])
                    if k not in sim:
                        day = Day(); day.signal_date = r["dt"]
                        day.outcome_bars = {r["code"]: tuple(bars[r["dt"]].get(r["code"], ())[:lim])}
                        tr = (PE._simulate_card(day, cards[k], ep) or {}).get("trade")
                        sim[k] = ((float(tr.net_return_pct), _d(tr.entry_date), _d(tr.exit_date))
                                  if tr and tr.executed and tr.exit_date else None)
                    s = sim[k]
                    r["net"], r["en"], r["ex"] = (s if s else (None, None, None))
                    picks[v].append(r)
            base_rows = [r for r in picks["base"] if r["net"] is not None]
            per = [one([r for r in picks[v] if r["net"] is not None]) for v in names]
            per = [x for x in per if x]
            # 21 次抽样取均值（同 §282）
            agg = {}
            for k in ("n", "avg", "median", "trim_both5", "trim5"):
                vals = [x[k] for x in per if x[k] is not None]
                agg[k] = round(statistics.fmean(vals), 3) if vals else None
            agg["robust"] = bool(agg["trim_both5"] is not None and agg["trim_both5"] > 0 and (agg["median"] or 0) > 0)
            agg["label"] = "稳健型：多数交易都赚一点" if agg["robust"] else "彩票型：靠少数暴涨，多数时候原地踏步"
            agg["draw_share"] = round(sum(1 for x in per if x["robust"]) / len(per), 2)
            agg["window"] = "仅近12个月（2024 起面板未生成，N3 缺）"
            try:
                import sys as _s, pandas as _pd
                _s.path.insert(0, str(B / "scripts/midterm"))
                from s309_excess_hs300 import load_hs300, idx_returns, summarize
                ix = load_hs300()
                en = [r["en"] for r in base_rows]
                exd = [r["ex"] for r in base_rows]
                rets = [r["net"] for r in base_rows]
                agg.update(summarize(rets, idx_returns(ix, en, exd, "close")))
            except Exception as _e:
                print("hs300 skip", sid, _e, flush=True)
            out[sid] = agg
            print(sid, json.dumps(agg, ensure_ascii=False), flush=True)
            del cards, bars, sim, rows_by, picks
            gc.collect()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("written", OUT)


if __name__ == "__main__":
    main()
