import json
from datetime import date, datetime, timezone

from app.models.recommendation import Recommendation, RecommendationOutcome, RecommendationRun
from app.models.strategy import SkillRegistry
from app.services.daily_output_check import daily_output_status
from app.services.evidence.identity import EvidenceClass, RecommendationEvidenceIdentity
from app.services.live_strategy_circuit import (
    STREAK_INSUFFICIENT, STREAK_NEGATIVE, STREAK_NOT_NEGATIVE, attribution_gap, breakdown_strategy_ids,
    live_candidate_rows, monthly_live_excess, negative_streak, paused_on, record_pause, record_resume,
    streak_status, summarize_month,
)


STRATEGY = "test-live-circuit"


def monthly(month):
    return summarize_month(month, {f"{month}-01": [-1.0, -3.0], f"{month}-02": [-5.0], f"{month}-03": [-2.0]}, 0)


def positive(month):
    return summarize_month(month, {f"{month}-01": [1.0, 3.0], f"{month}-02": [5.0], f"{month}-03": [2.0]}, 0)


def test_three_consecutive_negative_months_pause_and_manual_resume(db):
    db.add(SkillRegistry(skill_id=STRATEGY, name="熔断测试策略", installed_path="."))
    db.flush()
    months = [monthly(month) for month in ("2026-09", "2026-10", "2026-11")]
    assert months[0].signal_days == 3 and months[0].trades == 4
    assert months[0].cluster_ci95_pct[1] < 0

    assert record_pause(db, STRATEGY, "2026-12-03", months[-2:]) is None
    assert paused_on(db, {STRATEGY}, "2026-12-03") == set()

    record = record_pause(db, STRATEGY, "2026-12-03", months)
    db.flush()
    assert record.trigger_month == "2026-11"
    assert len(json.loads(record.evidence_json)) == 3
    assert paused_on(db, {STRATEGY}, "2026-12-03") == {STRATEGY}
    assert record_pause(db, STRATEGY, "2026-12-03", months) is None

    record_resume(db, STRATEGY, "复核已完成", "2026-12-04")
    db.flush()
    assert paused_on(db, {STRATEGY}, "2026-12-03") == {STRATEGY}
    assert paused_on(db, {STRATEGY}, "2026-12-04") == set()
    assert record_pause(db, STRATEGY, "2026-12-04", months) is None


def test_missing_or_unsettled_month_interrupts_streak():
    empty = summarize_month("2026-10", {}, 0)
    unsettled = summarize_month("2026-10", {"2026-10-08": [-1.0]}, 1)
    for middle in (empty, unsettled, monthly("2026-08")):
        assert not negative_streak([monthly("2026-09"), middle, monthly("2026-11")])


def test_paused_strategy_stays_in_daily_output_denominator(db):
    strategy_id = "oversold-capital-reversal"
    skill = db.get(SkillRegistry, strategy_id)
    if skill is None:
        skill = SkillRegistry(skill_id=strategy_id, name="超跌资金反转", installed_path=".")
        db.add(skill)
    skill.enabled = True
    skill.installed_at = datetime(2026, 9, 1)
    db.flush()
    trade_date = "2026-12-03"
    checked_at = datetime(2026, 12, 3, 23)
    before = daily_output_status(db, trade_date, now=checked_at)
    assert strategy_id in before["short_missing"]

    record_pause(db, strategy_id, trade_date, [monthly(month) for month in ("2026-09", "2026-10", "2026-11")])
    db.flush()
    after = daily_output_status(db, trade_date, now=checked_at)
    assert strategy_id in after["short_paused"]
    assert strategy_id not in after["short_missing"]
    assert after["short_expected"] == before["short_expected"]
    assert after["short_done"] == before["short_done"]
    assert not after["ok"]


