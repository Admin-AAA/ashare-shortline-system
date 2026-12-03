"""策略清单 API —— 全部策略元数据 + 当前版本半年 canonical 回测画像。

填补前端"策略清单页"缺口：用户在一个页面看到系统全部策略（中文名 + 简介 + 启用状态 +
调用覆盖 + 胜率），一眼看清哪些策略在 work、哪些尚未完成当前版本回测。

数据来源：
- 策略元信息：workbench_service.list_skills（SkillRegistry + manifest，含中文名/简介/预设/回测能力）
- 表现画像：backtest_runs_v2/backtest_trades 中精确匹配当前版本、参数、成交政策和半年窗口的结果
绝不回退到跨版本混合的真实推荐收益。
"""

import logging
import sys
import time
from pathlib import Path

from fastapi import Depends, HTTPException, Query
from app.api.contracts import ContractRouter as APIRouter
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.backtest.strategy_profile import StrategyBacktestProfiles
from app.services.outcome_service import exposure_sample_counts
from app.services.registry.backtest_metrics import (
    backtest_returns_for,
    load_backtest_metrics,
    short_quality_for,
)
from app.services.strategy_center_service import (
    StrategyVersionNotFoundError,
    get_strategy_center_detail,
)
from app.services.workbench_service import list_skills

logger = logging.getLogger(__name__)

# 进程级 TTL 缓存：gate_blocked_detail 查 14 天 experiment run LIKE，
# 60s 内不重复查（补跑 run 每 8:03 才产生新数据，60s 足够）
_GATE_CACHE: dict[str, tuple[float, dict | None]] = {}
_GATE_CACHE_TTL = 60.0  # seconds

# 统计可信阈值：与 scheduler_service.DEFAULT_EXPOSURE_MIN_SAMPLE=20 对齐。
MIN_SAMPLE_FOR_RELIABLE = 20
# E 项曝光样本下限（与 self_check SAMPLE_FLOOR / DEFAULT_EXPOSURE_MIN_SAMPLE 一致）
EXPOSURE_SAMPLE_FLOOR = 20

# self_check 门线明细（scripts/）——与 E 项 gate_blocked 同源，避免二次实现漂移
_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))
import self_check  # type: ignore[import-not-found]  # noqa: E402

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/strategies", tags=["strategies"])


def _performance_payload(
    profile: dict | None,
    *,
    exposure_30d: int = 0,
    last_exp_gate: dict | None = None,
) -> dict | None:
    if not profile:
        return None
    sample_count = int(profile.get("executed_trade_count") or 0)
    selected_signal_count = int(profile.get("selected_signal_count") or 0)
    raw_signal_count = int(profile.get("raw_signal_count") or 0)
    payload = {
        "source": "canonical_backtest",
        "strategy_version": profile.get("strategy_version"),
        "profile_fingerprint": profile.get("profile_fingerprint"),
        "backtest_id": profile.get("backtest_id"),
        "selection_policy": profile.get("selection_policy"),
        "daily_selection_limit": profile.get("daily_selection_limit"),
        "selection_tiebreaker": profile.get("selection_tiebreaker"),
        "raw_signal_count": raw_signal_count,
        "selected_signal_count": selected_signal_count,
        "selected_signal_days": int(profile.get("selected_signal_days") or 0),
        "sample_count": sample_count,
        "labeled_count": sample_count,
        "triggered_count": selected_signal_count,
        "missed_count": max(0, selected_signal_count - sample_count),
        "success_count": int(profile.get("win_count") or 0),
        "trigger_rate": (
            sample_count / selected_signal_count if selected_signal_count else None
        ),
        "hit_rate": (
            float(profile.get("win_rate_pct") or 0) / 100
            if sample_count
            else None
        ),
        "avg_score": None,
        "avg_return": (
            profile.get("average_net_return_pct") if sample_count else None
        ),
        "profit_loss_ratio": profile.get("profit_loss_ratio"),
        "window_metrics": profile.get("window_metrics") or {},
        "monthly_metrics": profile.get("monthly_metrics") or [],
        "date_from": profile.get("date_from"),
        "date_to": profile.get("date_to"),
        "target_date_from": profile.get("target_date_from"),
        "target_date_to": profile.get("target_date_to"),
        "window_rolled": bool(profile.get("window_rolled")),
        "generated_at": profile.get("generated_at"),
        "reliable": sample_count >= MIN_SAMPLE_FOR_RELIABLE,
        "exposure_30d": int(exposure_30d or 0),
        "exposure_floor": EXPOSURE_SAMPLE_FLOOR,
    }
    if last_exp_gate is not None:
        payload["last_exp_gate"] = last_exp_gate
    return payload


