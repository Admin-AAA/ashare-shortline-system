# 每日盘后核对：出票完整性、L-253(e) 暂停线、目标三指标。
# 用法（backend 目录）：PYTHONPATH=. .venv/bin/python scripts/nightcheck.py [--snapshot] [--log]
# --snapshot：当天快照未写时追加一行到 output/healthcheck-20261126/goal_snapshots.jsonl
# --log：追加一行读数到 output/healthcheck-20261126/goal_loop_state.md 的日志区
# 只读数据库与本地文件，不改代码、不重启服务。
import collections
import datetime as dt
import json
import random
import sys
from pathlib import Path

from sqlalchemy import text

from app.db.session import SessionLocal
from app.services import goal_metrics as gm
from app.services import horizon_analytics as ha
from app.services import midterm_service as ms
from app.services import rolling_r12 as rr
from app.services.standalone_strategies import standalone_strategy_ids
from app.services.workbench_service import sync_skills

HEALTH_DIR = Path(__file__).resolve().parents[2] / "output" / "healthcheck-20261126"
SNAPSHOT = HEALTH_DIR / "goal_snapshots.jsonl"
STATE_MD = HEALTH_DIR / "goal_loop_state.md"

db = SessionLocal()
today = dt.date.today()
r6_start = (today - dt.timedelta(days=183)).isoformat()
cutoff = str(db.execute(text("SELECT MAX(trade_date) FROM daily_kbars WHERE code='000001'")).scalar())
print(f"最新交易日 {cutoff}；近 6 个月窗口起点 {r6_start}")

# ── 一、出票完整性 ────────────────────────────────────────────────────────
skills = sync_skills(db)
short_active = standalone_strategy_ids(skills)
mid_active = [k for k, v in ms.STRATEGIES.items() if v.get("horizon") == "mid"]
print(f"\n=== 现役名单：短线 {len(short_active)} 条 {short_active}")
print(f"=== 现役名单：中线 {len(mid_active)} 条")

print(f"\n=== 短线 run（{cutoff}）")
rows = db.execute(text("""SELECT run_id, selected_skills_json, recommended_count, status, started_at
    FROM recommendation_runs WHERE trade_date=:d AND run_mode='formal' ORDER BY started_at"""), {"d": cutoff}).all()
have = set()
short_picks = 0
for rid, sel, cnt, st, at in rows:
    sids = [s.get("skill_id") for s in json.loads(sel or "[]")]
    have.update(sids)
    short_picks += int(cnt or 0)
    print(f"  {sids} n={cnt} {st} {at}")
short_missing = [s for s in short_active if s not in have]
print("  短线缺 run:", short_missing or "无")

print(f"\n=== 中线（{cutoff}）")
gate = ms.market_gate_state(db, cutoff, "ma60_below_1")
print(f"  闸门 ma60_below_1 value={gate['value']} open={gate['open']}")
no_record = []
mid_picks = 0
mid_with_picks = 0
for sid in sorted(mid_active):
    f = ms.OUT_DIR / f"{cutoff}_{sid}.json"
    gated = bool(ms.STRATEGIES[sid].get("market_gate"))
    if f.exists():
        n = len(json.loads(f.read_text()).get("picks") or [])
        mid_picks += n
        mid_with_picks += 1 if n else 0
        print(f"  {sid:40s} {'闸门' if gated else '    '} picks={n}")
    else:
        st = ms.latest_daily_status(sid)
        stat = st.get("status") if st else None
        if stat is None:
            no_record.append(sid)
        print(f"  {sid:40s} {'闸门' if gated else '    '} 无文件 status={stat} date={st.get('date') if st else None}")
print("  中线无任何状态记录:", no_record or "无")


# ── 二、L-253(e) 暂停线 ───────────────────────────────────────────────────
def ci95(rows_, B=2000):
    """按信号日聚类的 95% 区间：对信号日合计做 bootstrap。"""
    byd = collections.defaultdict(float)
    for sd, _code, net, bench in rows_:
        byd[sd] += net - bench
    d = list(byd.values())
    if len(d) < 3:
        return None, None
    rng = random.Random(7)
    xs = sorted(sum(rng.choices(d, k=len(d))) for _ in range(B))
    return round(xs[int(B * 0.025)], 1), round(xs[int(B * 0.975) - 1], 1)


def unique_rows(by_strategy, active):
    keys = collections.defaultdict(set)
    for sid in active:
        for r in by_strategy.get(sid, []):
            keys[(r[0], r[1])].add(sid)
    return {sid: [r for r in by_strategy.get(sid, []) if not (keys.get((r[0], r[1]), set()) - {sid})] for sid in active}