def test_live_query_excludes_replay_and_late(db):
    day = "2026-09-02"
    generated = datetime(2026, 9, 2, 13, 35, tzinfo=timezone.utc)
    entries = (
        ("live", "live_forward", EvidenceClass.LIVE_FORWARD, None),
        ("replay", "historical_replay", EvidenceClass.HISTORICAL_RECONSTRUCTION, "circuit-test-batch"),
        ("late", "late", EvidenceClass.LIVE_FORWARD, None),
    )
    for suffix, scope, evidence_class, batch in entries:
        run_id = f"test-circuit-{suffix}"
        identity = RecommendationEvidenceIdentity(
            evidence_class=evidence_class, signal_date=day, actual_generated_at=generated,
            data_as_of=day, source_snapshot_id="circuit-test-snapshot", strategy_policy_fingerprint="a" * 64,
            execution_policy_fingerprint="b" * 64, code_revision="c" * 40,
            reconstruction_batch_id=batch,
        )
        db.add(RecommendationRun(
            run_id=run_id, trade_date=day, run_mode="formal", status="completed", evaluation_scope=scope,
            actual_generated_at=generated.replace(tzinfo=None), data_as_of=day,
            source_snapshot_id=identity.source_snapshot_id, evidence_class=evidence_class.value,
            evidence_identity_hash=identity.identity_hash, code_revision=identity.code_revision,
            strategy_policy_fingerprint=identity.strategy_policy_fingerprint,
            execution_policy_fingerprint=identity.execution_policy_fingerprint,
            provenance_schema_version=identity.provenance_schema_version, reconstruction_batch_id=batch,
            selected_skills_json=json.dumps([{"skill_id": STRATEGY}]),
        ))
        db.add(Recommendation(recommendation_id=run_id, run_id=run_id, trade_date=day,
                              code="600000", name="浦发银行", final_score=80))
        db.add(RecommendationOutcome(recommendation_id=run_id, outcome_label="missed", entry_triggered=False))
    db.flush()
    rows = live_candidate_rows(db, day, day)
    assert [run.run_id for _, run, _ in rows if run.run_id.startswith("test-circuit-")] == ["test-circuit-live"]
    report = monthly_live_excess(db, {STRATEGY}, date(2026, 10, 1))[STRATEGY][-1]
    assert report.month == "2026-09" and report.trades == 0 and report.unresolved == 0


def test_streak_status_agrees_with_negative_streak():
    """status == negative 必须与 negative_streak 非空严格等价——这是不改暂停行为的保证。"""
    empty = summarize_month("2026-10", {}, 0)
    unsettled = summarize_month("2026-10", {"2026-10-08": [-1.0]}, 1)
    cases = {
        "三个月全负": [monthly("2026-09"), monthly("2026-10"), monthly("2026-11")],
        "中间月为空": [monthly("2026-09"), empty, monthly("2026-11")],
        "中间月未结算": [monthly("2026-09"), unsettled, monthly("2026-11")],
        "中间月为正": [monthly("2026-09"), positive("2026-10"), monthly("2026-11")],
        "只有两个月": [monthly("2026-10"), monthly("2026-11")],
        "月份不连续": [monthly("2026-08"), monthly("2026-10"), monthly("2026-11")],
        "全为空": [empty, empty, empty],
    }
    for name, months in cases.items():
        assert (streak_status(months).status == STREAK_NEGATIVE) == bool(negative_streak(months)), name
        for after in ("", "2026-09", "2026-10"):
            assert (streak_status(months, after=after).status == STREAK_NEGATIVE) == bool(
                negative_streak(months, after=after)), f"{name} after={after}"


