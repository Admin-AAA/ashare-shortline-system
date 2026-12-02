"""§99 限售解禁回避：未来 N 个交易日内解禁占总股本 %（share_floats，严格 PIT）。

口径（scripts/midterm/lt_research17.py / scripts/research_unlock_entry_filter.py 共用）：
  - 只用有公告日的行。小石日历行（holder_name 以 'xiaoshi:' 开头）仍排除：该源已退役，
    早期比例曾按流通股本而不是总股本，和股东明细重叠。东财日历行若带公告日则保留。
  - 同一笔按 share_float_ratio 去重：去掉 eastmoney:/xiaoshi: 前缀后，股东（或限售类型）
    与解禁股数相同只留一次；两个来源的日历行只要股数和比例相同也只留一次。取最早公告日。
  - 窗口：float_date ∈ (T, T 之后第 N 个交易日]；PIT：只计 ann_date ≤ T 的行；
  - float_ratio 为占总股本 %。不同股东仍相加；公告日不同的股东分开，避免把尚未公告的份额提前算进 PIT。
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Iterable

from sqlalchemy import bindparam, text

from app.services.share_float_ratio import HOLDER_NORM_SQL, VENDOR_FLAG_SQL, aggregate_deduped_events

# (float_date, ann_date, ratio%)，均为 YYYYMMDD 字符串
Events = dict[str, list[tuple[str, str, float]]]

_SQL = f"""
SELECT code, float_date, holder_norm, is_vendor, float_share_key, ann, r FROM (
  SELECT code, float_date,
    {HOLDER_NORM_SQL} AS holder_norm,
    {VENDOR_FLAG_SQL} AS is_vendor,
    float_share_key,
    MIN(ann_date) AS ann,
    MAX(float_ratio) AS r
  FROM share_floats
  WHERE ann_date IS NOT NULL AND ann_date <> ''
    AND (holder_name IS NULL OR holder_name NOT LIKE 'xiaoshi:%%')
    AND float_date > :fd0 AND float_date <= :fd1 {{codes}}
  GROUP BY 1, 2, 3, 4, 5
) d
"""


def _ymd(d: str) -> str:
    return str(d).replace("-", "")[:8]


def load_events(db, fd_from: str, fd_to: str, codes: Iterable[str] | None = None) -> Events:
    """解禁事件（去重后按 (code, float_date, ann_date) 汇总）。fd_from 不含、fd_to 含。"""
    codes = sorted(set(codes)) if codes is not None else None
    if codes is not None and not codes:
        return {}
    sql = _SQL.format(codes="AND code IN :codes" if codes is not None else "").replace("%%", "%")
    q = text(sql)
    params: dict[str, Any] = {"fd0": _ymd(fd_from), "fd1": _ymd(fd_to)}
    if codes is not None:
        q = q.bindparams(bindparam("codes", expanding=True))
        params["codes"] = codes
    rows = []
    for code, fd, holder_norm, is_vendor, shares, ann, ratio in db.execute(q, params):
        holder = f"eastmoney:{holder_norm or ''}" if int(is_vendor or 0) else holder_norm
        rows.append((code, fd, holder, shares, ratio, ann))
    return aggregate_deduped_events(rows)


def ratio_between(events: Events, code: str, t: str, end: str, pit: bool = True) -> float:
    """float_date ∈ (t, end] 的解禁合计（占总股本 %）；pit=True 时只计 ann_date ≤ t。"""
    t, end = _ymd(t), _ymd(end)
    return sum(r for fd, ann, r in events.get(code, ()) if t < fd <= end and (not pit or ann <= t))


def nth_trading_day(db, as_of: str, n: int) -> str:
    """as_of 之后第 n 个交易日（YYYYMMDD）；trade_calendar 不够长时用工作日近似补足。"""
    t = _ymd(as_of)
    cal_min = db.execute(text("SELECT MIN(cal_date) FROM trade_calendar WHERE exchange='SSE' AND is_open=1")).scalar()
    if cal_min and t >= str(cal_min):
        days = [str(r[0]) for r in db.execute(text(
            "SELECT cal_date FROM trade_calendar WHERE exchange='SSE' AND is_open=1 AND cal_date>:d "
            "ORDER BY cal_date LIMIT :n"), {"d": t, "n": int(n)})]
    else:  # trade_calendar 只覆盖近端：历史日期用 daily_kbars 的交易日
        iso = f"{t[:4]}-{t[4:6]}-{t[6:]}"
        days = [str(r[0]).replace("-", "") for r in db.execute(text(
            "SELECT DISTINCT trade_date FROM daily_kbars WHERE code='000001' AND trade_date>:d "
            "ORDER BY trade_date LIMIT :n"), {"d": iso, "n": int(n)})]
    if len(days) >= n:
        return days[n - 1]
    d = _dt.datetime.strptime(days[-1] if days else t, "%Y%m%d").date()
    k = len(days)
    while k < n:
        d += _dt.timedelta(days=1)
        if d.weekday() < 5:
            k += 1
    return d.strftime("%Y%m%d")


def unlock_ratios(db, codes: Iterable[str], as_of: str, n_days: int, pit: bool = True) -> dict[str, float]:
    codes = sorted(set(codes))
    if not codes:
        return {}
    end = nth_trading_day(db, as_of, n_days)
    ev = load_events(db, as_of, end, codes)
    return {c: ratio_between(ev, c, as_of, end, pit) for c in codes}


def blocked_codes(db, codes: Iterable[str], as_of: str, n_days: int, threshold_pct: float) -> set[str]:
    """未来 n_days 个交易日内（PIT）解禁合计 ≥ threshold_pct% 总股本的代码。"""
    return {c for c, r in unlock_ratios(db, codes, as_of, n_days).items() if r >= threshold_pct - 1e-9}
