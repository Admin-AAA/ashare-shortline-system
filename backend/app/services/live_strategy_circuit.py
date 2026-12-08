import json
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.alerts import emit_alert, resolve_alert
from app.core.time import utcnow_naive
from app.db.session import SessionLocal
from app.engine.trading_costs import TOTAL_ROUND_TRIP_COST_PCT, net_return_after_cost
from app.models.recommendation import Recommendation, RecommendationOutcome, RecommendationRun
from app.models.strategy import LiveStrategyPause, SkillRegistry
from app.services.evidence.validation import canonical_live_forward_run_ids
from app.services.market_benchmark import equal_weight_curve, holding_benchmark_return
from app.services.midterm_live_seal import generated_before_entry_open
from app.services.outcome_simulation import EXECUTED_OUTCOME_LABELS
from app.services.standalone_strategies import run_skill_ids


ALERT_KIND = "live_consecutive_negative"
ATTRIBUTION_ALERT_KIND = "live_attribution_gap"
PAUSED_STATUS = "paused_live_circuit"
CN_TZ = ZoneInfo("Asia/Shanghai")

# streak_status 的三种结论。negative_streak 只回答「触没触发」，这三种回答「为什么没触发」。
STREAK_NEGATIVE = "negative"
STREAK_NOT_NEGATIVE = "not_negative"
STREAK_INSUFFICIENT = "insufficient_data"


@dataclass(frozen=True)
class MonthlyLiveExcess:
    month: str
    trades: int
    signal_days: int
    excess_sum_pct: float
    excess_mean_pct: float | None
    cluster_ci95_pct: tuple[float, float] | None
    unresolved: int


@dataclass(frozen=True)
class StreakStatus:
    """最近三个月的熔断判定结论与原因。

    运营要区分「超额为正所以不暂停」和「没有可归因实盘数据所以不暂停」——两者都不暂停，
    但只有前者是策略没问题。status == STREAK_NEGATIVE 当且仅当 negative_streak 返回非空。
    """

    status: str
    reason: str
    months: tuple[str, ...]
    months_with_trades: int
    trades: int
    signal_days: int
    unresolved: int


def closed_months(as_of: date, count: int = 6) -> tuple[date, ...]:
    months = []
    cursor = as_of.replace(day=1)
    for _ in range(count):
        cursor = (cursor - timedelta(days=1)).replace(day=1)
        months.append(cursor)
    return tuple(reversed(months))


def summarize_month(month: str, day_returns: dict[str, list[float]], unresolved: int) -> MonthlyLiveExcess:
    groups = [day_returns[day] for day in sorted(day_returns)]
    totals = np.array([sum(values) for values in groups])
    sizes = np.array([len(values) for values in groups])
    count = int(sizes.sum())
    total = round(float(totals.sum()), 10)
    ci = None
    if len(groups) >= 3:
        draws = np.random.default_rng(416).integers(len(groups), size=(10_000, len(groups)))
        means = totals[draws].sum(axis=1) / sizes[draws].sum(axis=1)
        lower, upper = np.quantile(means, (0.025, 0.975))
        ci = (float(lower), float(upper))
    return MonthlyLiveExcess(month, count, len(groups), total, total / count if count else None, ci, unresolved)


def live_candidate_rows(db: Session, first: str, last: str):
    run_ids = canonical_live_forward_run_ids(db, date_from=first, date_to=last)
    if not run_ids:
        return []
    return db.execute(
        select(Recommendation, RecommendationRun, RecommendationOutcome)
        .join(RecommendationRun, RecommendationRun.run_id == Recommendation.run_id)
        .outerjoin(RecommendationOutcome, RecommendationOutcome.recommendation_id == Recommendation.recommendation_id)
        .where(Recommendation.run_id.in_(run_ids), RecommendationRun.evaluation_scope == "live_forward")
        .order_by(RecommendationRun.actual_generated_at, Recommendation.recommendation_id)
    ).all()


def monthly_live_excess(db: Session, strategy_ids: set[str], as_of: date) -> dict[str, list[MonthlyLiveExcess]]:
    months = closed_months(as_of)
    last = (as_of.replace(day=1) - timedelta(days=1)).isoformat()
    cutoff = as_of.isoformat()
    rows = live_candidate_rows(db, months[0].isoformat(), last)
    days, market_returns = equal_weight_curve(db)
    days = [day for day in days if day <= cutoff]
    grouped = defaultdict(lambda: defaultdict(list))
    unresolved = defaultdict(int)
    seen = set()
    eligible_runs = {}
    for recommendation, run, outcome in rows:
        ids = run_skill_ids(run.selected_skills_json)
        day = recommendation.trade_date
        if len(ids) != 1 or ids[0] not in strategy_ids or run.trade_date != day:
            continue
        if run.run_id not in eligible_runs:
            eligible_runs[run.run_id] = bool(run.actual_generated_at and generated_before_entry_open(day, run.actual_generated_at))
        if not eligible_runs[run.run_id]:
            continue
        identity = (ids[0], day, recommendation.code)
        if identity in seen:
            continue
        seen.add(identity)
        key = (ids[0], day[:7])
        if outcome is not None and outcome.outcome_label == "missed":
            continue
        if outcome is None or outcome.outcome_label not in EXECUTED_OUTCOME_LABELS or not outcome.exit_date or outcome.exit_date > cutoff:
            unresolved[key] += 1
            continue
        if not outcome.entry_triggered:
            continue
        benchmark = holding_benchmark_return(
            days, market_returns, day, max(1, int(outcome.holding_days or 1)),
            cost_pct=TOTAL_ROUND_TRIP_COST_PCT,
        )
        if benchmark is None or outcome.executed_return is None:
            unresolved[key] += 1
            continue
        grouped[key][day].append(net_return_after_cost(outcome.executed_return) - benchmark)
    labels = [month.isoformat()[:7] for month in months]
    return {sid: [summarize_month(month, grouped[sid, month], unresolved[sid, month]) for month in labels]
            for sid in sorted(strategy_ids)}


