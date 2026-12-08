import json
from datetime import date, datetime, time, timedelta, timezone

import pytest

from app.models.market import TradeCalendar
from app.models.ops import ScheduledTaskRun
from app.models.recommendation import RecommendationRun
from app.services.evidence.live_window import CN_TZ
from app.services.scheduler_pure import POSTCLOSE_PIPELINE_TASK_ID
from scripts.formal_output_reliability import STRATEGY_IDS, reliability_report


@pytest.fixture
def calendar(db):
    start = date(2032, 6, 1)
    holiday = date(2032, 6, 4)
    opened = []
    for offset in range(25):
        day = start + timedelta(days=offset)
        is_open = day.weekday() < 5 and day != holiday
        db.add(TradeCalendar(exchange="SSE", cal_date=day.strftime("%Y%m%d"), is_open=is_open))
        if is_open:
            opened.append(day)
    db.flush()
    return opened


def utc_at(day, clock):
    return datetime.combine(day, clock, tzinfo=CN_TZ).astimezone(timezone.utc).replace(tzinfo=None)


def add_strategy_run(db, day, strategy, *, at=None, scope="live_forward", suffix=""):
    at = at or utc_at(day, time(21, 40))
    db.add(RecommendationRun(
        run_id=f"reliability-{day.day}-{strategy}{suffix}", trade_date=day.isoformat(),
        selected_skills_json=json.dumps([{"skill_id": strategy}]), run_mode="formal", status="completed",
        evidence_class="live_forward" if scope == "live_forward" else "historical_reconstruction",
        evaluation_scope=scope, started_at=at, finished_at=at, actual_generated_at=at, recommended_count=0,
    ))


def add_attempt(db, day, status, *, started=None, finished=None, suffix=""):
    started = started or utc_at(day, time(21, 30))
    db.add(ScheduledTaskRun(
        task_id=POSTCLOSE_PIPELINE_TASK_ID, task_run_id=f"reliability-main-{day.day}{suffix}",
        task_name="正式出票", task_type="postclose", status=status, started_at=started,
        finished_at=finished or started + timedelta(minutes=5), result_json=json.dumps({"trade_date": day.isoformat()}),
    ))


def test_reliability_keeps_failed_and_empty_days_in_denominator(db, calendar):
    target = calendar[-2]
    window = calendar[-11:-1]
    broken = window[-3]
    missing_strategy = "rsi6-capitulation"
    for day in window:
        for strategy in STRATEGY_IDS:
            if day != broken or strategy != missing_strategy:
                add_strategy_run(db, day, strategy)
        if day not in {window[0], window[1], window[2], target}:
            add_attempt(db, day, "completed")
    add_strategy_run(db, broken, missing_strategy, scope="historical_replay", suffix="-replay")
    add_strategy_run(db, broken, missing_strategy, at=utc_at(window[-2], time(9, 15)), suffix="-late")
    add_attempt(db, window[0], "failed")
    retry_at = utc_at(window[0] + timedelta(days=1), time(8, 30))
    add_attempt(db, window[0], "completed", started=retry_at, suffix="-retry")
    add_attempt(db, window[2], "partial_failed")
    add_attempt(db, target, "completed", started=utc_at(target, time(22, 58)), finished=utc_at(target, time(23, 5)))
    db.flush()

    report = reliability_report(db, datetime.combine(target, time(23), tzinfo=CN_TZ))

    assert report["trade_days"] == 10
    assert report["complete_trade_days"] == 9
    assert report["consecutive_complete_in_window"] == 2
    assert report["output_success_rate_pct"] == 90
    assert not report["ten_consecutive_complete"]
    assert report["main_failed_trade_days"] == 3
    assert report["main_failure_rate_pct"] == 30
    assert not report["main_failure_rate_pass"]
    assert report["daily"][0]["main_attempts"] == {"completed": 1, "failed": 1}
    assert report["daily"][1]["main_attempts"] == {}
    assert report["daily"][-3]["missing"] == [missing_strategy]
    assert report["daily"][-1]["main_attempts"] == {"running": 1}
    assert all(run["recommended_count"] == 0 for day in report["daily"] for run in day["completed"].values())


def test_reliability_pass_and_excludes_day_before_evening_cutoff(db, calendar):
    target = calendar[-2]
    for day in calendar[-12:-1]:
        for strategy in STRATEGY_IDS:
            add_strategy_run(db, day, strategy)
        add_attempt(db, day, "completed")
    db.flush()

    before = reliability_report(db, datetime.combine(target, time(22, 49)))
    assert before["daily"][-1]["trade_date"] == calendar[-3].isoformat()
    at_cutoff = reliability_report(db, datetime.combine(target, time(22, 50)))
    assert at_cutoff["daily"][-1]["trade_date"] == target.isoformat()
    assert at_cutoff["ten_consecutive_complete"]
    assert at_cutoff["output_success_rate_pct"] == 100
    assert at_cutoff["main_failure_rate_pass"]
    assert at_cutoff["main_failure_rate_pct"] == 0


def test_reliability_refuses_incomplete_calendar(db, calendar):
    target = calendar[-2]
    removed = calendar[-5]
    row = db.get(TradeCalendar, ("SSE", removed.strftime("%Y%m%d")))
    db.delete(row)
    db.flush()

    with pytest.raises(ValueError, match="存在日期缺口"):
        reliability_report(db, datetime.combine(target, time(23), tzinfo=CN_TZ))