def _wrap_gate_detail(det: dict) -> dict:
    """把 _build_gate_detail 的 raw 输出包装为 API 响应格式（加 gate_blocked）。

    与 _last_exp_gate_for 逻辑一致，但直接从已查出的 det 构造，
    不再走 DB 查询（批量已查出 raw，避免 N+1）。
    """
    return {
        "effective_line": det.get("effective_line"),
        "max_candidate_score": det.get("max_candidate_score"),
        "base_score_line": det.get("base_score_line"),
        "gate_blocked": (
            det.get("max_candidate_score") is None
            or (
                det.get("effective_line") is not None
                and det.get("max_candidate_score") is not None
                and float(det["max_candidate_score"]) < float(det["effective_line"])
            )
        ),
        "panic_day": bool(det.get("panic_day")),
        "limit_down_count": det.get("limit_down_count"),
        "limit_up_count": det.get("limit_up_count"),
        "regime": det.get("regime"),
        "trade_date": det.get("trade_date"),
    }


def _last_exp_gate_for(db: Session, skill_id: str) -> dict | None:
    """最近 completed experiment 补跑门线明细（有效线 vs 最高候选）。

    仅供曝光 < floor 策略展示「门线拦截」；无数据返回 None。
    附 panic_day/ld/regime（self_check T28）——有效线 89–101 在恐慌日属设计内。
    60s TTL 缓存：补跑 run 每 8:03 才产生新数据，连续请求不重复 LIKE 查询。
    """
    now = time.monotonic()
    cached = _GATE_CACHE.get(skill_id)
    if cached and (now - cached[0]) < _GATE_CACHE_TTL:
        return cached[1]
    det = self_check._fetch_gate_blocked_detail(db, skill_id)
    if not det:
        result = None
    else:
        result = {
            "effective_line": det.get("effective_line"),
            "max_candidate_score": det.get("max_candidate_score"),
            "base_score_line": det.get("base_score_line"),
            "gate_blocked": (
                det.get("max_candidate_score") is None
                or (
                    det.get("effective_line") is not None
                    and det.get("max_candidate_score") is not None
                    and float(det["max_candidate_score"]) < float(det["effective_line"])
                )
            ),
            "panic_day": bool(det.get("panic_day")),
            "limit_down_count": det.get("limit_down_count"),
            "limit_up_count": det.get("limit_up_count"),
            "regime": det.get("regime"),
            "trade_date": det.get("trade_date"),
        }
    _GATE_CACHE[skill_id] = (now, result)
    return result


