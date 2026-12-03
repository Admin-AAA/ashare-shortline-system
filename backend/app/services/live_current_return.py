"""画像条前瞻格：近 12 个月已入场推荐的当前收益。

已卖出沿用现行生产结算，不另改费率。持有中沿用已经算好的浮动盈亏
（中长线是批次结算的 holding.ret，短线是 outcome 的 close_return：入场成交价到最新收盘），
不再套一套新的成交假设。待买入没有仓位，只计数，不进均值和中位数。
回放不进这个函数的短线入口；中长线调用方只把 origin=live 的行传进来。
"""

from __future__ import annotations

import datetime as _dt
from statistics import median
from typing import Any

from app.engine.trading_costs import net_return_after_cost

# 与 horizon_analytics.PORTRAIT_CLOSED_WINDOW_DAYS 同一长度：信号日 >= 锚点往前 365 个自然日。
CURRENT_RETURN_WINDOW_DAYS = 365
_SETTLED_LABELS = frozenset({"success", "failed"})


def summarize_current_returns(
    closed: list[float],
    floating: list[float],
    pending: int,
    *,
    nd: int,
) -> dict[str, Any]:
    """已平仓 + 持有中合成一个样本。pending 只计数。空样本的均值/中位数是 None，不是 0。"""
    sample = [*closed, *floating]
    n = len(sample)
    return {
        "n": n,
        "avg": round(sum(sample) / n, nd) if n else None,
        "median": round(float(median(sample)), nd) if n else None,
        "closed_n": len(closed),
        "floating_n": len(floating),
        "pending_n": pending,
    }


def horizon_live_mark(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """中长线实盘行 → 画像前瞻格。

    closed.ret 已是生产结算（含 0.27% 往返成本）。holding.ret 已是入场开盘到最新收盘
    （或盘中现价）的浮动盈亏，这里不再扣一次成本。skipped / 无 ret 的持有中不进样本。
    """
    closed: list[float] = []
    floating: list[float] = []
    pending = 0
    for row in rows:
        status = str(row.get("status") or "")
        ret = row.get("ret")
        if status == "closed" and ret is not None:
            closed.append(float(ret))
        elif status == "holding" and ret is not None:
            floating.append(float(ret))
        elif status == "pending":
            pending += 1
    summary = summarize_current_returns(closed, floating, pending, nd=2)
    return {
        "n": summary["n"],
        "avg_ret": summary["avg"],
        "median_ret": summary["median"],
        "closed_n": summary["closed_n"],
        "floating_n": summary["floating_n"],
        "pending_n": summary["pending_n"],
    }


def _get(row: Any, key: str, default: Any = None) -> Any:
    if isinstance(row, dict):
        return row.get(key, default)
    return getattr(row, key, default)


def _iso_date(value: Any) -> str:
    digits = str(value or "").strip().replace("-", "")
    if len(digits) >= 8 and digits[:8].isdigit():
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    return ""


def _short_kind_and_return(row: Any) -> tuple[str, float | None]:
    """短线一条推荐落到 closed / floating / pending / ignore。

    已卖出用 net_return_after_cost(executed_return)，与 by-strategy 的 sold_* 同一成本函数。
    持有中（provisional 且已入场）用 close_return：入场成交价到窗口内最新收盘，不含出场滑点、不再扣税费。
    close_return 缺失时退回已写入的 executed_return，仍不另扣税费。
    """
    raw = _get(row, "outcome_label")
    label = str(raw or "pending").strip().lower()
    if label == "risk_hit":
        label = "failed"
    triggered = bool(_get(row, "entry_triggered"))
    if label in _SETTLED_LABELS and triggered:
        gross = _get(row, "executed_return")
        if gross is None:
            gross = _get(row, "close_return")
        if gross is None:
            return "closed", None
        return "closed", net_return_after_cost(float(gross))
    # provisional 是观察期没走完的临时标记。pending 但已经记了入场，同样是持仓，不能当成待买入的 0%。
    if triggered and label in {"provisional", "pending"}:
        mark = _get(row, "close_return")
        if mark is None:
            mark = _get(row, "executed_return")
        if mark is None:
            return "floating", None
        return "floating", float(mark)
    if raw is None or label == "pending":
        return "pending", None
    return "ignore", None


def short_live_mark_fields(
    rows: list[Any],
    *,
    today: _dt.date,
    window_days: int = CURRENT_RETURN_WINDOW_DAYS,
) -> dict[str, Any]:
    """live_forward 推荐行 → 短线画像前瞻格字段。调用方必须已经限定 live_forward，这里不再看回放。

    窗口按 trade_date（信号日），截止日是 today，不套结算滞后期：滞后期会把还没卖出的近期推荐裁掉。
    """
    start = (today - _dt.timedelta(days=window_days)).isoformat()
    end = today.isoformat()
    closed: list[float] = []
    floating: list[float] = []
    pending = 0
    for row in rows:
        iso = _iso_date(_get(row, "trade_date"))
        if not iso or iso < start or iso > end:
            continue
        kind, ret = _short_kind_and_return(row)
        if kind == "closed" and ret is not None:
            closed.append(ret)
        elif kind == "floating" and ret is not None:
            floating.append(ret)
        elif kind == "pending":
            pending += 1
    summary = summarize_current_returns(closed, floating, pending, nd=3)
    return {
        "mark_n": summary["n"],
        "mark_avg_net_return": summary["avg"],
        "mark_median_net_return": summary["median"],
        "mark_closed_n": summary["closed_n"],
        "mark_floating_n": summary["floating_n"],
        "mark_pending_n": summary["pending_n"],
        "mark_window_start": start,
        "mark_window_end": end,
        "mark_window_basis": "trade_date",
    }
