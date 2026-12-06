import json
from collections import defaultdict
from dataclasses import asdict, dataclass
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
PAUSED_STATUS = "paused_live_circuit"
CN_TZ = ZoneInfo("Asia/Shanghai")


@dataclass(frozen=True)
class MonthlyLiveExcess:
    month: str
    trades: int
    signal_days: int
    excess_sum_pct: float
    excess_mean_pct: float | None
    cluster_ci95_pct: tuple[float, float] | None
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
    with SessionLocal.begin() as db:
        reports = monthly_live_excess(db, strategy_ids, date.fromisoformat(trade_date))
        for sid, months in reports.items():
            if negative_streak(months):
                record_pause(db, sid, trade_date, months)
        db.flush()
        paused = paused_on(db, strategy_ids, signal_date or trade_date)
        alerts = db.execute(select(
            LiveStrategyPause.strategy_id, LiveStrategyPause.trigger_month, LiveStrategyPause.evidence_json,
        ).where(LiveStrategyPause.strategy_id.in_(strategy_ids), LiveStrategyPause.resumed_from.is_(None))).all()
    for sid, month, evidence in alerts:
        emit_alert(ALERT_KIND, sid, f"{sid} 截至 {month} 连续三个月实盘超额为负，日频出票已暂停。{evidence}",
                   cooldown=86_400)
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