def negative_streak(months: list[MonthlyLiveExcess], *, after: str = "") -> list[MonthlyLiveExcess]:
    last = months[-3:]
    if len(last) != 3 or any(m.month <= after or not m.trades or m.unresolved or m.excess_sum_pct >= 0 for m in last):
        return []
    next_month = (date.fromisoformat(last[-1].month + "-01").replace(day=28) + timedelta(days=4)).replace(day=1)
    if tuple(month.isoformat()[:7] for month in closed_months(next_month, 3)) != tuple(m.month for m in last):
        return []
    return last


def streak_status(months: list[MonthlyLiveExcess], *, after: str = "") -> StreakStatus:
    """把 negative_streak 的六种不触发原因显式化。

    判定条件与 negative_streak 逐条对齐，status == STREAK_NEGATIVE 当且仅当
    negative_streak 返回非空（test_streak_status_agrees_with_negative_streak 守住这条）。
    只新增读数，不改暂停行为。
    """
    last = months[-3:]
    base = StreakStatus(
        status=STREAK_INSUFFICIENT, reason="", months=tuple(m.month for m in last),
        months_with_trades=sum(1 for m in last if m.trades),
        trades=sum(m.trades for m in last), signal_days=sum(m.signal_days for m in last),
        unresolved=sum(m.unresolved for m in last),
    )
    if len(last) != 3:
        return replace(base, reason=f"只有 {len(last)} 个已结束自然月，需要 3 个")
    if any(m.month <= after for m in last):
        return replace(base, reason=f"最近三个月含人工恢复前的月份（恢复于 {after}）")
    if any(not m.trades for m in last):
        empty = "、".join(m.month for m in last if not m.trades)
        return replace(base, reason=f"{empty} 没有可归因的实盘成交，实盘证据链断裂")
    if any(m.unresolved for m in last):
        bad = "、".join(m.month for m in last if m.unresolved)
        return replace(base, reason=f"{bad} 有 {base.unresolved} 笔未结算或基准缺日，不计入判定")
    if any(m.excess_sum_pct >= 0 for m in last):
        pos = "、".join(m.month for m in last if m.excess_sum_pct >= 0)
        return replace(base, status=STREAK_NOT_NEGATIVE, reason=f"{pos} 实盘超额不为负")
    next_month = (date.fromisoformat(last[-1].month + "-01").replace(day=28) + timedelta(days=4)).replace(day=1)
    if tuple(month.isoformat()[:7] for month in closed_months(next_month, 3)) != tuple(m.month for m in last):
        return replace(base, reason="最近三个月不是连续的已结束自然月")
    return replace(base, status=STREAK_NEGATIVE, reason="连续三个月实盘超额为负")


def breakdown_strategy_ids(raw: object) -> list[str]:
    """Recommendation.skill_breakdown_json → 逐笔 strategy_id 列表。

    该列存的是 JSON 字符串（不是已解析的 list），解析失败一律当空——归因缺口统计
    宁可报「无归因」也不猜。
    """
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return []
    if not isinstance(raw, list):
        return []
    return [str(item["strategy_id"]) for item in raw
            if isinstance(item, dict) and item.get("strategy_id")]


def attribution_gap(db: Session, first: str, last: str) -> dict[str, dict[str, int]]:
    """live_forward 里因 run 策略数 ≠ 1 而进不了 monthly_live_excess 的笔，按月统计。

    这些笔既不进熔断判定也不进 L-253，等于实盘证据在静默流失。unambiguous 是
    skill_breakdown_json 恰有一个 strategy_id 的笔——技术上可救回，但要不要救是口径决策，
    这里只报数不改判定。
    """
    run_ids = canonical_live_forward_run_ids(db, date_from=first, date_to=last)
    if not run_ids:
        return {}
    rows = db.execute(
        select(Recommendation.trade_date, Recommendation.code, Recommendation.skill_breakdown_json,
               RecommendationRun.run_id, RecommendationRun.selected_skills_json)
        .join(RecommendationRun, RecommendationRun.run_id == Recommendation.run_id)
        .where(Recommendation.run_id.in_(run_ids), RecommendationRun.evaluation_scope == "live_forward")
    ).all()
    gap: dict[str, dict[str, int]] = defaultdict(
        lambda: {"trades": 0, "runs": 0, "unambiguous": 0, "ambiguous": 0, "no_breakdown": 0})
    seen_runs: set[str] = set()
    for trade_date, _code, breakdown, run_id, selected in rows:
        if len(run_skill_ids(selected)) == 1:
            continue
        month = str(trade_date)[:7]
        entry = gap[month]
        entry["trades"] += 1
        if run_id not in seen_runs:
            seen_runs.add(run_id)
            entry["runs"] += 1
        size = len(breakdown_strategy_ids(breakdown))
        entry["unambiguous" if size == 1 else "ambiguous" if size > 1 else "no_breakdown"] += 1
    return {month: dict(counts) for month, counts in sorted(gap.items())}


