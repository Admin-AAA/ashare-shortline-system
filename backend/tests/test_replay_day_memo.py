"""回放按信号日整市场缓存的辅助视图，必须与逐日 SQL 逐字段一致（含 coverage、龙虎榜、同热度板块的先后）。"""
from app.models.market import CapitalFlow, ConceptSector, ConceptSectorStock, DailyBasic
from app.models.tables import DragonTiger
from app.services.auxiliary import state_adapters as sa
from app.services.auxiliary.application import load_auxiliary_feature_views

DAY = "2026-06-10"


def _seed(db):
    db.add_all([
        ConceptSector(sector_code="S2", trade_date=DAY, sector_name="乙", heat_rank=1),
        ConceptSector(sector_code="S1", trade_date=DAY, sector_name="甲", heat_rank=1),
        ConceptSector(sector_code="S3", trade_date=DAY, sector_name="丙", heat_rank=5),
        ConceptSectorStock(sector_code="S2", code="600001", trade_date=DAY),
        ConceptSectorStock(sector_code="S3", code="600001", trade_date=DAY),
        ConceptSectorStock(sector_code="S1", code="600001", trade_date=DAY),
        ConceptSectorStock(sector_code="S1", code="600002", trade_date=DAY),
        CapitalFlow(code="600001", trade_date=DAY, main_net_inflow_yi=1.5),
        CapitalFlow(code="600003", trade_date=DAY, main_net_inflow_yi=-0.5),
        DailyBasic(code="600002", trade_date=DAY, pe_ttm=12.0),
        DragonTiger(code="600001", trade_date="2026-06-09", net_amount_yi=0.8),
        DragonTiger(code="600009", trade_date="2026-06-09", net_amount_yi=0.2),
    ])
    db.flush()


def test_day_memo_views_match_sql(db, monkeypatch):
    _seed(db)
    subsets = [["600001", "600002", "600003", "600009"], ["600002"], ["600001", "699999"]]
    monkeypatch.setitem(sa._REPLAY_PRELOAD, "on", False)
    via_sql = [dict(load_auxiliary_feature_views(db, s, trade_date=DAY)) for s in subsets]
    monkeypatch.setitem(sa._REPLAY_PRELOAD, "on", True)
    monkeypatch.delitem(sa._REPLAY_PRELOAD, "day_memo", raising=False)
    via_memo = [dict(load_auxiliary_feature_views(db, s, trade_date=DAY)) for s in subsets]
    for a, b in zip(via_sql, via_memo):
        assert a == b
    # 截取只含请求代码；同热度板块按 sector_code 排在前面
    assert set(via_memo[1]["concept_sectors"]) == {"600002"}
    assert [x["sector_code"] for x in via_memo[0]["concept_sectors"]["600001"]] == ["S1", "S2", "S3"]
    assert via_memo[2]["coverage"]["capital_flow"]["missing_instruments"] == ("699999",)


def test_day_memo_copies_rows(db, monkeypatch):
    _seed(db)
    monkeypatch.setitem(sa._REPLAY_PRELOAD, "on", True)
    monkeypatch.delitem(sa._REPLAY_PRELOAD, "day_memo", raising=False)
    first = load_auxiliary_feature_views(db, ["600001"], trade_date=DAY)
    first["capital_flows"]["600001"]["main_net_inflow_yi"] = 99.0
    first["concept_sectors"]["600001"][0]["sector_name"] = "改"
    second = load_auxiliary_feature_views(db, ["600001"], trade_date=DAY)
    assert second["capital_flows"]["600001"]["main_net_inflow_yi"] == 1.5
    assert second["concept_sectors"]["600001"][0]["sector_name"] == "甲"


def test_inspect_from_preload_matches_sql(db, monkeypatch):
    from app.models.market import PledgeStat

    from app.services.auxiliary.application import run_auxiliary_application

    db.add_all([
        PledgeStat(code="600001", end_date="2026-05-22", pledge_count=1, unrest_pledge=1.0, rest_pledge=2.0, pledge_ratio=3.0),
        PledgeStat(code="600001", end_date="2026-06-12", pledge_count=1, unrest_pledge=1.0, rest_pledge=2.0, pledge_ratio=4.0),
        PledgeStat(code="600002", end_date="2026-06-05", pledge_count=1, unrest_pledge=1.0, rest_pledge=2.0, pledge_ratio=5.0),
    ])
    db.flush()
    codes = ["600001", "600002", "600003"]

    def coverage(on):
        monkeypatch.setitem(sa._REPLAY_PRELOAD, "on", on)
        for k in ("day_memo", ("inspect_rows", "pledge_stats"), "pledge"):
            monkeypatch.delitem(sa._REPLAY_PRELOAD, k, raising=False)
        res = run_auxiliary_application(db, instruments=codes, trade_date=DAY, refresh=False, datasets=["pledge_stat"])
        return res.feature_views["coverage"]["pledge_stat"], res.orchestrated.results[0].refresh

    assert coverage(True) == coverage(False)
    assert coverage(True)[0]["covered_instruments"] == ("600001", "600002")


def test_feature_views_cut_holder_and_pledge_at_signal_day(db, monkeypatch):
    """回放：股东人数与质押必须按信号日截断，不能拿到信号日之后才披露的期末数据。"""
    from app.models.market import HolderNumber, PledgeStat

    db.add_all([
        HolderNumber(code="600001", end_date="2026-03-31", ann_date="2026-04-20", holder_num=1000),
        HolderNumber(code="600001", end_date="2026-06-30", ann_date="2026-07-25", holder_num=800),
        PledgeStat(code="600001", end_date="2026-06-05", pledge_count=1, unrest_pledge=1.0, rest_pledge=2.0, pledge_ratio=10.0),
        PledgeStat(code="600001", end_date="2026-06-19", pledge_count=1, unrest_pledge=1.0, rest_pledge=2.0, pledge_ratio=50.0),
    ])
    db.flush()
    for on in (False, True):
        monkeypatch.setitem(sa._REPLAY_PRELOAD, "on", on)
        for k in ("day_memo", "pledge", "holder"):
            monkeypatch.delitem(sa._REPLAY_PRELOAD, k, raising=False)
        views = load_auxiliary_feature_views(db, ["600001"], trade_date=DAY)
        assert views["pledges"]["600001"]["pledge_ratio"] == 10.0
        assert views["holder_numbers"]["600001"]["holder_num"] == 1000
