"""akshare (free, tokenless) backup provider behind Tushare for a few event/aux APIs.

Exposed as gateway datasets ``tushare.<api>`` so rows come back in the Tushare field
shape and existing ``get_pro().<api>()`` callers are unchanged.  Routing order is
always Tushare first (``TushareProviderRouter``), akshare only after Tushare failed or
returned empty (see ``tushare_client._TushareSession._call``).

APIs and upstreams (all verified on akshare==1.19.1):
* ``margin_detail``  <- stock_margin_detail_sse + stock_margin_detail_szse (1 req / exchange / day;
  both must succeed, never a half-market answer)
* ``stk_surv``       <- stock_jgdy_tj_em (东财机构调研统计; window <= 62 days)
* ``anns_d``         <- stock_notice_report("全部", day) (whole market per day, <= 7 days)
* ``trade_cal``      <- tool_trade_date_hist_sina (all SSE open days; days in range up to the
  last listed date get is_open 0/1); then baostock query_trade_dates (baostock_backup)
* ``index_daily``    <- 东财指数日 K（push2his kline）；再由 baostock query_history_k_data_plus 兜底。
  用于主源 teajoin 对已知指数返回 valid_empty 时仍能补到 6 只官方指数。
* ``pledge_stat``    <- stock_gpzy_pledge_ratio_em (中登 weekly, whole market per date;
  history back to 2018 available)
* ``repurchase``     <- 东财数据中心 RPTA_WEB_GETHGLIST_NEW（akshare stock_repurchase_em 同一张报表，
  这里按首次公告日 DIM_DATE 过滤只取窗口内的，不拉全量）。EXPLICIT ONLY：不进 tushare_client 的自动兜底，
  只由调用方（midterm 回购预案）在 Tushare 多次等待重试仍失败后显式调用。实测 2026-10-09..16：Tushare 29 条
  「预案」东财只覆盖 16 条（召回约 55%），东财每个回购方案只保留最新进度一行，所以结果是「降级」数据。

Breaker / timeout / retry come from ``DatasetGateway``; rate limit is a shared limiter
(``gateway:akshare``); enabled switch is ``data_source_config(akshare, tushare_provider)``.
Every row carries ``source`` (akshare_sse / akshare_szse / akshare_jgdy_em / ...).
"""
from __future__ import annotations

import threading
import time
from datetime import date, datetime, timedelta
from typing import Any, Callable, Mapping

from app.services.datasource.gateway import DataSourceError, DatasetGateway, ErrorKind

PROVIDER_NAME = "akshare"
CONFIG_KEY = (PROVIDER_NAME, "tushare_provider")
# 「数据源管理」里灾备那一列的数据项键：这个网关服务整族 tushare.<api>，开关按列生效。
BACKUP_ITEM_KEY = "tushare.backup"
AKSHARE_BACKUP_APIS: frozenset[str] = frozenset({"margin_detail", "stk_surv", "anns_d", "pledge_stat", "trade_cal", "index_daily"})
# Served by this provider but never as an automatic fallback (see module doc).
EXPLICIT_BACKUP_APIS: frozenset[str] = frozenset({"repurchase"})
MAX_REPURCHASE_WINDOW_DAYS = 62
EM_DATACENTER_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
# 东财 REPURPROGRESS -> Tushare repurchase.proc 口径（只有「预案」参与中线回购策略）
EM_REPURCHASE_PROC = {"001": "预案", "002": "股东大会通过", "003": "股东大会否决", "004": "实施",
                      "005": "停止实施", "006": "完成", "007": "提议"}
AKSHARE_RPM = 30
_CACHE_TTL = 600.0
MAX_SURV_WINDOW_DAYS = 62
# 全市场机构调研每个工作日通常上百条；akshare（东财统计页）偶发只回几行，那是「不完整」不是「成功」
MIN_SURV_ROWS_MARKET = 20
MAX_ANNS_DAYS = 7

_cache: dict[tuple, tuple[float, list[dict[str, Any]]]] = {}
_cache_lock = threading.Lock()


def _ak():
    import akshare  # lazy: heavy import, optional dependency

    return akshare


def _limit() -> None:
    from app.services.datasource.web_backups import _lim

    _lim("akshare", AKSHARE_RPM).acquire()


def suffix(code6: str) -> str:
    if code6.startswith(("4", "8", "92")):
        return "BJ"
    return "SH" if code6.startswith(("5", "6", "9")) else "SZ"


