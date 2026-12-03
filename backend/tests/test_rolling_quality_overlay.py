"""画像条的 quality.R12 跟滚动近 12 个月走，上线快照留在 adoption。不改 pass/上线标准。"""
from app.api import midterm as midterm_api
from app.services import rolling_r12 as rr
from scripts.midterm.s282_quality import LABEL_LOTTERY, LABEL_ROBUST


def _quality(*, robust: bool = True, avg: float = 3.47, median: float = 1.44, n: int = 34):
    window = {
        "n": n, "avg": avg, "median": median, "trim_both5": 2.64, "pf": 3.18, "mdd": -1.9, "win": 64.7,
        "trim5": 1.95, "top10_share": 1.233, "streak": 4, "excess_hs300": 2.49,
        "label": LABEL_ROBUST if robust else LABEL_LOTTERY, "robust": robust,
    }
    return {
        "standard": "§282",
        "R12": dict(window),
        "N3": {"n": 99, "avg": 4.07, "median": 3.13, "trim_both5": 3.77, "robust": True, "label": LABEL_ROBUST},
        "label": LABEL_ROBUST if robust else LABEL_LOTTERY,
        "label_rule": "§285：两头各去5%后均值>0 且 中位数>0（R12、N3 都满足才是稳健型）",
        "pass": True,
        "fail": [],
    }


def test_label_constants_match_s282():
    assert rr.LABEL_ROBUST == LABEL_ROBUST and rr.LABEL_LOTTERY == LABEL_LOTTERY


def test_apply_rolling_quality_flips_steady_tag_and_keeps_adoption():
    quality = _quality()
    row = {"n": 71, "avg": -3.25, "median": -2.4, "trim_both5": -1.5, "win": 35.0, "pf": 0.49,
           "mdd": -12.0, "verdict": "negative"}
    assert rr.apply_rolling_quality(quality, row, "2025-12-01~2026-12-01", series="rolling_research")
    r12 = quality["R12"]
    assert r12["n"] == 71 and r12["avg"] == -3.25 and r12["median"] == -2.4
    assert r12["source"] == "rolling" and r12["window"] == "2025-12-01~2026-12-01"
    assert r12["label"] == LABEL_LOTTERY and quality["label"] == LABEL_LOTTERY
    assert quality["label_basis"] == "rolling_r12"
    assert quality["pass"] is True and quality["fail"] == []
    assert quality["N3"]["median"] == 3.13 and quality["N3"]["label"] == LABEL_ROBUST
    assert quality["adoption"]["label"] == LABEL_ROBUST
    assert quality["adoption"]["R12"]["n"] == 34 and quality["adoption"]["R12"]["avg"] == 3.47
    assert quality["adoption"]["R12"]["excess_hs300"] == 2.49
    assert "excess_hs300" not in r12 and "trim5" not in r12 and "top10_share" not in r12


def test_apply_rolling_quality_keeps_steady_when_both_windows_still_robust():
    quality = _quality(avg=3.96, median=2.12, n=228)
    row = {"n": 180, "avg": 1.2, "median": 0.4, "trim_both5": 0.2, "pf": 1.4, "mdd": -6, "win": 55, "verdict": "positive"}
    assert rr.apply_rolling_quality(quality, row, "2025-12-01~2026-12-01", series="rolling_research")
    assert quality["label"] == LABEL_ROBUST
    assert quality["adoption"]["R12"]["n"] == 228


def test_apply_rolling_quality_skips_zero_error_and_missing_block():
    quality = _quality()
    assert rr.apply_rolling_quality(quality, {"n": 0, "verdict": "insufficient_sample"}, "w", series="rolling_research") is False
    assert quality["R12"]["n"] == 34 and "adoption" not in quality
    assert rr.apply_rolling_quality(quality, {"n": 10, "avg": 1, "median": 1, "trim_both5": 1, "verdict": "error"}, "w", series="rolling_research") is False
    assert rr.apply_rolling_quality(None, {"n": 10, "median": 1, "trim_both5": 1}, "w", series="rolling_research") is False
    assert rr.apply_rolling_quality({"label": LABEL_ROBUST}, {"n": 10, "median": 1, "trim_both5": 1}, "w", series="rolling_research") is False


def test_negative_median_alone_drops_steady_tag():
    quality = _quality()
    row = {"n": 40, "avg": 0.5, "median": -0.2, "win": 48, "pf": 1.1, "mdd": -4, "verdict": "positive"}
    assert rr.apply_rolling_quality(quality, row, "2025-12-01~2026-12-01", series="rolling_short")
    assert quality["label"] == LABEL_LOTTERY
    assert quality["R12"]["series"] == "rolling_short"
    assert quality["R12"]["trim_both5"] is None


