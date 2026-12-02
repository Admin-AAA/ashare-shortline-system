"""解禁比例去重：双源日历重复只计一次，不同股东仍相加。"""

import pytest

from app.services.feature_builder import _sum_float_ratio
from app.services.share_float_ratio import (
    aggregate_deduped_events,
    normalize_holder_name,
    sum_unique_float_ratios,
)
from app.services.unlock_filter import _SQL, ratio_between

# 301310 追加承诺批次：计划解禁 93,418,892 股，占总股本 48.6947%。两行相加是页面上的 97.39%。
_LOT = 93_418_900
_RATIO = 48.6947
_TYPE = "追加承诺限售股份上市流通"


def _row(
    holder, ratio=_RATIO, shares=_LOT, code="301310", float_date="20261202", ann=None
):
    return {
        "code": code,
        "float_date": float_date,
        "holder_name": holder,
        "float_share": shares,
        "float_ratio": ratio,
        "ann_date": ann,
    }


def test_dual_source_same_lot_counts_once():
    rows = [
        _row("eastmoney:" + _TYPE),
        _row("xiaoshi:" + _TYPE),
    ]
    assert sum_unique_float_ratios(rows) == pytest.approx(_RATIO)
    assert sum_unique_float_ratios(rows) < 50
    assert _sum_float_ratio(rows) == pytest.approx(_RATIO)


def test_share_count_float_noise_and_label_drift_still_one_event():
    rows = [
        _row("eastmoney:" + _TYPE, shares=93_418_892),
        _row("xiaoshi:追加承诺限售股份", shares=93_418_900),
    ]
    assert sum_unique_float_ratios(rows) == pytest.approx(_RATIO)


def test_same_type_disagreement_keeps_one_ratio_not_the_sum():
    """同一限售类型、股数不同：两个来源对同一批大小不一致，不能 48.69+16.51。"""
    rows = [
        _row("eastmoney:" + _TYPE, ratio=48.6947, shares=93_418_892),
        _row("xiaoshi:" + _TYPE, ratio=16.5127, shares=31_678_892),
    ]
    assert sum_unique_float_ratios(rows) == pytest.approx(48.6947)


def test_distinct_holders_and_distinct_types_still_sum():
    rows = [
        _row("股东甲", ratio=4.0, shares=5_000_000, code="600010"),
        _row(
            "股东乙", ratio=3.5, shares=5_000_000, code="600010"
        ),  # 股数相同但是另一个股东
        _row("股东甲", ratio=2.0, shares=2_000_000, code="600010"),  # 同一股东另一笔
        _row(
            "eastmoney:首发原股东限售股份", ratio=10.0, shares=8_000_000, code="600010"
        ),
        _row("xiaoshi:股权激励限售股份", ratio=1.5, shares=1_000_000, code="600010"),
    ]
    assert sum_unique_float_ratios(rows) == pytest.approx(4.0 + 3.5 + 2.0 + 10.0 + 1.5)


def test_reannouncement_of_same_holder_counts_once():
    rows = [
        ("600001", "20261116", "股东甲", 10_000_000, 4.0),
        ("600001", "20261116", "股东甲", 10_000_000, 4.0),
        ("600001", "20261116", "股东乙", 20_000_000, 2.0),
    ]
    assert sum_unique_float_ratios(rows) == pytest.approx(6.0)


def test_bj_duplicate_does_not_exceed_100():
    """920035 追加承诺批次占总股本 60.4667%。两个来源各记一行会超过 100%。"""
    ratio = round(0.604667242869 * 100, 4)
    rows = [
        _row(
            "eastmoney:追加承诺限售股份上市流通",
            ratio=ratio,
            shares=41_976_000,
            code="920035",
        ),
        _row(
            "xiaoshi:追加承诺限售股份上市流通",
            ratio=ratio,
            shares=41_976_000,
            code="920035",
        ),
    ]
    assert ratio * 2 > 100
    assert sum_unique_float_ratios(rows) == pytest.approx(ratio)


def test_different_dates_and_bare_ratios_still_sum():
    rows = [
        {
            "float_date": "2026-12-02",
            "holder_name": "eastmoney:甲",
            "float_share": 100,
            "float_ratio": 10.0,
        },
        {
            "float_date": "20261202",
            "holder_name": "xiaoshi:甲",
            "float_share": 100,
            "float_ratio": 10.0,
        },
        {
            "float_date": "2026-12-20",
            "holder_name": "eastmoney:甲",
            "float_share": 100,
            "float_ratio": 4.0,
        },
    ]
    assert sum_unique_float_ratios(rows) == pytest.approx(14.0)
    assert _sum_float_ratio([{"float_ratio": 12.5}, {"float_ratio": None}, {}]) == 12.5
    assert _sum_float_ratio([{"float_ratio": 1.0}, {"float_ratio": 2.5}]) == 3.5
    assert _sum_float_ratio([]) == 0.0


def test_pit_keeps_distinct_holders_apart_and_collapses_vendor_copies():
    rows = [
        _row(
            "股东甲", ratio=4.0, shares=1_000_000, float_date="20261220", ann="20261201"
        ),
        _row(
            "股东乙", ratio=3.0, shares=2_000_000, float_date="20261220", ann="20261215"
        ),
        _row("eastmoney:" + _TYPE, float_date="20261220", ann="20261101"),
        _row("xiaoshi:" + _TYPE, float_date="20261220", ann="20261120"),
    ]
    events = aggregate_deduped_events(rows)
    # 解禁日在信号日之后才计入；股东乙尚未公告，日历两行只留 11-01 那次。
    assert ratio_between(events, "301310", "20261202", "20261231") == pytest.approx(
        4.0 + _RATIO
    )
    assert ratio_between(
        events, "301310", "20261130", "20261231", pit=True
    ) == pytest.approx(_RATIO)
    assert ratio_between(
        events, "301310", "20261215", "20261231", pit=False
    ) == pytest.approx(7.0 + _RATIO)
    assert normalize_holder_name("eastmoney:" + _TYPE) == _TYPE
    assert normalize_holder_name("xiaoshi:" + _TYPE) == _TYPE


def test_unlock_filter_sql_strips_vendor_prefix():
    sql = _SQL.format(codes="").replace("%%", "%")
    assert "holder_key" not in sql
    assert "SUBSTRING(holder_name, 11)" in sql
    assert "SUBSTRING(holder_name, 9)" in sql
    assert "NOT LIKE 'xiaoshi:%'" in sql
    assert "{codes}" not in sql