@router.get("")
def list_strategies(
    include_retired: bool = Query(default=False, description="true 时返回全部注册策略（含已退役/停用）"),
    db: Session = Depends(get_db),
):
    """全部策略清单（当前版本半年 canonical 回测，缺失时明确 pending）。

    返回固定顺序：已调用（有样本）的策略在前、按胜率降序；从未调用的策略在后。
    performance=None 表示当前版本、参数与窗口尚无正式画像；不会读取历史推荐补位。
    """
    skills = list_skills(db)
    if not include_retired:
        # 策略页只展示每日独立运行的现役策略；退役/停用/风险提示技能自动隐藏（名单以 standalone_strategies 为准）。
        from app.services.standalone_strategies import standalone_strategy_ids
        from app.services.workbench_service import sync_skills

        active = set(standalone_strategy_ids(sync_skills(db)))
        skills = [s for s in skills if s.get("skill_id") in active]
    profiles = StrategyBacktestProfiles(db)
    try:
        targets = profiles.current_targets()
    except ValueError:
        targets = ()
    target_by_id = {target.strategy_id: target for target in targets}
    # 窗口随交易日漂移（每来一个新交易日整体平移一天）。read_many_rolled 优先精确匹配
    # 当前目标窗口，miss 时回退到同一 strategy_version 下最新完成的画像并标注 window_rolled，
    # 不跨版本混合——避免窗口每天漂移导致页面长期「尚未生成」。
    profiles_by_id = profiles.read_many_rolled(targets)
    exposure_30d = exposure_sample_counts(db, window_days=30)
    # 三窗回测指标（path A 诊断口径）：来自 app/policies/strategy_backtest_metrics.json，
    # 与 canonical_backtest 画像分开呈现，缺失时整块降级为 None。
    backtest_metrics = load_backtest_metrics()

    # T4：低曝光策略门线明细**批量**查询（1 次索引扫描替代 N 次全扫）
    low_sids = [
        s["skill_id"] for s in skills
        if int(exposure_30d.get(s["skill_id"]) or 0) < EXPOSURE_SAMPLE_FLOOR
    ]
    raw_gate_map = self_check.fetch_gate_blocked_details(db, low_sids)
    # _last_exp_gate_for 包装 raw detail 加 gate_blocked/panic_day 等字段（与 strategy_detail 端点一致）
    gate_map: dict[str, dict | None] = {}
    for sid in low_sids:
        raw = raw_gate_map.get(sid)
        if raw is None:
            gate_map[sid] = None
            continue
        # 缓存 raw detail 供 _last_exp_gate_for 的 TTL 缓存使用（避免重复 LIKE 查询）
        now = time.monotonic()
        _GATE_CACHE[sid] = (now, raw)
        gate_map[sid] = _wrap_gate_detail(raw)
    result = []
    for s in skills:
        sid = s["skill_id"]
        target = target_by_id.get(sid)
        profile = profiles_by_id.get(sid)
        exp_n = int(exposure_30d.get(sid) or 0)
        # 仅低曝光策略展示门线明细（gate_map 已批量查出，非 N 次全扫）
        gate = gate_map.get(sid) if exp_n < EXPOSURE_SAMPLE_FLOOR else None
        perf = _performance_payload(profile, exposure_30d=exp_n, last_exp_gate=gate)
        item = {
            "skill_id": sid,
            "name": s["name"],
            "description": (s.get("manifest") or {}).get("description") or "",
            "enabled": s["enabled"],
            "source_type": s.get("source_type"),
            "assigned_presets": s.get("assigned_presets") or [],
            "has_backtest_adapter": s.get("has_backtest_adapter", False),
            "exposure_30d": exp_n,
            "exposure_floor": EXPOSURE_SAMPLE_FLOOR,
            "performance_status": (
                "ready"
                if perf is not None
                else ("pending_backtest" if target is not None else "unavailable")
            ),
            "current_strategy_version": (
                target.strategy_version if target is not None else None
            ),
            "performance": perf,
            "backtest_returns": backtest_returns_for(sid, backtest_metrics),
            "quality": short_quality_for(sid),
        }
        if gate is not None:
            item["last_exp_gate"] = gate
        if item["performance_status"] == "pending_backtest":
            item.update(_pending_backtest_info(db, sid, item["current_strategy_version"]))
        result.append(item)

    # 画像条读的是 quality.R12。滚动重算原先只盖了 standalone 的 last_12m，这里同样盖到清单上的 quality。
    from app.services.rolling_r12 import overlay_listed_qualities

    overlay_listed_qualities(result)

    result.sort(
        key=lambda x: (
            # 页面按三窗回测均值排序：有回测收益的技能排在没有收益的技能之前，
            # 同一批内部仍按生产画像（ready + hit_rate）细分。
            bool(
                (x.get("backtest_returns") or {}).get("avg_net_pct_mean")
                is not None
            ),
            (x.get("backtest_returns") or {}).get("avg_net_pct_mean") or -9e9,
            x["performance_status"] == "ready",
            x["performance"]["hit_rate"]
            if x["performance"] and x["performance"]["hit_rate"] is not None
            else -1,
        ),
        reverse=True,
    )
    return result



