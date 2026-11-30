"""§1070 小盘超跌反转周度（mid-smallcap-reversal-weekly）出票日频率研究 —— 加 ma60_below_1 行情闸门后的现役口径。

问题：现役只在「周五」出票。能否把出票日放宽到周一~周五每天都可出票（提高信号频率）？
现役同时要求三个条件（midterm_service.generate_picks）：
  1) schedule=weekly -> 仅周五（weekday==4）
  2) guard=True -> 小盘指数（最小400只等权）> MA20（scid > scid20）
  3) market_gate=ma60_below_1 -> 全市场等权指数收盘/MA60 在 (0,1)（mkt_eqw_ma60_ratio<1）
选股：合格池（20日均额>3000万、上市>250日、非ST、非北交所、PE_ttm>0）按总市值前400只里，近20日复权涨跌幅最低的10只。

§338（weekday_trigger_s338.py，2026-10-27）测过非闸门版的周几对比，本脚本补上 2026-11-29 才加入的 ma60_below_1 行情闸门，
只对 SMR 一个策略做「哪些交易日允许出信号」的替换，其余不变。
引擎：realistic（T+1 开盘买、开盘涨停不买、跌停封死顺延卖出、0.3% 成本），K=20、max_new=10、持20日。
bench：同日同市值五分位（cohort_bench）。资金效率=avg/20（每持有日收益）。
闸门口径与 app/services/market_trend.py 一致：全市场 amount>0 个股 pct_chg 截尾 ±20 求日均值（count>=1000），累乘成等权指数，比值取 60 日均线。
窗口：P19~R12 八段 + N3_3y。
用法：cd backend && PYTHONPATH=.:scripts/midterm .venv/bin/python scripts/midterm/weekday_trigger_gated_s1070.py [scheme ...]
"""
from __future__ import annotations
import json
import os
import sys
from pathlib import Path

import polars as pl

from lt_research import fixed
from realistic import run_real, metrics_real
from lt_research46 import PH as PH0
from lt_research104 import prep as prep104
from lt_research6_ctrl import cohort_bench
from s282_quality import tail_metrics, verdict, overall_label
import lt_data as L

c = pl.col
OUT = Path(__file__).resolve().parents[2] / "output/research/s1070"
OUT.mkdir(parents=True, exist_ok=True)

PH = dict(PH0)
PH["N3_3y 2023-10-27~2026-10-26"] = ("2023-10-27", "2026-10-26")
R12 = "R12 2025-10~2026-10"
N3 = "N3_3y 2023-10-27~2026-10-26"
P8 = ["P19 2019", "P20 2020", "P21 2021", "W0 2022-04~2023-03", "W00 2023-04~12",
      "W1 2024", "W2 2025-01~09", R12]

# polars weekday: Mon=1 .. Fri=5
SCHEMES = {
    "fri":         {"wd": {5}, "label": "仅周五(现役)"},
    "mon":         {"wd": {1}, "label": "仅周一"},
    "tue":         {"wd": {2}, "label": "仅周二"},
    "wed":         {"wd": {3}, "label": "仅周三"},
    "thu":         {"wd": {4}, "label": "仅周四"},
    "first_half":  {"wd": {1, 2, 3}, "label": "每周前半(一二三)"},
    "second_half": {"wd": {4, 5}, "label": "每周后半(四五)"},
    "daily":       {"wd": {1, 2, 3, 4, 5}, "label": "每个交易日"},
    "week_last":   {"wd": "week_last", "label": "每周最后一个交易日"},
}


def market_gate_series() -> pl.DataFrame:
    """全市场等权指数 / MA60，与 app/services/market_trend.py 同口径。返回 (trade_date, mkt_eqw_ma60_ratio)。"""
    px = L.prices()
    m = (px.filter(c("amount") > 0)
           .group_by("trade_date")
           .agg(c("pct_chg").clip(-20, 20).mean().alias("r"), pl.len().alias("n"))
           .filter(c("n") >= 1000).sort("trade_date"))
    m = m.with_columns((1 + c("r") / 100).cum_prod().alias("level"))
    m = m.with_columns(c("level").rolling_mean(60).alias("ma60"))
    m = m.with_columns((c("level") / c("ma60")).alias("ratio"))
    return m.select("trade_date", c("ratio").alias("mkt_eqw_ma60_ratio"))


