import pytest

from app.services.datasource import zzshare
from app.services.datasource.gateway import DataSourceError, ErrorKind, validate_rows


def _daily_payload():
    return {"count": 2, "list": [
        {"ts_code": "600030.SH", "trade_date": "20261127", "open": 24.72, "high": 26.23, "low": 24.61,
         "close": 26.19, "volume": 181996280.0, "turnover": 4681897340.0, "quote_rate": 5.9466,
         "turnover_rate": 1.4946},
        {"ts_code": "600030.SH", "trade_date": "20261126", "open": 24.9, "high": 24.95, "low": 24.66,
         "close": 24.72, "volume": 57612128.0, "turnover": 1429827607.31, "quote_rate": -0.322581,
         "turnover_rate": 0.47311},
    ]}


def _minute_payload():
    return {"count": 2, "list": [
        {"code": "600030.SH", "trade_time": "202611270935", "open": 24.72, "close": 24.7,
         "high": 24.76, "low": 24.61, "vol": 3226100.0, "amount": 79667864.85},
        {"code": "600030.SH", "trade_time": "202611270940", "open": 24.7, "close": 24.75,
         "high": 24.76, "low": 24.68, "vol": 2153165.0, "amount": 53195949.0},
    ]}


def test_zz_code_suffixes():
    assert zzshare.zz_code("600030", "SH") == "600030.SH"
    assert zzshare.zz_code("000001") == "000001.SZ"
    assert zzshare.zz_code("920001") == "920001.BJ"
    assert zzshare.zz_code("600030.SH") == "600030.SH"


def test_fetch_daily_rows_maps_to_standard_bars(monkeypatch):
    calls = {}

    def fake_get(path, params=None):
        calls["path"], calls["params"] = path, dict(params or {})
        return _daily_payload()

    monkeypatch.setattr(zzshare, "_get", fake_get)
    rows = zzshare.fetch_daily_rows("600030", "SH", "20261120", "20261201")
    assert calls["path"] == "v3/market/kline/day/600030.SH"
    assert calls["params"]["get_type"] == "range" and calls["params"]["candle_mode"] == 0
    assert [r["trade_date"] for r in rows] == ["2026-11-26", "2026-11-27"]  # 升序
    row = rows[-1]
    assert row["code"] == "600030" and row["close"] == 26.19
    assert row["volume"] == 181996280.0 and row["amount"] == 4681897340.0
    assert row["pct_chg"] == 5.9466 and row["turnover_rate"] == 1.4946


def test_fetch_daily_rows_clips_to_requested_window(monkeypatch):
    monkeypatch.setattr(zzshare, "_get", lambda path, params=None: _daily_payload())
    rows = zzshare.fetch_daily_rows("600030", "SH", "20261127", "20261201")
    assert len(rows) == 1 and rows[0]["trade_date"] == "2026-11-27"


def test_map_minute_rows_normalizes_schema():
    rows = zzshare.map_minute_rows(_minute_payload(), "600030", "zzshare_minute")
    assert len(rows) == 2
    validate_rows("bar.minute", rows, "zzshare_minute")
    assert rows[0]["trade_date"] == "2026-11-27"
    assert rows[0]["trade_time"] == "2026-11-27 09:35:00"
    assert rows[0]["close"] == 24.7 and rows[0]["volume"] == 3226100.0
    assert rows[0]["source"] == "zzshare_minute"


def _resp(status, payload=None):
    class R:
        status_code = status

        def json(self):
            if payload is None:
                raise ValueError("no json")
            return payload

    return R()


@pytest.mark.parametrize("status,kind", [
    (401, ErrorKind.NO_PERMISSION),
    (403, ErrorKind.NO_PERMISSION),
    (429, ErrorKind.RATE_LIMIT),
    (422, ErrorKind.INVALID_REQUEST),
    (500, ErrorKind.UPSTREAM),
    (404, ErrorKind.UPSTREAM),
])
def test_http_status_mapping(monkeypatch, status, kind):
    monkeypatch.setattr(zzshare.requests, "get", lambda *a, **k: _resp(status, {"message": "x"}))
    with pytest.raises(DataSourceError) as exc:
        zzshare._get("v3/market/trade/days", {"days": 5})
    assert exc.value.kind == kind


def test_business_code_mapping(monkeypatch):
    monkeypatch.setattr(zzshare.requests, "get", lambda *a, **k: _resp(200, {"code": 50001, "message": "bad"}))
    with pytest.raises(DataSourceError) as exc:
        zzshare._get("v3/market/trade/days")
    assert exc.value.kind == ErrorKind.UPSTREAM


def test_success_codes(monkeypatch):
    monkeypatch.setattr(zzshare.requests, "get", lambda *a, **k: _resp(200, {"code": 20000, "data": [1]}))
    assert zzshare._get("v3/market/trade/days") == [1]


def test_minute_provider_accepts_only_supported_freqs():
    provider = zzshare.ZzshareMinuteProvider()
    for freq in ("5min", "15min", "30min", "60min"):
        assert provider.supports("bar.minute", {"freq": freq})
    assert not provider.supports("bar.minute", {"freq": "1min"})
    assert not provider.supports("bar.minute", {"freq": "2min"})
    assert not provider.supports("bar.minute", {"freq": "5min", "is_index": True})
    assert not provider.supports("quote.realtime", {"freq": "5min"})


def test_minute_provider_declines_long_ranges(monkeypatch):
    def fail(path, params=None):
        raise AssertionError("超限区间不应发请求")

    monkeypatch.setattr(zzshare, "_get", fail)
    provider = zzshare.ZzshareMinuteProvider()
    assert provider._fetch("bar.minute", {
        "code": "600030", "start_date": "2026-01-01", "end_date": "2026-11-27", "freq": "5min",
    }) == []
    # 单日 1min 估计 240 根，高于 1000/4 的 60 分钟上限等规则另行判定；这里覆盖 5min 超 180 天。


def test_minute_provider_fetches_with_window(monkeypatch):
    calls = {}

    def fake_get(path, params=None):
        calls["path"], calls["params"] = path, dict(params or {})
        return _minute_payload()

    monkeypatch.setattr(zzshare, "_get", fake_get)
    provider = zzshare.ZzshareMinuteProvider()
    rows = provider._fetch("bar.minute", {
        "code": "600030", "start_date": "2026-11-27", "end_date": "2026-11-27", "freq": "5min",
    })
    assert calls["path"] == "v3/market/kline/minute/600030.SH"
    assert calls["params"] == {
        "freq": "5min", "start_time": "2026-11-27 09:30:00", "end_time": "2026-11-27 15:00:00",
    }
    assert len(rows) == 2 and rows[0]["source"] == "zzshare_minute"