def test_streak_status_separates_no_data_from_not_negative():
    """「没数据所以不暂停」和「超额为正所以不暂停」都不暂停，但只有后者说明策略没问题。"""
    no_data = streak_status([monthly("2026-09"), summarize_month("2026-10", {}, 0), monthly("2026-11")])
    assert no_data.status == STREAK_INSUFFICIENT
    assert no_data.months_with_trades == 2 and no_data.trades == 8
    assert "2026-10" in no_data.reason and "没有可归因的实盘成交" in no_data.reason

    not_negative = streak_status([monthly("2026-09"), positive("2026-10"), monthly("2026-11")])
    assert not_negative.status == STREAK_NOT_NEGATIVE
    assert "2026-10" in not_negative.reason and "不为负" in not_negative.reason

    unsettled = streak_status([monthly("2026-09"), summarize_month("2026-10", {"2026-10-08": [-1.0]}, 1),
                               monthly("2026-11")])
    assert unsettled.status == STREAK_INSUFFICIENT and unsettled.unresolved == 1
    assert "未结算" in unsettled.reason

    triggered = streak_status([monthly("2026-09"), monthly("2026-10"), monthly("2026-11")])
    assert triggered.status == STREAK_NEGATIVE and triggered.signal_days == 9
    assert triggered.reason == "连续三个月实盘超额为负"


def test_breakdown_strategy_ids_tolerates_string_list_and_garbage():
    assert breakdown_strategy_ids(json.dumps([{"strategy_id": "a"}, {"strategy_id": "b"}])) == ["a", "b"]
    assert breakdown_strategy_ids([{"strategy_id": "a"}]) == ["a"]
    assert breakdown_strategy_ids(json.dumps([{"strategy_name": "无 id"}, "字符串", 3])) == []
    assert breakdown_strategy_ids("不是 JSON") == []
    assert breakdown_strategy_ids(None) == [] and breakdown_strategy_ids({"strategy_id": "a"}) == []


def _live_run(db, run_id, day, skills):
    generated = datetime.fromisoformat(f"{day}T13:35:00+00:00")
    identity = RecommendationEvidenceIdentity(
        evidence_class=EvidenceClass.LIVE_FORWARD, signal_date=day, actual_generated_at=generated,
        data_as_of=day, source_snapshot_id="gap-test-snapshot", strategy_policy_fingerprint="a" * 64,
        execution_policy_fingerprint="b" * 64, code_revision="c" * 40, reconstruction_batch_id=None,
    )
    db.add(RecommendationRun(
        run_id=run_id, trade_date=day, run_mode="formal", status="completed", evaluation_scope="live_forward",
        actual_generated_at=generated.replace(tzinfo=None), data_as_of=day,
        source_snapshot_id=identity.source_snapshot_id, evidence_class=identity.evidence_class.value,
        evidence_identity_hash=identity.identity_hash, code_revision=identity.code_revision,
        strategy_policy_fingerprint=identity.strategy_policy_fingerprint,
        execution_policy_fingerprint=identity.execution_policy_fingerprint,
        provenance_schema_version=identity.provenance_schema_version, reconstruction_batch_id=None,
        selected_skills_json=json.dumps([{"skill_id": skill} for skill in skills]),
    ))


def test_attribution_gap_counts_only_multi_skill_runs(db):
    day = "2026-09-23"
    _live_run(db, "gap-single", day, [STRATEGY])
    _live_run(db, "gap-multi", day, [STRATEGY, "other-skill"])
    db.add(Recommendation(recommendation_id="gap-single-1", run_id="gap-single", trade_date=day,
                          code="600000", name="浦发银行", final_score=80))
    for index, breakdown in enumerate((
        [{"strategy_id": STRATEGY}],                                   # 可唯一归因
        [{"strategy_id": STRATEGY}, {"strategy_id": "other-skill"}],  # 多策略共推
        [],                                                            # 无归因
    )):
        db.add(Recommendation(recommendation_id=f"gap-multi-{index}", run_id="gap-multi", trade_date=day,
                              code=f"60000{index}", name="测试", final_score=80,
                              skill_breakdown_json=json.dumps(breakdown)))
    db.flush()

    gap = attribution_gap(db, day, day)
    assert gap == {"2026-09": {"trades": 3, "runs": 1, "unambiguous": 1, "ambiguous": 1, "no_breakdown": 1}}
    assert attribution_gap(db, "2026-10-01", "2026-10-31") == {}