def build():
    """prep104 + SMR 选股排名 + 行情闸门 + week_last 标记，不含触发日。"""
    os.environ.setdefault("LPS_ST_SRC", "db")
    df = prep104()
    Ur = ((c("rk_s") <= 400) & c("r20").is_not_null()).fill_null(False)
    df = df.with_columns(
        pl.when(Ur).then(c("r20")).rank("ordinal").over("trade_date").alias("rk_lo"),
        (-c("r20")).fill_null(-1e9).alias("sc_r"),
    )
    df = df.join(market_gate_series(), on="trade_date", how="left")
    gate_open = (c("mkt_eqw_ma60_ratio") > 0) & (c("mkt_eqw_ma60_ratio") < 1)
    guard = (c("scid") > c("scid20")).fill_null(False)
    df = df.with_columns(gate_open.fill_null(False).alias("gate_open"), guard.alias("guard_on"))
    td = df.select("trade_date").unique().sort("trade_date")
    td = td.with_columns(
        c("trade_date").str.to_date().dt.week().alias("iso_w"),
        c("trade_date").str.to_date().dt.year().alias("iso_y"),
    )
    td = td.with_columns(
        (c("iso_w").shift(-1).is_null() | (c("iso_w") != c("iso_w").shift(-1))
         | (c("iso_y") != c("iso_y").shift(-1))).alias("week_last")
    )
    df = df.join(td.select("trade_date", "week_last"), on="trade_date", how="left")
    df = df.with_columns(c("trade_date").str.to_date().dt.weekday().alias("wd"))
    return df.sort("code", "trade_date")


def scheme_signal(df, scheme: str) -> pl.DataFrame:
    spec = SCHEMES[scheme]
    if spec["wd"] == "week_last":
        day_ok = c("week_last").fill_null(False)
    else:
        day_ok = c("wd").is_in(list(spec["wd"]))
    on = c("guard_on") & c("gate_open") & day_ok
    return df.with_columns((on & (c("rk_lo") <= 10)).fill_null(False).alias(f"S_{scheme}"))


def years_span(s, e):
    from datetime import date
    a, b = date.fromisoformat(s), date.fromisoformat(e)
    return max((b - a).days / 365.25, 1e-9)


def enrich(df, t, cur, s, e):
    m = metrics_real(t, cur)
    if t is None or t.height == 0:
        m.update({"trim_both5": None, "median": None, "label": None, "streak": 0,
                  "ann_trades": 0.0, "sigdays": 0, "bench": None, "excess": None, "ex_win": None, "per_day": None})
        return m
    b = cohort_bench(df, t)
    bench = round(100 * float(b["bench"].mean()), 2)
    rets = [100.0 * x for x in t.sort("entry")["ret"].to_list()]
    tm = tail_metrics(rets)
    m["trim_both5"] = None if tm["trim_both5"] is None else round(tm["trim_both5"], 2)
    m["median"] = round(tm["median"], 2)
    m["label"] = tm["label"]
    m["streak"] = tm["streak"]
    m["bench"] = bench
    m["excess"] = round(m["avg"] - bench, 2)
    m["ex_win"] = round(100 * float(((b["ret"] - b["bench"]) > 0).mean()), 1)
    # 资金效率：每持有日收益（avg / 平均持有天数）
    m["per_day"] = round(m["avg"] / m["days"], 3) if m.get("days") else None
    yr = years_span(s, e)
    m["ann_trades"] = round(m["n"] / yr, 1)
    m["sigdays"] = t["entry"].n_unique()
    return {k: (float(v) if isinstance(v, (int, float)) and k != "label" else v) for k, v in m.items()}


