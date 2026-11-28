"""回放整表预加载的质押视图必须与逐日 SQL 逐字段一致：最新一期、as-of 上界、未请求的代码不出现。"""
from datetime import date

from app.models.market import PledgeStat
from app.services.auxiliary import state_adapters as sa


class _Req:
    def __init__(self, codes, d):
        self.requested_codes = tuple(codes)
        self.trade_date = d


def _stat(code, end, ratio):
    return PledgeStat(code=code, end_date=end, pledge_count=1, unrest_pledge=1.0, rest_pledge=2.0, pledge_ratio=ratio)


def test_pledge_preload_matches_sql(db, monkeypatch):
    db.add_all([
        _stat("600001", "2025-01-03", 10.0), _stat("600001", "2025-03-07", 12.0), _stat("600001", "2026-06-19", 30.0),
        _stat("600002", "2026-05-22", 5.0), _stat("600003", "2025-02-14", 8.0),
    ])
    db.flush()
    for as_of in (date(2025, 3, 14), date(2026, 6, 19), None):
        views = sa._StateViews(db, as_of_date=as_of)
        req = _Req(["600001", "600002", "699999"], as_of or date(2026, 11, 27))
        monkeypatch.setitem(sa._REPLAY_PRELOAD, "on", False)
        via_sql = views.pledge_stat(req)
        monkeypatch.setitem(sa._REPLAY_PRELOAD, "on", True)
        monkeypatch.delitem(sa._REPLAY_PRELOAD, "pledge", raising=False)
        via_preload = views.pledge_stat(req)
        assert via_preload == via_sql
        assert "600003" not in via_preload["pledges"]
    assert via_preload["pledges"]["600001"]["pledge_ratio"] == 30.0
    views = sa._StateViews(db, as_of_date=date(2025, 3, 14))
    assert views.pledge_stat(_Req(["600001"], date(2025, 3, 14)))["pledges"]["600001"]["end_date"] == "2025-03-07"