def _pending_backtest_info(db: Session, strategy_id: str, current_version: str | None) -> dict:
    """pending_backtest 时说明为什么待跑、旧版本画像何时产出（不混用旧版本指标，只给出处）。"""
    from sqlalchemy import select

    from app.models.tables import BacktestRunV2
    from app.services.backtest.strategy_profile import STRATEGY_PROFILE_EXPERIMENT_ID

    prev = db.execute(
        select(BacktestRunV2.strategy_version, BacktestRunV2.date_to, BacktestRunV2.finished_at)
        .where(
            BacktestRunV2.experiment_id == STRATEGY_PROFILE_EXPERIMENT_ID,
            BacktestRunV2.strategy_id == strategy_id,
            BacktestRunV2.status == "completed",
            BacktestRunV2.strategy_version != (current_version or ""),
        )
        .order_by(BacktestRunV2.finished_at.desc())
        .limit(1)
    ).first()
    return {
        "pending_reason": "当前策略版本尚无回测画像（新版本不跨版本复用旧画像），已排入每个交易日 19:40 的自动补跑（每次 1 个）",
        "previous_version_profile": (
            None if prev is None else {
                "strategy_version": prev[0], "date_to": str(prev[1]),
                "generated_at": prev[2].isoformat() if prev[2] else None,
                "note": "旧版本画像，仅供参考出处，指标不展示以免跨版本混用",
            }
        ),
    }

STANDALONE_METRICS_PATH = Path(__file__).resolve().parents[2] / "data" / "strategy_metrics" / "standalone_metrics.json"


def _bj_offset(value):
    """compute_standalone_metrics.py 历史上写的是无时区北京时间；补 +08:00，已带偏移的原样返回。"""
    if isinstance(value, str) and len(value) >= 19 and value[10] in "T " and value[-6] not in "+-" and not value.endswith("Z"):
        return value.replace(" ", "T", 1) + "+08:00"
    return value


@router.get("/rolling-r12")
def rolling_r12():
    """现役策略近12个月扣成本后每笔（每月第一个交易日 22:30 滚动重算；cutoff=截止日）。还没算过返回 available=false。"""
    from app.services.rolling_r12 import load_latest

    doc = load_latest()
    return doc or {"available": False, "message": "还没有滚动重算结果（每月第一个交易日 22:30 自动跑）"}


