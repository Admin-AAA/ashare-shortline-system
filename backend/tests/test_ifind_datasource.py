import pytest

from app.services.datasource import ifind
from app.services.datasource.gateway import DataSourceError, ErrorKind, validate_rows


def _quote_payload():
    return {"errorcode": 0, "tables": [
        {"thscode": "600030.SH", "table": {
            "tradeDate": ["2026-12-02"], "tradeTime": ["2026-12-02 14:12:46"],
            "preClose": [25.5], "open": [25.6], "high": [25.9], "low": [25.4],
            "latest": [25.73], "changeRatio": [0.9], "volume": [488477], "amount": [1260604748.14],
        }},
        {"thscode": "300033.SZ", "table": {
            "tradeDate": ["2026-12-02"], "tradeTime": ["2026-12-02 14:12:46"],
            "preClose": [201.0], "open": [200.5], "high": [202.0], "low": [199.8],
            "latest": [200.77], "changeRatio": [-0.11], "volume": [96806], "amount": [1947345067.51],
        }},
    ]}


def _minute_payload():
    return {"errorcode": 0, "tables": [
        {"thscode": "600030.SH", "time": ["2026-11-27 09:35", "2026-11-27 09:40"], "table": {
            "open": [24.72, 24.70], "high": [24.76, 24.75], "low": [24.61, 24.68],
            "close": [24.70, 24.73], "volume": [3226100, 1000000], "amount": [79667864.85, 24730000.0],
        }},
    ]}


def test_ifind_symbol_suffixes():
    assert ifind.ifind_symbol("600030") == "600030.SH"
    assert ifind.ifind_symbol("000001") == "000001.SZ"
    assert ifind.ifind_symbol("920001") == "920001.BJ"


def test_iso_day_and_minute_time():
    assert ifind._iso_day("20261202") == "2026-12-02"
    assert ifind._iso_day("2026-12-02") == "2026-12-02"
    assert ifind._minute_time("2026-11-27 09:35") == ("2026-11-27", "2026-11-27 09:35:00")
    assert ifind._minute_time("20261127093500") == ("2026-11-27", "2026-11-27 09:35:00")
    assert ifind._minute_time("") == ("", "")


def test_interval_parsing():
    assert ifind._interval("5min") == "5"
    assert ifind._interval("1min") == "1"
    assert ifind._interval(None) == "1"


def test_map_quotes_normalizes_schema():
    rows = ifind.map_quotes(_quote_payload(), {"600030", "300033"}, "ifind_quote")
    assert set(rows) == {"600030", "300033"}
    validate_rows("quote.realtime", rows.values(), "ifind_quote")
    row = rows["600030"]
    assert row["price"] == 25.73 and row["pre_close"] == 25.5
    assert row["volume"] == 488477 and row["trade_date"] == "2026-12-02"
    assert row["ts_code"] == "600030.SH" and row["source"] == "ifind_quote"


def test_map_quotes_respects_wanted_and_skips_zero_price():
    payload = _quote_payload()
    payload["tables"][1]["table"]["latest"] = [0]
    rows = ifind.map_quotes(payload, {"600030", "300033"}, "ifind_quote")
    assert set(rows) == {"600030"}


def test_map_minute_builds_ordered_schema_rows():
    rows = ifind.map_minute(_minute_payload(), "600030", "ifind_minute")
    assert len(rows) == 2
    validate_rows("bar.minute", rows, "ifind_minute")
    assert rows[0]["trade_time"] == "2026-11-27 09:35:00"
    assert rows[0]["close"] == 24.70 and rows[0]["volume"] == 3226100
    assert rows[0]["trade_date"] == "2026-11-27" and rows[0]["source"] == "ifind_minute"


def test_no_data_returns_empty():
    assert ifind._check({"errorcode": -4001, "errmsg": "no data"}, "real_time_quotation") == {}


@pytest.mark.parametrize("code,kind", [
    (-1302, ErrorKind.NO_PERMISSION),
    (-1010, ErrorKind.NO_PERMISSION),
    (-4204, ErrorKind.INVALID_REQUEST),
    (-4308, ErrorKind.INVALID_REQUEST),
    (-4400, ErrorKind.RATE_LIMIT),
    (-4301, ErrorKind.QUOTA_EXHAUSTED),
    (-4325, ErrorKind.QUOTA_EXHAUSTED),
    (-1002, ErrorKind.TIMEOUT),
    (-5002, ErrorKind.UPSTREAM),
    (-9999, ErrorKind.UPSTREAM),
])
def test_error_code_mapping(code, kind):
    with pytest.raises(DataSourceError) as exc:
        ifind._check({"errorcode": code, "errmsg": "x"}, "high_frequency")
    assert exc.value.kind == kind


def test_minute_accept_rejects_index_and_unsupported_freq():
    provider = ifind.IfindMinuteProvider()
    assert provider.supports("bar.minute", {"freq": "5min"})
    assert provider.supports("bar.minute", {"freq": "1min"})
    assert not provider.supports("bar.minute", {"freq": "2min"})
    assert not provider.supports("bar.minute", {"freq": "5min", "is_index": True})
    assert not provider.supports("quote.realtime", {})
