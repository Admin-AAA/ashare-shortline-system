"""§1070 补充：fri / second_half / daily 三个方案的 L-253 集中度检验 + 按信号日 block bootstrap。

对每个方案、R12 与 N3 两个窗口：
- 逐笔超额 = 100*(ret - 同日同市值五分位 bench)；
- 全期超额合计、去掉「超额最高的 3 个信号日」后合计（L-253 条件 2）；
- 按信号日整簇重采样的 95% 区间（每笔平均收益），比较 daily 相对 fri 差值的区间是否跨 0。
用法：cd backend && PYTHONPATH=.:scripts/midterm .venv/bin/python scripts/midterm/weekday_gated_l253_s1070.py
"""
from __future__ import annotations
import json
import random
from pathlib import Path

import polars as pl

from lt_research import fixed
from realistic import run_real
from lt_research6_ctrl import cohort_bench
from weekday_trigger_gated_s1070 import build, scheme_signal, PH, R12, N3, OUT

c = pl.col
SCHEMES = ["fri", "second_half", "daily"]


def signal_of(cal: list[str], entry: str) -> str:
    # 信号日 = entry 的前一个交易日
    i = cal.index(entry)
    return cal[i - 1] if i > 0 else entry


def trades_with_excess(df, scheme: str, s: str, e: str):
    d = scheme_signal(df, scheme)
    t, _ = run_real(d, f"S_{scheme}", "sc_r", fixed(20), s, e, k_slots=20, max_new=10, max_hold=20)
    if t is None or t.height == 0:
        return None
    b = cohort_bench(df, t)
    cal = sorted(df.select("trade_date").unique()["trade_date"].to_list())
    f = (b.select("code", "entry", "exit", "ret", "bench")
           .with_columns((100 * (c("ret") - c("bench"))).alias("ex"))
           .with_columns(pl.col("entry").map_elements(lambda x, cal=cal: signal_of(cal, x), return_dtype=pl.Utf8).alias("sd")))
    return f.sort("sd", "entry", "code")


def drop_top_days(f: pl.DataFrame, k: int = 3) -> float:
    by = f.group_by("sd").agg(c("ex").sum().alias("sx")).sort("sx", descending=True)
    drop = set(by.head(k)["sd"].to_list())
    return float(f.filter(~c("sd").is_in(list(drop)))["ex"].sum())


def boot_ci(f: pl.DataFrame, n: int = 4000, seed: int = 20261130):
    """按信号日整簇重采样，返回每笔平均收益(%)的 95% 区间。"""
    rng = random.Random(seed)
    days = f.select("sd", c("ret") * 100).group_by("sd").agg(c("ret").alias("r")).to_dicts()
    clusters = [grp["r"] for grp in days]
    means = []
    for _ in range(n):
        pick = [clusters[rng.randrange(len(clusters))] for _ in range(len(clusters))]
        flat = [x for g in pick for x in g]
        means.append(sum(flat) / len(flat))
    means.sort()
    return round(means[int(0.025 * n)], 2), round(means[int(0.975 * n)], 2)


def boot_diff(fa: pl.DataFrame, fb: pl.DataFrame, n: int = 4000, seed: int = 20261130):
    """daily(b) - fri(a) 每笔平均收益差；两方案按同一信号日集合有放回重采样，返回 95% 区间。"""
    rng = random.Random(seed)
    ga = {r["sd"]: r["r"] for r in fa.select("sd", c("ret") * 100).group_by("sd").agg(c("ret").alias("r")).to_dicts()}
    gb = {r["sd"]: r["r"] for r in fb.select("sd", c("ret") * 100).group_by("sd").agg(c("ret").alias("r")).to_dicts()}
    days = sorted(set(ga) | set(gb))
    diffs = []
    for _ in range(n):
        ra, rb = [], []
        for _d in days:
            dd = days[rng.randrange(len(days))]
            ra += ga.get(dd, [])
            rb += gb.get(dd, [])
        if not ra or not rb:
            continue
        diffs.append(sum(rb) / len(rb) - sum(ra) / len(ra))
    diffs.sort()
    m = len(diffs)
    return round(diffs[int(0.025 * m)], 2), round(diffs[int(0.975 * m)], 2)


def main():
    print("building panel...", flush=True)
    df = build()
    print("built", df.height, flush=True)
    out = {}
    trades = {}
    for sch in SCHEMES:
        for ph in (R12, N3):
            s, e = PH[ph]
            f = trades_with_excess(df, sch, s, e)
            key = f"{sch}__{ph.split()[0]}"
            if f is None:
                out[key] = {"n": 0}
                continue
            tot = float(f["ex"].sum())
            out[key] = {
                "n": f.height,
                "sigdays": f["sd"].n_unique(),
                "avg_ret": round(float(f["ret"].mean() * 100), 2),
                "avg_ex": round(float(f["ex"].mean()), 2),
                "ex_sum": round(tot, 1),
                "ex_sum_drop3": round(drop_top_days(f, 3), 1),
                "ci_avg_ret": boot_ci(f),
            }
            trades[key] = f
            f.write_parquet(OUT / f"trades_{key}.parquet")
            print(key, out[key], flush=True)
    # daily - fri 差值区间（同一窗口）
    for ph in (R12, N3):
        a = trades.get(f"fri__{ph.split()[0]}")
        b = trades.get(f"daily__{ph.split()[0]}")
        if a is not None and b is not None:
            out[f"diff_daily_minus_fri__{ph.split()[0]}"] = boot_diff(a, b)
            print(f"diff daily-fri {ph.split()[0]}", out[f"diff_daily_minus_fri__{ph.split()[0]}"], flush=True)
    (OUT / "l253.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("DONE", OUT / "l253.json", flush=True)


if __name__ == "__main__":
    main()