def test_recent_12m_rows_keeps_median_and_trim(monkeypatch):
    monkeypatch.setattr(rr, "load_latest", lambda: {
        "status": "completed",
        "cutoff": "2026-12-01",
        "window": {"signal_start": "2025-12-01"},
        "midlong": {"mid-earnings-accel-dip": {
            "n": 71, "avg": -3.25, "median": -2.4, "win_rate": 40.0, "pf": 0.49,
            "trim5_avg": -1.5, "tot": -20.0, "mdd": -12.0, "verdict": "negative", "open": 3,
        }},
        "short": {"strategies": {"short-a": {
            "n": 12, "avg": 1.0, "median": 0.5, "win_rate": 60, "pf": 1.2,
            "trim5_avg": 0.4, "tot": 1.0, "mdd": -2.0, "verdict": "insufficient_sample", "open": 0,
        }}},
    })
    cutoff, label, rows = rr.recent_12m_rows()
    assert cutoff == "2026-12-01" and label == "2025-12-01~2026-12-01"
    dip = rows["mid-earnings-accel-dip"]
    assert dip["median"] == -2.4 and dip["trim_both5"] == -1.5 and dip["win"] == 40.0 and dip["avg"] == -3.25
    assert rows["short-a"]["trim_both5"] == 0.4 and rows["short-a"]["median"] == 0.5


def test_horizon_overlay_writes_quality_r12(monkeypatch):
    quality = _quality()
    rows = [{
        "id": "mid-earnings-accel-dip",
        "metrics": {
            "recent_12m": {"n": 34, "avg": 3.47, "tot": 5.9, "mdd": -1.9, "win": 64.7, "pf": 3.18},
            "quality": quality,
            "window": "2019-01~2026-10-16 分阶段",
            "phases": {"R12 2025-10~2026-10": {"avg": 3.47}},
        },
    }, {
        "id": "mid-quiet",
        "metrics": {"recent_12m": {"n": 10, "avg": 1.0, "tot": 1, "mdd": -1, "win": 50, "pf": 1.2},
                    "quality": _quality(n=10), "phases": {"P19 2019": {"avg": 1}}},
    }]
    rolling = {
        "mid-earnings-accel-dip": {
            "n": 71, "avg": -3.25, "median": -2.4, "trim_both5": -1.5, "win": 35, "pf": 0.49,
            "tot": -20, "mdd": -12, "verdict": "negative", "open": 3,
        },
        "mid-quiet": {"n": 0, "avg": None, "median": None, "trim_both5": None, "verdict": "insufficient_sample"},
    }
    monkeypatch.setattr(rr, "recent_12m_rows", lambda: ("2026-12-01", "2025-12-01~2026-12-01", rolling))
    assert midterm_api._rolling_metrics_into(rows) == rr.ROLLING_STALE_DAYS
    covered = rows[0]["metrics"]
    assert covered["recent_12m"]["avg"] == -3.25 and covered["recent_12m"]["median"] == -2.4
    assert covered["window"] == "2025-12-01~2026-12-01"
    assert covered["quality"]["R12"]["n"] == 71 and covered["quality"]["label"].startswith("彩票")
    assert covered["quality"]["adoption"]["R12"]["avg"] == 3.47
    assert covered["phases"]["R12 2025-10~2026-10"]["avg"] == 3.47
    assert rows[0]["rolling_cutoff"] == "2026-12-01"
    quiet = rows[1]
    assert quiet["snapshot_fallback"] and quiet["rolling_n_zero"]
    assert quiet["metrics"]["quality"]["R12"]["n"] == 10 and "adoption" not in quiet["metrics"]["quality"]


def test_overlay_listed_qualities_for_short(monkeypatch):
    rows = [{"skill_id": "short-a", "quality": _quality()}, {"skill_id": "short-missing", "quality": _quality()}]
    monkeypatch.setattr(rr, "recent_12m_rows", lambda: ("2026-12-01", "2025-12-01~2026-12-01", {
        "short-a": {"n": 71, "avg": -3.25, "median": -2.4, "trim_both5": -1.5, "win": 30, "pf": 0.5,
                    "tot": -8, "mdd": -9, "verdict": "negative"},
    }))
    assert rr.overlay_listed_qualities(rows) == 1
    assert rows[0]["quality"]["label"] == LABEL_LOTTERY
    assert rows[0]["quality"]["R12"]["series"] == "rolling_short"
    assert rows[0]["rolling_cutoff"] == "2026-12-01"
    assert rows[1]["quality"]["label"] == LABEL_ROBUST and "adoption" not in rows[1]["quality"]


def test_overlay_listed_qualities_without_rolling_file(monkeypatch):
    rows = [{"skill_id": "short-a", "quality": _quality()}]
    monkeypatch.setattr(rr, "recent_12m_rows", lambda: None)
    assert rr.overlay_listed_qualities(rows) == 0
    assert rows[0]["quality"]["R12"]["avg"] == 3.47