def ts_code(code6: str) -> str:
    code6 = str(code6).strip().zfill(6)
    return f"{code6}.{suffix(code6)}"


def _compact(value: Any) -> str:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    return digits[:8] if len(digits) >= 8 else ""


def _num(value: Any) -> float | None:
    if value is None:
        return None
    try:
        s = str(value).replace(",", "").strip()
        if s in ("", "-", "nan", "None", "NaN"):
            return None
        return float(s)
    except (TypeError, ValueError):
        return None


def _int(value: Any) -> int | None:
    v = _num(value)
    return None if v is None else int(v)


def _str(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return None if s in ("", "nan", "None", "NaT") else s


def _day(s: str) -> date:
    return datetime.strptime(s, "%Y%m%d").date()


def _records(df: Any) -> list[dict[str, Any]]:
    if df is None or getattr(df, "empty", True):
        return []
    return df.to_dict("records")


def _call(fn_name: str, **kwargs: Any) -> list[dict[str, Any]]:
    """One rate-limited akshare call; native schema drift -> CONTRACT (network errors propagate)."""
    key = (fn_name, tuple(sorted(kwargs.items())))
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
    _limit()
    fn: Callable[..., Any] = getattr(_ak(), fn_name)
    try:
        rows = _records(fn(**kwargs))
    except (KeyError, IndexError, AttributeError) as exc:
        raise DataSourceError(ErrorKind.CONTRACT, f"{fn_name}: {exc!r}", provider=PROVIDER_NAME) from exc
    except TypeError as exc:  # EM endpoints answer result=null for empty days
        if "NoneType" in str(exc):
            rows = []
        else:
            raise DataSourceError(ErrorKind.CONTRACT, f"{fn_name}: {exc!r}", provider=PROVIDER_NAME) from exc
    with _cache_lock:
        _cache[key] = (now + _CACHE_TTL, rows)
    return rows


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _range(params: Mapping[str, Any], single: str) -> tuple[str, str]:
    one = _compact(params.get(single))
    start = one or _compact(params.get("start_date"))
    end = one or _compact(params.get("end_date")) or start
    if not start:
        raise DataSourceError(ErrorKind.INVALID_REQUEST, f"akshare backup needs {single} or start_date",
                              provider=PROVIDER_NAME)
    return start, end


def _filter_code(rows: list[dict[str, Any]], params: Mapping[str, Any]) -> list[dict[str, Any]]:
    want = {c.strip().upper() for c in str(params.get("ts_code") or "").split(",") if c.strip()}
    return [r for r in rows if r["ts_code"] in want] if want else rows


# ── per-API mappers (output = Tushare field names) ──────────────────────────
def map_margin_sse(rows: list[dict[str, Any]], td: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        code = str(r.get("标的证券代码") or "").strip()
        if len(code) != 6:
            continue
        out.append({
            "trade_date": _compact(r.get("信用交易日期")) or td, "ts_code": ts_code(code),
            "name": _str(r.get("标的证券简称")),
            "rzye": _num(r.get("融资余额")), "rqye": None, "rzmre": _num(r.get("融资买入额")),
            "rqyl": _num(r.get("融券余量")), "rzche": _num(r.get("融资偿还额")), "rqchl": _num(r.get("融券偿还量")),
            "rqmcl": _num(r.get("融券卖出量")), "rzrqye": None, "source": "akshare_sse",
        })
    return out


def map_margin_szse(rows: list[dict[str, Any]], td: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        code = str(r.get("证券代码") or "").strip().zfill(6)
        if len(code) != 6 or not code.isdigit():
            continue
        out.append({
            "trade_date": td, "ts_code": ts_code(code), "name": _str(r.get("证券简称")),
            "rzye": _num(r.get("融资余额")), "rqye": _num(r.get("融券余额")), "rzmre": _num(r.get("融资买入额")),
            "rqyl": _num(r.get("融券余量")), "rzche": None, "rqchl": None,
            "rqmcl": _num(r.get("融券卖出量")), "rzrqye": _num(r.get("融资融券余额")), "source": "akshare_szse",
        })
    return out


def map_surv(rows: list[dict[str, Any]], start: str, end: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        code = str(r.get("代码") or "").strip()
        sd = _compact(r.get("接待日期"))
        if len(code) != 6 or not sd or not (start <= sd <= end):
            continue
        out.append({
            "ts_code": ts_code(code), "name": _str(r.get("名称")), "surv_date": sd,
            "fund_visitors": _str(r.get("接待人员")), "rece_place": _str(r.get("接待地点")),
            "rece_mode": _str(r.get("接待方式")), "rece_org": None, "org_type": None, "comp_rece": None,
            "org_count": _int(r.get("接待机构数量")), "ann_date": _compact(r.get("公告日期")) or None,
            "source": "akshare_jgdy_em",
        })
    return out


def map_anns(rows: list[dict[str, Any]], day: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        code = str(r.get("代码") or "").strip()
        title = _str(r.get("公告标题"))
        if len(code) != 6 or not title:
            continue
        out.append({
            "ts_code": ts_code(code), "symbol": code, "name": _str(r.get("名称")), "title": title,
            "ann_type": _str(r.get("公告类型")), "ann_date": _compact(r.get("公告日期")) or day,
            "ann_time": None, "url": _str(r.get("网址")), "source": "akshare_notice_em",
        })
    return out


def map_pledge(rows: list[dict[str, Any]], end_date: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        code = str(r.get("股票代码") or "").strip()
        if len(code) != 6:
            continue
        out.append({
            "ts_code": ts_code(code), "end_date": _compact(r.get("交易日期")) or end_date,
            "pledge_count": _int(r.get("质押笔数")),
            "unrest_pledge": _num(r.get("无限售股质押数")),  # 万股, same unit as Tushare
            "rest_pledge": _num(r.get("限售股质押数")),
            "total_share": None, "rest_total": None,
            "pledge_ratio": _num(r.get("质押比例")),  # %
            "source": "akshare_gpzy_em",
        })
    return out


def _em_report(report: str, flt: str, sort: str, max_pages: int = 20) -> list[dict[str, Any]]:
    """东财数据中心报表（akshare 各 *_em 函数背后的同一接口），带过滤条件分页拉取。"""
    import requests

    key = ("em", report, flt)
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
    rows: list[dict[str, Any]] = []
    page, pages = 1, 1
    while page <= min(pages, max_pages):
        _limit()
        resp = requests.get(EM_DATACENTER_URL, timeout=(5, 20), params={
            "sortColumns": sort, "sortTypes": ",".join(["-1"] * len(sort.split(","))), "pageSize": "500",
            "pageNumber": str(page), "reportName": report, "columns": "ALL", "source": "WEB",
            "client": "WEB", "filter": flt})
        resp.raise_for_status()
        payload = resp.json()
        result = payload.get("result")
        if result is None:  # EM answers result=null (code 9201) for an empty filter result
            if payload.get("success") is False and payload.get("code") not in (9201, "9201"):
                raise DataSourceError(ErrorKind.CONTRACT, f"{report}: {payload.get('message')}",
                                      provider=PROVIDER_NAME)
            break
        pages = int(result.get("pages") or 1)
        rows += list(result.get("data") or [])
        page += 1
    with _cache_lock:
        _cache[key] = (now + _CACHE_TTL, rows)
    return rows


def map_repurchase(rows: list[dict[str, Any]], start: str, end: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        code = str(r.get("DIM_SCODE") or "").strip()
        ann = _compact(r.get("DIM_DATE"))
        if len(code) != 6 or not ann or not (start <= ann <= end):
            continue
        amount = _num(r.get("REPURAMOUNTLIMIT"))
        if amount is None:
            amount = _num(r.get("JESX"))
        out.append({
            "ts_code": ts_code(code), "ann_date": ann, "end_date": None,
            "proc": EM_REPURCHASE_PROC.get(str(r.get("REPURPROGRESS") or ""), _str(r.get("REPURPROGRESS"))),
            "exp_date": _compact(r.get("REPURENDDATE")) or None,
            "vol": _num(r.get("REPURNUMCAP")), "amount": amount,
            "high_limit": _num(r.get("REPURPRICECAP")), "low_limit": _num(r.get("REPURPRICELOWER")),
            "source": "em_hglist",
        })
    return out


def calendar_rows(opens: set[str], start: str, end: str, params: Mapping[str, Any],
                  source: str) -> list[dict[str, Any]]:
    """Tushare trade_cal shape for every calendar day in [start, end]; honours is_open filter."""
    out: list[dict[str, Any]] = []
    d, last = _day(start), _day(end)
    want = str(params.get("is_open") or "").strip()
    while d <= last:
        day = d.strftime("%Y%m%d")
        is_open = 1 if day in opens else 0
        if not want or str(is_open) == want:
            out.append({"exchange": str(params.get("exchange") or "SSE"), "cal_date": day,
                        "is_open": is_open, "source": source})
        d += timedelta(days=1)
    return out


# ── provider ────────────────────────────────────────────────────────────────
class AkshareProvider:
    name = PROVIDER_NAME
    config_keys = (CONFIG_KEY,)

    def supports(self, dataset: str, query: Mapping[str, Any]) -> bool:
        return dataset.startswith("tushare.") and dataset.split(".", 1)[1] in (AKSHARE_BACKUP_APIS | EXPLICIT_BACKUP_APIS)

    def fetch(self, dataset: str, query: Mapping[str, Any]) -> list[dict[str, Any]]:
        api = dataset.split(".", 1)[1]
        params = dict(query.get("params") or {})
        return _filter_code(getattr(self, f"_{api}")(params), params)

    def _margin_detail(self, params: Mapping[str, Any]) -> list[dict[str, Any]]:
        td = _compact(params.get("trade_date"))
        if not td:
            raise DataSourceError(ErrorKind.INVALID_REQUEST, "margin_detail backup needs trade_date",
                                  provider=PROVIDER_NAME)
        sse = map_margin_sse(_call("stock_margin_detail_sse", date=td), td)
        szse = map_margin_szse(_call("stock_margin_detail_szse", date=td), td)
        if not sse or not szse:  # never hand back half the market
            return []
        return sse + szse

    def _stk_surv(self, params: Mapping[str, Any]) -> list[dict[str, Any]]:
        start, end = _range(params, "trade_date")
        if (date.today() - _day(start)).days > MAX_SURV_WINDOW_DAYS:
            raise DataSourceError(ErrorKind.INVALID_REQUEST, "stk_surv backup window too old",
                                  provider=PROVIDER_NAME)
        since = (_day(start) - timedelta(days=1)).strftime("%Y%m%d")
        rows = map_surv(_call("stock_jgdy_tj_em", date=since), start, end)
        if params.get("ts_code"):
            return [r for r in rows if r["ts_code"] == params["ts_code"]]
        d0, d1 = _day(start), _day(end)
        has_weekday = any((d0 + timedelta(days=i)).weekday() < 5 for i in range((d1 - d0).days + 1))
        if has_weekday and len(rows) < MIN_SURV_ROWS_MARKET:
            # 窗口含工作日却不足 MIN_SURV_ROWS_MARKET 条：当作失败/空，不能让半截数据被网关记成成功并写库
            import logging as _logging
            _logging.getLogger(__name__).warning(
                "akshare stk_surv backup only %d rows for %s..%s (< %d); treated as incomplete",
                len(rows), start, end, MIN_SURV_ROWS_MARKET)
            return []
        return rows

    def _anns_d(self, params: Mapping[str, Any]) -> list[dict[str, Any]]:
        start, end = _range(params, "ann_date")
        d0, d1 = _day(start), _day(end)
        if (d1 - d0).days >= MAX_ANNS_DAYS:
            raise DataSourceError(ErrorKind.INVALID_REQUEST, "anns_d backup range > 7 days", provider=PROVIDER_NAME)
        out: list[dict[str, Any]] = []
        d = d0
        while d <= d1:
            day = d.strftime("%Y%m%d")
            out += map_anns(_call("stock_notice_report", symbol="全部", date=day), day)
            d += timedelta(days=1)
        return out

    def _repurchase(self, params: Mapping[str, Any]) -> list[dict[str, Any]]:
        start, end = _range(params, "ann_date")
        if (_day(end) - _day(start)).days > MAX_REPURCHASE_WINDOW_DAYS:
            raise DataSourceError(ErrorKind.INVALID_REQUEST, "repurchase backup window > 62 days",
                                  provider=PROVIDER_NAME)
        a, b = _day(start).isoformat(), _day(end).isoformat()
        return map_repurchase(_em_report("RPTA_WEB_GETHGLIST_NEW", f"(DIM_DATE>='{a}')(DIM_DATE<='{b}')",
                                         "UPD,DIM_DATE,DIM_SCODE"), start, end)

    def _trade_cal(self, params: Mapping[str, Any]) -> list[dict[str, Any]]:
        start, end = _range(params, "cal_date")
        opens = {_compact(r.get("trade_date")) for r in _call("tool_trade_date_hist_sina")}
        opens.discard("")
        if not opens:
            return []
        return calendar_rows(opens, start, min(end, max(opens)), params, "akshare_sina")

    def _index_daily(self, params: Mapping[str, Any]) -> list[dict[str, Any]]:
        ts_code = str(params.get("ts_code") or "").strip().upper()
        if not ts_code or "," in ts_code:
            # 主路径总是按单只指数查询；多代码或空代码不在备源范围，避免误拉全市场。
            return []
        start, end = _range(params, "trade_date")
        return fetch_index_daily_eastmoney(ts_code, start, end)

    def _pledge_stat(self, params: Mapping[str, Any]) -> list[dict[str, Any]]:
        # 中登 data is weekly (Fridays).  end_date given: that date, else the last 3 Fridays <= it;
        # no end_date (per-stock "latest"): last 3 Fridays from today.  Whole market cached per date.
        end = _compact(params.get("end_date"))
        if end:
            rows = map_pledge(_call("stock_gpzy_pledge_ratio_em", date=end), end)
            if rows:
                return rows
        d = _day(end) if end else date.today()
        d -= timedelta(days=(d.weekday() - 4) % 7)
        if end and d.strftime("%Y%m%d") == end:
            d -= timedelta(days=7)
        for _ in range(3):
            day = d.strftime("%Y%m%d")
            rows = map_pledge(_call("stock_gpzy_pledge_ratio_em", date=day), day)
            if rows:
                return rows
            d -= timedelta(days=7)
        return []


def _index_secid(ts_code: str) -> str:
    """000001.SH -> 1.000001; 399006.SZ -> 0.399006. 不能复用股票 _secid（上证指数以 000 开头）。"""
    raw = str(ts_code or "").strip().upper()
    code, _, mkt = raw.partition(".")
    if not code or mkt not in {"SH", "SZ"}:
        raise DataSourceError(ErrorKind.INVALID_REQUEST, f"index_daily backup needs ts_code like 000001.SH, got {ts_code!r}",
                              provider=PROVIDER_NAME)
    return f"{'1' if mkt == 'SH' else '0'}.{code}"


def map_index_daily(ts_code: str, start: str, end: str, lines: list[str]) -> list[dict[str, Any]]:
    """东财 kline 字段: date,open,close,high,low,volume,amount,...,pct_chg,..."""
    out: list[dict[str, Any]] = []
    for line in lines:
        p = str(line).split(",")
        if len(p) < 7:
            continue
        day = _compact(p[0])
        if not day or day < start or day > end:
            continue
        pct = _num(p[8]) if len(p) > 8 else None
        out.append({
            "ts_code": ts_code,
            "trade_date": day,
            "open": _num(p[1]),
            "close": _num(p[2]),
            "high": _num(p[3]),
            "low": _num(p[4]),
            "vol": _num(p[5]),
            "volume": _num(p[5]),
            "amount": _num(p[6]),
            "pct_chg": pct,
            "source": "eastmoney_index",
        })
    return out


def fetch_index_daily_eastmoney(ts_code: str, start: str, end: str) -> list[dict[str, Any]]:
    from app.services.datasource.eastmoney import _get

    secid = _index_secid(ts_code)
    payload = _get(
        "https://push2his.eastmoney.com/api/qt/stock/kline/get",
        {
            "secid": secid,
            "klt": 101,
            "fqt": 0,
            "beg": start,
            "end": end,
            "fields1": "f1,f2,f3,f4,f5,f6",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        },
    )
    lines = ((payload.get("data") or {}).get("klines") or []) if isinstance(payload, dict) else []
    return map_index_daily(ts_code, start, end, [str(x) for x in lines])


_GATEWAY: DatasetGateway | None = None


def backup_gateway() -> DatasetGateway:
    global _GATEWAY
    if _GATEWAY is None:
        from app.services.datasource.baostock_backup import BaostockIndexDailyProvider, BaostockTradeCalProvider

        _GATEWAY = DatasetGateway(
            [AkshareProvider(), BaostockTradeCalProvider(), BaostockIndexDailyProvider()],
            item_key=BACKUP_ITEM_KEY,
        )
    return _GATEWAY


def backup_enabled() -> bool:
    from app.services.datasource.gateway import item_enabled, provider_enabled

    return provider_enabled(AkshareProvider()) and item_enabled(BACKUP_ITEM_KEY, PROVIDER_NAME)
