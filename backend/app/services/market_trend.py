"""全市场等权指数趋势（Sprint4 §84）。

等权指数 = 每日全市场（成交额>0）个股 pct_chg（截尾 ±20%）均值的累乘。
输出信号日收盘可得的两个比值，供 strategy.yaml phases 当日级闸门使用：
  mkt_eqw_ma20_ratio = 指数收盘 / MA20
  mkt_eqw_ma60_ratio = 指数收盘 / MA60
历史不足 60 个交易日时为 0（闸门表达式统一写成 `x > 0 and x < 1`，缺数据不拦）。
回测（research_runner）与实盘（feature_builder）共用本模块，口径一致。
"""
from __future__ import annotations

import logging
import os
from datetime import date, timedelta
from typing import Any, Iterable, Mapping

from sqlalchemy import func, select

from app.models.market import DailyKbar, IndexDaily

logger = logging.getLogger(__name__)

FIELDS = ("mkt_eqw_ma20_ratio", "mkt_eqw_ma60_ratio", "mkt_rsi6", "mkt_qvix50_chg5")
_MIN_SAMPLE = 1000
_LOOKBACK_CAL_DAYS = 130
_QVIX_TS_CODE = "QVIX50.SH"


def _clip(v: float) -> float:
    return max(-20.0, min(20.0, float(v)))


def _rsi_wilder(values: list[float], n: int = 6) -> list[float]:
    """Wilder RSI（因果）；前 n 个涨跌幅均值做初值，预热不足返回 0。"""
    out = [0.0] * len(values)
    if len(values) <= n:
        return out
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, len(values)):
        delta = values[i] - values[i - 1]
        gains.append(max(0.0, delta))
        losses.append(max(0.0, -delta))
    avg_gain = sum(gains[:n]) / n
    avg_loss = sum(losses[:n]) / n
    out[n] = _rsi_value(avg_gain, avg_loss)
    for i in range(n + 1, len(values)):
        avg_gain = (avg_gain * (n - 1) + gains[i - 1]) / n
        avg_loss = (avg_loss * (n - 1) + losses[i - 1]) / n
        out[i] = _rsi_value(avg_gain, avg_loss)
    return out


def _rsi_value(avg_gain: float, avg_loss: float) -> float:
    if avg_loss <= 0:
        return 100.0 if avg_gain > 0 else 50.0
    if avg_gain <= 0:
        return 0.0
    return 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)


_RET_CACHE: dict[str, float] = {}
_COVER: list[str] = []  # [start, last_date_with_data]：_RET_CACHE 在该区间内完整


def daily_mean_returns(session: Any, start: str, end: str) -> dict[str, float]:
    """按日均值（进程内增量缓存：回放逐日递增调用时只补查新增日期）。"""
    if _COVER and start >= _COVER[0] and end <= _COVER[1]:
        return {d: r for d, r in _RET_CACHE.items() if start <= d <= end}
    q_start = start
    if _COVER and _COVER[0] <= start <= _COVER[1]:
        q_start = (date.fromisoformat(_COVER[1]) + timedelta(days=1)).isoformat()
    fresh = _query_mean_returns(session, q_start, end)
    if q_start == start:
        _RET_CACHE.clear()
        _COVER[:] = [start, start]
    _RET_CACHE.update(fresh)
    if fresh:
        _COVER[1] = max(_COVER[1], max(fresh))
    out = {d: r for d, r in _RET_CACHE.items() if start <= d <= end}
    return out


def seed_mean_returns(start: str, returns: Mapping[str, float]) -> None:
    """回放多进程：主进程查一次整窗按日均值后写入各进程缓存，与 daily_mean_returns 首次查询后的状态相同。"""
    _RET_CACHE.clear()
    _RET_CACHE.update(returns)
    _COVER[:] = [start, max(returns) if returns else start]


def _query_mean_returns(session: Any, start: str, end: str) -> dict[str, float]:
    pct = func.least(func.greatest(DailyKbar.pct_chg, -20.0), 20.0)
    rows = session.execute(
        select(DailyKbar.trade_date, func.avg(pct), func.count())
        .where(DailyKbar.trade_date >= start, DailyKbar.trade_date <= end, DailyKbar.amount > 0)
        .group_by(DailyKbar.trade_date)
    ).all()
    return {str(d): float(r) for d, r, n in rows if r is not None and int(n or 0) >= _MIN_SAMPLE}


