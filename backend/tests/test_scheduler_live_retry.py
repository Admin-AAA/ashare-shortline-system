import json
from datetime import datetime, timezone

import pytest

from app.models.recommendation import RecommendationRun
from app.services.scheduler_service import _completed_standalone_runs


SIGNAL = "2026-11-19"


@pytest.fixture
def formal_runs(db):
    def add(skill, name, *, generated=None, finished=None, scope="live_forward", evidence=None, status="completed"):
        db.add(RecommendationRun(
            run_id=f"retry-{name}", trade_date=SIGNAL, selected_skills_json=json.dumps([{"skill_id": f"test-retry-{skill}"}]),
            status=status, run_mode="formal", evaluation_scope=scope, evidence_class=evidence,
            actual_generated_at=datetime.fromisoformat(generated) if generated else None,
            started_at=datetime.fromisoformat("2026-11-19T13:00:00"),
            finished_at=datetime.fromisoformat(finished) if finished else None, recommended_count=0,
        ))

    add("zero", "zero-live", generated="2026-11-19T13:30:00", finished="2026-11-19T13:30:00")
    add("zero", "zero-replay", scope="historical_replay", finished="2026-11-19T14:00:00")
    add("catchup", "catchup", evidence="unverified", generated="2026-11-20T00:30:00", finished="2026-11-20T00:30:00")
    add("replay", "replay", scope="historical_replay", finished="2026-11-19T14:00:00")
    add("reconstructed", "reconstructed", evidence="historical_reconstruction", finished="2026-11-19T14:00:00")
    add("unstamped", "unstamped")
    add("late", "late", generated="2026-11-20T01:15:00", finished="2026-11-20T01:15:00")
    add("early", "early", generated="2026-11-18T13:30:00", finished="2026-11-19T13:30:00")
    add("failed", "failed", status="failed", finished="2026-11-19T14:00:00")
    db.flush()


def retry_completed(db, now):
    rows = _completed_standalone_runs(db, {"trade_date_override": SIGNAL}, now=now)
    return {skill: run for skill, run in rows.items() if skill.startswith("test-retry-")}


def test_live_retry_reuses_only_completed_timely_live_runs(db, formal_runs):
    now = datetime(2026, 11, 20, 1, 14, 59, tzinfo=timezone.utc)

    assert retry_completed(db, now) == {
        "test-retry-zero": {"run_id": "retry-zero-live", "recommended_count": 0},
        "test-retry-catchup": {"run_id": "retry-catchup", "recommended_count": 0},
    }


def test_after_entry_reuses_completed_formal_replay(db, formal_runs):
    now = datetime(2026, 11, 20, 1, 15, tzinfo=timezone.utc)

    completed = retry_completed(db, now)

    assert completed["test-retry-replay"] == {"run_id": "retry-replay", "recommended_count": 0}
    assert completed["test-retry-zero"] == {"run_id": "retry-zero-replay", "recommended_count": 0}
    assert "test-retry-failed" not in completed
