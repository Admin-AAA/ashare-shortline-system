# 同花顺 iFinD HTTP API 接入（https://quantapi.51ifind.com/api/v1）。
# 两个 provider：实时行情 real_time_quotation 进 quote.realtime，分钟 K 线 high_frequency 进 bar.minute。
# 鉴权：refresh_token 换 access_token，进程内缓存；令牌失效按错误码强制刷新重试一次。
from __future__ import annotations

import threading
import time
from collections.abc import Mapping
from typing import Any

import requests

from app.services.datasource.adapter import ProviderBase, code6 as _code6, quote_row, to_float
from app.services.datasource.gateway import DataSourceError, ErrorKind

QUOTE_PROVIDER_NAME = "ifind_quote"
MINUTE_PROVIDER_NAME = "ifind_minute"
QUOTE_DATASET = "quote.realtime"
MINUTE_DATASET = "bar.minute"

# real_time_quotation 一次请求的指标；name 不在指标列表里，行情行 name 留空。
QUOTE_INDICATORS = "tradeDate,tradeTime,preClose,open,high,low,latest,changeRatio,volume,amount"
MINUTE_INDICATORS = "open,high,low,close,volume,amount"
MINUTE_INTERVALS = frozenset({"1", "3", "5", "10", "15", "30", "60"})

# access_token 官方 7 天有效；进程内提前一天换新，避免临界失效。
TOKEN_REFRESH_SECONDS = 6 * 24 * 3600

# 错误码分组（见手册错误码说明）
NO_DATA_CODES = frozenset({-4001})
AUTH_ERROR_CODES = frozenset({-1010, -1300, -1301, -1302, -1303, -1305})
INVALID_ERROR_CODES = frozenset({-4204, -4205, -4206, -4210, -4211, -4212, -4213, -4308})
RATE_LIMIT_CODES = frozenset({-4400})
TIMEOUT_ERROR_CODES = frozenset({-1002, -5004})
UPSTREAM_ERROR_CODES = frozenset({-5002, -4102})
QUOTA_CODE_RANGE = (-4325, -4301)

_TOKEN_LOCK = threading.Lock()
_TOKEN: dict[str, Any] = {"value": None, "refresh_at": 0.0}


def _settings():
    from app.core.config import get_settings

    return get_settings()


def ifind_symbol(code6: Any) -> str:
    """6 位代码 -> iFinD 代码（600000.SH / 000001.SZ / 920001.BJ）。"""
    from app.services.datasource.akshare_backup import suffix

    body = str(code6 or "").strip().zfill(6)
    return f"{body}.{suffix(body)}"


def _iso_day(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) >= 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    return raw


def _minute_time(value: Any) -> tuple[str, str]:
    """iFinD 时间戳 -> (trade_date, trade_time)；trade_time 统一为 19 位。"""
    raw = str(value or "").strip()
    if not raw:
        return "", ""
    if "-" not in raw and len(raw) >= 12:
        digits = "".join(ch for ch in raw if ch.isdigit())
        seconds = digits[12:14] if len(digits) >= 14 else "00"
        raw = f"{digits[:4]}-{digits[4:6]}-{digits[6:8]} {digits[8:10]}:{digits[10:12]}:{seconds}"
    elif len(raw) == 16:
        raw = f"{raw}:00"
    return _iso_day(raw[:10]), raw


def _first(table: Mapping[str, Any], key: str) -> Any:
    values = table.get(key)
    if isinstance(values, (list, tuple)):
        return values[0] if values else None
    return values


def _column(table: Mapping[str, Any], key: str) -> list[Any]:
    values = table.get(key)
    return list(values) if isinstance(values, (list, tuple)) else []


def _error_code(payload: Any) -> int:
    raw = payload.get("errorcode") if isinstance(payload, Mapping) else None
    if raw in (None, ""):
        return 0
    try:
        return int(raw)
    except (TypeError, ValueError):
        return -1


def _error_message(payload: Any) -> str:
    if not isinstance(payload, Mapping):
        return ""
    return str(payload.get("errmsg") or payload.get("message") or "").strip()