@router.get("/standalone-metrics")
def standalone_metrics(db: Session = Depends(get_db)):
    """每日独立运行策略的单策略口径指标（scripts/compute_standalone_metrics.py 落盘）。

    清单以当前 standalone_strategy_ids 为准；落盘里没有的策略标 pending，已退役的不返回。
    """
    import json

    from app.services.standalone_strategies import WATCH_STRATEGY_IDS, standalone_strategy_ids
    from app.services.workbench_service import sync_skills

    skills = sync_skills(db)
    ids = standalone_strategy_ids(skills)
    names = {s.skill_id: s.name for s in skills}
    stored: dict = {}
    if STANDALONE_METRICS_PATH.exists():
        try:
            stored = json.loads(STANDALONE_METRICS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("standalone_metrics.json unreadable", exc_info=True)
    by_id = {str(r.get("strategy_id")): r for r in stored.get("strategies") or []}
    rows = []
    for sid in ids:
        row = dict(by_id.get(sid) or {"strategy_id": sid, "status": "pending"})
        row["name"] = names.get(sid, row.get("name") or sid)
        if sid in WATCH_STRATEGY_IDS and row.get("status") == "positive":
            row["status"] = "watch"
        rows.append(row)
    from app.services.rolling_r12 import ROLLING_STALE_DAYS, recent_12m_rows
    from app.services.strategy_rank import rank_short_strategies

    # 排序与卡面的近 12 个月数字用滚动重算（rolling_r12_latest.json，每月 22:30 自动重算）的最新口径；
    # recent 窗口与 method 说明仍来自快照。滚动里没有的策略保留快照数字并标 snapshot_fallback。
    # 画像条的 quality.R12 在 GET /api/strategies 里覆盖，不在本接口。
    rolling_end = None
    rolling_window = None
    got = recent_12m_rows()
    if got is not None:
        cutoff, rolling_window, by_sid = got
        rolling_end = cutoff
        for row in rows:
            v = by_sid.get(str(row.get("strategy_id")))
            snap = row.get("last_12m") or {}
            # 滚动窗口里 0 笔（低频策略近 12 个月没信号）时保留快照数字排序，并标 low_activity 提示。
            if v is None or (not v.get("n") and snap.get("n")):
                row["snapshot_fallback"] = True
                if v is not None and not v.get("n"):
                    row["rolling_n_zero"] = True
                continue
            row["last_12m"] = {"n": v["n"], "win_rate": v["win"], "avg_return_pct": v["avg"],
                               "pf": v["pf"], "max_drawdown_pct": v["mdd"]}
            row["rolling_cutoff"] = cutoff
            if v.get("verdict") in ("error", "unavailable"):
                row["rolling_unavailable"] = v["verdict"]
    window = stored.get("window")
    # 综合分（仅短线周期内比较）；默认综合分降序，沉底的在后保持原序。
    # 过期判定按滚动截止日：月度重算节奏下超 45 天没更新才算「数据过期」。
    stale_days = ROLLING_STALE_DAYS if rolling_end else None
    ranked = rank_short_strategies(rows, rolling_end or ((window or {}).get("end") if isinstance(window, dict) else None),
                                   stale_days=stale_days)
    return {
        "generated_at": _bj_offset(stored.get("generated_at")),
        "window": window,
        "rolling_window": rolling_window,
        "rolling_cutoff": rolling_end,
        "method": stored.get("method"),
        "strategies": ranked,
    }


@router.get("/data-readiness")
def strategy_data_readiness(db: Session = Depends(get_db)):
    """每个现役策略（短/中/长）依赖的数据现在是否最新，以及最近一次出票时数据闸门的记录。

    live：按巡检的期望交易日现查（60 秒缓存）；recorded：最近一个出票日 output/strategy_readiness/<日期>.json。
    前端在推荐卡片/策略页显示「缺数据：XX 最新 10-23，应为 11-04」。只读。"""
    from app.services import strategy_data_readiness as sdr
    from app.services.standalone_strategies import standalone_strategy_ids
    from app.services.workbench_service import sync_skills

    skills = sync_skills(db)
    return sdr.overview(db, standalone_strategy_ids(skills), {s.skill_id: s.name for s in skills})


@router.get("/{strategy_id}")
def strategy_detail(
    strategy_id: str,
    version_id: str | None = Query(default=None, description="查看指定的不可变策略版本快照"),
    db: Session = Depends(get_db),
):
    try:
        detail = get_strategy_center_detail(db, strategy_id, version_id=version_id)
    except StrategyVersionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="strategy version not found") from exc
    if detail is None:
        raise HTTPException(status_code=404, detail="strategy not found")
    profiles = StrategyBacktestProfiles(db)
    target = profiles.current_target(strategy_id)
    profile = (
        profiles.read_rolled(target)
        if target is not None and detail.get("selected_is_current")
        else None
    )
    exp_n = int(exposure_sample_counts(db, window_days=30).get(strategy_id) or 0)
    gate = _last_exp_gate_for(db, strategy_id) if exp_n < EXPOSURE_SAMPLE_FLOOR else None
    detail["performance"] = _performance_payload(profile, exposure_30d=exp_n, last_exp_gate=gate)
    detail["performance_status"] = (
        "ready"
        if profile is not None
        else (
            "pending_backtest"
            if target is not None and detail.get("selected_is_current")
            else "selected_version_not_current"
        )
    )
    detail["exposure_30d"] = exp_n
    detail["exposure_floor"] = EXPOSURE_SAMPLE_FLOOR
    if gate is not None:
        detail["last_exp_gate"] = gate
    if detail["performance_status"] == "pending_backtest":
        detail.update(_pending_backtest_info(db, strategy_id, target.strategy_version if target is not None else None))
    return detail
