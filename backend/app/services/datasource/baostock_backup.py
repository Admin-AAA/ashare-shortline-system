"""baostock (free, anonymous login) backup for Tushare ``trade_cal`` and ``index_daily``.

Second backup after akshare in ``akshare_backup.backup_gateway()``; breaker / timeout /
retry come from DatasetGateway, enabled switch is data_source_config(baostock, tushare_provider).
"""
from __future__ import annotations

import logging
import threading
from typing import Any, Mapping

from app.services.datasource.gateway import DataSourceError, ErrorKind

logger = logging.getLogger(__name__)

PROVIDER_NAME = "baostock"
CONFIG_KEY = (PROVIDER_NAME, "tushare_provider")
_lock = threading.Lock()  # baostock keeps one global socket session


def _bs():
    import baostock  # lazy: optional dependency

    return baostock


def _iso(compact: str) -> str:
    return f"{compact[:4]}-{compact[4:6]}-{compact[6:8]}"


def query_open_days(start: str, end: str) -> tuple[set[str], str]:
    """Returns (open days YYYYMMDD, last covered day YYYYMMDD) for [start, end]."""
    bs = _bs()
    with _lock:
        lg = bs.login()
        if str(getattr(lg, "error_code", "0")) != "0":
            raise DataSourceError(ErrorKind.NETWORK, f"baostock login: {lg.error_msg}", provider=PROVIDER_NAME)
        try:
            rs = bs.query_trade_dates(start_date=_iso(start), end_date=_iso(end))
            if str(rs.error_code) != "0":
                raise DataSourceError(ErrorKind.NETWORK, f"baostock query_trade_dates: {rs.error_msg}",
                                      provider=PROVIDER_NAME)
            opens: set[str] = set()
            last = ""
            while rs.next():
                row = dict(zip(rs.fields, rs.get_row_data()))
                day = str(row.get("calendar_date", "")).replace("-", "")
                if len(day) != 8:
                    continue
                last = max(last, day)
                if str(row.get("is_trading_day")) == "1":
                    opens.add(day)
            return opens, last
        finally:
            try:
                bs.logout()
            except Exception:  # noqa: BLE001 - 清理动作，抛出会盖掉原始错误
                logger.warning("baostock logout 失败，全局 socket 会话可能残留", exc_info=True)


class BaostockTradeCalProvider:
    name = PROVIDER_NAME
    config_keys = (CONFIG_KEY,)

    def supports(self, dataset: str, query: Mapping[str, Any]) -> bool:
        return dataset == "tushare.trade_cal"

    def fetch(self, dataset: str, query: Mapping[str, Any]) -> list[dict[str, Any]]:
        from app.services.datasource.akshare_backup import _range, calendar_rows

        params = dict(query.get("params") or {})
        start, end = _range(params, "cal_date")
        opens, last = query_open_days(start, end)
        if not last:
            return []
        return calendar_rows(opens, start, min(end, last), params, "baostock")


def _bs_index_code(ts_code: str) -> str:
    raw = str(ts_code or "").strip().upper()
    code, _, mkt = raw.partition(".")
    if not code or mkt not in {"SH", "SZ"}:
        raise DataSourceError(ErrorKind.INVALID_REQUEST, f"baostock index_daily needs ts_code like 000001.SH, got {ts_code!r}",
                              provider=PROVIDER_NAME)
    return f"{mkt.lower()}.{code}"


def query_index_daily(ts_code: str, start: str, end: str) -> list[dict[str, Any]]:
    """Fetch official index bars as Tushare-shaped rows (trade_date=YYYYMMDD)."""
    from app.services.datasource.akshare_backup import _compact, _num

    bs = _bs()
    symbol = _bs_index_code(ts_code)
    fields = "date,open,high,low,close,volume,amount,pctChg"
    with _lock:
        lg = bs.login()
        if str(getattr(lg, "error_code", "0")) != "0":
            raise DataSourceError(ErrorKind.NETWORK, f"baostock login: {lg.error_msg}", provider=PROVIDER_NAME)
        try:
            rs = bs.query_history_k_data_plus(
                symbol, fields,
                start_date=_iso(start), end_date=_iso(end),
                frequency="d", adjustflag="3",
            )
            if str(rs.error_code) != "0":
                raise DataSourceError(ErrorKind.UPSTREAM, f"baostock index_daily: {rs.error_msg}", provider=PROVIDER_NAME)
            rows: list[dict[str, Any]] = []
            while rs.error_code == "0" and rs.next():
                rec = dict(zip(fields.split(","), rs.get_row_data()))
                day = _compact(rec.get("date"))
                if not day:
                    continue
                pct = _num(rec.get("pctChg"))
                vol = _num(rec.get("volume"))
                rows.append({
                    "ts_code": ts_code,
                    "trade_date": day,
                    "open": _num(rec.get("open")),
                    "high": _num(rec.get("high")),
                    "low": _num(rec.get("low")),
                    "close": _num(rec.get("close")),
                    "vol": vol,
                    "volume": vol,
                    "amount": _num(rec.get("amount")),
                    "pct_chg": pct,
                    "source": "baostock_index",
                })
            return rows
        finally:
            try:
                bs.logout()
            except Exception:  # noqa: BLE001
                logger.warning("baostock logout 失败，全局 socket 会话可能残留", exc_info=True)


class BaostockIndexDailyProvider:
    name = PROVIDER_NAME
    config_keys = (CONFIG_KEY,)

    def supports(self, dataset: str, query: Mapping[str, Any]) -> bool:
        return dataset == "tushare.index_daily"

    def fetch(self, dataset: str, query: Mapping[str, Any]) -> list[dict[str, Any]]:
        from app.services.datasource.akshare_backup import _range

        params = dict(query.get("params") or {})
        ts_code = str(params.get("ts_code") or "").strip().upper()
        if not ts_code or "," in ts_code:
            return []
        start, end = _range(params, "trade_date")
        return query_index_daily(ts_code, start, end)