def qvix_chg5_by_dates(session: Any, start: str, end: str) -> dict[str, float]:
    """QVIX50 相对 5 个交易日前的涨幅（T 收盘可得，因果）。

    数据：index_daily QVIX50.SH（期权隐含波动率，2015+）。上游脏数据口径：
    close<=0 丢弃；同日重复行按日期去重留最后有效行。前 5 个交易日不足或
    当日缺失的日期不返回（调用方按 0 处理 → 不触发 QVIX 尖峰，安全降级为价格恐慌门）。
    """
    q_start = (date.fromisoformat(start) - timedelta(days=15)).isoformat()
    rows = session.execute(
        select(IndexDaily.trade_date, IndexDaily.close)
        .where(
            IndexDaily.ts_code == _QVIX_TS_CODE,
            IndexDaily.trade_date >= q_start,
            IndexDaily.trade_date <= end,
            IndexDaily.close > 0,
        )
        .order_by(IndexDaily.trade_date)
    ).all()
    by_date: dict[str, float] = {}
    for d, cl in rows:
        if cl is not None and float(cl) > 0:
            by_date[str(d)] = float(cl)  # 同日重复留最后
    ds = sorted(by_date)
    out: dict[str, float] = {}
    for i, d in enumerate(ds):
        if i >= 5 and start <= d <= end and by_date[ds[i - 5]] > 0:
            out[d] = round(by_date[d] / by_date[ds[i - 5]] - 1.0, 6)
    return out


def ratios_from_returns(returns: Mapping[str, float]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    level = 1.0
    closes: list[float] = []
    for d in sorted(returns):
        level *= 1.0 + returns[d] / 100.0
        closes.append(level)
        r20 = level / (sum(closes[-20:]) / 20) if len(closes) >= 60 else 0.0
        r60 = level / (sum(closes[-60:]) / 60) if len(closes) >= 60 else 0.0
        out[d] = {"mkt_eqw_ma20_ratio": round(r20, 6), "mkt_eqw_ma60_ratio": round(r60, 6)}
    rsi6 = _rsi_wilder(closes, 6)
    for i, d in enumerate(sorted(returns)):
        out[d]["mkt_rsi6"] = round(rsi6[i], 6)
    return out


def trend_by_dates(session: Any, dates: Iterable[str]) -> dict[str, dict[str, float]]:
    ds = sorted(str(d) for d in dates)
    if not ds:
        return {}
    start = (date.fromisoformat(ds[0]) - timedelta(days=_LOOKBACK_CAL_DAYS)).isoformat()
    try:
        out = ratios_from_returns(daily_mean_returns(session, start, ds[-1]))
        qv = qvix_chg5_by_dates(session, start, ds[-1])
        for d in ds:
            out.setdefault(d, {})["mkt_qvix50_chg5"] = qv.get(d, 0.0)
        return out
    except Exception:  # noqa: BLE001 - 闸门字段缺失时退化为 0（不拦），不阻断出票
        logger.warning("market_trend.trend_by_dates failed: 趋势闸门字段按缺失处理（退化为不拦）", exc_info=True)
        return {}


def trend_for_live(session: Any, trade_date: str, stocks: Iterable[Mapping[str, Any]]) -> dict[str, float]:
    """实盘：DB 里还没有当日 K 线时，用当日行情 pct 均值补上最后一天。"""
    zero = {k: 0.0 for k in FIELDS}
    if not trade_date or os.environ.get("ASHARE_MKT_TREND_OFF") == "1":  # 研究对照：关闭趋势闸门
        return zero
    td = str(trade_date)[:10]
    try:
        start = (date.fromisoformat(td) - timedelta(days=_LOOKBACK_CAL_DAYS)).isoformat()
        rets = daily_mean_returns(session, start, td)
        if td not in rets:
            pcts = [_clip(s.get("pct") or 0) for s in stocks if float(s.get("amount") or 1) > 0]
            if len(pcts) < _MIN_SAMPLE:
                return zero
            rets[td] = sum(pcts) / len(pcts)
        res = dict(ratios_from_returns(rets).get(td, zero))
        try:
            qv = qvix_chg5_by_dates(session, (date.fromisoformat(td) - timedelta(days=15)).isoformat(), td)
            res["mkt_qvix50_chg5"] = qv.get(td, 0.0)
        except Exception:  # noqa: BLE001 - QVIX 缺失降级为 0（不触发尖峰），不阻断价格恐慌门
            res["mkt_qvix50_chg5"] = 0.0
        return res
    except Exception:  # noqa: BLE001
        logger.warning("market_trend.trend_for_live failed trade_date=%s: 趋势闸门退化为 0（不拦）", trade_date, exc_info=True)
        return zero
