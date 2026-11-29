"""股东减持事件 data/midterm/events/holdertrade_de_<年>.parquet 的每晚增量刷新（L-252 mid-reduce-dip 读它出票）。

为什么：这批文件原来只由 scripts/midterm/backfill_longterm.py events_de 一次性回填，之后只有开机自愈在滞后 >3 天时补拉，
mid-reduce-dip 上线后当天公告必须在 21:30 出票前入库（推后 1 个交易日超额少约三成，L-252）。

怎么刷：经数据网关 stk_holdertrade(trade_type=DE, start_date, end_date) 拉最近 LOOKBACK_DAYS 个自然日（每晚 1 次调用；
行数接近单页上限时对半拆窗口，拆开的请求之间限速），按 KEY_COLS 去重后并入对应年份文件，写临时文件再 os.replace。
告警：网关取数失败、或当天是交易日但拉回的当天公告为 0 行（2022-04 起每个交易日都有减持公告），都 emit_alert，不静默。
"""
from __future__ import annotations

import datetime as _dt
import logging
import os
import tempfile
import time
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

EVENTS_DIR = Path(__file__).resolve().parents[2] / "data" / "midterm" / "events"
LOOKBACK_DAYS = 10
ROW_CAP = 2900  # 与 backfill_longterm.EVENTS_DE_SPECS 相同：接近上游单页上限就对半拆
SPLIT_SLEEP_SECONDS = 0.6
KEY_COLS = ("ts_code", "ann_date", "holder_name", "holder_type", "in_de", "change_vol", "change_ratio",
            "after_share", "after_ratio", "avg_price", "total_share")


def _fetch(start: str, end: str):
    """[start, end]（YYYYMMDD）按公告日拉 DE；接近行数上限时对半拆。任一段失败返回 None。"""
    from app.services.midterm_service import _pro_fetch_with_wait

    df = _pro_fetch_with_wait("stk_holdertrade", f"DE {start}-{end}", start_date=start, end_date=end, trade_type="DE")
    if df is None:
        return None
    if len(df) >= ROW_CAP and start != end:
        a, b = (_dt.datetime.strptime(x, "%Y%m%d").date() for x in (start, end))
        mid = a + (b - a) / 2
        left = _fetch(start, mid.strftime("%Y%m%d"))
        time.sleep(SPLIT_SLEEP_SECONDS)
        right = _fetch((mid + _dt.timedelta(days=1)).strftime("%Y%m%d"), end)
        if left is None or right is None:
            return None
        df = pd.concat([left, right], ignore_index=True)
    return df


def _atomic_parquet(df: pd.DataFrame, path: Path) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".parquet.tmp")
    os.close(fd)
    try:
        df.to_parquet(tmp, index=False)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def merge_into_year_files(new: pd.DataFrame, events_dir: Path = EVENTS_DIR) -> dict[str, int]:
    """把新拉到的行并入各年份文件，返回每年新增行数。"""
    new = new.copy()
    new["ann_date"] = new["ann_date"].astype(str).str.replace("-", "").str[:8]
    for col in ("change_vol", "change_ratio", "after_share", "after_ratio", "avg_price", "total_share"):
        if col in new:
            new[col] = pd.to_numeric(new[col], errors="coerce")
    added: dict[str, int] = {}
    events_dir.mkdir(parents=True, exist_ok=True)
    for year, part in new.groupby(new["ann_date"].str[:4]):
        f = events_dir / f"holdertrade_de_{year}.parquet"
        old = pd.read_parquet(f) if f.exists() else part.iloc[0:0]
        old = old.assign(ann_date=old["ann_date"].astype(str).str.replace("-", "").str[:8])
        keys = [c for c in KEY_COLS if c in old.columns and c in part.columns]
        merged = pd.concat([old, part], ignore_index=True).drop_duplicates(subset=keys, keep="first")
        added[year] = len(merged) - len(old)
        if added[year]:
            _atomic_parquet(merged, f)
    return added


def refresh(trade_date: str, is_open_day: bool, events_dir: Path = EVENTS_DIR,
            lookback_days: int = LOOKBACK_DAYS) -> dict[str, Any]:
    """trade_date（YYYY-MM-DD）当晚刷新。返回状态摘要；失败或当天 0 行时已 emit_alert。"""
    from app.core.alerts import emit_alert

    end = _dt.date.fromisoformat(trade_date)
    start = end - _dt.timedelta(days=lookback_days)
    s, e = start.strftime("%Y%m%d"), end.strftime("%Y%m%d")
    t0 = time.monotonic()
    df = _fetch(s, e)
    if df is None:
        emit_alert("holdertrade_de_refresh_failed", trade_date,
                   f"{trade_date} 股东减持事件经网关增量拉取失败（{s}-{e}），mid-reduce-dip 当天不出票")
        return {"status": "failed", "window": f"{s}-{e}", "seconds": round(time.monotonic() - t0, 1)}
    today_rows = int((df["ann_date"].astype(str).str.replace("-", "").str[:8] == e).sum()) if len(df) else 0
    added = merge_into_year_files(df, events_dir) if len(df) else {}
    out = {"status": "completed", "window": f"{s}-{e}", "fetched": len(df), "today_rows": today_rows,
           "added": added, "seconds": round(time.monotonic() - t0, 1)}
    if is_open_day and today_rows == 0:
        out["status"] = "empty"
        emit_alert("holdertrade_de_refresh_empty", trade_date,
                   f"{trade_date} 是交易日，但股东减持事件拉回当天公告 0 行（窗口 {s}-{e} 共 {len(df)} 行）；"
                   "2022-04 起每个交易日都有减持公告，可能是上游未发布或取数异常，mid-reduce-dip 当天不出票")
    return out