def paused_on(db: Session, strategy_ids: set[str], trade_date: str) -> set[str]:
    if not strategy_ids:
        return set()
    return set(db.scalars(select(LiveStrategyPause.strategy_id).where(
        LiveStrategyPause.strategy_id.in_(strategy_ids), LiveStrategyPause.paused_from <= trade_date,
        or_(LiveStrategyPause.resumed_from.is_(None), LiveStrategyPause.resumed_from > trade_date),
    )))


def record_pause(db: Session, strategy_id: str, trade_date: str, months: list[MonthlyLiveExcess]) -> LiveStrategyPause | None:
    db.execute(select(SkillRegistry.skill_id).where(SkillRegistry.skill_id == strategy_id).with_for_update()).scalar_one()
    previous = db.scalar(select(LiveStrategyPause).where(LiveStrategyPause.strategy_id == strategy_id)
                         .order_by(LiveStrategyPause.id.desc()).limit(1).with_for_update())
    if previous and previous.resumed_from is None:
        return None
    reviewed = closed_months(date.fromisoformat(previous.resumed_from), 1)[0].isoformat()[:7] if previous else ""
    streak = negative_streak(months, after=reviewed)
    if not streak:
        return None
    row = LiveStrategyPause(strategy_id=strategy_id, trigger_month=streak[-1].month, paused_from=trade_date,
                            evidence_json=json.dumps([asdict(month) for month in streak], ensure_ascii=False))
    db.add(row)
    return row


def evaluate_circuit(strategy_ids: set[str], trade_date: str, *, signal_date: str | None = None) -> set[str]:
    as_of = date.fromisoformat(trade_date)
    with SessionLocal.begin() as db:
        reports = monthly_live_excess(db, strategy_ids, as_of)
        for sid, months in reports.items():
            if negative_streak(months):
                record_pause(db, sid, trade_date, months)
        db.flush()
        paused = paused_on(db, strategy_ids, signal_date or trade_date)
        alerts = db.execute(select(
            LiveStrategyPause.strategy_id, LiveStrategyPause.trigger_month, LiveStrategyPause.evidence_json,
        ).where(LiveStrategyPause.strategy_id.in_(strategy_ids), LiveStrategyPause.resumed_from.is_(None))).all()
        # 上个月月初到今天：既能报出已经流失的月份，也能报出正在流失的当月。
        gaps = attribution_gap(db, (as_of.replace(day=1) - timedelta(days=1)).replace(day=1).isoformat(), trade_date)
    for sid, month, evidence in alerts:
        emit_alert(ALERT_KIND, sid, f"{sid} 截至 {month} 连续三个月实盘超额为负，日频出票已暂停。{evidence}",
                   cooldown=86_400)
    for month, counts in gaps.items():
        emit_alert(
            ATTRIBUTION_ALERT_KIND, month,
            f"{month} 有 {counts['trades']} 笔实盘成交来自 {counts['runs']} 个多策略 run，无法归因到单一策略，"
            f"不进熔断与 L-253 判定（可唯一归因 {counts['unambiguous']} 笔、"
            f"多策略共推 {counts['ambiguous']} 笔、无归因 {counts['no_breakdown']} 笔）。"
            f"实盘证据在流失，出票链路需保证单策略 run。",
            cooldown=86_400,
        )
    return paused


def record_resume(db: Session, strategy_id: str, reason: str, resumed_from: str) -> None:
    if not reason.strip():
        raise ValueError("需要填写恢复原因")
    db.execute(select(SkillRegistry.skill_id).where(SkillRegistry.skill_id == strategy_id).with_for_update()).scalar_one()
    row = db.scalar(select(LiveStrategyPause).where(
        LiveStrategyPause.strategy_id == strategy_id, LiveStrategyPause.resumed_from.is_(None),
    ).with_for_update())
    if row is None:
        raise ValueError(f"{strategy_id} 没有待恢复的实盘熔断")
    row.resumed_from = resumed_from
    row.resumed_at = utcnow_naive()
    row.resume_reason = reason.strip()


def resume_strategy(strategy_id: str, reason: str) -> str:
    resumed_from = datetime.now(CN_TZ).date().isoformat()
    with SessionLocal.begin() as db:
        record_resume(db, strategy_id, reason, resumed_from)
    resolve_alert(ALERT_KIND, strategy_id, f"人工恢复日频出票。{reason.strip()}")
    return resumed_from