def _check(payload: dict[str, Any], endpoint: str) -> dict[str, Any]:
    code = _error_code(payload)
    if code == 0:
        return payload
    message = _error_message(payload)
    detail = f"{endpoint} 错误码 {code}: {message}"
    if code in NO_DATA_CODES:
        return {}
    if code in AUTH_ERROR_CODES:
        raise DataSourceError(ErrorKind.NO_PERMISSION, detail, provider="ifind")
    if code in INVALID_ERROR_CODES:
        raise DataSourceError(ErrorKind.INVALID_REQUEST, detail, provider="ifind")
    if code in RATE_LIMIT_CODES:
        raise DataSourceError(ErrorKind.RATE_LIMIT, detail, provider="ifind")
    if QUOTA_CODE_RANGE[0] <= code <= QUOTA_CODE_RANGE[1]:
        raise DataSourceError(ErrorKind.QUOTA_EXHAUSTED, detail, provider="ifind")
    if code in TIMEOUT_ERROR_CODES:
        raise DataSourceError(ErrorKind.TIMEOUT, detail, provider="ifind")
    if code in UPSTREAM_ERROR_CODES:
        raise DataSourceError(ErrorKind.UPSTREAM, detail, provider="ifind")
    raise DataSourceError(ErrorKind.UPSTREAM, detail, provider="ifind")


def _refresh_access_token(force: bool = False) -> str:
    now = time.monotonic()
    with _TOKEN_LOCK:
        if not force and _TOKEN["value"] and _TOKEN["refresh_at"] > now:
            return str(_TOKEN["value"])
        settings = _settings()
        refresh_token = str(getattr(settings, "ifind_refresh_token", "") or "").strip()
        if not refresh_token:
            raise DataSourceError(ErrorKind.CONFIGURATION, "iFinD refresh_token 未配置", provider="ifind")
        base_url = str(getattr(settings, "ifind_base_url", "") or "").rstrip("/")
        timeout = float(getattr(settings, "ifind_timeout_seconds", 20.0))
        try:
            resp = requests.post(
                f"{base_url}/get_access_token",
                headers={"Content-Type": "application/json", "refresh_token": refresh_token},
                timeout=timeout,
            )
        except requests.Timeout as exc:
            raise DataSourceError(ErrorKind.TIMEOUT, "iFinD 换取 access_token 超时", provider="ifind") from exc
        except requests.RequestException as exc:
            raise DataSourceError(ErrorKind.NETWORK, f"iFinD 换取 access_token 失败: {exc}", provider="ifind") from exc
        if resp.status_code in (401, 403):
            raise DataSourceError(
                ErrorKind.NO_PERMISSION, f"iFinD refresh_token 被拒绝 HTTP {resp.status_code}", provider="ifind"
            )
        resp.raise_for_status()
        payload = resp.json()
        data = payload.get("data")
        access_token = data.get("access_token") if isinstance(data, Mapping) else None
        if not access_token:
            raise DataSourceError(
                ErrorKind.CONFIGURATION,
                f"iFinD 未返回 access_token: {_error_message(payload)}",
                provider="ifind",
            )
        _TOKEN["value"] = str(access_token)
        _TOKEN["refresh_at"] = now + TOKEN_REFRESH_SECONDS
        return str(access_token)