def main():
    only = sys.argv[1:]
    print("building panel...", flush=True)
    df = build()
    print("built", df.height, "cols", len(df.columns), flush=True)
    # sanity：闸门开着的交易日数量（全样本 / 近12月）
    g = df.select("trade_date", "guard_on", "gate_open", "wd").unique().sort("trade_date")
    both = g.filter(c("guard_on") & c("gate_open"))
    print(f"guard∩gate open days: all={both.height}  "
          f"last12m={both.filter(c('trade_date') >= '2025-10-01').height}", flush=True)
    fri_both = both.filter(c("wd") == 5)
    print(f"  of which Friday={fri_both.height}  Mon-Thu={both.height - fri_both.height}", flush=True)

    schemes = [x for x in SCHEMES if not only or x in only] or list(SCHEMES)
    res_path = OUT / "res.json"
    res = json.load(open(res_path)) if res_path.exists() else {"_meta": {"note": "gated weekday trigger study §1070"}}

    for sch in schemes:
        print(f"\n==== scheme {sch} {SCHEMES[sch]['label']} ====", flush=True)
        d = scheme_signal(df, sch)
        sig = f"S_{sch}"
        key = f"SMR__{sch}"
        print(f"## {key}", flush=True)
        for ph in P8 + [N3]:
            if key in res and ph in res[key] and not os.environ.get("FORCE"):
                print(f"  skip {ph} (cached)", flush=True)
                continue
            s, e = PH[ph]
            t, cur = run_real(d, sig, "sc_r", fixed(20), s, e, k_slots=20, max_new=10, max_hold=20)
            m = enrich(d, t, cur, s, e)
            res.setdefault(key, {})[ph] = m
            print(f"  {ph.split()[0]:8s} n={m.get('n', 0)} avg={m.get('avg')} win={m.get('win')} pf={m.get('pf')} "
                  f"mdd={m.get('mdd')} per_day={m.get('per_day')} excess={m.get('excess')} "
                  f"sigdays={m.get('sigdays')} ann_tr={m.get('ann_trades')}", flush=True)
            del t, cur
        r12 = res[key].get(R12, {})
        n3 = res[key].get(N3, {})
        phases = {p.split()[0]: res[key].get(p, {}).get("avg") for p in P8}
        if r12.get("n") and n3.get("n"):
            v = verdict("mid", r12, n3, phases)
            res[key]["_verdict"] = v
            res[key]["_label"] = overall_label({"robust": r12.get("robust")}, {"robust": n3.get("robust")})
            print(f"  VERDICT pass={v['pass']} fail={v.get('fail')} pos={v['pos_phases']}/8 "
                  f"label={res[key]['_label'][:4]}", flush=True)
        json.dump(res, open(res_path, "w"), indent=1, ensure_ascii=False)
        d = d.drop([sig])
        del d

    rows = []
    for sch in SCHEMES:
        key = f"SMR__{sch}"
        if key not in res:
            continue
        r12, n3, v = res[key].get(R12, {}), res[key].get(N3, {}), res[key].get("_verdict", {})
        rows.append({
            "scheme": sch, "scheme_label": SCHEMES[sch]["label"],
            "r12_n": r12.get("n"), "r12_avg": r12.get("avg"), "r12_win": r12.get("win"), "r12_pf": r12.get("pf"),
            "r12_mdd": r12.get("mdd"), "r12_excess": r12.get("excess"), "r12_per_day": r12.get("per_day"),
            "r12_trim": r12.get("trim_both5"), "r12_sigdays": r12.get("sigdays"),
            "n3_n": n3.get("n"), "n3_avg": n3.get("avg"), "n3_win": n3.get("win"), "n3_pf": n3.get("pf"),
            "n3_mdd": n3.get("mdd"), "n3_excess": n3.get("excess"), "n3_per_day": n3.get("per_day"),
            "n3_trim": n3.get("trim_both5"), "n3_sigdays": n3.get("sigdays"), "n3_ann_tr": n3.get("ann_trades"),
            "pos8": v.get("pos_phases"), "pass": v.get("pass"), "fail": ",".join(v.get("fail") or []),
            "label": res[key].get("_label"),
        })
    pl.DataFrame(rows).write_csv(OUT / "summary.csv")
    json.dump(rows, open(OUT / "summary.json", "w"), indent=1, ensure_ascii=False)
    print("DONE", OUT, flush=True)


if __name__ == "__main__":
    main()