print(f"\n=== L-253(e)：近 6 个月（{r6_start} 起）独有扣费超额 + 按信号日聚类 95% 区间")
mid_by = collections.defaultdict(list)
for r in gm.load_research_trades():
    mid_by[r["strategy_id"]].append((r["signal_date"], r["code"], r["net"], r["bench"]))
for t in ha._trades_uncached(db, None, None):  # noqa: SLF001
    if (t.get("status") == "closed" and t.get("ret") is not None and t.get("bench_ret") is not None
            and str(t.get("origin") or "") != "historical_replay"):
        mid_by[str(t["strategy_id"])].append(
            (str(t["signal_date"])[:10], str(t["code"]), float(t["ret"]), float(t["bench_ret"])))
mid_u = unique_rows(mid_by, mid_active)

s_start = (dt.date.fromisoformat(cutoff) - dt.timedelta(days=gm.GOAL_WINDOW_DAYS + 40)).isoformat()
short_by = collections.defaultdict(list)
for r in rr.short_trade_rows(db, s_start, cutoff):
    short_by[r["strategy_id"]].append((r["signal_date"], r["code"], r["net"], r["bench"]))
short_u = unique_rows(short_by, short_active)

hits = []
for name, u in (("中线", mid_u), ("短线", short_u)):
    print(f"  -- {name}")
    for sid, rows_ in sorted(u.items()):
        r6 = [r for r in rows_ if r[0] >= r6_start]
        ex = sum(r[2] - r[3] for r in r6)
        lo, hi = ci95(r6)
        hit = bool(r6) and ex < 0 and hi is not None and hi < 0
        if hit:
            hits.append(f"{name} {sid} n={len(r6)} 超额合计={ex:+.1f} 区间=[{lo}, {hi}]")
        print(f"    {sid:42s} n={len(r6):4d} 超额合计={ex:+8.1f} 区间=[{lo}, {hi}] {'← 命中暂停' if hit else ''}")
print("  命中 L-253(e):", hits or "无")

# ── 三、目标三指标 ────────────────────────────────────────────────────────
g = gm.compute(ha.trades(db, "mid"), mid_active, research_rows=gm.load_research_trades())
sg = gm.compute_short(rr.short_trade_rows(db, s_start, cutoff))
print("\n=== 目标三指标")
print("  中线:", gm.summary_text(g))
print("  短线:", gm.short_summary_text(sg))
print(f"  中线窗口 {g['window_start']}～{g['window_end']}，正月份 {g['positive_months']}/{g['month_count']}")
print(f"  短线窗口 {sg['window_start']}～{sg['window_end']}，正月份 {sg['positive_months']}/{sg['month_count']}")

# ── 落盘 ─────────────────────────────────────────────────────────────────
if "--snapshot" in sys.argv:
    existing = SNAPSHOT.read_text().splitlines() if SNAPSHOT.exists() else []
    if any(json.loads(x).get("date", "").startswith(today.isoformat()) for x in existing if x.strip()):
        print("当天快照已存在，跳过")
    else:
        row = {"date": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "rolling_excess": g.get("rolling_excess"), "positive_months": g.get("positive_months"),
               "failing": g.get("strategies_failing") or [], "active_n": len(mid_active),
               "short": {"rolling_excess": sg.get("rolling_excess"), "positive_months": sg.get("positive_months"),
                         "failing": sg.get("strategies_failing") or [], "n": sg.get("dedup_n")}}
        with SNAPSHOT.open("a") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print("已写入快照:", json.dumps(row, ensure_ascii=False))

if "--log" in sys.argv:
    # 同一个数据日只留一行：补触发、手动重跑都会再进这个分支。
    existing_log = STATE_MD.read_text().splitlines() if STATE_MD.exists() else []
    if any(f"数据日 {cutoff}；" in x and x.startswith("- ") for x in existing_log):
        print(f"数据日 {cutoff} 的日志行已存在，跳过")
    else:
        line = (f"- {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} | 每日盘后核对（scripts/nightcheck.py）："
                f"数据日 {cutoff}；短线 {len(short_active)} 条全有 run、共 {short_picks} 张"
                f"（缺 run：{'、'.join(short_missing) or '无'}）；"
                f"中线 {len(mid_active)} 条全有状态记录、{mid_with_picks} 条出票共 {mid_picks} 张、"
                f"闸门 ma60_below_1={gate['value']} open={gate['open']}；"
                f"L-253(e) 近 6 个月（{r6_start} 起）命中：{'；'.join(hits) or '无'}；"
                f"中线 {gm.summary_text(g)}；短线 {gm.short_summary_text(sg)}。")
        with STATE_MD.open("a") as fh:
            fh.write(line + "\n")
        print("已写入日志行:", line)
