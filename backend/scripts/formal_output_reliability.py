import argparse
import json
from collections import Counter, defaultdict
from datetime import date, datetime, time, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.market import TradeCalendar
from app.models.ops import ScheduledTaskRun
from app.models.recommendation import RecommendationRun
from app.services.daily_output_check import output_due
from app.services.evidence.live_window import CN_TZ, entry_open_deadline, is_before_entry_open
from app.services.scheduler_pure import POSTCLOSE_PIPELINE_TASK_ID
from app.services.standalone_strategies import run_skill_ids
from app.services.trade_calendar import EXCHANGE


STRATEGY_IDS = frozenset({
    "oversold-capital-reversal", "rsi6-capitulation", "sector-relative-strength-leader", "volume-platform-breakout",
})
WINDOW_TRADE_DAYS = 10
MAIN_FAILURE_LIMIT_PCT = 5


def audit_sessions(db: Session, as_of: datetime) -> dict[date, date]:
    rows = db.execute(select(TradeCalendar.cal_date, TradeCalendar.is_open)
                      .where(TradeCalendar.exchange == EXCHANGE)
                      .order_by(TradeCalendar.cal_date)).all()
    calendar = {date.fromisoformat(value): is_open for value, is_open in rows}
    if as_of.date() not in calendar:
        raise ValueError(f"交易日历未覆盖报告日期 {as_of.date()}")
    open_days = [day for day, is_open in calendar.items() if is_open]
    next_open = dict(zip(open_days, open_days[1:]))
    due_days = [day for day in open_days if output_due(day.isoformat(), as_of)][-WINDOW_TRADE_DAYS:]
    if not due_days:
        return {}
    last_entry = next_open.get(due_days[-1])
    if last_entry is None:
        raise ValueError(f"交易日历缺少 {due_days[-1]} 之后的入场日")
    first = due_days[0]
    if sum(first <= day <= last_entry for day in calendar) != (last_entry - first).days + 1:
        raise ValueError(f"交易日历在 {first} 至 {last_entry} 存在日期缺口")
    return {day: next_open[day] for day in due_days}


def completed_short_runs(db: Session, sessions: dict[date, date], cutoff: datetime) -> dict:
    run = RecommendationRun
    rows = db.execute(select(run.trade_date, run.run_id, run.selected_skills_json, run.recommended_count,
                             run.actual_generated_at, run.finished_at)
                      .where(run.run_mode == "formal", run.status == "completed", run.evaluation_scope == "live_forward",
                             run.evidence_class == "live_forward", run.trade_date.in_([day.isoformat() for day in sessions]))
                      .order_by(run.run_id))
    completed = defaultdict(dict)
    for day_str, run_id, skills, count, generated_at, finished_at in rows:
        ids = run_skill_ids(skills)
        at = generated_at or finished_at
        if len(ids) != 1 or ids[0] not in STRATEGY_IDS or at is None or max(at, finished_at or at) > cutoff:
            continue
        day = date.fromisoformat(day_str)
        if not is_before_entry_open(day, at, sessions[day]):
            continue
        completed[day].setdefault(ids[0], {"run_id": run_id, "recommended_count": int(count or 0)})
    return completed


def main_task_attempts(db: Session, first: date, cutoff: datetime) -> dict:
    task = ScheduledTaskRun
    start = datetime.combine(first, time.min, tzinfo=CN_TZ).astimezone(timezone.utc).replace(tzinfo=None)
    rows = db.execute(select(task.started_at, task.finished_at, task.status, task.result_json, task.payload_json)
                      .where(task.task_id == POSTCLOSE_PIPELINE_TASK_ID, task.started_at.between(start, cutoff)))
    attempts = defaultdict(Counter)
    for started_at, finished_at, status, result_json, payload_json in rows:
        finished = finished_at is not None and finished_at <= cutoff
        result = json.loads(result_json or "{}") if finished else {}
        payload = json.loads(payload_json or "{}")
        signal = result.get("trade_date") or result.get("trade_date_override") or payload.get("trade_date_override")
        day = (date.fromisoformat(str(signal)[:10]) if signal else
               started_at.replace(tzinfo=timezone.utc).astimezone(CN_TZ).date())
        attempts[day][status if finished else "running"] += 1
    return attempts


def reliability_report(db: Session, as_of: datetime) -> dict:
    as_of = as_of.replace(tzinfo=CN_TZ) if as_of.tzinfo is None else as_of.astimezone(CN_TZ)
    sessions = audit_sessions(db, as_of)
    cutoff = as_of.astimezone(timezone.utc).replace(tzinfo=None)
    completed = completed_short_runs(db, sessions, cutoff) if sessions else {}
    attempts = main_task_attempts(db, min(sessions), cutoff) if sessions else {}
    daily = []
    consecutive = 0
    for day, entry in sessions.items():
        done = completed.get(day, {})
        missing = sorted(STRATEGY_IDS - done.keys())
        task_statuses = attempts.get(day, {})
        consecutive = consecutive + 1 if not missing else 0
        daily.append({
            "trade_date": day.isoformat(),
            "entry_deadline": entry_open_deadline(entry).isoformat(),
            "completed": done,
            "missing": missing,
            "main_attempts": dict(sorted(task_statuses.items())),
            "main_day_ok": "completed" in task_statuses,
        })
    complete_days = sum(not day["missing"] for day in daily)
    main_failed_days = sum(not day["main_day_ok"] for day in daily)
    size = len(daily)
    failure_rate_pct = 100 * main_failed_days / size if size else None
    return {
        "as_of": as_of.isoformat(timespec="seconds"),
        "strategy_ids": sorted(STRATEGY_IDS),
        "trade_days": size,
        "complete_trade_days": complete_days,
        "consecutive_complete_in_window": consecutive,
        "output_success_rate_pct": 100 * complete_days / size if size else None,
        "ten_consecutive_complete": consecutive == WINDOW_TRADE_DAYS,
        "main_failed_trade_days": main_failed_days,
        "main_failure_rate_pct": failure_rate_pct,
        "main_failure_rate_pass": size == WINDOW_TRADE_DAYS and failure_rate_pct < MAIN_FAILURE_LIMIT_PCT,
        "daily": daily,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="只读核验四个短线策略最近十个交易日的出票情况")
    parser.add_argument("--as-of", type=datetime.fromisoformat, help="核验时刻，未标时区时使用北京时间")
    args = parser.parse_args()
    with SessionLocal() as db:
        db.execute(text("START TRANSACTION READ ONLY"))
        report = reliability_report(db, args.as_of or datetime.now(CN_TZ))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