def _send(endpoint: str, payload: Mapping[str, Any], access_token: str) -> dict[str, Any]:
    settings = _settings()
    base_url = str(getattr(settings, "ifind_base_url", "") or "").rstrip("/")
    timeout = float(getattr(settings, "ifind_timeout_seconds", 20.0))
    try:
        resp = requests.post(
            f"{base_url}/{endpoint}",
            json=dict(payload),
            headers={"Content-Type": "application/json", "access_token": access_token},
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise DataSourceError(ErrorKind.TIMEOUT, f"iFinD {endpoint} 超时", provider="ifind") from exc
    except requests.RequestException as exc:
        raise DataSourceError(ErrorKind.NETWORK, f"iFinD {endpoint} 网络失败: {exc}", provider="ifind") from exc
    if resp.status_code in (401, 403):  # 过期令牌也可能以 HTTP 状态返回，交给上层刷新重试
        return {"errorcode": -1302, "errmsg": f"HTTP {resp.status_code}"}
    if resp.status_code >= 500:
        raise DataSourceError(ErrorKind.UPSTREAM, f"iFinD {endpoint} HTTP {resp.status_code}", provider="ifind")
    resp.raise_for_status()
    try:
        return resp.json()
    except ValueError as exc:
        raise DataSourceError(ErrorKind.CONTRACT, f"iFinD {endpoint} 返回非 JSON", provider="ifind") from exc


def _post(endpoint: str, payload: Mapping[str, Any]) -> dict[str, Any]:
    access_token = _refresh_access_token()
    data = _send(endpoint, payload, access_token)
    if _error_code(data) in AUTH_ERROR_CODES:
        data = _send(endpoint, payload, _refresh_access_token(force=True))
    return _check(data, endpoint)


def clear_token_cache() -> None:
    with _TOKEN_LOCK:
        _TOKEN.update(value=None, refresh_at=0.0)


def enabled() -> bool:
    settings = _settings()
    return bool(getattr(settings, "ifind_enabled", True)) and bool(
        str(getattr(settings, "ifind_refresh_token", "") or "").strip()
    )


def map_quotes(payload: Mapping[str, Any], wanted: set[str], source: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for item in payload.get("tables") or []:
        if not isinstance(item, Mapping):
            continue
        symbol = str(item.get("thscode") or "")
        code6 = symbol.split(".")[0].strip()
        if len(code6) != 6 or (wanted and code6 not in wanted):
            continue
        table = item.get("table")
        if not isinstance(table, Mapping):
            continue
        price = to_float(_first(table, "latest"))
        if price <= 0:
            continue
        out[code6] = quote_row(
            code=code6,
            ts_code=symbol,
            source=source,
            trade_date=_iso_day(_first(table, "tradeDate")),
            quote_time=str(_first(table, "tradeTime") or ""),
            price=price,
            open=_first(table, "open"),
            pre_close=_first(table, "preClose"),
            high=_first(table, "high"),
            low=_first(table, "low"),
            volume=_first(table, "volume"),
            amount=_first(table, "amount"),
        )
    return out


def map_minute(payload: Mapping[str, Any], code6: str, source: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in payload.get("tables") or []:
        if not isinstance(item, Mapping):
            continue
        table = item.get("table")
        if not isinstance(table, Mapping):
            continue
        times = item.get("time") or []
        opens, highs = _column(table, "open"), _column(table, "high")
        lows, closes = _column(table, "low"), _column(table, "close")
        volumes, amounts = _column(table, "volume"), _column(table, "amount")
        for i, raw_time in enumerate(times):
            trade_date, trade_time = _minute_time(raw_time)
            close = to_float(closes[i] if i < len(closes) else None)
            if not trade_date or not trade_time or close <= 0:
                continue
            open_price = to_float(opens[i] if i < len(opens) else None, close)
            high_price = to_float(highs[i] if i < len(highs) else None, max(open_price, close))
            low_price = to_float(lows[i] if i < len(lows) else None, min(open_price, close))
            rows.append({
                "code": code6,
                "trade_date": trade_date,
                "trade_time": trade_time,
                "open": round(open_price, 3),
                "high": round(max(high_price, open_price, close), 3),
                "low": round(min(low_price, open_price, close), 3),
                "close": round(close, 3),
                "volume": to_float(volumes[i] if i < len(volumes) else None),
                "amount": to_float(amounts[i] if i < len(amounts) else None),
                "source": source,
            })
    rows.sort(key=lambda r: r["trade_time"])
    return rows


class IfindQuoteProvider(ProviderBase):
    name = QUOTE_PROVIDER_NAME
    dataset = QUOTE_DATASET
    config_keys = (("ifind", "quote"),)

    def __init__(self) -> None:
        super().__init__()
        self.limiter_rpm = int(getattr(_settings(), "ifind_rate_limit_per_minute", 300))

    def _fetch(self, dataset: str, query: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
        keys = [_code6(k) for k in query.get("keys") or []]
        keys = [k for k in keys if k]
        if not keys:
            return {}
        payload = _post("real_time_quotation", {
            "codes": ",".join(ifind_symbol(c) for c in keys),
            "indicators": QUOTE_INDICATORS,
        })
        return map_quotes(payload, set(keys), self.name)


class IfindMinuteProvider(ProviderBase):
    name = MINUTE_PROVIDER_NAME
    dataset = MINUTE_DATASET
    config_keys = (("ifind", "kline"),)

    def __init__(self) -> None:
        super().__init__()
        self.limiter_rpm = int(getattr(_settings(), "ifind_rate_limit_per_minute", 300))

    def accept(self, query: Mapping[str, Any]) -> bool:
        if query.get("is_index"):
            return False
        return _interval(query.get("freq")) in MINUTE_INTERVALS

    def _fetch(self, dataset: str, query: Mapping[str, Any]) -> list[dict[str, Any]]:
        code6 = _code6(query.get("code"))
        interval = _interval(query.get("freq"))
        start_day = _iso_day(query.get("start_date"))
        end_day = _iso_day(query.get("end_date"))
        if not code6 or not start_day or not end_day:
            return []
        payload = _post("high_frequency", {
            "codes": ifind_symbol(code6),
            "indicators": MINUTE_INDICATORS,
            "starttime": f"{start_day} 09:00:00",
            "endtime": f"{end_day} 15:30:00",
            "functionpara": {"Interval": interval, "Fill": "Blank", "CPS": "no"},
        })
        return map_minute(payload, code6, self.name)


def _interval(freq: Any) -> str:
    return str(freq or "1min").strip().lower().removesuffix("min")


def quote_provider() -> IfindQuoteProvider | None:
    return IfindQuoteProvider() if enabled() else None


def minute_provider() -> IfindMinuteProvider | None:
    return IfindMinuteProvider() if enabled() else None
