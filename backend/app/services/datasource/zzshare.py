# zzshare（自在量化开放接口，https://api.zizizaizai.com）接入。
# 直接调用它的 HTTP 数据接口（与官方 SDK 同一组端点），网关侧统一做限流、熔断与错误分类。
# 覆盖两处：bar.daily 的日 K 线（_fetch_zzshare_kline 调用 fetch_daily_rows），
# bar.minute 的 5/15/30/60 分钟 K 线（ZzshareMinuteProvider）。
# 匿名即可用；配置 ASHARE_ZZSHARE_TOKEN 后请求头换成正式 sdk-key。
from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

import requests

from app.services.datasource.adapter import ProviderBase, code6 as _code6, to_float
from app.services.datasource.gateway import DataSourceError, ErrorKind

PROVIDER_NAME = "zzshare"
DAILY_PROVIDER_NAME = "zzshare_kline"
MINUTE_PROVIDER_NAME = "zzshare_minute"
ANONYMOUS_KEY = "anonymous"
# 单次分钟区间最多返回 1000 根；按周期限制可查询的自然日跨度，超出则不接（避免半截数据被当成成功）。
MINUTE_SPECS: dict[str, tuple[int, int]] = {  # freq -> (最大自然日跨度, 每交易日根数)
    "5": (180, 48), "15": (365, 16), "30": (365, 8), "60": (730, 4),
}
MAX_MINUTE_BARS = 1000
_LIM: list[Any] = []


def _settings():
    from app.core.config import get_settings

    return get_settings()


def _limit() -> None:
    """日 K 与分钟共用同一个限流桶（匿名额度按账号/IP 计）。"""
    if not _LIM:
        from app.services.tushare_transport import _make_limiter

        rpm = int(getattr(_settings(), "zzshare_rate_limit_per_minute", 30))
        _LIM.append(_make_limiter("gateway:zzshare", rpm))
    _LIM[0].acquire()


def enabled() -> bool:
    return bool(getattr(_settings(), "zzshare_enabled", True))


def _base_url() -> str:
    return str(getattr(_settings(), "zzshare_base_url", "https://api.zizizaizai.com") or "").rstrip("/")


def _token() -> str:
    return str(getattr(_settings(), "zzshare_token", "") or "").strip() or ANONYMOUS_KEY


def zz_code(value: Any, exchange: Any = "") -> str:
    """6 位代码 -> zzshare 代码（600000.SH / 000001.SZ / 920001.BJ）。"""
    raw = str(value or "").strip()
    if "." in raw:
        return raw.upper()
    body = "".join(ch for ch in raw if ch.isdigit())[-6:]
    suffix = str(exchange or "").strip().upper()
    if suffix in ("SH", "SZ", "BJ"):
        return f"{body}.{suffix}"
    from app.services.datasource.akshare_backup import suffix as _suffix

    return f"{body}.{_suffix(body)}"


def _compact(value: Any) -> str:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    return digits[:8] if len(digits) >= 8 else ""


def _iso_day(value: Any) -> str:
    digits = _compact(value)
    return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}" if digits else ""


def _get(path: str, params: Mapping[str, Any] | None = None) -> Any:
    settings = _settings()
    timeout = float(getattr(settings, "zzshare_timeout_seconds", 20.0))
    _limit()
    try:
        resp = requests.get(
            f"{_base_url()}/{path.lstrip('/')}",
            params=dict(params or {}),
            headers={"sdk-key": _token()},
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise DataSourceError(ErrorKind.TIMEOUT, f"zzshare {path} 超时", provider=PROVIDER_NAME) from exc
    except requests.RequestException as exc:
        raise DataSourceError(ErrorKind.NETWORK, f"zzshare {path} 网络失败: {exc}", provider=PROVIDER_NAME) from exc
    status = resp.status_code
    if status in (401, 403):
        raise DataSourceError(ErrorKind.NO_PERMISSION, f"zzshare {path} HTTP {status}", provider=PROVIDER_NAME)
    if status == 429:
        raise DataSourceError(ErrorKind.RATE_LIMIT, f"zzshare {path} HTTP 429", provider=PROVIDER_NAME)
    if status in (400, 422):
        raise DataSourceError(ErrorKind.INVALID_REQUEST, f"zzshare {path} HTTP {status}", provider=PROVIDER_NAME)
    if status >= 500:
        raise DataSourceError(ErrorKind.UPSTREAM, f"zzshare {path} HTTP {status}", provider=PROVIDER_NAME)
    if status != 200:
        raise DataSourceError(ErrorKind.UPSTREAM, f"zzshare {path} HTTP {status}", provider=PROVIDER_NAME)
    try:
        payload = resp.json()
    except ValueError as exc:
        raise DataSourceError(ErrorKind.CONTRACT, f"zzshare {path} 返回非 JSON", provider=PROVIDER_NAME) from exc
    code = payload.get("code") if isinstance(payload, Mapping) else None
    if code not in (None, 200, 20000):
        message = str(payload.get("message") or payload.get("detail") or "").strip()
        raise DataSourceError(ErrorKind.UPSTREAM, f"zzshare {path} 业务码 {code}: {message}",
                              provider=PROVIDER_NAME)
    return payload.get("data") if isinstance(payload, Mapping) else payload


def _records(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [r for r in data if isinstance(r, Mapping)]
    if isinstance(data, Mapping):
        rows = data.get("list")
        if isinstance(rows, list):
            return [r for r in rows if isinstance(r, Mapping)]
    return []


def fetch_daily_rows(code: Any, exchange: Any, start_date: Any, end_date: Any) -> list[dict[str, Any]]:
    """单只股票日 K（不复权），字段与 ``_fetch_tushare_kline`` 的输出一致。"""
    body = _code6(code)
    start, end = _compact(start_date), _compact(end_date)
    if not body or not start or not end:
        return []
    data = _get(f"v3/market/kline/day/{zz_code(body, exchange)}", {
        "get_type": "range", "start_date": start, "end_date": end, "candle_mode": 0,
    })
    rows: list[dict[str, Any]] = []
    for r in _records(data):
        day = _compact(r.get("trade_date"))
        close = to_float(r.get("close"))
        if not day or not (start <= day <= end) or close <= 0:
            continue
        rows.append({
            "code": body,
            "trade_date": f"{day[:4]}-{day[4:6]}-{day[6:8]}",
            "open": to_float(r.get("open"), close),
            "high": to_float(r.get("high"), close),
            "low": to_float(r.get("low"), close),
            "close": close,
            "volume": to_float(r.get("volume")),
            "amount": to_float(r.get("turnover")),
            "pct_chg": to_float(r.get("quote_rate", r.get("pct_chg"))),
            "turnover_rate": to_float(r.get("turnover_rate")),
        })
    rows.sort(key=lambda r: r["trade_date"])
    return rows


def map_minute_rows(data: Any, code: Any, source: str) -> list[dict[str, Any]]:
    body = _code6(code)
    rows: list[dict[str, Any]] = []
    for r in _records(data):
        raw = "".join(ch for ch in str(r.get("trade_time") or "") if ch.isdigit())[:12]
        close = to_float(r.get("close"))
        if len(raw) < 12 or close <= 0:
            continue
        rows.append({
            "code": body,
            "trade_date": f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}",
            "trade_time": f"{raw[:4]}-{raw[4:6]}-{raw[6:8]} {raw[8:10]}:{raw[10:12]}:00",
            "open": to_float(r.get("open"), close),
            "high": to_float(r.get("high"), close),
            "low": to_float(r.get("low"), close),
            "close": close,
            "volume": to_float(r.get("vol", r.get("volume"))),
            "amount": to_float(r.get("amount")),
            "source": source,
        })
    rows.sort(key=lambda r: r["trade_time"])
    return rows


def _interval(freq: Any) -> str:
    return str(freq or "").strip().lower().removesuffix("min")


def _weekdays(start: date, end: date) -> int:
    days = (end - start).days + 1
    full, rest = divmod(days, 7)
    return full * 5 + sum(1 for i in range(rest) if (start.weekday() + i) % 7 < 5)


class ZzshareMinuteProvider(ProviderBase):
    name = MINUTE_PROVIDER_NAME
    dataset = "bar.minute"
    config_keys = (("zzshare", "kline"),)

    def __init__(self) -> None:
        super().__init__()
        # 不设 limiter_rpm：限流统一在 _get 里走 gateway:zzshare，和日 K 共用同一个桶。

    def accept(self, query: Mapping[str, Any]) -> bool:
        return not query.get("is_index") and _interval(query.get("freq")) in MINUTE_SPECS

    def _fetch(self, dataset: str, query: Mapping[str, Any]) -> list[dict[str, Any]]:
        code = _code6(query.get("code"))
        interval = _interval(query.get("freq"))
        start_day, end_day = _iso_day(query.get("start_date")), _iso_day(query.get("end_date"))
        if not code or not start_day or not end_day or interval not in MINUTE_SPECS:
            return []
        max_days, bars_per_day = MINUTE_SPECS[interval]
        d0, d1 = date.fromisoformat(start_day), date.fromisoformat(end_day)
        if (d1 - d0).days > max_days:
            return []
        if _weekdays(d0, d1) * bars_per_day > MAX_MINUTE_BARS:
            return []  # 上游只回最近 1000 根，长区间会被截断
        data = _get(f"v3/market/kline/minute/{zz_code(code)}", {
            "freq": f"{interval}min",
            "start_time": f"{start_day} 09:30:00",
            "end_time": f"{end_day} 15:00:00",
        })
        return [
            row for row in map_minute_rows(data, code, self.name)
            if start_day <= row["trade_date"] <= end_day
        ]


def minute_provider() -> ZzshareMinuteProvider | None:
    return ZzshareMinuteProvider() if enabled() else None
