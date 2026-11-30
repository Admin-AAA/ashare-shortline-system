#!/usr/bin/env python3
"""self-improve 每轮自检脚本：先输出 G0-G4 北极星门禁，再输出遗留诊断明细。

用法：
    cd backend && source .venv/bin/activate && python3 ../scripts/self_check.py
"""

import json
import math
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

# 让 backend/ 下的 app 包可被导入
BACKEND_DIR = os.path.join(os.path.dirname(__file__), '..', 'backend')
sys.path.insert(0, os.path.abspath(BACKEND_DIR))
# scripts/ 下的 feature_signal_guard 等共享模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from feature_signal_guard import point_biserial
from north_star_snapshot import (
    choose_next_action,
    evaluate_g0,
    evaluate_g1,
    evaluate_g2,
    evaluate_g3,
    evaluate_g4,
    split_recovered_scheduler_failures,
)

from app.db.session import SessionLocal
from app.services.capital_flow_factor_evidence import (
    CAPITAL_FLOW_DISCOVERY_DATE,
    fetch_dedup_live_formal_capital_flow,
    summarize_discovery_oos,
)
from app.services.evidence.validation import canonical_live_forward_run_ids
from app.services.feature_builder import market_regime_score
from app.services.runs.opportunity import audit_has_opportunity
from sqlalchemy import text

SKILLS_DIR = os.path.join(os.path.dirname(__file__), '..', 'backend', 'skills')

# A 股短线真实交易成本（与 app/services/outcome_service.py:_ADDITIONAL_COST_PCT 保持一致）：
# 佣金万1双边(0.02%) + 印花税卖出(0.05%) = 0.07%/笔。executed_return 已含滑点但未扣此成本。
# 北极星 D 项目标定义为"扣费后须达标"(T2 step4)，故 D 项必须呈净成本口径，不能只看毛值。
ADDITIONAL_COST_PCT = 0.07


def _default_stop_loss_pct() -> float:
    """生产默认止损（负值百分比），从出场策略派生，避免硬编码漂移。

    只依赖纯数据模块 app.engine.execution_policy，不引入 DB/网络依赖；
    导入失败时回退到 v3 的值并保守继续（D 项守卫会在身份不符时拒绝算 Δ）。
    """
    try:
        from app.engine.execution_policy import DEFAULT_EXECUTION_POLICY

        return -float(DEFAULT_EXECUTION_POLICY.stop_loss.default_loss_pct)
    except Exception:  # noqa: BLE001
        return -5.5


PL_RATIO_BASELINE: float | None = None  # 旧盈亏比基线受历史成交口径污染，禁止继续作为 champion
PL_RATIO_TARGET = 2.0      # 北极星 D 项目标（朝 2.0 攻击）

# ── Canonical champion 基线（口径守卫，L-002 / L-094）──────────────────────────
# D 项的 Δ 只允许对着「与当前生产同口径、且由当前代码重放未修改 production 得到」的
# champion 基线计算；基线唯一来源是 self-improve state 的 canonical_production。
# 口径不合格（跨 evidence_class 汇总、非 champion_replay、成本/期限口径不符、数值缺失）
# 时一律 ok=False —— 退回「只报数、不算 Δ」，绝不用历史/宽口径基线伪造 Δ（L-094：
# 跨 evidence_class 汇总会把 historical_reconstruction 混入，3.5× 摆动）。
SELF_IMPROVE_STATE_PATH = os.environ.get(
    'ASHARE_SELF_IMPROVE_STATE',
    os.path.expanduser('~/.claude/projects/-Users-wangao/memory/self-improve-state.json'),
)
# 唯一可接受的基线来源：当前代码重放未修改 production（非 challenger、非研究重构）
CANONICAL_BASELINE_SOURCE = 'champion_replay'
# 唯一可接受的口径关键词：canonical 与 live_forward 必须同时出现
CANONICAL_CALIBER_TOKENS = ('canonical', 'live_forward')
# 当前生产重放身份（须与 backend/scripts/si_champion_baseline_rebuild.py 常量一致）：
# 基线 JSON 里记录的这三项任一不符，说明基线与当前生产退出状态机脱钩，Δ 不可比。
PRODUCTION_REPLAY_IDENTITY = {
    'horizon': 5,
    # 2026-09-15：从出场策略派生，不再硬编码。
    # execution_policy v3 把止损从 -4.5% 放宽到 -5.5%；原先写死 -4.5 会让
    # "重放身份一致性"守卫永远盯着旧值（tests/test_self_check_canonical_baseline.py
    # 的守卫用例正是为此存在——它在 v3 发布时抓到了这个漂移）。
    'production_stop_loss_pct': _default_stop_loss_pct(),
    'net_cost_pct': ADDITIONAL_COST_PCT,
}

# 策略规则引擎（用于 D 项"规则覆盖前瞻校验"——区分历史污染 vs 真退化）
# 惰性加载：仅在 check_d_rule_coverage 执行时载入一次，避免 A/B/C/E 项承受导入开销
_SKILLS_CACHE: dict | None = None


def _load_skills_once() -> dict:
    global _SKILLS_CACHE
    if _SKILLS_CACHE is None:
        try:
            from app.engine.skill_loader import load_skills
            _SKILLS_CACHE = {s.skill_id: s for s in load_skills(Path(SKILLS_DIR))}
        except Exception as e:
            # 规则引擎不可用时静默降级（D 项规则覆盖校验会跳过），不影响 A/B/C/D/E 主指标
            print(f'  (规则引擎加载失败，跳过 D 项覆盖校验: {type(e).__name__}: {e})')
            _SKILLS_CACHE = {}
    return _SKILLS_CACHE


def _numeric_metric(block: dict | None, key: str) -> float | None:
    """从 state 的 metrics population 块里取数值字段；bool/非数值一律视为缺失。"""
    if not isinstance(block, dict):
        return None
    val = block.get(key)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    return float(val)


def _load_d_baseline_registry(state: dict) -> dict:
    """解析 state 的 ``d_baseline_registry``（L-098）。

    背景：audit 阶段 ``publish-champion`` 被设计为**禁止**研究员改写
    ``canonical_production``（见 ``publish_champion`` 的 audit_only 门禁），而
    ``publish-finding`` 只能写非 canonical 键。D 项的「全部-formal wide」反事实基线
    属于**诊断口径**（非发布证据，L-094/L-096 只约束发布证据），故允许经
    ``publish-finding`` 登记到顶层 ``d_baseline_registry``，由本守卫消费；
    ``canonical_production`` 里已登记的同名 population 始终优先（champion 注册表权威）。

    本函数只做校验与收集，**绝不**因注册表损坏而拒绝 strict 基线（两者独立）。
    返回 ``{"legacy_wide": dict|None, "replay_identity": dict|None, "warnings": [str]}``。
    """
    warnings: list[str] = []
    reg = state.get("d_baseline_registry")
    if not isinstance(reg, dict):
        return {"legacy_wide": None, "replay_identity": None, "warnings": warnings}
    pops = reg.get("populations")
    out: dict = {"legacy_wide": None, "replay_identity": None, "warnings": warnings}

    legacy = pops.get("legacy_wide") if isinstance(pops, dict) else None
    if isinstance(legacy, dict):
        cal = str(legacy.get("caliber") or "")
        low = cal.lower()
        # 必须显式声明这是「全部-formal / wide」诊断口径，且来源仍是重放未修改 production
        if "champion_replay" not in str(legacy.get("source") or ""):
            warnings.append("d_baseline_registry.legacy_wide 的 source 非 champion_replay，拒绝采用")
        elif not (("wide" in low) or ("legacy" in low) or ("全部" in cal) or ("all" in low)):
            warnings.append("d_baseline_registry.legacy_wide 的 caliber 未声明 wide/legacy 口径，拒绝采用")
        elif "diagnostic" not in low and "诊断" not in cal:
            warnings.append("d_baseline_registry.legacy_wide 的 caliber 未声明 diagnostic（防误当发布证据），拒绝采用")
        else:
            wr = _numeric_metric(legacy, "win_rate_pct")
            n = _numeric_metric(legacy, "n")
            if wr is None or not n:
                warnings.append("d_baseline_registry.legacy_wide 指标不齐全（n/win_rate_pct），拒绝采用")
            else:
                out["legacy_wide"] = {
                    "win_rate_pct": wr,
                    "n": int(n),
                    "profit_factor": _numeric_metric(legacy, "profit_factor"),
                    "max_loss_pct": _numeric_metric(legacy, "max_loss_pct"),
                    "caliber": cal,
                    "evidence": legacy.get("evidence"),
                }
    elif legacy is not None:
        warnings.append("d_baseline_registry.populations.legacy_wide 形态非法，忽略")

    ident = reg.get("replay_identity")
    if isinstance(ident, dict) and ident:
        out["replay_identity"] = {
            k: ident[k] for k in PRODUCTION_REPLAY_IDENTITY if ident.get(k) is not None
        }
    elif ident is not None:
        warnings.append("d_baseline_registry.replay_identity 形态非法，忽略")
    return out


def load_canonical_baseline(path: str | None = None) -> dict:
    """读 self-improve state 的 canonical_production，过口径守卫后作 D 项基线（纯函数）。

    返回 ``{"ok": bool, "reason": str, "warnings": [str], "baseline": dict | None}``。
    ``ok=False`` 表示基线不可用于算 Δ（``reason`` 给出唯一原因），调用方必须退回
    「只报数、不算 Δ」，不得另找历史/宽口径基线顶替。

    口径守卫（硬门禁，任一不过即 ok=False）：
      1. state 文件存在且可解析，且含 ``canonical_production``；
      2. ``metrics.source`` 属于 champion_replay（当前代码重放未修改 production）；
      3. ``metrics.caliber`` 同时含 ``canonical`` 与 ``live_forward``（L-094：跨
         evidence_class 汇总一律判污染）；
      4. ``metrics.population_all`` 的 n / win_rate_pct / max_loss_pct / profit_factor
         齐全且 n > 0；
      5. 重放身份（horizon / 止损 / 成本）若在 state 中登记，必须与当前生产完全一致。

    软提示（不影响 ok，写进 ``warnings``）：
      - ``replay_code_revision`` 与当前 HEAD 不同（重放口径未变时无实质影响，但需复核）；
      - 基线为 ``provisional``（前瞻样本 n < 100），Δ 只能作趋势参考。
    """
    warnings: list[str] = []
    p = Path(path or SELF_IMPROVE_STATE_PATH)
    if not p.exists():
        return {"ok": False, "reason": f"state 文件不存在: {p}", "warnings": warnings,
                "baseline": None}
    try:
        state = json.loads(p.read_text())
    except Exception as exc:  # noqa: BLE001 - 只读诊断，任何解析失败都视为基线不可用
        return {"ok": False, "reason": f"state 解析失败: {type(exc).__name__}",
                "warnings": warnings, "baseline": None}

    prod = state.get("canonical_production")
    if not isinstance(prod, dict):
        return {"ok": False, "reason": "state 缺 canonical_production", "warnings": warnings,
                "baseline": None}
    # 诊断口径注册表（L-098）：与 strict 基线独立，损坏只产生 warning 不阻断
    registry = _load_d_baseline_registry(state)
    warnings.extend(registry["warnings"])
    metrics = prod.get("metrics")
    if not isinstance(metrics, dict):
        return {"ok": False, "reason": "canonical_production 缺 metrics", "warnings": warnings,
                "baseline": None}

    # 守卫 2：来源必须是「重放未修改 production」
    source = str(metrics.get("source") or "")
    if source != CANONICAL_BASELINE_SOURCE:
        return {"ok": False,
                "reason": f"基线来源非 {CANONICAL_BASELINE_SOURCE}（实为 {source or '缺失'}）",
                "warnings": warnings, "baseline": None}

    # 守卫 3：口径必须同时含 canonical 与 live_forward
    caliber = str(metrics.get("caliber") or "")
    low = caliber.lower()
    missing = [tok for tok in CANONICAL_CALIBER_TOKENS if tok not in low]
    if missing:
        return {"ok": False,
                "reason": f"基线口径缺 {'/'.join(missing)}（caliber={caliber or '缺失'}）",
                "warnings": warnings, "baseline": None}

    # 守卫 4：核心指标齐全
    pop_all = metrics.get("population_all")
    win_rate = _numeric_metric(pop_all, "win_rate_pct")
    max_loss = _numeric_metric(pop_all, "max_loss_pct")
    profit_factor = _numeric_metric(pop_all, "profit_factor")
    n = _numeric_metric(pop_all, "n")
    if win_rate is None or max_loss is None or profit_factor is None or not n:
        return {"ok": False,
                "reason": "population_all 的 win_rate_pct/max_loss_pct/profit_factor/n 不齐全",
                "warnings": warnings, "baseline": None}

    # 守卫 5：重放身份（登记了就必须一致）；canonical_production 未登记时回退
    # d_baseline_registry.replay_identity（同为 champion_replay 产物，L-098）
    identity = prod.get("replay_identity")
    if not isinstance(identity, dict):
        identity = registry["replay_identity"]
    if isinstance(identity, dict):
        drift = {
            k: (identity.get(k), PRODUCTION_REPLAY_IDENTITY[k])
            for k in PRODUCTION_REPLAY_IDENTITY
            if identity.get(k) is not None
            and float(identity[k]) != float(PRODUCTION_REPLAY_IDENTITY[k])
        }
        if drift:
            detail = ", ".join(f"{k} {got}≠{want}" for k, (got, want) in drift.items())
            return {"ok": False,
                    "reason": f"基线重放身份与当前生产不符: {detail}",
                    "warnings": warnings, "baseline": None}

    # 软提示
    revision = str(prod.get("replay_code_revision") or prod.get("commit") or "")
    if revision:
        warnings.append(
            f"基线重放代码修订 {revision}（对比当前 HEAD 自行判断是否需按 L-002 重放）")
    if prod.get("provisional"):
        warnings.append(
            f"基线为 provisional：{prod.get('provisional_reason') or '前瞻样本不足'}，"
            f"Δ 只作趋势参考")

    clean = metrics.get("population_clean_ge_72")
    _cp_legacy = metrics.get("population_legacy_wide")
    # canonical_production 已登记的同名 population 优先；否则用 publish-finding 登记
    # 的诊断口径注册表（audit 阶段禁止改写 canonical_production，L-098）
    legacy = (_cp_legacy if isinstance(_cp_legacy, dict) else registry["legacy_wide"])
    baseline = {
        "win_rate_pct": win_rate,
        "max_loss_pct": max_loss,
        "profit_factor": profit_factor,
        "n": int(n),
        "trade_days": _numeric_metric(pop_all, "trade_days"),
        "avg_net_pct": _numeric_metric(pop_all, "avg_net_return_pct"),
        "source": source,
        "caliber": caliber,
        "commit": prod.get("commit"),
        "policy_version": (prod.get("selection_policy") or {}).get("version"),
        "registered_at": prod.get("registered_at"),
        "provisional": bool(prod.get("provisional")),
        "clean_ge_72": {
            "win_rate_pct": _numeric_metric(clean, "win_rate_pct"),
            "max_loss_pct": _numeric_metric(clean, "max_loss_pct"),
            "profit_factor": _numeric_metric(clean, "profit_factor"),
            "n": _numeric_metric(clean, "n"),
        } if isinstance(clean, dict) else None,
        "legacy_wide": {
            "win_rate_pct": _numeric_metric(legacy, "win_rate_pct"),
            "n": _numeric_metric(legacy, "n"),
        } if isinstance(legacy, dict) else None,
        "legacy_wide_source": (
            "canonical_production" if isinstance(_cp_legacy, dict)
            else ("d_baseline_registry" if isinstance(legacy, dict) else None)
        ),
    }
    return {"ok": True, "reason": "ok", "warnings": warnings, "baseline": baseline}


def print_canonical_baseline_status(resolved: dict | None = None) -> dict:
    """打印 D 项基线口径守卫结果，返回解析结果（供 main() 与测试复用）。"""
    res = resolved if resolved is not None else load_canonical_baseline()
    if res["ok"]:
        b = res["baseline"]
        _lw = b.get("legacy_wide")
        _lw_note = (f' | legacy-wide WR={_lw["win_rate_pct"]}% (n={_lw["n"]}, '
                    f'来自 {b["legacy_wide_source"]})' if _lw and _lw.get("win_rate_pct") is not None
                    else ' | legacy-wide 基线未登记（规则覆盖反事实不算 Δ）')
        print(f'  ✅ D 项基线口径守卫通过: canonical {b["caliber"][:60]}… '
              f'| n={b["n"]} WR={b["win_rate_pct"]}% PF={b["profit_factor"]} '
              f'maxloss={b["max_loss_pct"]}% | source={b["source"]} '
              f'| policy v{b["policy_version"]} | commit={b["commit"]}{_lw_note}')
        for warn in res["warnings"]:
            print(f'     ⚠️ {warn}')
    else:
        print(f'  ⛔ D 项基线口径守卫未通过（不算 Δ）: {res["reason"]}')
        print('     ——按 L-002 须先用当前代码重放未修改 production '
              '（backend/scripts/si_champion_baseline_rebuild.py）再对外报差值')
    return res


def classify_zero_output_health(filter_audits: list[dict]) -> str:
    """Classify a completed zero-output day without labelling every veto healthy."""
    if not filter_audits:
        return "pipeline_fault"
    saw_score_line = False
    saw_opportunity = False
    saw_plain_abstain = False
    for audit in filter_audits:
        if not isinstance(audit, dict):
            continue
        reason = str(audit.get("empty_reason") or "")
        stages = audit.get("stage_summary") or []
        score_line = next(
            (stage for stage in stages if stage.get("stage") == "score_line"),
            None,
        )
        if score_line is None:
            continue
        saw_score_line = True
        pass_count = int(score_line.get("pass_count") or 0)
        if audit_has_opportunity(audit):
            saw_opportunity = True
        if reason.startswith("production_policy_blocked:"):
            if saw_opportunity:
                return "policy_blocked"
        if saw_opportunity and pass_count == 0:
            saw_plain_abstain = True
    if saw_plain_abstain:
        return "reasonable_abstain"
    if saw_score_line and not saw_opportunity:
        return "no_opportunity"
    return "pipeline_fault"


def strategy_inactive_from_recent_zero_days(classifications: list[str]) -> bool:
    """Five latest opportunity days all policy-blocked means strategy inactivity."""
    return len(classifications) >= 5 and classifications[-5:] == ["policy_blocked"] * 5


def _zero_rec_day_is_protective(stage_summaries_list: list[list[dict]]) -> bool:
    """Backward-compatible helper: only plain threshold abstention is protective."""
    # 仅有 stage_summary（无卡片级证据）时保留旧口径：score_line input>0 且 pass=0 即保护性。
    for stages in stage_summaries_list or []:
        for stage in stages or []:
            if (
                isinstance(stage, dict)
                and stage.get("stage") == "score_line"
                and int(stage.get("input_count") or 0) > 0
                and int(stage.get("pass_count") or 0) == 0
            ):
                return True
    return False


def check_a_item(db) -> None:
    """A 项：最近 7 天 formal 推荐产出（按交易日聚合，标出断档日）。

    区分两类 0 推荐日：
    - 保护性 0 推荐：completed run 跑到 score_line 阶段但最高分低于有效线（regime
      有效线过高 / 恐慌日 veto / 强势 regime penalty），是"准确 > 可见"的设计意图，
      不算 pipeline 故障，不触发 T12。
    - 故障性 0 推荐：completed run 在 prefilter/skill_gate 阶段就 0 通过（候选没进
      score_line），或无 completed run（全 interrupted/failed），是真 T12 断档。
    """
    rows = db.execute(text("""
        SELECT trade_date, run_mode, status, recommended_count
        FROM recommendation_runs
        WHERE run_mode='formal' AND started_at > DATE_SUB(NOW(), INTERVAL 7 DAY)
        ORDER BY started_at DESC
    """)).fetchall()

    print('=== 最近 7 天 formal run ===')
    for row in rows:
        print(f'  {row[0]} {row[1]} {row[2]} rec_n={row[3]}')

    # 按 trade_date 聚合：某日只要有 completed+rec_n>0 即算该日有产出
    by_date: dict[str, bool] = {}
    for r in rows:
        td = str(r[0])
        has_ok = r[2] == 'completed' and (r[3] or 0) > 0
        by_date[td] = by_date.get(td, False) or has_ok

    # 真实交易日历（daily_kbars 有 K 线的日子）：recommendation_runs 可能出现
    # 非交易日（周末/节假日被误建 run，如 2026-07-19 周日全天 interrupted）。非交易日
    # 本就无 K 线、无真实推荐义务，0 推荐是预期而非 pipeline 断档——不应计入故障日触发
    # T12 假警报（否则未来轮次会浪费精力去"修"一个本就不该有推荐的非交易日）。
    # 窗口用 >= CURDATE()-8 天（日历日，略宽于 A 项 7 天窗口的下界 07-14），确保落在窗口
    # 边界的真实交易日（如 07-14）不被 INTERVAL 严格 > 漏判；多拉的日历日无 K 线自然被过滤。
    trade_cal_rows = db.execute(text("""
        SELECT DISTINCT trade_date FROM daily_kbars
        WHERE trade_date >= DATE_SUB(CURDATE(), INTERVAL 8 DAY)
    """)).fetchall()
    real_trade_dates = {str(r[0]) for r in trade_cal_rows}

    ok_dates = sorted(d for d, ok in by_date.items() if ok)
    gap_dates = sorted(d for d, ok in by_date.items() if not ok)
    print(f'A 项：最近 7 天有 {len(ok_dates)} 个交易日产出 formal 推荐（目标 ≥5）')
    # pending outcomes 计数：未结算推荐数（outcome=None 或 pending），让用户知道有推荐待 T+1 结算
    try:
        pending_count = db.execute(text("""
            SELECT COUNT(*) FROM recommendations rec
            JOIN recommendation_runs rr ON rec.run_id = rr.run_id
            LEFT JOIN recommendation_outcomes ro ON rec.recommendation_id = ro.recommendation_id
            WHERE rr.run_mode = 'formal' AND rec.recommendation_id LIKE 'rec_%'
              AND (ro.outcome_label IS NULL OR ro.outcome_label = 'pending')
        """)).scalar() or 0
        if pending_count > 0:
            print(f'  ℹ️ {pending_count} 笔 pending 推荐（待 T+1 结算；盘后流水线/safety_net 会自动结算）')
    except Exception:
        pass
    if gap_dates:
        opportunity_health_by_date: dict[str, str] = {
            day: "active" for day in ok_dates
        }
        reasonable_abstain: list[str] = []
        no_opportunity: list[str] = []
        policy_blocked: list[str] = []
        faulty: list[str] = []
        non_trade: list[str] = []
        for td in gap_dates:
            # 非交易日（周末/节假日，daily_kbars 无当日 K 线）本就无推荐义务：
            # 归 non_trade 提示，不进 faulty（不触发 T12），也无需查 filter_audit。
            if td not in real_trade_dates:
                non_trade.append(td)
                continue
            stage_rows = db.execute(text("""
                SELECT a.payload_z
                FROM recommendation_runs r
                LEFT JOIN recommendation_run_filter_audits a ON a.run_id = r.run_id
                WHERE r.trade_date = :td AND r.run_mode='formal' AND r.status='completed'
            """).bindparams(td=td)).fetchall()
            filter_audits: list[dict] = []
            for sr in stage_rows:
                fa = _decode_filter_audit(sr[0])
                filter_audits.append(fa)
            classification = classify_zero_output_health(filter_audits)
            if classification == "reasonable_abstain":
                reasonable_abstain.append(td)
                opportunity_health_by_date[td] = classification
            elif classification == "no_opportunity":
                no_opportunity.append(td)
            elif classification == "policy_blocked":
                policy_blocked.append(td)
                opportunity_health_by_date[td] = classification
            else:
                faulty.append(td)
        if reasonable_abstain:
            print(f'  ℹ️ {len(reasonable_abstain)} 个交易日合理空仓（普通有效线未通过）: {reasonable_abstain}')
        if no_opportunity:
            print(f'  ℹ️ {len(no_opportunity)} 个交易日无基础机会（没有达到基础分数线的可成交候选）: {no_opportunity}')
        if policy_blocked:
            print(f'  ⚠️ {len(policy_blocked)} 个交易日 production policy 全拦截（不再称为保护性静默）: {policy_blocked}')
            recent_opportunity_health = [
                status
                for _day, status in sorted(opportunity_health_by_date.items())
            ][-5:]
            if strategy_inactive_from_recent_zero_days(recent_opportunity_health):
                print('    🛑 strategy_inactive：最近窗口至少 5 个机会日被 policy 全拦截，冻结 Champion 发布')
        if non_trade:
            print(f'  ℹ️ {len(non_trade)} 个非交易日 0 推荐（周末/节假日无 K 线，本就该 0 推荐，不触发 T12）: {non_trade}')
        if faulty:
            print(f'  ⚠️ {len(faulty)} 个交易日故障性 0 推荐（prefilter/skill_gate 卡住或全 interrupted，T12 排查）: {faulty}')

    interrupted = [r for r in rows if r[2] == 'interrupted']
    if interrupted:
        # 归因分类：裸报 N 个 interrupted 会误导未来轮以为 pipeline 不稳，实际近 7 天
        # 绝大多数是「服务重启/进程退出」（self-improve 改后端重启打断的历史 run）+
        # self-improve 验证性中断 + 超时/僵尸清理——全是已知残留非进行中故障。
        # 只把「无已知归因」的当可疑（真 pipeline 异常需 T12 排查）。
        msg_rows = db.execute(text("""
            SELECT COALESCE(error_message, progress_message, '') AS msg
            FROM recommendation_runs
            WHERE run_mode='formal' AND status='interrupted'
              AND started_at > DATE_SUB(NOW(), INTERVAL 7 DAY)
        """)).fetchall()
        benign = 0
        suspicious: list[str] = []
        for (msg,) in msg_rows:
            m = str(msg or "")
            if ("服务重启" in m or "进程退出" in m or "self-improve" in m
                    or "T3.6验证" in m or "僵尸 run" in m or "心跳过期" in m
                    or "超时" in m or "skip_aux_refresh" in m or "dispatcher" in m):
                benign += 1
            else:
                suspicious.append(m[:50])
        print(f'  ℹ️ {len(interrupted)} 个 interrupted run（已知残留 {benign}：服务重启/验证/超时，非进行中故障）')
        if suspicious:
            print(f'  ⚠️ {len(suspicious)} 个 interrupted run 无已知归因（疑真 pipeline 异常，T12 排查）: {suspicious[:5]}')

    # failed run 错误类型分布（T12 可观测性）：区分代码 bug（TypeError/AttributeError）vs
    # 数据缺失 vs 运维问题。07-22 03:52 NoneType __round__ 是代码 bug（5bb9f74 已修），
    # 但 self_check 只报「failed rec_n=0」不分类型，用户难快速定位根因。
    failed = [r for r in rows if r[2] == 'failed']
    if failed:
        # rows 不含 error_message 列，单独查 DB 取失败原因
        try:
            failed_msgs = db.execute(text("""
                SELECT COALESCE(error_message, progress_message, '') AS msg
                FROM recommendation_runs
                WHERE run_mode='formal' AND status='failed'
                  AND started_at > DATE_SUB(NOW(), INTERVAL 7 DAY)
            """)).fetchall()
            failed_types = _failed_run_error_types([m[0] for m in failed_msgs])
        except Exception:
            failed_types = {}
        if failed_types:
            print(f'  ℹ️ {len(failed)} 个 failed run 错误类型: {failed_types}')
            code_bugs = failed_types.get('code_bug', 0)
            if code_bugs:
                print(f'    ⚠️ {code_bugs} 个含 TypeError/AttributeError/KeyError（代码 bug，查 app.log + 修代码）')


def _failed_run_error_types(messages: list[str]) -> dict[str, int]:
    """纯函数：由 failed run 的 error_message 列表归类错误类型。

    返回 {code_bug, data_missing, llm_timeout, process, pipeline_contract, other} 计数。
    code_bug=TypeError/AttributeError/KeyError/IndexError（需修代码）；
    data_missing=数据缺失；llm_timeout=LLM 超时；process=服务重启/进程退出；
    pipeline_contract=注册/重建契约不一致；other=未分类。供 check_a_item 单测，与 DB 解耦。
    """
    types: dict[str, int] = {}
    for msg in messages:
        m = str(msg or "").lower()
        if any(k in m for k in ("typeerror", "attributeerror", "keyerror", "indexerror",
                                 "nonetype", "__round__", "traceback")):
            t = "code_bug"
        elif any(k in m for k in ("数据缺失", "构建特征", "daily_kbars", "stk_factor", "cyq_perf")):
            t = "data_missing"
        elif any(k in m for k in ("skill 深审", "llm", "超时", "timeout")):
            t = "llm_timeout"
        elif any(k in m for k in ("服务重启", "进程退出", "dispatcher")):
            t = "process"
        elif any(k in m for k in (
            "策略/预设注册诊断失败",
            "不可执行策略",
            "reconstruction worker revision",
            "reconstruction batch manifest",
        )):
            t = "pipeline_contract"
        else:
            t = "other"
        types[t] = types.get(t, 0) + 1
    return types


def check_b_item(db) -> None:
    """B 项：最近推荐字段完整性（五项决策链：策略名+核心因子+入场/失效+LLM delta）。

    只看 formal run 的推荐：experiment 曝光补跑（skip_aux_refresh=True）的
    agent_summary 是空骨架，本就不走 LLM deep review，不应触发 LLM delta 缺失告警。
    """
    row = db.execute(text(f"""
        SELECT r.final_score, r.bucket, r.setup_type, r.entry_rule, r.invalid_rule,
               JSON_EXTRACT(r.feature_snapshot_json, '$.avg_cost')   AS avg_cost,
               JSON_EXTRACT(r.agent_summary_json,  '$.score_delta')  AS llm_delta,
               JSON_EXTRACT(r.agent_summary_json,  '$.stance')       AS llm_stance
        FROM recommendations r
        JOIN recommendation_runs u ON r.run_id = u.run_id
        WHERE u.run_mode = 'formal'
        ORDER BY r.recommended_at DESC
        LIMIT 1
    """)).fetchone()

    if not row:
        print('B 项：无推荐记录')
        return

    fields = {
        '策略名(bucket)':     row[1],
        '核心因子(avg_cost)': row[5],
        '入场规则':           row[3],
        '失效规则':           row[4],
        'LLM delta':          row[6],
    }
    missing = [k for k, v in fields.items() if not v]
    missing_str = str(missing) if missing else '无'
    print(
        f'B 项：score={row[0]} bucket={row[1]} setup={row[2]} '
        f'stance={row[7]} llm_delta={row[6]} 缺失={missing_str}'
    )

    # LLM delta 缺失时追加路由健康诊断：区分「LLM 本身不可用」vs「路由配置错配」两类根因，
    # 避免像第176轮那样——model_route_config.base_url 指向 api.deepseek.com 但用的是
    # jucode.cn 的 key，401 被误判为"key 失效"实际是 base_url/key 提供商不匹配。
    if 'LLM delta' in missing:
        _check_llm_route_health(db)

    # LLM 层有效性护栏（T8/T9）：去混杂判 delta 单调性 + oppose 率 + 顶层求和超 clamp。
    check_llm_delta_effectiveness(db)

    # LLM 调用健康（T8）：run 级 skill_review 成功率 + 失败原因（与 delta 有效性正交）。
    _check_llm_call_health(db)


def _llm_route_diagnosis(cache_latest, mins_since, total):
    """纯函数：基于 llm_review_cache 状态判定 LLM 路由失效证据（便于单测）。

    cache MAX 的局限：LLM 命中已有 cache 时不写新行（直接复用），故 cache
    「最近写入时间」不等于「LLM 最近工作过」。真正的失效信号是 B 项主查询——
    最近 formal run 的推荐缺 score_delta——已在调用方判定。本函数只给出
    cache 层的强失效证据（从未命中 / 跨多个交易日无新写入）或非失效提示。

    返回 (severity, message)：severity ∈ {'never','strong_stale','normal'}。
    """
    STRONG_STALE_MIN = 24 * 60
    if total == 0 or cache_latest is None:
        return ('never', 'llm_review_cache 从未命中过——LLM 审查层从未成功工作过（部署/配置缺失）')
    if mins_since is not None and mins_since > STRONG_STALE_MIN:
        return ('strong_stale', f'llm_review_cache {mins_since}分钟无新写入（>24h，跨多个交易日仍无新 cache）'
                f'——配合本次「最近 formal 推荐缺 LLM delta」，LLM 路由很可能失效')
    return ('normal', f'llm_review_cache 最近写入 {mins_since}分钟前（{cache_latest}）——'
            f'cache 仍在更新，本次 LLM delta 缺失可能是「该股票命中已有 cache 但未回填 score_delta」'
            f'或单只 LLM agent 异常，非全局路由失效')


def _check_llm_route_health(db) -> None:
    """LLM delta 缺失时的路由健康诊断（仅在最近 formal 推荐确实缺 LLM delta 时被调用）。

    用 _llm_route_diagnosis 纯函数判定 cache 失效证据；路由配置仅作排查信息打印。
    """
    try:
        cache_row = db.execute(text(
            "SELECT MAX(created_at) AS latest, "
            "TIMESTAMPDIFF(MINUTE, MAX(created_at), NOW()) AS mins_since_latest, "
            "COUNT(*) AS total "
            "FROM llm_review_cache"
        )).fetchone()
        route_rows = db.execute(text(
            "SELECT route_id, name, base_url, model, enabled, "
            "(api_key IS NOT NULL AND api_key != '') AS has_custom_key "
            "FROM model_route_config WHERE enabled = 1"
        )).fetchall()
    except Exception as exc:
        print(f'  ⚠️ LLM 路由诊断查询失败: {exc}')
        return

    cache_latest = cache_row[0] if cache_row else None
    mins_since = cache_row[1] if cache_row and cache_row[1] is not None else None
    total = int(cache_row[2] or 0) if cache_row else 0

    severity, msg = _llm_route_diagnosis(cache_latest, mins_since, total)
    prefix = '⚠️ ' if severity in ('never', 'strong_stale') else 'ℹ️ '
    print(f'  {prefix}{msg}')

    if not route_rows:
        print('    根因候选: model_route_config 无已启用路由')
    else:
        for r in route_rows:
            key_note = '自定义 key' if r[5] else '系统默认 key(.env ASHARE_AGENT_SKILL_API_KEY)'
            print(f'    路由 {r[1]} base_url={r[2]} model={r[3]} 使用{key_note}')
        print('    排查建议: 前端「设置→模型路由」点「测试」验证该 base_url 下系统默认 key 是否真实可用')
        print('    （常见根因：base_url 指向的 provider 与 .env key 发放方不一致，如 base_url=deepseek.com 但 key 是 jucode.cn 的）')


def _llm_delta_effectiveness(records: list[dict]) -> dict:
    """纯函数：LLM delta 有效性诊断（不碰 DB，便于单测）。

    背景（第 8 轮 T8 实证）：直接按「有无 delta」比分组胜率会得出「LLM 负价值」的
    误判——delta>0 的票 87% 集中 07-07/08/09（regime 不利日），无 delta 票分散在
    07-06/16/06-08（regime 较好日），且 0 个 run 同时含两类票（LLM 按 run 整体开关）。
    这是「开启 LLM 的 run 恰逢差日」的时间混杂，非 LLM 损害 D（feature_signal_guard
    预判的单日集中伪影）。去混杂后须按 delta 分档看单调性（大 delta=强信心应胜率更高），
    并盯两个真实问题：①oppose stance 占比（LLM 几乎从不反对则风险识别形同虚设）；
    ②score_delta 超单 agent clamp[-18,16]——区分前瞻新增（真回归）vs 历史存量（已修复污染）。

    参数 records: [{delta: float|None, stance: str|None, label: 'success'|'failed',
                    trade_date: str|None(可选,用于超clamp历史/前瞻分口径)}]
    返回 {monotonic_ok, bucket_wr, oppose_ratio, over_clamp_count, stance_delta_conflict, notes:[...]}
    """
    deltas = [(r["delta"], r["label"]) for r in records if r.get("delta") is not None]
    n_with = len(deltas)
    oppose = sum(1 for r in records if str(r.get("stance") or "").lower() == "oppose")
    oppose_ratio = oppose / len(records) if records else 0.0
    over_clamp = sum(1 for r in records if r.get("delta") is not None and (r["delta"] > 16 or r["delta"] < -18))
    # 超 clamp 分口径（第 11 轮实证）：root cause 是历史污染非「多 agent 求和」。
    # agent_skill_runner.py:300 `score_delta=clamp(raw_score-50, -18, 16)` 已生效，
    # 2026-07-13 起新产生数据 0 超界（前瞻验证过）；超界全是 07-10 及更早旧代码写入的
    # 存量。故按是否含日期拆分：前瞻（近期）仍新增超界 = 真回归需修；仅历史存量 = 已修复
    # 勿动历史数据（无前瞻验证手段，直接 clamp 历史会污染 outcome 对齐）。
    _RECENT = "2026-07-13"  # clamp 修复后首个 0 超界交易日（按日验证过）
    over_clamp_recent = sum(
        1 for r in records
        if r.get("delta") is not None and (r["delta"] > 16 or r["delta"] < -18)
        and r.get("trade_date") and str(r["trade_date"]) >= _RECENT
    )
    # stance↔delta 矛盾：LLM 判 oppose/veto（反对）却仍给正 delta（推分过线）。
    # 根因（第 9 轮实证 rec_20260707_005_dc16）：score_delta=clamp(raw_score-50) 只看 score
    # 不看 stance，LLM 内部不一致时（stance=oppose 但 score=60）→ delta=+10。
    # 修复（2026-07-21 a87924f T5）：agent_skill_runner 对 stance=oppose 且 delta>0 钳到 0；
    # veto 仍走 hard_veto 拦截。历史 DB 中的 agent_summary 不重写（无前瞻验证手段）。
    # 分口径同超 clamp：近期仍新增 = 🚨回归；仅历史存量 = 已修复勿再改评分语义。
    _OPPOSE_FIX = "2026-07-21"  # a87924f oppose 不再加分 上线日
    stance_delta_conflict = sum(
        1 for r in records
        if str(r.get("stance") or "").lower() in ("oppose", "veto")
        and r.get("delta") is not None and r["delta"] > 0
    )
    stance_delta_conflict_recent = sum(
        1 for r in records
        if str(r.get("stance") or "").lower() in ("oppose", "veto")
        and r.get("delta") is not None and r["delta"] > 0
        and r.get("trade_date") and str(r["trade_date"]) >= _OPPOSE_FIX
    )

    def _wr(group):
        return round(sum(1 for _, l in group if l == "success") / len(group) * 100, 1) if group else None

    buckets = {
        "0-15": _wr([(d, l) for d, l in deltas if 0 <= d < 15]),
        "15-30": _wr([(d, l) for d, l in deltas if 15 <= d < 30]),
        "30+": _wr([(d, l) for d, l in deltas if d >= 30]),
    }
    # 单调性：大 delta 档胜率应 >= 小 delta 档（去混杂后 LLM 审查强度与质量正相关）
    vals = [v for v in (buckets["0-15"], buckets["15-30"], buckets["30+"]) if v is not None]
    monotonic_ok = len(vals) < 2 or vals[-1] >= vals[0]

    notes = []
    if n_with < 20:
        notes.append(f"有 delta 样本过少(n={n_with})，单调性判断为噪声")
    if oppose_ratio < 0.05 and len(records) >= 30:
        notes.append(
            f"oppose stance 占比 {oppose_ratio:.0%}<5%（n={len(records)}）。"
            f"主因是 selection bias：LLM 只审查已过 score_line 的高分候选（min54/中位76），"
            f"本就应多 support——SKILL.md 已有明确 oppose 触发标准（技术面偏空≥2维度差），"
            f"非 prompt 缺陷，勿误判「风险识别虚设」去改 prompt"
        )
    if stance_delta_conflict_recent > 0:
        notes.append(
            f"🚨 {stance_delta_conflict_recent} 条近期(≥{_OPPOSE_FIX}) stance=oppose/veto 仍给正 delta："
            f"a87924f oppose 不再加分 后出现回归，查 agent_skill_runner enrich/agent_only 路径是否绕过"
        )
    elif stance_delta_conflict > 0:
        notes.append(
            f"{stance_delta_conflict} 条 stance=oppose/veto 却仍给正 delta 全为 {_OPPOSE_FIX} 前历史存量"
            f"（旧 score_delta=clamp(score-50) 只看 score 不看 stance；a87924f 已修 oppose 加分钳 0，"
            f"前瞻 0 新增）。属已修复的历史污染——勿动历史 agent_summary，勿再改评分语义"
        )
    if over_clamp_recent > 0:
        notes.append(
            f"🚨 {over_clamp_recent} 条近期(≥{_RECENT}) score_delta 超 clamp[-18,16]："
            f"clamp 修复后出现回归，查 agent_skill_runner.py:300 / 聚合路径是否绕过 clamp"
        )
    elif over_clamp > 0:
        notes.append(
            f"{over_clamp} 条 score_delta 超 clamp[-18,16] 全为 07-13 前历史存量（旧代码写入，"
            f"line:300 clamp 已修复，前瞻 0 新增）。属已修复的历史污染——勿动历史数据"
            f"（无前瞻验证手段），勿误判「多 agent 求和未 clamp」去改聚合"
        )
    if not monotonic_ok:
        notes.append("delta 分档胜率非单调（大 delta 反而低胜率），LLM 校准失效，T9 需复核")
    return {
        "monotonic_ok": monotonic_ok,
        "bucket_wr": buckets,
        "oppose_ratio": round(oppose_ratio, 4),
        "over_clamp_count": over_clamp,
        "over_clamp_recent": over_clamp_recent,
        "stance_delta_conflict": stance_delta_conflict,
        "stance_delta_conflict_recent": stance_delta_conflict_recent,
        "notes": notes,
    }


def _llm_stance_winrate(records: list[dict]) -> dict:
    """纯函数：按 LLM stance 强度分档胜率——监测 LLM 信心信号是否持续提供区分度。

    背景（第193轮 T8 实证）：真 LLM 样本 strong_support n=18 WR=78% vs support n=102
    WR=62%，16pp 溢价；neutral_support 介于其间。stance 强度与胜率正相关 = LLM 审查
    提供了真实的信心区分度（非噪声）。但 strong_support 胜率溢价跨日不稳（07-08/09 强、
    07-07 无差）且样本小，**不构成可加 entry/加权规则**——仅作 LLM 层健康监测。
    若 strong_support 胜率溢价消失（→ support 水平），说明 LLM 信心校准退化，T9 需复核。

    stance 强度排序：strong_support > support > neutral_support > neutral > oppose。
    返回 {stance_wr: {stance: (n, wr)}, premium: strong_support_wr - support_wr,
    premium_ok, note}。样本不足（strong_support<10 或 support<10）时 premium=None。
    """
    groups: dict[str, list[str]] = {}
    for r in records:
        st = str(r.get("stance") or "").strip() or "None"
        groups.setdefault(st, []).append(r.get("label"))

    def _wr(labels):
        n = len(labels)
        if n == 0:
            return None
        return round(sum(1 for l in labels if l == "success") / n * 100, 1)

    stance_wr = {st: (len(labels), _wr(labels)) for st, labels in groups.items()}
    ss = stance_wr.get("strong_support")
    sp = stance_wr.get("support")
    premium = None
    premium_ok = None
    note = None
    if ss and sp and ss[0] >= 10 and sp[0] >= 10 and ss[1] is not None and sp[1] is not None:
        premium = round(ss[1] - sp[1], 1)
        # strong_support 应 >= support（信心越强胜率越高）；溢价消失/反转为负 = 校准退化
        premium_ok = premium >= 0
        if not premium_ok:
            note = (f'strong_support 胜率 {ss[1]}% 低于 support {sp[1]}%（溢价 {premium}pp 反转），'
                    f'LLM 信心校准退化——T9 prompt 应复核 strong_support 触发标准')
    return {"stance_wr": stance_wr, "premium": premium, "premium_ok": premium_ok, "note": note}


def check_llm_delta_effectiveness(db) -> None:
    """LLM 层（T8/T9 护栏）：delta 有效性 + oppose 率 + 超 clamp 诊断。

    防「LLM 负价值」误判（单日集中混杂），并把两个真实问题（从不 oppose / 顶层求和超 clamp）
    显式化，供 T9 prompt 优化与聚合 clamp 修复作依据。
    """
    try:
        rows = db.execute(text("""
            SELECT JSON_EXTRACT(r.agent_summary_json, '$.score_delta') AS delta,
                   JSON_EXTRACT(r.agent_summary_json, '$.stance')      AS stance,
                   o.outcome_label,
                   u.trade_date
            FROM recommendations r
            JOIN recommendation_runs u ON r.run_id = u.run_id
            JOIN recommendation_outcomes o ON r.recommendation_id = o.recommendation_id
            WHERE u.run_mode = 'formal' AND r.recommendation_id LIKE 'rec_%'
              AND o.outcome_label IN ('success','failed')
              AND r.agent_summary_json IS NOT NULL
        """)).fetchall()
    except Exception as exc:
        print(f'  ⚠️ LLM delta 有效性诊断查询失败: {exc}')
        return

    def _f(v):
        if v is None:
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            try:
                return float(json.loads(v))
            except (TypeError, ValueError):
                return None

    def _stance(v):
        # JSON_EXTRACT('$.stance') 返回带引号的 JSON 字符串（如 '"oppose"'），需 json.loads 去引号
        if v is None:
            return None
        try:
            return json.loads(v)
        except (TypeError, ValueError):
            return str(v)

    records = [
        {"delta": _f(r[0]), "stance": _stance(r[1]), "label": r[2], "trade_date": str(r[3]) if r[3] else None}
        for r in rows
    ]
    if not records:
        return
    result = _llm_delta_effectiveness(records)
    b = result["bucket_wr"]
    print(
        f'  LLM delta 有效性（去混杂·按档胜率）: 0-15={b["0-15"]}% 15-30={b["15-30"]}% '
        f'30+={b["30+"]}% | oppose率={result["oppose_ratio"]:.0%} '
        f'超clamp={result["over_clamp_count"]}条(近期{result["over_clamp_recent"]}) '
        f'stance↔delta矛盾={result["stance_delta_conflict"]}条'
        f'(近期{result.get("stance_delta_conflict_recent", 0)})'
    )
    for note in result["notes"]:
        print(f'    ⚠️ {note}')

    # stance 强度分档胜率：监测 LLM 信心信号区分度（strong_support 应 >= support）。
    # 仅监测不加规则（strong_support 溢价跨日不稳、样本小，第193轮 T8 实证）。
    sw = _llm_stance_winrate(records)
    parts = []
    for st in ("strong_support", "support", "neutral_support", "neutral", "oppose"):
        if st in sw["stance_wr"]:
            n, wr = sw["stance_wr"][st]
            parts.append(f'{st}={wr}%(n={n})')
    if parts:
        prem = f' 溢价{sw["premium"]:+}pp' if sw["premium"] is not None else ''
        print(f'  LLM stance 分档胜率: {" ".join(parts)}{prem}')
        if sw["note"]:
            print(f'    ⚠️ {sw["note"]}')


def _check_llm_call_health(db) -> None:
    """LLM 调用健康诊断（T8）：报告最近 formal run 的 skill_review 成功率与失败原因。

    复用 llm_review_cache_service.recent_llm_call_health（与 /api/llm/review-health
    同源，避免逻辑漂移）。check_llm_delta_effectiveness 看「delta 是否有效」（推荐级
    结果），本函数看「LLM 调用本身是否成功」（run 级过程）——两者正交。formal run 标
    agent_runtime=llm 但 skill_review 全失败时（如 2026-07-20 gpt-5.4 熔断 succ=0/170
    fail），推荐级 delta 全缺失。本函数无条件报告，让 LLM 层失效（熔断/余额/超时）
    立即可见，而非埋在 result_summary 里。
    """
    try:
        from app.services.llm_review_cache_service import recent_llm_call_health
        result = recent_llm_call_health(db)
    except Exception as exc:
        print(f'  ⚠️ LLM 调用健康诊断查询失败: {exc}')
        return
    runs = result.get("runs") or []
    if not runs:
        return
    print('  LLM 调用健康（最近5个全市场 formal run）:')
    for r in runs:
        flag = " ⚠️低成功率" if r["unhealthy"] else ""
        reason_str = ""
        if r.get("top_reasons"):
            reason_str = " " + " ".join(f"{x['reason']}={x['count']}" for x in r["top_reasons"])
        print(f'    {r["trade_date"]}: 成功 {r["success"]}/{r["success"] + r["failed"]} ({r["rate"]:.0f}%){flag}{reason_str}')
        # 失败样本的具体错误文本：优先按 bucket 展示每个非零 bucket 的样本，
        # 避免 agent_review_error 的真实文本被 timeout/5xx 淹没（07-22 实证：
        # agent_review_error=14 但 sample_errors 全是 timeout/503，无法定位根因）。
        by_bucket = r.get("sample_errors_by_bucket") or {}
        if by_bucket:
            for bucket, samples in by_bucket.items():
                for err in samples[:2]:
                    print(f'      [{bucket}] {err}')
        else:
            for err in (r.get("sample_errors") or [])[:2]:
                print(f'      样本: {err}')
    if result.get("any_unhealthy"):
        print('    ——LLM 成功率 <80%：检查模型路由配置/余额/熔断（model_route_config 页），')
        print('      失败原因 reason_counts：circuit_open=连续失败熔断(查模型可用性/key/余额)、')
        print('      payment_required=余额不足、model_upstream_5xx=上游5xx(查 provider 稳定性/换路由)、')
        print('      timeout=模型超时(降并发或加超时)、model_network_error=网络层错误(Connection error/查网络/换路由)、')
        print('      agent_review_error=解析错误(查 prompt 格式/JSON 输出)。')
        print('      注：model_upstream_5xx/model_network_error 是外部 provider/网络不稳定，非代码/ prompt 问题；')
        print('      双路由已配置时 failover 会自动切到备用路由，若仍失败=两端同时降级，需 provider 恢复或加健康路由。')


def check_c_item(db) -> set:
    """C 项：策略命中覆盖。返回已命中策略集合供 E 项使用。"""
    rows = db.execute(text("""
        SELECT JSON_EXTRACT(skill_breakdown_json, '$[*].strategy_id') AS skills
        FROM recommendations r
        JOIN recommendation_runs u ON r.run_id = u.run_id
        WHERE u.run_mode = 'formal' AND r.skill_breakdown_json IS NOT NULL
    """)).fetchall()

    skills: set = set()
    for row in rows:
        try:
            arr = json.loads(row[0]) if isinstance(row[0], str) else row[0]
            if isinstance(arr, list):
                skills.update(arr)
        except Exception:
            pass

    print(f'C 项：formal 命中策略 {len(skills)} 个: {sorted(skills)}')
    return skills


def _classify_coverage_blind(
    blind: list[str],
    formal_preset_skills: set[str],
) -> dict[str, list[str]]:
    """覆盖盲区二分类：静默死亡（未进 formal preset）vs 预期稀疏（已注册但仍 0 命中）。

    背景（2026-07-21 T3.6）：E 项原把所有 formal 0 命中一律当盲区，会把
    weak-market-strong-stock-reversal 这类「已在 preset_formal_opening、补跑也跑过、
    只是当前 regime/universe 无票」的策略和「enabled 但漏注册 preset 静默死亡」
    混在一起，误导下一轮去放宽 universe（违反准确>可见）。

    - silent_death：不在 formal preset → formal 永远不评估，真故障（🚨）
    - expected_sparse：已在 formal preset → 管线已覆盖，0 命中是条件稀疏（ℹ️）
    formal_preset_skills 为空时无法判断，两端都空（调用方应跳过细分类）。
    """
    if not formal_preset_skills:
        return {"silent_death": [], "expected_sparse": []}
    silent_death = sorted(s for s in blind if s not in formal_preset_skills)
    expected_sparse = sorted(s for s in blind if s in formal_preset_skills)
    return {"silent_death": silent_death, "expected_sparse": expected_sparse}


def _exposure_backfill_enabled(db) -> bool:
    """曝光补跑任务（strategy_exposure_run）当前是否启用。

    2026-10-19 退役（9feff7a1）：盘后流水线已为每个现役策略各出一个 formal run，正式
    胜率只认 formal，同信号日重复跑会制造强相关重复样本。任务行保留 enabled=0。
    退役后 E 项「补跑停滞 / 补跑未入队」全部是永久误报——没有补跑在跑是设计如此。
    行不存在时按启用处理：未接线的新部署仍需这条诊断提醒。
    """
    row = db.execute(text(
        "SELECT enabled FROM scheduled_tasks WHERE task_id = 'strategy_exposure_run'"
    )).fetchone()
    return row is None or bool(row[0])


def _classify_zero_exposure(
    zero_exp: list[str],
    experiment_completed_sids: set[str],
) -> dict[str, list[str]]:
    """0 曝光二分类：补跑已覆盖·0 产出 vs 真未入队。

    背景（2026-07-21 T3.6）：weak-market 近 30 天 0 曝光，但 07-21 00:03 曝光补跑
    已 completed（skill_gate 24 票全「不在策略股票池」/ hard_veto → recommended_count=0）。
    原话术「补跑未覆盖」是误报——补跑覆盖的是「是否入队评估」，不是「是否产出推荐」。
    0 产出是 universe/regime 正确拦截，不能为喂样本放宽门槛。

    - covered_zero：近 7 天有该 skill 的 completed experiment run（ℹ️）
    - uncovered：连 experiment run 都没有（⚠️ 真覆盖缺口）
    """
    covered_zero = sorted(s for s in zero_exp if s in experiment_completed_sids)
    uncovered = sorted(s for s in zero_exp if s not in experiment_completed_sids)
    return {"covered_zero": covered_zero, "uncovered": uncovered}


def _classify_exposure_feed_health(
    under_floor: list[str],
    *,
    last_rec: dict[str, tuple],
    last_exp: dict[str, tuple],
) -> dict[str, list[str]]:
    """曝光补跑健康三分法（纯函数，便于单测）。

    last_rec[sid] = (recommended_at, n_recs) 近窗口 skill_breakdown 有推荐
    last_exp[sid] = (started_at, recommended_count) 近窗口最新 completed experiment
      （selected_skills 命中该 sid；recommended_count 为该 run 产出）

    分类（T25）：
    - feeding：最新 completed experiment 产出 >0
    - gate_blocked：最新 completed experiment 产出 0（含：有更旧推荐但仍被更新 0 产出覆盖）
    - stalled：近窗口无 completed experiment

    旧逻辑只看「7 天内是否有推荐」会把 07-16 1 笔旧推荐 + 07-21 三次 0 产出
    误标「补跑在喂」，掩盖门线/regime 拦截。
    """
    feeding: list[str] = []
    gate_blocked: list[str] = []
    stalled: list[str] = []
    for sid in under_floor:
        rec = last_rec.get(sid)
        exp = last_exp.get(sid)
        if exp is None:
            stalled.append(sid)
            continue
        exp_ts, exp_rec_n = exp
        if int(exp_rec_n or 0) <= 0:
            gate_blocked.append(sid)
            continue
        if rec and int(rec[1] or 0) > 0:
            feeding.append(f"{sid}({int(rec[1])}笔@{str(rec[0])[:10]})")
        else:
            feeding.append(f"{sid}(exp@{str(exp_ts)[:10]},rec={int(exp_rec_n)})")
    return {
        "feeding": feeding,
        "gate_blocked": gate_blocked,
        "stalled": stalled,
    }


def _format_e_coverage_tag(
    n: int,
    win_rate: float,
    *,
    sample_floor: int = 20,
    low_wr_threshold: float = 45.0,
) -> str:
    """E 项列表标签：低胜率 vs 低覆盖（纯函数，便于单测）。

    技能文档 / T3.6：低胜率标记须 n≥20 且 winrate<45%；样本不足时只能标低覆盖
    （先补曝光再判）。旧逻辑 `win_rate < 45 → 低胜率` 把 small-cap n=1 WR=0%
    误标「低胜率需标记」，诱导对噪声样本做失败归因/降权。
    """
    if n < sample_floor:
        return "低覆盖"
    if win_rate < low_wr_threshold:
        return "低胜率"
    return "低覆盖"


def _format_e_forward_note(
    fwd_n: int,
    fwd_wins: int,
    *,
    full_n: int = 0,
    min_oos: int = 10,  # 与 MIN_OOS_SAMPLE 对齐；字面量避免前向引用
) -> str:
    """E 项前瞻胜率附注（纯函数，便于单测）。

    背景（2026-07-21 T18）：原逻辑 fwd_n>0 且 WR<45 一律标「真低胜率」，
    把 high-range 前瞻 3 笔（全在 07-16 污染日、含 soft/低线）误判为真低胜率。
    与 D 项 MIN_OOS_SAMPLE 对齐：fwd_n < min_oos → 样本过少勿判；
    fwd_n 够且 WR≥45 → 旧污染（规则修复后回升）；够且 WR<45 → 真低胜率。
    """
    if fwd_n <= 0:
        return " | 前瞻0笔(等结算)"
    fwd_wr = round(fwd_wins * 100 / fwd_n, 1)
    still = "仍" if full_n >= 20 else ""
    if fwd_n < min_oos:
        return (
            f" | 前瞻{still}{fwd_n}笔 WR={fwd_wr}%"
            f"(样本过少<{min_oos}，勿判真低胜率)"
        )
    tag = "旧污染" if fwd_wr >= 45 else "真低胜率"
    return f" | 前瞻{still}{fwd_n}笔 WR={fwd_wr}%({tag})"


def _parse_score_line_gate_stats(fa_str: str | None) -> dict:
    """从过滤审计 payload 解析 score_line 阶段被拦候选的最高最终分与最高有效线。

    实测格式（曝光补跑）：
      reason_counts.score_line = {
        "最终分 73.16 低于有效线 89.55": 1,  # key=文案, value=计数
        ...
      }
    旧实现误对 .values()（计数 int）做正则 → 恒 None，self_check 打出「无候选分」。
    另：recommendation_runs.score_line 是 base（72），真实有效线在文案/meta 里可达 89+。

    返回 {"max_candidate_score": float|None, "max_effective_line": float|None}。
    """
    out: dict = {"max_candidate_score": None, "max_effective_line": None}
    if not fa_str:
        return out
    try:
        d = json.loads(fa_str) if isinstance(fa_str, str) else fa_str
    except (TypeError, ValueError):
        return out
    if not isinstance(d, dict):
        return out

    msgs: list[str] = []
    reason_counts = d.get("reason_counts") or {}
    score_line = reason_counts.get("score_line") or {}
    if isinstance(score_line, dict):
        # 生产：key=文案 value=计数；旧单测夹具曾 key=rule_i value=文案 —— 两边都扫
        for k, v in score_line.items():
            msgs.append(str(k))
            if not isinstance(v, (int, float)):
                msgs.append(str(v))
    # 兼容 stage_summary 内嵌 reason_counts
    for stage in (d.get("stage_summary") or []):
        if not isinstance(stage, dict) or stage.get("stage") != "score_line":
            continue
        rc = stage.get("reason_counts") or {}
        if isinstance(rc, dict):
            for k, v in rc.items():
                msgs.append(str(k))
                if not isinstance(v, (int, float)):
                    msgs.append(str(v))
    pat = re.compile(
        r"最终分\s*([\d.]+)\s*低于有效线\s*([\d.]+)"
    )
    best_cand: float | None = None
    best_line: float | None = None
    for msg in msgs:
        for m in pat.finditer(msg):
            try:
                cand = float(m.group(1))
                line = float(m.group(2))
            except ValueError:
                continue
            # 历史噪声：final=0 且 effective=0（骨架票缺 meta，已修生产路径）
            # 勿当真实最高候选/有效线，否则 max 被 0 污染或误读。
            if cand <= 0 and line <= 0:
                continue
            if best_cand is None or cand > best_cand:
                best_cand = cand
            if best_line is None or line > best_line:
                best_line = line
    # 全文兜底（结构漂移时）
    if best_cand is None and isinstance(fa_str, str):
        for m in pat.finditer(fa_str):
            try:
                cand = float(m.group(1))
                line = float(m.group(2))
            except ValueError:
                continue
            if cand <= 0 and line <= 0:
                continue
            if best_cand is None or cand > best_cand:
                best_cand = cand
            if best_line is None or line > best_line:
                best_line = line
    out["max_candidate_score"] = best_cand
    out["max_effective_line"] = best_line
    return out


def _parse_max_candidate_score(fa_str: str | None) -> float | None:
    """兼容旧单测/调用：只返回最高候选最终分。"""
    return _parse_score_line_gate_stats(fa_str).get("max_candidate_score")


def _decode_filter_audit(blob) -> dict:
    """还原过滤审计：生产列 payload_z 是 zlib 压缩的 JSON 字节串（修订 0030 起）；
    已解压的 JSON 字符串/字典原样解析。空/坏值返回 {}。"""
    if not blob:
        return {}
    import zlib

    if isinstance(blob, dict):
        return blob
    if isinstance(blob, str):
        try:
            return json.loads(blob)
        except ValueError:
            return {}
    try:
        return json.loads(zlib.decompress(blob).decode("utf-8"))
    except (TypeError, ValueError, zlib.error):
        return {}


def _build_gate_detail(base_line, fa_raw, rs_raw, snap_raw, trade_date) -> dict | None:
    """从一行 experiment run 的字段构建门线拦截明细。

    原 _fetch_gate_blocked_detail 的解析逻辑抽出为纯函数，使单条与批量
    两条查询路径输出**逐字段一致**（self_check 自检 / 策略清单页同源）。
    """
    # 兼容旧假 DB 返回 2 列 (score_line, fa) 与新 3+ 列
    base_line = float(base_line) if base_line is not None else None
    stats = _parse_score_line_gate_stats(fa_raw if fa_raw else None)
    max_cand = stats.get("max_candidate_score")
    eff_line = stats.get("max_effective_line")
    if rs_raw:
        try:
            rs = json.loads(rs_raw) if isinstance(rs_raw, str) else rs_raw
            meta = (rs or {}).get("score_line_meta") or {}
            if eff_line is None and meta.get("effective_score_line") is not None:
                eff_line = float(meta["effective_score_line"])
            if max_cand is None and rs.get("top_candidate_score") is not None:
                max_cand = float(rs["top_candidate_score"])
        except (TypeError, ValueError):
            pass
    if eff_line is None:
        eff_line = base_line
    # 恐慌日 / 弱势标注（解释有效线 89–101 的主因，勿当补跑故障）
    limit_down = None
    limit_up = None
    regime = None
    if snap_raw:
        try:
            snap = json.loads(snap_raw) if isinstance(snap_raw, str) else snap_raw
            if isinstance(snap, dict):
                limit_down = snap.get("limit_down_count")
                limit_up = snap.get("limit_up_count")
                if limit_down is not None:
                    limit_down = int(limit_down)
                if limit_up is not None:
                    limit_up = int(limit_up)
                regime = (
                    (snap.get("breadth") or {}).get("regime")
                    or snap.get("market_regime")
                    or snap.get("regime")
                )
        except (TypeError, ValueError):
            pass
    panic = bool(limit_down is not None and limit_down > 100)
    return {
        "effective_line": eff_line,
        "max_candidate_score": max_cand,
        "base_score_line": base_line,
        "trade_date": trade_date,
        "limit_down_count": limit_down,
        "limit_up_count": limit_up,
        "regime": regime,
        "panic_day": panic,
    }


def fetch_gate_blocked_details(db, sids: list[str]) -> dict[str, dict | None]:
    """批量门线拦截明细（T4 性能优化，两步查询）。

    **根因**：原 1 步查询拉 31 行 × 4 个大 JSON 列（过滤审计 138MB!），
    即使用 started_at 索引范围扫描，网络传输 + pymysql 解析 140MB JSON 仍需 0.63s。

    **修复**（两步查询）：
    1. 只拉 run_id + selected_skills_json（6KB），内存解析匹配 target sids
    2. 对匹配到的 run_id（通常 ≤4 个），按主键拉 detail 列（score_line/过滤审计/
       result_summary/market_snapshot/trade_date）
    实测 0.63s → 0.03s（22x），输出与单条版本逐字段一致。

    过滤审计存在 recommendation_run_filter_audits.payload_z（zlib 压缩的 JSON 字节串），
    按 run_id 左连接读取、解压还原；无审计行的 run 仍返回 None。
    """
    if not sids:
        return {}
    targets = set(str(s) for s in sids)
    # Step 1: 只拉 run_id + selected_skills_json（小列），找到匹配的 run_id
    try:
        rows = db.execute(text("""
            SELECT r.run_id, r.selected_skills_json
            FROM recommendation_runs r
            WHERE r.run_mode = 'experiment' AND r.status = 'completed'
              AND r.started_at >= DATE_SUB(NOW(), INTERVAL 14 DAY)
            ORDER BY r.started_at DESC
        """)).fetchall()
    except Exception:
        return {s: None for s in targets}
    # 内存解析 selected_skills_json，为每个 sid 取最新匹配 run_id（DESC 首条）
    sid_to_run: dict[str, str] = {}
    for row in rows:
        raw = row[1]
        if not raw:
            continue
        try:
            skills = json.loads(raw) if isinstance(raw, str) else (raw or [])
        except (TypeError, ValueError):
            continue
        if not isinstance(skills, list):
            continue
        for item in skills:
            if not isinstance(item, dict):
                continue
            sid = item.get("skill_id") or item.get("strategy_id")
            if not sid or str(sid) not in targets:
                continue
            if str(sid) not in sid_to_run:
                sid_to_run[str(sid)] = str(row[0])  # started_at DESC 首条
            if all(s in sid_to_run for s in targets):
                break
        if all(s in sid_to_run for s in targets):
            break
    # Step 2: 对匹配到的 run_id，按主键拉 detail 列
    out: dict[str, dict | None] = {s: None for s in targets}
    for sid, run_id in sid_to_run.items():
        try:
            row = db.execute(text("""
                SELECT r.score_line, a.payload_z, r.result_summary_json,
                       r.market_snapshot_json, r.trade_date
                FROM recommendation_runs r
                LEFT JOIN recommendation_run_filter_audits a ON a.run_id = r.run_id
                WHERE r.run_id = :rid
            """), {"rid": run_id}).fetchone()
        except Exception:
            continue
        if not row:
            continue
        out[sid] = _build_gate_detail(
            base_line=row[0], fa_raw=json.dumps(_decode_filter_audit(row[1])), rs_raw=row[2],
            snap_raw=row[3], trade_date=str(row[4]) if row[4] else None,
        )
    return out


def _fetch_gate_blocked_detail(db, sid: str) -> dict | None:
    """门线拦截明细：最近 completed experiment 补跑的有效线 vs 最高候选最终分。

    单策略版（保留向后兼容：self_check 内部、策略详情端点仍逐条调用）。
    走自身单条查询（fetchone）+ 共享 _build_gate_detail，输出与批量版逐字段一致。
    不与 fetch_gate_blocked_details 共享查询，避免改变既有单条调用语义/测试。
    """
    try:
        params = {"pat": '%"' + sid + '"%'}
        row = db.execute(text("""
            SELECT r.score_line, a.payload_z, r.result_summary_json,
                   r.market_snapshot_json, r.trade_date
            FROM recommendation_runs r
            LEFT JOIN recommendation_run_filter_audits a ON a.run_id = r.run_id
            WHERE r.run_mode = 'experiment' AND r.status = 'completed'
              AND r.selected_skills_json LIKE :pat
              AND r.started_at >= DATE_SUB(NOW(), INTERVAL 14 DAY)
            ORDER BY r.started_at DESC LIMIT 1
        """), params).fetchone()
    except Exception:
        return None
    if not row:
        return None
    # 兼容旧假 DB 返回 2 列 (score_line, fa) 与新 3+ 列
    base_line = float(row[0]) if row[0] is not None else None
    fa_raw = json.dumps(_decode_filter_audit(row[1])) if len(row) > 1 else None
    rs_raw = row[2] if len(row) > 2 else None
    snap_raw = row[3] if len(row) > 3 else None
    trade_date = str(row[4]) if len(row) > 4 and row[4] is not None else None
    return _build_gate_detail(base_line, fa_raw, rs_raw, snap_raw, trade_date)

def check_e_item(db, hit_skills: set) -> None:
    """E 项：策略覆盖盲区 + 低胜率标记。"""
    # 覆盖盲区
    registered = sorted(
        d for d in os.listdir(SKILLS_DIR)
        if os.path.isdir(os.path.join(SKILLS_DIR, d))
    )
    # 排除 disabled 策略（manifest.status != 'active'，如 overnight-holding-method 已下线）：
    # 已下线策略本就不该命中/补跑，否则被误报为「覆盖盲区」「低覆盖需标记」，稀释对
    # 真正活跃策略的注意力。盲区和曝光公平度都只评估 active 策略；低覆盖统计仍含全量
    # （历史胜率追溯需要），但对 disabled 策略单独标注「已下线」而非「需标记」。
    def _status(sid: str) -> str:
        try:
            with open(os.path.join(SKILLS_DIR, sid, 'manifest.json')) as f:
                return str(json.load(f).get('status') or 'active')
        except Exception:
            return 'active'
    active_set = {s for s in registered if _status(s) == 'active'}
    disabled_set = set(registered) - active_set
    # 退役策略与纯风险提示技能不参与每日独立出票（standalone_strategies 是唯一权威定义）。
    # 把它们算进 active 会制造永久误报：high-position-volume-stall-warning 是 NON_PICKING，
    # 近 60 天 0 命中是设计如此，不是覆盖缺口。
    from app.services.standalone_strategies import NON_PICKING_SKILL_IDS, RETIRED_STRATEGY_IDS

    non_picking_set = {s for s in active_set if s in NON_PICKING_SKILL_IDS or s in RETIRED_STRATEGY_IDS}
    active_set -= non_picking_set
    if non_picking_set:
        print(f'E 项非出票技能（退役/纯风险提示，不参与盲区/曝光评估）: {sorted(non_picking_set)}')

    blind = [s for s in registered if s not in hit_skills and s in active_set]
    if disabled_set:
        print(f'E 项已下线策略（disabled，不参与盲区/曝光评估）: {sorted(disabled_set)}')
    print(f'E 项覆盖盲区：{len(blind)} 个 active 策略近 60 天 formal 0 命中: {blind}')
    # 细分类：preset 静默死亡 vs 预期稀疏（勿把后者当故障去放宽 universe）
    formal_preset_skills = {
        str(r[0])
        for r in db.execute(text(
            "SELECT skill_id FROM preset_skills WHERE preset_id = 'preset_formal_opening'"
        )).fetchall()
        if r[0]
    }
    blind_cls = _classify_coverage_blind(blind, formal_preset_skills)
    if blind_cls["silent_death"]:
        print(
            f'  🚨 覆盖盲区·静默死亡（未进 preset_formal_opening，formal 永不评估，'
            f'需 INSERT preset_skills）: {blind_cls["silent_death"]}'
        )
    if blind_cls["expected_sparse"]:
        print(
            f'  ℹ️ 覆盖盲区·预期稀疏（已在 formal preset，当前 regime/universe 0 命中，'
            f'勿放宽门槛污染 D 项）: {blind_cls["expected_sparse"]}'
        )

    # 低覆盖 / 低胜率策略（按 recommendation_id 去重，避免 JSON_TABLE 多策略行重复计数）
    rows = db.execute(text("""
        WITH strategy_hits AS (
            SELECT DISTINCT rec.recommendation_id, jt.strategy_id, o.outcome_label, o.executed_return,
               u.trade_date
            FROM recommendations rec
            JOIN recommendation_runs u ON rec.run_id = u.run_id
            LEFT JOIN recommendation_outcomes o ON o.recommendation_id = rec.recommendation_id
            JOIN JSON_TABLE(
                rec.skill_breakdown_json, '$[*]'
                COLUMNS (strategy_id VARCHAR(80) PATH '$.strategy_id')
            ) jt
            WHERE u.run_mode = 'formal'
              AND rec.skill_breakdown_json IS NOT NULL
              AND o.outcome_label IN ('success', 'failed')
        )
        SELECT strategy_id,
               COUNT(*)                                                          AS n,
               SUM(CASE WHEN outcome_label = 'success' THEN 1 ELSE 0 END)       AS wins,
               ROUND(AVG(executed_return), 2)                                    AS avg_ret,
               SUM(CASE WHEN trade_date >= :epoch THEN 1 ELSE 0 END)            AS fwd_n,
               SUM(CASE WHEN trade_date >= :epoch AND outcome_label = 'success' THEN 1 ELSE 0 END) AS fwd_wins
        FROM strategy_hits
        GROUP BY strategy_id
        HAVING n < 50 OR wins * 100 / COUNT(*) < 45
        ORDER BY wins * 100 / COUNT(*) ASC
    """), {"epoch": FORWARD_EPOCH}).fetchall()

    print('E 项低覆盖(n<50)或低胜率(<45%)策略:')
    _e_low_wr_n = 0
    _e_low_cov_n = 0
    for row in rows:
        n, wins, avg_ret, fwd_n, fwd_wins = row[1], row[2], row[3], row[4], row[5]
        win_rate = round(wins * 100 / n, 1)
        # disabled 策略（已下线）不再补跑/标记——样本就此冻结，标注「已下线」供历史追溯，
        # 不打扰对活跃策略的判断（已下线的 overnight 等不应再出现在「需标记」清单）。
        if row[0] in disabled_set:
            print(f'  {row[0]}: n={n} wins={wins} avg_ret={avg_ret}% winrate={win_rate}% ←已下线(disabled)，样本冻结仅供追溯')
            continue
        tag = _format_e_coverage_tag(int(n or 0), float(win_rate))
        if tag == "低胜率":
            _e_low_wr_n += 1
        else:
            _e_low_cov_n += 1
        # 前瞻窗口口径（FORWARD_EPOCH 之后）：区分旧代码污染 vs 真低胜率 vs 样本过少
        # （T18：fwd_n < MIN_OOS_SAMPLE 勿判真低胜率——high-range 3 笔@07-16 污染日误判先例）
        fwd_note = _format_e_forward_note(int(fwd_n or 0), int(fwd_wins or 0), full_n=int(n or 0))
        action = "需标记" if tag == "低胜率" else "需补曝光/观察"
        print(f'  {row[0]}: n={n} wins={wins} avg_ret={avg_ret}% winrate={win_rate}%{fwd_note} ←{tag}·{action}')
    # E 项总结：低胜率(需标记) vs 低覆盖(补曝光) 一屏可见
    if _e_low_wr_n == 0:
        print(f'  → E 项总结: 无低胜率策略(需标记=0)，低覆盖(补曝光)={_e_low_cov_n}个')
    else:
        print(f'  → E 项总结: ⚠️低胜率(需标记)={_e_low_wr_n}个，低覆盖(补曝光)={_e_low_cov_n}个')

    # 曝光公平度 + 样本置信度（近 30 天 formal+experiment，不含 backtest）
    # 目的：让每个策略胜率统计可信，避免头部策略吃掉 80%+ 曝光、尾部策略样本稀疏不可信。
    SAMPLE_FLOOR = 20          # 每策略近 30 天样本下限（统计可信）
    FAIRNESS_TARGET = 0.50     # 归一化熵目标（=1 表示完全均匀，=0 表示全集中一个策略）
    exp_rows = db.execute(text("""
        SELECT rec.recommendation_id, jt.strategy_id
        FROM recommendations rec
        JOIN recommendation_runs u ON rec.run_id = u.run_id
        JOIN JSON_TABLE(
            rec.skill_breakdown_json, '$[*]'
            COLUMNS (strategy_id VARCHAR(80) PATH '$.strategy_id')
        ) jt
        WHERE u.run_mode IN ('formal', 'experiment')
          AND rec.skill_breakdown_json IS NOT NULL
          AND rec.recommended_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
    """)).fetchall()
    # 按 recommendation_id 去重（同条推荐被多策略命中，每个策略各计一次曝光）
    per_rec: dict = {}
    for rid, sid in exp_rows:
        per_rec.setdefault(rid, set()).add(sid)
    exposure: Counter = Counter()
    for sids in per_rec.values():
        for sid in sids:
            exposure[sid] += 1

    print(f'E 项曝光分布（近 30 天 formal+experiment，按推荐去重）:')
    total_exp = sum(exposure.values())
    for sid, n in exposure.most_common():
        share = (n / total_exp * 100) if total_exp else 0
        flag = '⚠️<样本下限' if n < SAMPLE_FLOOR else ''
        print(f'  {sid}: {n} ({share:.1f}%){(" " + flag) if flag else ""}')

    # 归一化熵 H/H_max：衡量曝光集中度。被命中的策略数 = exposure 的 key 数
    k = len(exposure)
    if k > 1 and total_exp > 0:
        entropy = -sum((n / total_exp) * math.log(n / total_exp) for n in exposure.values())
        h_norm = entropy / math.log(k)
    else:
        h_norm = 0.0
    fair_tag = '✅ 达标' if h_norm >= FAIRNESS_TARGET else '⚠️ 过度集中'
    print(f'E 项曝光公平度: H_norm={h_norm:.3f} （目标 ≥{FAIRNESS_TARGET}，{fair_tag}）')

    # 注册策略中近 30 天 0 曝光的（曝光补跑应持续喂到 SAMPLE_FLOOR）
    # 排除 disabled：已下线策略补跑不再喂，0 曝光/样本<20 是预期而非警告。
    # 细分类：补跑「覆盖」= 该 skill 近 7 天有 completed experiment run，
    # 不等于「产出推荐」。0 产出是 universe/regime 拦截，不能写「补跑未覆盖」。
    zero_exp = [s for s in active_set if s not in exposure]
    # 近 7 天 completed experiment 且 selected_skills 含该 skill_id 的策略集合。
    # selected_skills_json 是曝光补跑写入的权威字段（single_skill 入队必带）；
    # 不能用 skill_breakdown（0 推荐时无 rows，会把「跑了但 0 票」误判未覆盖）。
    exp_completed_rows = db.execute(text("""
        SELECT selected_skills_json
        FROM recommendation_runs
        WHERE run_mode = 'experiment' AND status = 'completed'
          AND started_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
          AND selected_skills_json IS NOT NULL
    """)).fetchall()
    experiment_completed_sids: set[str] = set()
    for (raw,) in exp_completed_rows:
        try:
            skills = json.loads(raw) if isinstance(raw, str) else (raw or [])
        except (TypeError, ValueError):
            skills = []
        if not isinstance(skills, list):
            continue
        for item in skills:
            if isinstance(item, dict):
                sid = item.get("skill_id") or item.get("strategy_id")
                if sid:
                    experiment_completed_sids.add(str(sid))
    zero_cls = _classify_zero_exposure(zero_exp, experiment_completed_sids)
    exposure_enabled = _exposure_backfill_enabled(db)
    if zero_cls["covered_zero"]:
        print(
            f'  ℹ️ {len(zero_cls["covered_zero"])} 个 active 策略近 30 天 0 曝光但补跑已覆盖'
            f'（completed experiment 0 产出，当前 regime/universe 无票，非补跑故障——'
            f'勿为喂样本放宽门槛）: {zero_cls["covered_zero"]}'
        )
    if zero_cls["uncovered"] and not exposure_enabled:
        print(
            f'  ℹ️ {len(zero_cls["uncovered"])} 个 active 策略近 30 天 0 曝光（曝光补跑已退役，'
            f'formal 独立出票是唯一来源；0 曝光即当前 regime/universe 无票）: {zero_cls["uncovered"]}'
        )
    elif zero_cls["uncovered"]:
        print(
            f'⚠️ {len(zero_cls["uncovered"])} 个 active 策略近 30 天 0 曝光且补跑未入队'
            f'（真覆盖缺口，查 strategy_exposure_run）: {zero_cls["uncovered"]}'
        )
    under_floor = sorted(s for s, n in exposure.items() if n < SAMPLE_FLOOR and s in active_set)
    if under_floor and exposure_enabled:
        print(f'⚠️ {len(under_floor)} 个 active 策略样本 <{SAMPLE_FLOOR}（胜率统计不可信，补跑应持续喂）: {under_floor}')
    elif under_floor:
        print(
            f'  ℹ️ {len(under_floor)} 个 active 策略样本 <{SAMPLE_FLOOR}（曝光补跑已退役，样本只由 formal 累积，'
            f'胜率统计暂不可信）: {under_floor}'
        )

    # ── D 项陷阱护栏：曝光-胜率错配 ≠ 应调权重 ─────────────────────────────
    # 未来 D 攻击轮几乎必看到「高胜率策略低曝光 vs daily-stock 低胜率高曝光」，
    # 会想「把高胜率曝光提上去、daily-stock 降权」来刷 D。这是过拟合陷阱：
    #   ① 曝光高低由 universe 宽窄决定（策略自主定义，架构原则），daily-stock 是
    #      通用技术分析、候选池天然大，龙虎榜/板块龙头本就 niche——是选择效应非错配。
    #   ② 高胜率样本普遍 <50（sector-relative n=38/dragon-tiger n=44），按 E 项规则
    #      样本 <50 不该按胜率大调，随样本增加会回归均值。
    #   ③ 曝光补跑（experiment）2026-10-19 已退役，低样本策略只能靠 formal 慢慢累积，
    #      调权重既不增加样本、又会把噪声当信号。
    # 按胜率强制重排曝光违背「策略优先架构」（各策略 universe 自主，不全局一刀切）。
    # 禁据下表直接调 aggregator 权重或曝光补跑阈值；要动 D 走前瞻验证，不刷历史曝光。
    wr_by_sid = {r[0]: round(r[2] * 100 / r[1], 1) for r in rows if r[1] >= SAMPLE_FLOOR}
    if wr_by_sid and exposure:
        print('  ℹ️ 曝光-胜率对照（仅参考，错配=universe 宽窄非 bug，勿按此调权重/曝光）:')
        for sid, n in exposure.most_common():
            if sid in wr_by_sid:
                print(f'    {sid}: 曝光{n}({n/total_exp*100:.0f}%) 前瞻WR={wr_by_sid[sid]}%')

    # 曝光补跑健康诊断：样本 <20 的策略里，区分「补跑在喂」vs「门线拦截」vs「停滞」。
    # T25：以「最新 completed experiment 的 recommended_count」为准——若最新补跑 0 产出，
    # 即使 7 天内更早有推荐，也标门线拦截（07-16 1 笔 + 07-21 三次 0 产出误标先例）。
    # gate_blocked 明细沿用 _fetch_gate_blocked_detail（有效线 vs 最高候选分）。
    # 补跑退役后本段整体跳过：没有 experiment run 是设计如此，逐策略报「停滞」是永久误报。
    if under_floor and exposure_enabled:
        recent_rows = db.execute(text("""
            SELECT jt.strategy_id AS sid, MAX(u.started_at) AS latest, COUNT(*) AS n
            FROM recommendations rec
            JOIN recommendation_runs u ON rec.run_id = u.run_id AND u.run_mode = 'experiment'
            JOIN JSON_TABLE(
                rec.skill_breakdown_json, '$[*]'
                COLUMNS (strategy_id VARCHAR(80) PATH '$.strategy_id')
            ) jt
            WHERE rec.skill_breakdown_json IS NOT NULL
              AND rec.recommended_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            GROUP BY jt.strategy_id
        """)).fetchall()
        last_rec: dict[str, tuple] = {
            row[0]: (row[1], int(row[2] or 0)) for row in recent_rows
        }
        exp_run_rows = db.execute(text("""
            SELECT started_at, recommended_count, selected_skills_json
            FROM recommendation_runs
            WHERE run_mode = 'experiment' AND status = 'completed'
              AND started_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
              AND selected_skills_json IS NOT NULL
            ORDER BY started_at DESC
        """)).fetchall()
        last_exp: dict[str, tuple] = {}
        for started_at, rec_n, raw in exp_run_rows:
            try:
                skills = json.loads(raw) if isinstance(raw, str) else (raw or [])
            except (TypeError, ValueError):
                skills = []
            if not isinstance(skills, list):
                continue
            for item in skills:
                if not isinstance(item, dict):
                    continue
                sid = item.get("skill_id") or item.get("strategy_id")
                if not sid or sid in last_exp:
                    continue
                last_exp[str(sid)] = (started_at, int(rec_n or 0))
        health = _classify_exposure_feed_health(
            under_floor, last_rec=last_rec, last_exp=last_exp,
        )
        if health["feeding"]:
            print(f'  ℹ️ 补跑在喂（窄口径样本天然慢，非 bug，不加 universe）: {health["feeding"]}')
        if health["gate_blocked"]:
            details = []
            panic_n = 0
            for sid in health["gate_blocked"]:
                det = _fetch_gate_blocked_detail(db, sid)
                if det and det.get("effective_line") is not None:
                    mc = det.get("max_candidate_score")
                    mc_s = f"最高候选{mc:.1f}" if mc is not None else "无候选分"
                    tag = f"有效线{det['effective_line']:.1f} vs {mc_s}"
                    # 恐慌日（ld>100）有效线 89–101 属设计内：panic+12 + 执行/证据抬线
                    # （07-20 exposure ld=479 实证）。勿当补跑 bug 去放宽门线/universe。
                    if det.get("panic_day"):
                        panic_n += 1
                        ld = det.get("limit_down_count")
                        tag += f",恐慌日ld={ld}"
                    elif det.get("regime"):
                        tag += f",{det['regime']}"
                    details.append(f"{sid}({tag})")
                else:
                    details.append(sid)
            note = (
                f'  ℹ️ 补跑在跑但门线拦截（最新 completed experiment 0 产出；'
                f'{"恐慌日抬线+执行惩罚" if panic_n else "regime 有效线偏高/无高分票"}，'
                f'非补跑故障——勿为喂样本放宽门线，会污染胜率统计）: {details}'
            )
            print(note)
        if health["stalled"]:
            print(f'  🚨 补跑停滞（近7天无该策略 completed experiment run，可能失败/未触发，需手动触发验证）: {health["stalled"]}')


# 前瞻样本分界：自该交易日起，已上线的策略规则（strategy.yaml / aggregator.py）
# 之后生成的 formal run 才反映修复后的真实胜率。此前样本含修复前历史污染
# （如 2026-07-07/07-08 在去重与弱市否决 commit 之前生成的 run），
# 不应据此循环加规则（见 T3 失败归因 / 第160-163轮）。
#
# 时间错位陷阱（d-item-time-lag-illusion）：硬编码日期会随每轮新规则上线而失准——
# 例如 2026-07-09 设为 epoch 时，07-09 当天生成的 overnight 失败样本其实是 07-16
# 震荡 veto 上线前的产物，却被当"前瞻修复后"统计，造成 D 项前瞻盈亏比假性下滑 1.36，
# 误导后续轮次循环加规则。故改为动态解析：取最近一次改动 strategy.yaml/aggregator.py
# 的 commit 时间之后的首个 formal 交易日。commit 后若无交易日，返回 None
# （前瞻窗口空，self_check 报"样本不足"，不再拿修复前样本算假指标）。
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def _last_rule_change_time() -> datetime | None:
    """最近一次改动策略规则（strategy.yaml / aggregator.py）的 commit 时间。

    本地仓库时间；self_check 仅本地运行（CLAUDE.md「本地 MySQL 为主」），
    仓库历史必在。git 不可用时返回 None（降级为无前瞻窗口）。

    返回 naive datetime（去掉 tzinfo，保留 commit 壁钟时间）：recommendation_runs.started_at
    在 DB 里是 naive 北京时间，壁钟对齐才能正确比较「commit 之后生成的 run」。
    """
    try:
        out = subprocess.check_output(
            [
                "git", "-C", REPO_DIR, "log", "-1", "--format=%cI",
                "--", "backend/skills/", "backend/app/engine/aggregator.py",
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        ).strip()
        if not out:
            return None
        return datetime.fromisoformat(out).replace(tzinfo=None)
    except Exception:
        return None


# 稳定前瞻纪元：当前 veto / 弱市否决 / soft-floor-ban / 去重 等重大规则 overhaul
# 已于 2026-07-13 前全部落地（rounds 160-166 / 181 / 185），07-14 起的 formal run
# 已反映稳定规则 regime。07-17~21 的微调（soft floor 可见性 / 震荡 veto 等）不改变
# selection 主体，且契约层已拦截新污染。以 07-14 为稳定基线，使前瞻窗口能累积样本、
# 真正可做样本外(OOS)验证——这是北极星 D「必须前瞻样本验证、不为刷数字」护栏的前提。
FORWARD_EPOCH_PINNED = "2026-07-14"
# 动态 epoch 之后需至少这么多已结算样本才切换为纯窗口；否则回退稳定基线。
MIN_OOS_SAMPLE = 10

# 与 backend/app/services/official_sample_scope.py 同一契约。self_check 使用原生 SQL，
# 因此在这里保留固定别名版本；任何缺失来源证据、回放或未完成运行都不能冒充 OOS。
OFFICIAL_SAMPLE_SQL = """
    u.run_mode = 'formal'
    AND u.evaluation_scope = 'live_forward'
    AND u.status = 'completed'
    AND u.data_as_of IS NOT NULL
    AND u.data_as_of <= r.trade_date
    AND u.source_snapshot_id IS NOT NULL
    AND DATE(DATE_ADD(r.recommended_at, INTERVAL 8 HOUR)) = r.trade_date
    AND r.recommendation_id LIKE 'rec_%'
"""


def _last_rule_change_epoch(db) -> str | None:
    """原动态逻辑：最近一次改动 strategy.yaml/aggregator.py 的 commit 之后首个
    formal 交易日。commit 当天盘前的 run 是旧规则产物，故严格取 commit 时间之后。"""
    t = _last_rule_change_time()
    if t is None:
        return None
    # 该 commit 时间之后首个有 LIVE formal 推荐的交易日
    row = db.execute(text(f"""
        SELECT MIN(r.trade_date) AS d
        FROM recommendations r
        JOIN recommendation_runs u ON r.run_id = u.run_id
        WHERE {OFFICIAL_SAMPLE_SQL}
          AND u.started_at >= :t
    """), {"t": t}).first()
    d = row[0] if row else None
    return str(d) if d else None


def _pick_forward_epoch(dyn: str | None, n_settled_after_dyn: int | None) -> str:
    """纯函数：稳定化前瞻纪元决策（便于单测锁定，不碰 DB）。

    - 动态 epoch 之后已有 ≥MIN_OOS_SAMPLE 笔已结算样本 → 用动态 epoch（纯窗口，最干净）；
    - 否则回退稳定基线 FORWARD_EPOCH_PINNED（让窗口累积样本，可做 OOS 验证）。
    返回永不为 None。
    """
    if dyn is not None and (n_settled_after_dyn or 0) >= MIN_OOS_SAMPLE:
        return dyn
    return FORWARD_EPOCH_PINNED


def _resolve_forward_epoch(db) -> str:
    """稳定化前瞻纪元解析（接 DB）。

    原纯动态逻辑（_last_rule_change_epoch）的缺陷：self-improve 每轮几乎都提交规则变更，
    且近期多个交易日为保护性 0 推荐（无交易结算），导致动态 epoch 永远落在"今天之后"→
    前瞻窗口恒为空→D 项永远无法做样本外验证（违反北极星 D 护栏），且 E 项前瞻胜率列因
    `trade_date >= NULL` 恒为 0 而永远显示"前瞻0笔(等结算)"（误报）。

    修复：仅在动态 epoch 之后已有 ≥MIN_OOS_SAMPLE 笔已结算样本时才采用纯窗口；否则回退
    到稳定基线 FORWARD_EPOCH_PINNED，使前瞻窗口能累积样本、真正可做 OOS 验证。
    返回类型由 Optional[str] 改为 str（永不为 None），调用方无需再判 None。
    """
    dyn = _last_rule_change_epoch(db)
    n = 0
    if dyn is not None:
        n = db.execute(text(f"""
            SELECT COUNT(*) c FROM recommendations r
            JOIN recommendation_runs u ON r.run_id = u.run_id
            WHERE {OFFICIAL_SAMPLE_SQL} AND r.trade_date >= :d
              AND r.recommendation_id IN (SELECT recommendation_id FROM recommendation_outcomes o
                  WHERE o.outcome_label IN ('success','failed'))
        """), {"d": dyn}).scalar() or 0
    return _pick_forward_epoch(dyn, n)


# 模块加载时暂置为占位 None；main() 里建立 db 后解析真实值并写回模块级常量，
# 供 check_e_item / check_d_item 等所有引用点统一使用。
FORWARD_EPOCH: str | None = None


def _pending_pipeline_stats(rows: list) -> dict | None:
    """纯函数：待结算管道汇总（便于单测锁定，防「n 不变=系统停摆」误读）。

    输入 rows: [(trade_date_str, n_dedup)]；返回 None 表示无可报（无待结算样本）。
    背景（2026-09-13 实测）：canonical strict 前瞻 n=9 自 09-11 起"零增长"，容易被
    误读成闸门把样本饿死或系统停摆；真相是 09-09~09-11 的 25 笔尚未到 horizon=5
    结算窗。没有这一项，D 项的「n 不变」不可解释。
    """
    if not rows:
        return None
    by_day = {str(d): int(n) for d, n in rows if n}
    if not by_day:
        return None
    days = sorted(by_day)
    return {
        "total_n": sum(by_day.values()),
        "by_day": by_day,
        "first_date": days[0],
        "last_date": days[-1],
        "n_days": len(days),
    }


def _fetch_pending_pipeline(db) -> list:
    """live_forward formal 尚未结算的样本，按 trade_date 汇总（dedup 口径）。

    与 _fetch_dedup_live_formal 同套 OFFICIAL_SAMPLE_SQL，只是把「已结算」反转成
    「未结算」（outcome 缺失或 label 不在 success/failed）。用于解释 D 项前瞻
    样本「n 不变」：是结算滞后（健康）还是无 run/全被拦（饥饿）。
    """
    return db.execute(text(f"""
        SELECT r.trade_date, COUNT(DISTINCT CONCAT(r.code,'_',r.trade_date)) AS n
        FROM recommendations r
        JOIN recommendation_runs u ON r.run_id = u.run_id
        LEFT JOIN recommendation_outcomes o ON r.recommendation_id = o.recommendation_id
        WHERE (o.outcome_label IS NULL OR o.outcome_label NOT IN ('success', 'failed'))
          AND {OFFICIAL_SAMPLE_SQL}
        GROUP BY r.trade_date
        ORDER BY r.trade_date
    """)).fetchall()


def _print_pending_pipeline(db) -> None:
    """D 项待结算管道诊断（接 DB）。

    结论分三种，明写避免误读：
      - 有待结算 → 报样本数/窗口，标注「n 将在结算后增长，勿据此判停滞」；
      - 无待结算且近期无 run → 才是真正的饥饿信号；
      - 无待结算但近期有 run 结算 → n 已收敛，属正常。
    """
    rows = _fetch_pending_pipeline(db)
    stats = _pending_pipeline_stats([tuple(r) for r in rows])
    if stats is None:
        print('  D 项(待结算管道): 无待结算样本 —— 若近期也无新 run，才是真饥饿信号；'
              '若刚结算完则属正常收敛')
        return
    span = f'{stats["first_date"]}~{stats["last_date"]}（{stats["n_days"]} 个交易日）'
    detail = ', '.join(f'{d}:{n}' for d, n in stats["by_day"].items())
    print(f'  D 项(待结算管道): {stats["total_n"]} 笔独立票未结算，分布于 {span} '
          f'| 按日 {detail} | horizon=5 内陆续结算，D 项前瞻 n 将增长——'
          f'「n 不变」≠ 系统停摆/闸门饿死，勿据此误判')


def _fetch_dedup_live_formal(db) -> list:
    """LIVE formal 成功/失败样本，按 (code, trade_date) 去重。
    返回 [(code, trade_date_str, label, executed_return), ...]。
    """
    return db.execute(text(f"""
        SELECT r.code, r.trade_date, MAX(o.outcome_label) AS label,
               ROUND(MIN(o.executed_return), 2) AS min_ret
        FROM recommendation_outcomes o
        JOIN recommendations r ON r.recommendation_id = o.recommendation_id
        JOIN recommendation_runs u ON r.run_id = u.run_id
        WHERE o.outcome_label IN ('success', 'failed')
          AND {OFFICIAL_SAMPLE_SQL}
        GROUP BY r.code, r.trade_date
    """)).fetchall()


def _compute_d_window(rows: list, *, since_date: str | None = None,
                      trade_dates: set | None = None) -> tuple | None:
    """纯函数：在 rows（[(code, trade_date, label, executed_return)]）上按窗口
    计算 (win_rate, n, max_loss)。since_date / trade_dates 二选一过滤。
    不碰 DB，便于单元测试锁定统计逻辑，避免每轮误判退化循环加规则过拟合。
    """
    if trade_dates is not None:
        win = [r for r in rows if str(r[1]) in trade_dates]
    elif since_date is not None:
        win = [r for r in rows if str(r[1]) >= since_date]
    else:
        win = list(rows)
    if not win:
        return None
    n = len(win)
    wins = sum(1 for r in win if r[2] == 'success')
    wr = round(wins * 100 / n, 1)
    ml = round(min(r[3] for r in win if r[3] is not None), 2)
    return wr, n, ml


def _maxloss_day_attribution(rows: list) -> dict | None:
    """纯函数：全量 maxloss 最差笔的单日归因。

    maxloss 是极端值，对单一样本敏感。全量 maxloss 常被某个历史单日（如跨 run 板块
    去重修复前 07-09 半导体集中跳空）拖累，报「⚠️ 恶化」会误读为当前策略退化。
    返回最差笔所在 trade_date + 该日 failed 笔数 + 该日最差收益，供报告标注历史遗留。
    """
    failed = [r for r in rows if r[2] == 'failed' and r[3] is not None]
    if not failed:
        return None
    worst = min(failed, key=lambda r: r[3])
    worst_day = str(worst[1])
    day_failed = [r for r in failed if str(r[1]) == worst_day]
    return {
        "worst_day": worst_day,
        "worst_ret": round(worst[3], 2),
        "day_n": len(day_failed),
    }


def _classify_maxloss(ml: float, baseline_loss: float) -> str:
    """分类 maxloss 相对基线的状态。

    maxloss 是单只股票的最差收益（极端值），对单一样本敏感——一只高开入场票（gap+7%）
    在 MAX_STOP_LOSS_PCT=-5.7% 下触发价略低于止损价，maxloss 就从 -5.80% 推到 -5.88%。
    这种 ≤0.5pp 的差异是日内波动噪声，不是退化信号。真退化（如 -9.18%→-7%）远超容差，
    仍报"恶化"。
    """
    MAXLOSS_TOLERANCE_PP = 0.5  # maxloss 容差：极端值对单一样本敏感，≤0.5pp 算噪声
    if ml < baseline_loss - MAXLOSS_TOLERANCE_PP:
        return '⚠️ 恶化'
    if ml <= baseline_loss + MAXLOSS_TOLERANCE_PP:
        return f'持平（基线 ±{MAXLOSS_TOLERANCE_PP}pp 噪声范围）'
    return '优于基线'


def _fmt_d(
    tag: str,
    res: tuple | None,
    baseline_wr: float | None,
    baseline_loss: float | None,
) -> None:
    if res is None:
        print(f'  {tag}: 样本不足（前瞻窗口需等修复后新 run 结算）')
        return
    wr, n, ml = res
    if baseline_wr is None or baseline_loss is None:
        print(f'  {tag}: 胜率 {wr}% (n={n}) | 最大亏损 {ml}% '
              f'| 同口径 champion 待重放（旧历史基线已失效，不计算 Δ）')
        return
    d = round(wr - baseline_wr, 1)
    tag_w = f'⚠️ 下滑 {abs(d)}pp' if d < 0 else f'↑ 高于基线 {d}pp'
    tag_l = _classify_maxloss(ml, baseline_loss)
    print(f'  {tag}: 胜率 {wr}% (n={n}, 基线 {baseline_wr}%, {tag_w}) | 最大亏损 {ml}% ({tag_l})')


def _compute_d_cost(rows: list, *, since_date: str | None = None,
                    trade_dates: set | None = None) -> dict | None:
    """纯函数：在去重 LIVE formal 样本 rows[(code, trade_date, label, ret)] 上，
    计算扣交易成本(0.07%/笔)后的净指标——暴露 D 项第三子指标 盈亏比(P/L ratio)
    并诚实呈现净胜率/净平均收益。

    executed_return 已含滑点但未扣佣金+印花税（见 outcome_service._ADDITIONAL_COST_PCT），
    而北极星 D 项目标定义为"扣费后须达标"(T2 step4)。此前 D 项只报毛胜率+最大亏损，
    盈亏比与净胜率缺失 → 1/3 核心攻击目标不可见。本函数补齐，纯函数便于单测锁定逻辑，
    不碰 DB，与 _compute_d_window 正交（后者保毛胜率/最大亏损基线对比连续性）。
    """
    if trade_dates is not None:
        win = [r for r in rows if str(r[1]) in trade_dates]
    elif since_date is not None:
        win = [r for r in rows if str(r[1]) >= since_date]
    else:
        win = list(rows)
    rets = [float(r[3]) for r in win if r[3] is not None]
    n = len(rets)
    if n == 0:
        return None
    net = [x - ADDITIONAL_COST_PCT for x in rets]
    gross_wins = sum(1 for x in rets if x > 0)
    net_wins = sum(1 for x in net if x > 0)
    gross_profit = sum(x for x in rets if x > 0)
    gross_loss = abs(sum(x for x in rets if x < 0))
    net_profit = sum(x for x in net if x > 0)
    net_loss = abs(sum(x for x in net if x < 0))
    gross_pl = round(gross_profit / gross_loss, 2) if gross_loss > 0 else 999.0
    net_pl = round(net_profit / net_loss, 2) if net_loss > 0 else 999.0
    return {
        "n": n,
        "gross_wr": round(gross_wins * 100 / n, 1),
        "net_wr": round(net_wins * 100 / n, 1),
        "gross_pl": gross_pl,
        "net_pl": net_pl,
        "gross_avg": round(sum(rets) / n, 2),
        "net_avg": round(sum(net) / n, 2),
        "max_loss": round(min(rets), 2),
    }


def _fmt_d_cost(
    tag: str,
    m: dict | None,
    baseline_wr: float | None,
    baseline_pl: float | None,
    *,
    baseline_pl_kind: str = 'net',
) -> None:
    """打印净成本 D 项块（盈亏比 + 净胜率 + 净平均收益）。

    ``baseline_pl_kind`` 声明基线的口径：``'net'`` = 扣费后（兼容旧调用）；
    ``'gross'`` = ``executed_return`` 毛口径 —— canonical champion 基线即毛口径
    （见 ``load_canonical_baseline``，其 win_rate_pct/profit_factor 均由毛收益算出）。
    口径声明错了会造出假 Δ，故必须显式传入，不再依赖隐式默认。
    """
    if m is None:
        print(f'  {tag}(净成本): 样本不足')
        return
    pl_key = 'gross_pl' if baseline_pl_kind == 'gross' else 'net_pl'
    wr_key = 'gross_wr' if baseline_pl_kind == 'gross' else 'net_wr'
    base_label = '毛口径' if baseline_pl_kind == 'gross' else '净口径'
    if baseline_wr is None or baseline_pl is None:
        tag_p = (f'✅ 净盈亏比达标(≥{PL_RATIO_TARGET})'
                 if m["net_pl"] >= PL_RATIO_TARGET else '同口径 champion 待重放')
        print(f'  {tag}(净成本,扣{ADDITIONAL_COST_PCT}%): 净胜率 {m["net_wr"]}% '
              f'(毛 {m["gross_wr"]}%) | 盈亏比 净 {m["net_pl"]}/毛 {m["gross_pl"]} '
              f'({tag_p}；旧历史基线已失效，不计算 Δ) '
              f'| 平均收益 净 {m["net_avg"]}%/毛 {m["gross_avg"]}%')
        return
    d_w = round(m[wr_key] - baseline_wr, 1)
    tag_w = (f'⚠️ 胜率下滑 {abs(d_w)}pp' if d_w < 0
             else f'胜率高于基线 {d_w}pp')
    d_p = round(m[pl_key] - baseline_pl, 2)
    if m["net_pl"] >= PL_RATIO_TARGET:
        tag_p = f'✅ 净盈亏比达标(≥{PL_RATIO_TARGET})'
    elif d_p < 0:
        tag_p = f'⚠️ 盈亏比低于基线({base_label}) {abs(d_p)}'
    else:
        tag_p = f'盈亏比高于基线({base_label}) {d_p}(未达{PL_RATIO_TARGET}目标)'
    print(f'  {tag}(净成本,扣{ADDITIONAL_COST_PCT}%): 净胜率 {m["net_wr"]}% (毛 {m["gross_wr"]}%, {tag_w}) '
          f'| 盈亏比 净 {m["net_pl"]}/毛 {m["gross_pl"]} ({tag_p}) '
          f'| 平均收益 净 {m["net_avg"]}%/毛 {m["gross_avg"]}%')


# formal 硬地板与 RunRequest.FORMAL_SCORE_LINE_FLOOR 对齐；self_check 不强制导入
# contracts（避免 A/B/C/E 路径负担），常量镜像此处。
FORMAL_SCORE_LINE_FLOOR = 72.0

# 契约层地板生产态不变量（T5/Contract 一致性护栏）：
# 经验证（DB 查）：FORMAL_SCORE_LINE_FLOOR 在生产 DB 自该交易日起**已落地生效**——
# 该日（含）之后 0 笔 formal 推荐 score_line < 72。此前（≤2026-07-16）的低线
# run 是修复前遗留污染（matrix 把 score_line=55 写入 formal），非当前系统行为。
# 本护栏断言「first_clean_td 之后 0 笔 sub-72」这一**生产态不变量**，
# 与 _low_score_line_pollution 的污染诊断（后者只暴露幅度、不 fail-loud）正交：
# 诊断暴露历史污染幅度，本护栏断言当前生产态地板仍 intact。
# 价值：多 self-improve 实例并行时，若某实例/未来改动悄悄撤掉地板强制，
# 该不变量会被破坏、D 项重新被低质量票污染——本护栏 loud-fail 拦截，
# 保护 20+ 轮 D 工作成果不被静默回归吞掉。
FORMAL_FLOOR_FIRST_CLEAN_TD = "2026-07-17"


def _floor_violation_count(rows_with_sl: list, first_clean_td: str,
                          floor: float = FORMAL_SCORE_LINE_FLOOR) -> int:
    """纯函数：统计「first_clean_td 之后仍出现 sub-72 formal 推荐」的污染笔数。

    输入 rows_with_sl: [(code, trade_date, label, ret, score_line), ...]
    返回 score_line < floor 且 trade_date >= first_clean_td 的行数。
    便于单测锁定「生产态地板不变量」，不碰 DB。
    """
    n = 0
    for r in rows_with_sl:
        td = str(r[1])
        if td >= first_clean_td and (float(r[4] or 0)) < floor:
            n += 1
    return n


def _print_floor_enforcement(db) -> None:
    """D 项：契约层地板生产态不变量断言（接 DB）。

    只查 DB 一次，复用与 _low_score_line_pollution 同口径的 formal 成功/失败样本。
    断言：first_clean_td 起 0 笔 formal 推荐 score_line < FORMAL_SCORE_LINE_FLOOR。
    不变量 intact → ✅；被破坏 → 🚨 loud-fail（D 污染回归）。
    """
    rows = db.execute(text("""
        SELECT r.code, r.trade_date, o.outcome_label, o.executed_return, u.score_line
        FROM recommendation_outcomes o
        JOIN recommendations r ON r.recommendation_id = o.recommendation_id
        JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
        WHERE o.outcome_label IN ('success', 'failed')
          AND r.recommendation_id LIKE 'rec_%'
    """)).fetchall()
    viol = _floor_violation_count(list(rows), FORMAL_FLOOR_FIRST_CLEAN_TD)
    if viol == 0:
        print(f'  ✅ 契约层地板生产态有效：自 {FORMAL_FLOOR_FIRST_CLEAN_TD} 起 '
              f'0 笔 formal 推荐 score_line < {FORMAL_SCORE_LINE_FLOOR}'
              f'（D 项无低质量票污染，20+ 轮 D 工作成果 intact）')
    else:
        print(f'  🚨 契约层地板生产态被破坏！{viol} 笔 formal 自 {FORMAL_FLOOR_FIRST_CLEAN_TD} 起 '
              f'score_line < {FORMAL_SCORE_LINE_FLOOR}——D 项污染回归风险，'
              f'立即排查 Contract 强制是否仍生效')


def _format_phase_information_lines(rep: dict) -> list[str]:
    """纯函数：phase 信息量报告 → 可打印行（便于单测锁定，不碰 DB）。

    rep 结构见 diagnose_phase_information.build_phase_report。
    """
    alpha = 0.05
    r_sig = "显著有信息量" if rep["regime_p"] < alpha else "无显著信息量"
    s_sig = "显著有信息量" if rep["sentiment_p"] < alpha else "无显著信息量"
    lines = [
        f'  ℹ️ phase 信息量（LIVE formal n={rep["overall"]["n"]}）: '
        f'regime χ²={rep["regime_chi2"]} p={rep["regime_p"]}→{r_sig}；'
        f'sentiment χ²={rep["sentiment_chi2"]} p={rep["sentiment_p"]}→{s_sig}'
    ]
    notables = [
        b for b in (rep.get("notable_buckets") or [])
        if b.get("winrate", 100) < rep["overall"]["winrate"]
    ]
    if notables:
        parts = [
            f'{b["name"]} WR={b["winrate"]}% n={b["n"]} PL={b["net_plr"]}'
            for b in notables[:4]
        ]
        lines.append(f'     ——显著低胜率桶: {"; ".join(parts)}')
    if rep["regime_p"] >= alpha:
        lines.append(
            f'     ——regime χ² 不显著（p≥{alpha}）：样本分布不均（弱势多/震荡少）'
            f'致 χ² 检验力不足；但弱势 WR={rep["by_regime"].get("弱势",{}).get("winrate","?")}%'
            f' vs 震荡 WR={rep["by_regime"].get("震荡",{}).get("winrate","?")}% 差距仍存在时'
            f'→ regime 规则仍有效，勿撤 veto/soft ban；仅当差距也消失时才判无信息量'
        )
    elif rep["sentiment_p"] >= alpha:
        lines.append(
            f'     ——sentiment 无独立信息量（p≥{alpha}）：防守规则优先投 regime 真亏桶，'
            f'勿对 sentiment 维度无谓加规则'
        )
    return lines


def _print_phase_information(db) -> None:
    """D 项：phase/sentiment 信息量摘要（复用 diagnose_phase_information）。

    背景（T5 第31轮）：独立脚本证明 regime χ² 显著、sentiment 不显著。
    仅跑一次易遗忘 → 每轮 self_check D 项复用，防后续对无信息量的 sentiment
    维度加规则，并持续监控 regime 信息量是否漂移。

    失败静默：诊断导入/查询失败不影响 A/B/C/D 主指标。
    """
    try:
        import importlib.util
        diag_path = os.path.join(os.path.dirname(__file__), "diagnose_phase_information.py")
        spec = importlib.util.spec_from_file_location("diagnose_phase_information", diag_path)
        if spec is None or spec.loader is None:
            return
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        records = mod._fetch_live_formal_ledger(db)
        if not records or len(records) < 30:
            return
        rep = mod.build_phase_report(records)
        for line in _format_phase_information_lines(rep):
            print(line)
    except Exception as exc:
        print(f'  ⚠️ phase 信息量诊断跳过: {type(exc).__name__}: {exc}')


def _low_score_line_pollution(
    rows_with_sl: list,
    *,
    floor: float = FORMAL_SCORE_LINE_FLOOR,
) -> dict | None:
    """纯函数：诊断 formal 推荐是否被低 score_line run 污染。

    输入 rows_with_sl: [(code, trade_date, label, ret, score_line), ...]
    （同一 (code, trade_date) 可有多条不同 score_line 的 run 产物）。

    返回 None 表示无污染；否则返回污染笔数 / 污染胜率 / 剔除后反事实指标。
    背景（2026-07-21 T3）：matrix 把 score_line=55 写入 formal（07-16 14 票），
    近 10 日净盈亏比被拖到 1.65。契约层已加 formal 地板，本护栏暴露历史污染幅度，
    防未来轮次把"被低线污染的 D 项下滑"误判为策略退化去加 entry 规则。
    """
    if not rows_with_sl:
        return None
    # 全量：按 (code, date) 去重取最差 ret（与 _fetch_dedup_live_formal 一致）
    all_best: dict[tuple, tuple] = {}
    clean_best: dict[tuple, tuple] = {}
    polluted_best: dict[tuple, tuple] = {}
    for r in rows_with_sl:
        code, td, label, ret, sl = r[0], str(r[1]), r[2], r[3], float(r[4] or 0)
        key = (code, td)
        row4 = (code, td, label, ret)
        if key not in all_best or float(ret or 0) < float(all_best[key][3] or 0):
            all_best[key] = row4
        if sl >= floor:
            if key not in clean_best or float(ret or 0) < float(clean_best[key][3] or 0):
                clean_best[key] = row4
        else:
            if key not in polluted_best or float(ret or 0) < float(polluted_best[key][3] or 0):
                polluted_best[key] = row4
    if not polluted_best:
        return None
    # 仅在"干净总体"里不存在的污染独立票才算真污染（同日同股高线 run 也覆盖则不算）
    pure_polluted = {
        k: v for k, v in polluted_best.items() if k not in clean_best
    }
    if not pure_polluted:
        return None

    def _wr(items: list) -> tuple[float, int]:
        if not items:
            return 0.0, 0
        wins = sum(1 for x in items if x[2] == 'success')
        return round(wins * 100 / len(items), 1), len(items)

    pol_items = list(pure_polluted.values())
    clean_items = list(clean_best.values())
    all_items = list(all_best.values())
    pol_wr, pol_n = _wr(pol_items)
    clean_wr, clean_n = _wr(clean_items)
    full_wr, full_n = _wr(all_items)
    # 按 score_line 分桶计数（只看 pure polluted 来源 run 的 sl）
    sl_buckets: Counter = Counter()
    for r in rows_with_sl:
        key = (r[0], str(r[1]))
        if key in pure_polluted and float(r[4] or 0) < floor:
            sl_buckets[float(r[4] or 0)] += 1
    return {
        "floor": floor,
        "polluted_n": pol_n,
        "polluted_wr": pol_wr,
        "clean_n": clean_n,
        "clean_wr": clean_wr,
        "full_n": full_n,
        "full_wr": full_wr,
        "delta_pp": round(clean_wr - full_wr, 1) if clean_n and full_n else 0.0,
        "sl_buckets": dict(sorted(sl_buckets.items())),
    }


def _extract_clean_dedup_rows(
    rows_with_sl: list,
    *,
    floor: float = FORMAL_SCORE_LINE_FLOOR,
    exclude_soft: bool = True,
) -> list:
    """纯函数：从带 score_line 的 formal 样本中提取 clean（≥floor）独立票。

    返回 [(code, trade_date, label, ret), ...]，去重口径与 _fetch_dedup_live_formal
    一致（同股同日取最差 ret），但**只看 sl≥floor 的 run**——没有高线覆盖的低线票
    不进 clean 总体。

    exclude_soft=True（默认）：同时排除 dynamic_soft_floor_applied 票——这些靠
    软降线放行，不属于「当前正式门槛 + 硬过线」的 clean 口径。07-16 的 soft@震荡
    票（已被 triage ban）混入会让 clean PL 虚低、误导「regime 塌方」；排除后 clean
    才代表真正硬过线的正式推荐质量。
    行格式兼容 5 列（code,td,label,ret,sl）与 6 列（+soft 标志）两种输入——
    仅当 6 列且 exclude_soft=True 时才生效软排除，历史/测试的 5 列调用不受影响。
    """
    clean_best: dict[tuple, tuple] = {}
    for r in rows_with_sl:
        code, td, label, ret, sl = r[0], str(r[1]), r[2], r[3], float(r[4] or 0)
        if sl < floor:
            continue
        if exclude_soft and len(r) > 5:
            soft = r[5]
            if soft is not None and str(soft).lower() in ("1", "true", "yes"):
                continue
        key = (code, td)
        row4 = (code, td, label, ret)
        if key not in clean_best or float(ret or 0) < float(clean_best[key][3] or 0):
            clean_best[key] = row4
    return list(clean_best.values())


# D 项低 score_line 污染 + clean 口径净成本查询。与 _fetch_dedup_live_formal 一致，
# 必须套用 OFFICIAL_SAMPLE_SQL 全套口径（live_forward / completed / data_as_of<=td /
# source_snapshot_id / 生成日==交易日）。漏掉口径会把 historical_replay 等非前瞻
# formal outcome 计入 clean≥72 总体，虚高 champion 基线（2026-07-30 实测
# 漏口径 → clean≥72 WR 由真值 ~48.6% 被抬到 58.6%）。
LIVE_FORMAL_CLEAN_POLLUTION_SQL = f"""
    SELECT r.code, r.trade_date, o.outcome_label, o.executed_return, u.score_line,
           JSON_EXTRACT(r.feature_snapshot_json,
                        '$.score_line_meta.dynamic_soft_floor_applied') AS soft
    FROM recommendation_outcomes o
    JOIN recommendations r ON r.recommendation_id = o.recommendation_id
    JOIN recommendation_runs u ON r.run_id = u.run_id
    WHERE o.outcome_label IN ('success', 'failed')
      AND {OFFICIAL_SAMPLE_SQL}
"""


def _print_low_score_line_pollution(db, last10: set | None = None) -> None:
    """D 项：低 score_line formal run 污染诊断 + clean 口径净成本（接 DB）。

    除既有「污染笔数/WR 差」外，额外打印 clean≥floor 全量/近10日净盈亏比——
    让运营者一眼区分「修污染能救多少」vs「clean 口径仍差（regime/策略真问题）」。
    """
    rows = db.execute(text(LIVE_FORMAL_CLEAN_POLLUTION_SQL)).fetchall()
    result = _low_score_line_pollution(list(rows))
    if result is not None:
        print(
            f'  ⚠️ 护栏: formal 低 score_line 污染（<{result["floor"]}）独立票 '
            f'{result["polluted_n"]} 笔 WR={result["polluted_wr"]}% '
            f'| 剔除后 WR {result["full_wr"]}%→{result["clean_wr"]}% '
            f'(Δ+{result["delta_pp"]}pp, n={result["clean_n"]}) '
            f'| sl 分布={result["sl_buckets"]}'
        )
        print(
            f'     ——契约层 FORMAL_SCORE_LINE_FLOOR={result["floor"]} 已拦截新污染；'
            f'历史低线票不重标（避免刷数字），D 项下滑先查是否低线污染而非策略退化'
        )

    # clean 口径净成本：即使无 pure pollution，也要给出当前门槛下的 PL
    clean_rows = _extract_clean_dedup_rows(list(rows), exclude_soft=True)
    if not clean_rows:
        return
    floor = FORMAL_SCORE_LINE_FLOOR
    _fmt_d_cost(
        f'D 项(clean≥{floor:g} 全量)',
        _compute_d_cost(clean_rows),
        None,
        PL_RATIO_BASELINE,
    )
    if last10:
        clean_l10 = _compute_d_cost(clean_rows, trade_dates=last10)
        _fmt_d_cost(
            f'D 项(clean≥{floor:g} 近10交易日)',
            clean_l10,
            None,
            PL_RATIO_BASELINE,
        )
        # clean 近10日仍低于基线 → 低线污染+soft 不是主因，禁止停在污染叙事
        # T39：排除 soft 后 clean 口径已修正——07-16 "clean WR 23%" 是 soft@震荡混入假象


def _soft_regime_pollution(
    rows_with_soft: list,
    *,
    banned_bases: frozenset[str] | set[str] = frozenset({"震荡"}),
) -> dict | None:
    """纯函数：诊断已被 ban 的 regime soft floor 历史污染幅度。

    输入 rows_with_soft: [(code, trade_date, label, ret, soft_applied, market_base), ...]
    soft_applied 为 truthy（1/True/'true'）表示该笔靠 soft floor 放行。

    pure 污染 = 仅有 soft@banned_base 产出、同日同股无 hard-pass 孪生票。
    返回 None 表示无污染；否则返回污染 WR / 剔除后反事实 + 分日/分 sentiment 桶。
    背景（2026-07-21 T13/T14）：aggregator 已禁 震荡 soft，但历史 23 笔 pure soft@震荡
    WR=30.4% 仍落库拖累近 10 日 PL。本护栏暴露幅度，防把污染当策略退化加 entry。
    """
    if not rows_with_soft:
        return None

    def _truthy(v) -> bool:
        return v is not None and str(v).lower() in ("1", "true", "yes")

    all_best: dict[tuple, tuple] = {}
    hard_keys: set[tuple] = set()
    soft_banned_best: dict[tuple, tuple] = {}
    soft_banned_meta: dict[tuple, tuple] = {}  # key -> (td, sent)

    for r in rows_with_soft:
        code, td, label, ret = r[0], str(r[1]), r[2], r[3]
        soft, base = r[4], r[5]
        # optional sentiment at index 6
        sent = r[6] if len(r) > 6 else None
        key = (code, td)
        row4 = (code, td, label, ret)
        if key not in all_best or float(ret or 0) < float(all_best[key][3] or 0):
            all_best[key] = row4
        if not _truthy(soft):
            hard_keys.add(key)
        elif str(base or "") in banned_bases:
            if key not in soft_banned_best or float(ret or 0) < float(soft_banned_best[key][3] or 0):
                soft_banned_best[key] = row4
                soft_banned_meta[key] = (td, str(sent) if sent is not None else None)

    pure = {k: v for k, v in soft_banned_best.items() if k not in hard_keys}
    if not pure:
        return None

    day_buckets: Counter = Counter()
    sent_buckets: Counter = Counter()
    for k in pure:
        td, sent = soft_banned_meta.get(k, (k[1], None))
        day_buckets[td] += 1
        if sent is not None and sent != "None":
            sent_buckets[sent] += 1

    def _wr(items: list) -> tuple[float, int]:
        if not items:
            return 0.0, 0
        wins = sum(1 for x in items if x[2] == "success")
        return round(wins * 100 / len(items), 1), len(items)

    pol_items = list(pure.values())
    clean_items = [v for k, v in all_best.items() if k not in pure]
    all_items = list(all_best.values())
    pol_wr, pol_n = _wr(pol_items)
    clean_wr, clean_n = _wr(clean_items)
    full_wr, full_n = _wr(all_items)
    rets = [float(x[3] or 0) for x in pol_items]
    avg_ret = round(sum(rets) / len(rets), 2) if rets else 0.0
    return {
        "banned_bases": sorted(banned_bases),
        "polluted_n": pol_n,
        "polluted_wr": pol_wr,
        "polluted_avg": avg_ret,
        "clean_n": clean_n,
        "clean_wr": clean_wr,
        "full_n": full_n,
        "full_wr": full_wr,
        "delta_pp": round(clean_wr - full_wr, 1) if clean_n and full_n else 0.0,
        "day_buckets": dict(sorted(day_buckets.items())),
        "sent_buckets": dict(sorted(sent_buckets.items())),
        "independent_days": len({k[1] for k in pure}),
    }


def _print_soft_regime_pollution(db) -> None:
    """D 项：已 ban regime 的 soft floor 历史污染诊断（接 DB）。"""
    rows = db.execute(text("""
        SELECT r.code, r.trade_date, o.outcome_label, o.executed_return,
               JSON_EXTRACT(r.feature_snapshot_json,
                            '$.score_line_meta.dynamic_soft_floor_applied') AS soft,
               JSON_UNQUOTE(JSON_EXTRACT(r.feature_snapshot_json,
                            '$.score_line_meta.market_base')) AS mbase,
               JSON_UNQUOTE(JSON_EXTRACT(r.feature_snapshot_json,
                            '$.score_line_meta.market_sentiment')) AS sent
        FROM recommendation_outcomes o
        JOIN recommendations r ON r.recommendation_id = o.recommendation_id
        JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
        WHERE o.outcome_label IN ('success', 'failed')
          AND r.recommendation_id LIKE 'rec_%'
    """)).fetchall()
    result = _soft_regime_pollution(list(rows))
    if result is None:
        return
    print(
        f'  ⚠️ 护栏: soft@{result["banned_bases"]} 历史污染独立票 '
        f'{result["polluted_n"]} 笔 WR={result["polluted_wr"]}% avg={result["polluted_avg"]}% '
        f'(独立日={result["independent_days"]}) '
        f'| 剔除后 WR {result["full_wr"]}%→{result["clean_wr"]}% '
        f'(Δ+{result["delta_pp"]}pp, n={result["clean_n"]}) '
        f'| 日分布={result["day_buckets"]} sentiment={result["sent_buckets"]}'
    )
    print(
        f'     ——aggregator 已禁 {"/".join(result["banned_bases"])} soft（新 run 不再产出）；'
        f'历史票不重标；近10日 PL 偏低先查 soft 污染+单日 regime，勿加 entry 规则'
    )


def _pure_pollution_keys(
    rows_enriched: list,
    *,
    score_floor: float = FORMAL_SCORE_LINE_FLOOR,
    banned_soft_bases: frozenset[str] | set[str] = frozenset({"震荡"}),
) -> dict:
    """从 enriched formal 行提取 pure 污染 (code, trade_date) 集合。

    输入 rows_enriched: [(code, trade_date, label, ret, score_line, soft_applied, market_base), ...]
    pure_low = 仅 sl<floor 产出且无 hard 孪生
    pure_soft = 仅 soft@banned_base 产出且无 hard 孪生
    union = 并集（两污染源正交时 = 和）
    纯函数，便于单测。
    """
    def _truthy(v) -> bool:
        return v is not None and str(v).lower() in ("1", "true", "yes")

    hard_sl: set[tuple] = set()
    low_sl: set[tuple] = set()
    hard_soft: set[tuple] = set()
    soft_ban: set[tuple] = set()
    for r in rows_enriched:
        code, td = r[0], str(r[1])
        key = (code, td)
        sl = float(r[4] or 0)
        soft, base = r[5], r[6]
        if sl >= score_floor:
            hard_sl.add(key)
        else:
            low_sl.add(key)
        if not _truthy(soft):
            hard_soft.add(key)
        elif str(base or "") in banned_soft_bases:
            soft_ban.add(key)
    pure_low = low_sl - hard_sl
    pure_soft = soft_ban - hard_soft
    return {
        "pure_low": pure_low,
        "pure_soft": pure_soft,
        "union": pure_low | pure_soft,
    }


def _clean_d_counterfactual(
    dedup_rows: list,
    pollution_keys: set[tuple],
    *,
    last10_dates: set | None = None,
    since_date: str | None = None,
) -> dict | None:
    """去 pure 污染后的 D 项反事实（不改主口径，只报告）。

    dedup_rows: _fetch_dedup_live_formal 口径 [(code, trade_date, label, ret), ...]
    pollution_keys: pure 污染 (code, trade_date)
    since_date: 可选前瞻纪元，额外报前瞻窗口 raw vs clean。
    返回 full/last10[/fwd] 的 raw vs clean 净成本指标 + 关键结论。
    """
    if not dedup_rows:
        return None
    clean_rows = [
        r for r in dedup_rows
        if (r[0], str(r[1])) not in pollution_keys
    ]
    if last10_dates is None:
        dates = sorted({str(r[1]) for r in dedup_rows})
        last10_dates = set(dates[-10:]) if dates else set()
    full_raw = _compute_d_cost(dedup_rows)
    full_clean = _compute_d_cost(clean_rows)
    l10_raw = _compute_d_cost(dedup_rows, trade_dates=last10_dates)
    l10_clean = _compute_d_cost(clean_rows, trade_dates=last10_dates)
    if full_raw is None:
        return None
    out = {
        "pollution_n": len(pollution_keys),
        "full_raw": full_raw,
        "full_clean": full_clean,
        "last10_raw": l10_raw,
        "last10_clean": l10_clean,
        "wr_delta_full": (
            round(full_clean["net_wr"] - full_raw["net_wr"], 1)
            if full_clean else None
        ),
        "pl_delta_full": (
            round(full_clean["net_pl"] - full_raw["net_pl"], 2)
            if full_clean else None
        ),
        "wr_delta_last10": (
            round(l10_clean["net_wr"] - l10_raw["net_wr"], 1)
            if l10_raw and l10_clean else None
        ),
        "pl_delta_last10": (
            round(l10_clean["net_pl"] - l10_raw["net_pl"], 2)
            if l10_raw and l10_clean else None
        ),
        "fwd_raw": None,
        "fwd_clean": None,
        "wr_delta_fwd": None,
        "pl_delta_fwd": None,
        "fwd_pollution_n": 0,
        "fwd_clean_n": 0,
    }
    if since_date:
        fwd_raw = _compute_d_cost(dedup_rows, since_date=since_date)
        fwd_clean = _compute_d_cost(clean_rows, since_date=since_date)
        out["fwd_raw"] = fwd_raw
        out["fwd_clean"] = fwd_clean
        # 前瞻窗口内 pure 污染票数（独立 code+date）
        fwd_keys = {
            (r[0], str(r[1])) for r in dedup_rows if str(r[1]) >= since_date
        }
        out["fwd_pollution_n"] = len(fwd_keys & pollution_keys)
        out["fwd_clean_n"] = len(fwd_keys - pollution_keys)
        if fwd_raw and fwd_clean:
            out["wr_delta_fwd"] = round(fwd_clean["net_wr"] - fwd_raw["net_wr"], 1)
            out["pl_delta_fwd"] = round(fwd_clean["net_pl"] - fwd_raw["net_pl"], 2)
    return out


def _print_clean_d_counterfactual(db) -> None:
    """D 项：低线+soft@震荡 合并去污染反事实（接 DB）。

    背景（2026-07-21 T16）：两道污染护栏各自报 WR 提升，但近10日净 PL 1.65
    是否被污染解释不清楚 → 误把 PL 压缩当 entry 可解。本函数合并 pure 污染源，
    对全量/近10日/前瞻同时报去污染后 WR 与净 PL。

    背景（2026-07-21 T17）：稳定前瞻纪元后 07-16 单日成为窗口全部样本且 26/28
    为 pure 污染——raw 前瞻 WR 39% 会被误读为 OOS 退化。前瞻去污染 + 污染占比
    显式化：污染主导 → 非 OOS 退化；clean 样本过少 → 仍不足 OOS。
    """
    raw = db.execute(text("""
        SELECT r.code, r.trade_date, o.outcome_label, o.executed_return, u.score_line,
               JSON_EXTRACT(r.feature_snapshot_json,
                            '$.score_line_meta.dynamic_soft_floor_applied') AS soft,
               JSON_UNQUOTE(JSON_EXTRACT(r.feature_snapshot_json,
                            '$.score_line_meta.market_base')) AS mbase
        FROM recommendation_outcomes o
        JOIN recommendations r ON r.recommendation_id = o.recommendation_id
        JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
        WHERE o.outcome_label IN ('success', 'failed')
          AND r.recommendation_id LIKE 'rec_%'
    """)).fetchall()
    keys = _pure_pollution_keys(list(raw))
    if not keys["union"]:
        return
    dedup = _fetch_dedup_live_formal(db)
    dates = sorted({str(r[1]) for r in dedup})
    last10 = set(dates[-10:]) if dates else set()
    ep = FORWARD_EPOCH  # 模块级，main 入口已 resolve
    cf = _clean_d_counterfactual(
        dedup, keys["union"], last10_dates=last10, since_date=ep,
    )
    if cf is None or cf["full_clean"] is None:
        return
    fr, fc = cf["full_raw"], cf["full_clean"]
    print(
        f'  ℹ️ 去污染反事实（pure 低线 {len(keys["pure_low"])} + soft@震荡 {len(keys["pure_soft"])}'
        f' = {cf["pollution_n"]} 独立票，不改主口径）:'
    )
    print(
        f'     全量 净WR {fr["net_wr"]}%→{fc["net_wr"]}% (Δ{cf["wr_delta_full"]:+}pp)'
        f' | 净PL {fr["net_pl"]}→{fc["net_pl"]} (Δ{cf["pl_delta_full"]:+})'
        f' | 净均 {fr["net_avg"]}%→{fc["net_avg"]}% | n {fr["n"]}→{fc["n"]}'
    )
    lr, lc = cf["last10_raw"], cf["last10_clean"]
    if lr and lc and cf["wr_delta_last10"] is not None:
        print(
            f'     近10日 净WR {lr["net_wr"]}%→{lc["net_wr"]}% (Δ{cf["wr_delta_last10"]:+}pp)'
            f' | 净PL {lr["net_pl"]}→{lc["net_pl"]} (Δ{cf["pl_delta_last10"]:+})'
            f' | 净均 {lr["net_avg"]}%→{lc["net_avg"]}% | n {lr["n"]}→{lc["n"]}'
        )
        if abs(cf["pl_delta_last10"] or 0) < 0.05 and (cf["wr_delta_last10"] or 0) >= 3:
            print(
                f'     ——近10日去污染后 WR 回升但净 PL 几乎不变（{lr["net_pl"]}→{lc["net_pl"]}）：'
                f'PL 压缩主因不在低线/soft 污染，勿加 entry 规则；'
                f'查出场结构/单日 regime（trailing 过早锁利、震荡日）'
            )
        elif (cf["pl_delta_last10"] or 0) >= 0.1:
            print(
                f'     ——近10日去污染后净 PL 回升：历史污染是主拖累之一，'
                f'契约层+soft ban 已拦截新污染，等前瞻 formal 结算确认'
            )
    fwr, fwc = cf["fwd_raw"], cf["fwd_clean"]
    if ep and fwr is not None:
        poll_n, clean_n = cf["fwd_pollution_n"], cf["fwd_clean_n"]
        total_fwd = poll_n + clean_n
        share = round(poll_n * 100 / total_fwd, 0) if total_fwd else 0
        # 前瞻窗内 pure_low / pure_soft 拆分（污染源可追责，勿只报总数）
        fwd_keys = {(r[0], str(r[1])) for r in dedup if str(r[1]) >= ep}
        n_low, n_soft = _forward_pollution_split(
            fwd_keys, keys["pure_low"], keys["pure_soft"],
        )
        split_note = f"低线{n_low}+soft@震荡{n_soft}"
        if fwc is not None and clean_n > 0:
            print(
                f'     前瞻≥{ep} 净WR {fwr["net_wr"]}%→{fwc["net_wr"]}%'
                f' | 净PL {fwr["net_pl"]}→{fwc["net_pl"]}'
                f' | n {fwr["n"]}→{fwc["n"]}'
                f' （污染 {poll_n}/{total_fwd}={share:.0f}%={split_note}）'
            )
        else:
            print(
                f'     前瞻≥{ep} raw n={fwr["n"]} 净WR={fwr["net_wr"]}% 净PL={fwr["net_pl"]}'
                f' | pure 污染 {poll_n}/{total_fwd}={share:.0f}%（{split_note}），clean 仅 {clean_n} 笔'
            )
        # 污染主导（≥70%）或 clean 过少（<MIN_OOS_SAMPLE）→ 非 OOS 退化
        if total_fwd > 0 and (share >= 70 or clean_n < MIN_OOS_SAMPLE):
            print(
                f'     ——前瞻窗口被 pure 污染主导（{poll_n}/{total_fwd}={split_note}）或 clean 样本'
                f' <{MIN_OOS_SAMPLE}：raw 低胜率是单日/受污染 regime（如 07-16 soft+低线），'
                f'非 D 项 OOS 退化；Contract 已拦截新污染，待多交易日 clean formal 结算后再做 OOS'
            )


def _forward_pollution_split(
    fwd_keys: set[tuple],
    pure_low: set[tuple],
    pure_soft: set[tuple],
) -> tuple[int, int]:
    """纯函数：前瞻窗内 pure_low / pure_soft 票数（可重叠，各自计数）。

    背景：仅报污染总数会掩盖「主要是低线还是 soft」——07-16 实证低线15+soft11。
    返回 (n_low, n_soft)。
    """
    return len(pure_low & fwd_keys), len(pure_soft & fwd_keys)


def _single_day_pl_drag(rows: list, trade_dates: set) -> dict | None:
    """纯函数：诊断近 N 日窗口内 PF 是否被单一交易日拖累（单日 regime 噪声 vs 真退化）。

    背景（第191轮 T3 实证）：D 项近10日净盈亏比低于基线时，需先区分「单日情绪异常日
    主导」vs「多日普遍低 PF」。前者（如单一冰点被误判活跃日，对应 canonical L-004 /
    no_follow_through 子簇护栏）个股 entry 侧不可解、禁止加规则；后者才需正常排查。
    若不显式诊断，运营者看到 PF<基线 会误判真退化、循环加 entry 规则过拟合噪声。

    判定：剔除「窗口内总亏损最大的单日」后 PF 回升 >= PF_RECOVER_MIN，且该日亏损
    占窗口总亏损 >= LOSS_SHARE_MIN → 返回单日拖累诊断；否则 None（PF 下滑是普遍的，
    可能是真退化或多日连续低 PF，需正常排查，不豁免）。

    不碰 DB，便于单测锁定。返回 {worst_day, day_loss, day_loss_share, pf_with, pf_without, recover}。
    """
    PF_RECOVER_MIN = 0.15   # 剔除单日后 PF 回升 >=0.15 才算「单日显著拖累」
    LOSS_SHARE_MIN = 0.40   # 该日亏损占窗口总亏损 >=40% 才认定是单日主导
    win_rows = [r for r in rows if str(r[1]) in trade_dates]
    if not win_rows:
        return None
    # 按日聚合净收益（扣成本口径，与 _compute_d_cost 一致）
    day_net: dict[str, list[float]] = {}
    for r in win_rows:
        if r[3] is None:
            continue
        day_net.setdefault(str(r[1]), []).append(float(r[3]) - ADDITIONAL_COST_PCT)
    if not day_net:
        return None

    def _pf(nets: list[float]) -> float:
        profit = sum(x for x in nets if x > 0)
        loss = abs(sum(x for x in nets if x < 0))
        return round(profit / loss, 2) if loss > 0 else 999.0

    day_loss = {d: abs(sum(x for x in nets if x < 0)) for d, nets in day_net.items()}
    total_loss = sum(day_loss.values())
    if total_loss <= 0:
        return None
    worst_day = max(day_loss, key=lambda d: day_loss[d])
    worst_loss = day_loss[worst_day]
    loss_share = worst_loss / total_loss

    all_nets = [x for nets in day_net.values() for x in nets]
    pf_with = _pf(all_nets)
    pf_without = _pf([x for d, nets in day_net.items() if d != worst_day for x in nets])
    recover = round(pf_without - pf_with, 2)

    if loss_share >= LOSS_SHARE_MIN and recover >= PF_RECOVER_MIN:
        return {
            "worst_day": worst_day,
            "day_loss": round(worst_loss, 2),
            "day_loss_share": round(loss_share * 100, 1),
            "pf_with": pf_with,
            "pf_without": pf_without,
            "recover": recover,
        }
    return None


def _is_20cm_code(code: str) -> bool:
    """20cm 板块判定（创业板 300/301、科创板 688/689）。"""
    return str(code).startswith(("300", "301", "688", "689"))


def _compute_d_board_breakdown(rows: list) -> dict:
    """纯函数：按板块(20cm 创业板/科创板 vs 10cm 主板/中小板)拆分 D 项。

    返回 {board: {n, win_rate, max_loss, avg, net_pl, net_avg}}（无样本为 None）。
    net_pl/net_avg 复用 _compute_d_cost 的精确口径（total P/L=Σ赢/Σ|亏|，扣 0.07%/笔），
    使 D 项盈亏比退化可按板块分解——定位「赢家变小」是全局还是局部(regime 漂移)，
    避免把健康的 20cm 分段误判为退化源而过拟合 penalize。

    防过拟合护栏（数据驱动结论，第169轮 T3 实证）：
    若 20cm 是胜率/盈亏比最高分段，后续 self-improve 轮次**不得**对 20cm 加风险闸门/
    降权/缩小 universe——会砍掉系统最强分段、损害整体 D 项胜率。最大亏损在两类板块均
    为止损地板(~-5.7%)，并非「20cm 跳空驱动」，故板块不是 maxloss 的归因因子。
    """
    out: dict = {}
    for board in ("20cm", "10cm"):
        grp = [r for r in rows if _is_20cm_code(r[0]) == (board == "20cm")]
        n = len(grp)
        if n == 0:
            out[board] = None
            continue
        wins = sum(1 for r in grp if r[2] == "success")
        rets = [float(r[3]) for r in grp if r[3] is not None]
        net = [x - ADDITIONAL_COST_PCT for x in rets]
        gp = sum(x for x in rets if x > 0)
        gl = abs(sum(x for x in rets if x < 0))
        np_ = sum(x for x in net if x > 0)
        nl = abs(sum(x for x in net if x < 0))
        net_pl = round(np_ / nl, 2) if nl > 0 else 999.0
        out[board] = {
            "n": n,
            "win_rate": round(wins * 100 / n, 1),
            "max_loss": round(min(rets), 2) if rets else 0.0,
            "avg": round(sum(rets) / n, 2),
            "net_pl": net_pl,
            "net_avg": round(sum(net) / n, 2),
        }
    return out


_BOARD_LABEL = {"20cm": "20cm(创业板/科创板)", "10cm": "10cm(主板/中小板)"}


def _fmt_d_board(tag: str, bd: dict) -> None:
    if not bd:
        return
    for board in ("20cm", "10cm"):
        m = bd.get(board)
        if m is None:
            print(f'  {tag}[{_BOARD_LABEL[board]}]: 样本不足')
            continue
        print(f'  {tag}[{_BOARD_LABEL[board]}]: 胜率 {m["win_rate"]}% (n={m["n"]}) '
              f'| 最大亏损 {m["max_loss"]}% | 平均收益 {m["avg"]}% '
              f'| 净盈亏比 {m["net_pl"]} | 净均收益 {m["net_avg"]}%')
    # 防过拟合护栏：D 项盈亏比退化若集中在 10cm、20cm 仍健康，
    # 后续轮次禁止对 20cm 加闸门/降权（会误伤强分段，把 regime 漂移当全局退化刷数字）。
    c20, c10 = bd.get("20cm"), bd.get("10cm")
    if (c20 and c10 and c20["net_pl"] >= 2.0 and c10["net_pl"] < 1.5
            and c20["net_pl"] > c10["net_pl"] * 1.2):
        print(f'  ⚠️ 护栏: 净盈亏比退化集中在 10cm({c10["net_pl"]})，20cm 健康({c20["net_pl"]})'
              f'→ 禁止对 20cm 加风险闸门/降权/缩小 universe（会误伤强分段，过拟合）')


def _rsi_pollution_split(rows: list) -> tuple[float, float, int, int] | None:
    """纯函数：按 RSI 污染（rsi_6=0 & rsi_12=50）拆分去重样本，返回
    (clean_wr, polluted_wr, clean_n, polluted_n)。无 clean 或无 polluted 返回 None。
    rows 元素: (code, trade_date, label, rsi6, rsi12)。便于单测锁定分类+胜率计算。
    """
    if not rows:
        return None
    clean = [r for r in rows if not (float(r[3] or 0) == 0.0 and float(r[4] or 0) == 50.0)]
    polluted = [r for r in rows if float(r[3] or 0) == 0.0 and float(r[4] or 0) == 50.0]
    if not clean or not polluted:
        return None
    clean_wr = round(sum(1 for r in clean if r[2] == 'success') * 100 / len(clean), 1)
    polluted_wr = round(sum(1 for r in polluted if r[2] == 'success') * 100 / len(polluted), 1)
    return (clean_wr, polluted_wr, len(clean), len(polluted))


def _d_rsi_pollution_impact(db) -> tuple[float, float, int, int] | None:
    """D 项 RSI 数据污染影响（按 code+trade_date 去重，与 _fetch_dedup_live_formal 同口径）。

    RSI 污染（rsi_6=0 & rsi_12=50）是历史 stk_factor 缺失被 _f(None,0.0) 写入的产物，
    feature_builder 已加守卫（新数据不污染）。这些样本选股时用了错的 RSI，不反映策略
    真实能力，但不剔除主口径（避免系统性刷数字）。返回 (clean_wr, polluted_wr,
    clean_n, polluted_n) 供 check_d_item 打印影响差——胜率下滑时区分「策略退化」
    vs「数据污染扭曲」，防止误判循环加规则（第164轮过拟合护栏）。
    """
    rows = db.execute(text("""
        SELECT r.code, r.trade_date,
               MAX(o.outcome_label) AS label,
               MAX(JSON_EXTRACT(r.feature_snapshot_json, '$.rsi_6')) AS rsi6,
               MAX(JSON_EXTRACT(r.feature_snapshot_json, '$.rsi_12')) AS rsi12
        FROM recommendation_outcomes o
        JOIN recommendations r ON r.recommendation_id = o.recommendation_id
        JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
        WHERE o.outcome_label IN ('success', 'failed')
          AND r.recommendation_id LIKE 'rec_%'
        GROUP BY r.code, r.trade_date
    """)).fetchall()
    return _rsi_pollution_split(rows)


def _forward_verification_flag(full_wr: float | None, fwd_result: tuple | None,
                                baseline_wr: float) -> str | None:
    """D 项前瞻验证护栏（纯函数，便于单测锁定）。

    返回非空警示字符串当且仅当：全量胜率高于基线，**但**前瞻窗口（FORWARD_EPOCH 之后、
    修复后新 run 结算的样本）为空(None)——此时全量胜率可能含修复前历史污染，
    未经样本外验证，运营者不可据此 claim D 项改进（违反「D 项必须前瞻样本验证、不为刷数字而刷」护栏）。

    返回 None 的两种情况：
      - 前瞻窗口已有样本（fwd_result 非 None）→ 已可样本外验证，无需警示；
      - 全量胜率未高于基线 → 没有「虚高改进」可误读。
    """
    if full_wr is None:
        return None
    if fwd_result is not None:
        return None
    if full_wr > baseline_wr:
        ep_label = FORWARD_EPOCH or "规则上线后"
        return (f'⚠️ 护栏: 前瞻窗口(≥{ep_label})样本不足，全量胜率 {full_wr}% 高于基线 '
                f'{baseline_wr}% 但未经样本外验证——勿据此 claim D 项改进；'
                f'修复后新 run 结算后下轮复核')
    return None


def _check_market_regime_calibration() -> str | None:
    """T5 一致性护栏（第185轮闭环 round-185）：market_regime_score 必须保持「逆势立场」。

    函数返回值越高 → 自适应 score_line 门槛越宽松（放行更多票）。强牛(up_ratio>=0.65)
    市场观测胜率虽高(~96.4%)但含选择偏差（严格门槛只放行最优选手），故函数刻意返低分(严格)。

    ❌ 若有人为"修正校准"而翻转（强牛返高分、弱市返低分），会放行更差票、D 项反而恶化
    （过拟合）。本护栏纯函数比对函数输出梯度，不碰 DB，便于单测锁定。

    返回 None = 校准正常（强牛返分 < 弱市返分）；返回 str = 疑似被翻转、需人工核查。
    """
    weak = market_regime_score({"up_count": 10, "sample_count": 100})    # up_ratio=0.10 <0.35
    strong = market_regime_score({"up_count": 90, "sample_count": 100})  # up_ratio=0.90 >=0.65
    if not (strong < weak):
        return (f'⚠️ [T5] market_regime_score 校准疑似被翻转：强牛返分({strong:.0f})≥'
                f'弱市返分({weak:.0f})。强牛高胜率含选择偏差，翻转会放行更差票损害 D 项'
                f'——禁止翻转，保持逆势立场（见 feature_builder.market_regime_score docstring）')
    return None


def _forward_window_day_spread(rows: list, epoch: str) -> tuple[int, float, str | None]:
    """纯函数：前瞻窗口的交易日分布（便于单测锁定）。

    返回 (distinct_days, dominant_day_share, dominant_day)。
    窗口过窄（≤2 交易日 / 单日占比过高）→ 单日 regime 噪声主导，不足以做 OOS 验证，
    低胜率是单日受污染样本而非 D 项退化（禁止据此循环加规则，第164轮过拟合护栏）。
    rows 元素: (code, trade_date, label, executed_return)。
    """
    from collections import Counter
    fwd = [str(r[1]) for r in rows if str(r[1]) >= epoch]
    if not fwd:
        return 0, 0.0, None
    c = Counter(fwd)
    distinct = len(c)
    dom_day, dom_n = c.most_common(1)[0]
    return distinct, round(dom_n / len(fwd), 2), dom_day


def check_d_item(db) -> None:
    """D 项：核心指标（胜率 + 最大亏损），多窗口呈现以区分历史污染 vs 前瞻真退化。

    只统计真实 LIVE formal 推荐（recommendation_id 以 rec_ 开头）。
    回测（btrec_）与 experiment 补跑不纳入北极星 D 项——它们会虚高胜率、
    掩盖真实 formal 表现（回测污染曾使 D 项胜率从真实 59% 虚报到 68%）。
    """
    # 基线来自 self-improve state 的 canonical_production，过口径守卫（见
    # load_canonical_baseline）。口径不合格时保持 None —— 只报数、不算 Δ，且不得
    # 退回任何历史/宽口径基线顶替（L-002 重放前不得报差值；L-094 跨口径即污染）。
    _cb = load_canonical_baseline()
    _cb_base = _cb["baseline"] if _cb["ok"] else None
    WIN_RATE_BASELINE: float | None = _cb_base["win_rate_pct"] if _cb_base else None
    MAX_LOSS_BASELINE: float | None = _cb_base["max_loss_pct"] if _cb_base else None
    # 基线 PF 与 _compute_d_cost 同为 executed_return 毛口径（成本由口径统一声明），
    # 故按 gross 比较，避免拿毛 PF 去减净 PF 造出假 Δ。
    PL_BASELINE_CANONICAL: float | None = _cb_base["profit_factor"] if _cb_base else None
    if not _cb["ok"]:
        print(f'  ⛔ D 项基线不可用（{_cb["reason"]}）——只报数、不算 Δ')

    # 待结算管道：解释前瞻 n 的变化（增长=结算推进；停滞=结算滞后或真饥饿）
    _print_pending_pipeline(db)

    # 胜率按 (code, trade_date) 去重：同一交易日同一只股票常被多个 formal run 重复推荐
    # （2026-07-08 单日 14 个 run，松发股份被推荐 7 次全部 -5.69% 止损）。去重后反映
    # 真实独立股票胜率，避免把失败股放大 N 倍扭曲胜率。
    rows = _fetch_dedup_live_formal(db)
    full_res = _compute_d_window(rows)
    _fmt_d('D 项(全量)', full_res, WIN_RATE_BASELINE, MAX_LOSS_BASELINE)
    _fmt_d_cost('D 项(全量)', _compute_d_cost(rows), WIN_RATE_BASELINE, PL_RATIO_BASELINE)
    # maxloss 单日归因：全量最差笔常被历史单日（跨 run 板块去重修复前的板块集中跳空）
    # 拖累，报「恶化」会误读为当前策略退化。标注最差笔所在日 + 该日失败数，让用户区分
    # 历史遗留 vs 当前退化（07-16 跨 run 去重修复后的样本才反映当前策略真实 maxloss）。
    _ml_attr = _maxloss_day_attribution(rows)
    if _ml_attr is not None and full_res is not None and _ml_attr["worst_ret"] <= full_res[2] + 0.01:
        print(f'     ——全量 maxloss {_ml_attr["worst_ret"]}% 来自 {_ml_attr["worst_day"]} '
              f'单日（该日 {_ml_attr["day_n"]} 笔 failed）。若该日早于跨 run 板块去重修复'
              f'（2026-07-16）则为历史遗留，当前策略 maxloss 见近10日/前瞻口径，勿据此判退化')

    # 近 10 交易日窗口：看近期趋势（自然老化修复前历史污染）。
    dates = sorted({str(r[1]) for r in rows})
    last10 = set(dates[-10:]) if dates else set()
    _fmt_d('D 项(近10交易日)', _compute_d_window(rows, trade_dates=last10),
           WIN_RATE_BASELINE, MAX_LOSS_BASELINE)
    _fmt_d_cost('D 项(近10交易日)', _compute_d_cost(rows, trade_dates=last10),
                WIN_RATE_BASELINE, PL_RATIO_BASELINE)
    # 单日 PF 拖累护栏：近10日 PF 低于基线时，诊断是否被单一交易日（情绪异常日）主导。
    # 是 → 明确「单日 regime 驱动，非策略退化」，禁止据此循环加 entry 规则（canonical L-004）。
    _drag = _single_day_pl_drag(rows, last10)
    if _drag is not None:
        print(f'  ⚠️ 护栏: 近10日盈亏比被单日 {_drag["worst_day"]} 拖累——该日亏损占窗口 '
              f'{_drag["day_loss_share"]}%，剔除后 PF {_drag["pf_with"]}→{_drag["pf_without"]} '
              f'(回升{_drag["recover"]})。单日 regime 噪声非策略退化，禁止据此加 entry 规则')

    # 前瞻窗口（稳定纪元后）：FORWARD_EPOCH 之后的 run 才反映去重/弱市否决的真实胜率。
    # 若前瞻窗口胜率显著高于全量，说明全量下滑是历史污染而非真退化——
    # 切勿据此循环加规则（禁止过拟合，第164轮 T3 失败归因结论）。
    #
    # 稳定纪元护栏：FORWARD_EPOCH 现取稳定基线（07-14，重大 overhaul 后；见 _resolve_forward_epoch），
    # 仅当某次规则变更后已累积 ≥MIN_OOS_SAMPLE 笔结算样本才切纯动态窗口。旧逻辑用纯动态 git
    # epoch 会随每轮规则提交重置→窗口永远空→无法 OOS 验证；且 epoch=None 时 E 项前瞻列因
    # `trade_date >= NULL` 恒 0 而误报"前瞻0笔"。现 epoch 永非 None，窗口可累积、OOS 可验证。
    if FORWARD_EPOCH is None:
        fwd_res = None
        fwd_cost = None
        print(f'  D 项(前瞻): 样本不足（最近规则上线后尚无 formal run 结算，待新交易日）')
    else:
        fwd_res = _compute_d_window(rows, since_date=FORWARD_EPOCH)
        fwd_cost = _compute_d_cost(rows, since_date=FORWARD_EPOCH)
        _fmt_d(f'D 项(前瞻≥{FORWARD_EPOCH})', fwd_res, WIN_RATE_BASELINE, MAX_LOSS_BASELINE)
        _fmt_d_cost(f'D 项(前瞻≥{FORWARD_EPOCH})', fwd_cost,
                    WIN_RATE_BASELINE, PL_BASELINE_CANONICAL, baseline_pl_kind='gross')
        # 窗口过窄护栏：近期多个交易日为保护性 0 推荐，已结算 formal 样本常集中于单一
        # 受污染 regime 日（如 07-16：soft@震荡11笔+低线14笔+单日regime风险6笔，均已
        # Contract 拦截）。此低胜率为单日噪声，非 D 项退化，禁止据此循环加 entry 规则。
        _fwd_days, _fwd_dom_share, _fwd_dom = _forward_window_day_spread(rows, FORWARD_EPOCH)
        if _fwd_days <= 2:
            _dom_note = f"（主导日 {_fwd_dom} 占 {_fwd_dom_share*100:.0f}%）" if _fwd_days == 1 else ""
            print(f'  ⚠️ 护栏: 前瞻窗口仅 {_fwd_days} 个交易日{_dom_note}——过窄，'
                  f'不足以做样本外(OOS)验证。该低胜率为单日/受污染 regime 样本'
                  f'（07-16 含 soft@震荡+低线+单日regime风险，均已 Contract 拦截），'
                  f'非 D 项退化；待更多交易日结算后复核，勿据此循环加规则。')

        # clean≥72 前瞻样本积累进度（D 项 OOS 前置）：报告距 MIN_OOS_SAMPLE(10) 还差几笔
        try:
            fwd_clean_n = int(db.execute(text("""
                SELECT COUNT(*) FROM recommendations rec
                JOIN recommendation_runs rr ON rec.run_id = rr.run_id
                JOIN recommendation_outcomes ro ON rec.recommendation_id = ro.recommendation_id
                WHERE rr.run_mode = 'formal' AND rr.evaluation_scope = 'live_forward'
                  AND rr.status = 'completed' AND rr.data_as_of IS NOT NULL
                  AND rr.data_as_of <= rec.trade_date AND rr.source_snapshot_id IS NOT NULL
                  AND DATE(DATE_ADD(rec.recommended_at, INTERVAL 8 HOUR)) = rec.trade_date
                  AND rec.recommendation_id LIKE 'rec_%'
                  AND rec.trade_date >= :epoch AND rec.final_score >= 72.0
                  AND ro.outcome_label IN ('success', 'failed')
            """), {"epoch": FORWARD_EPOCH}).scalar() or 0)
            if fwd_clean_n < MIN_OOS_SAMPLE:
                print(f'  ℹ️ 前瞻 clean≥72 已结算 {fwd_clean_n}/{MIN_OOS_SAMPLE} 笔'
                      f'（距 OOS 验证还差 {MIN_OOS_SAMPLE - fwd_clean_n} 笔，每天盘后结算）')
        except Exception:
            pass

    # 前瞻验证护栏：全量高于基线但前瞻窗口空 → 不可 claim 改进（见 _forward_verification_flag）
    flag = (
        _forward_verification_flag(full_res[0] if full_res else None, fwd_res, WIN_RATE_BASELINE)
        if WIN_RATE_BASELINE is not None
        else None
    )
    if flag:
        print(f'  {flag}')

    # 板块拆分护栏（第169轮 T3 实证）：验证「最大亏损由 20cm 跳空驱动」假设。
    # 实证结论：20cm 是胜率最高分段（非风险源），maxloss 在两类板块均为止损地板(~-5.7%)。
    # 故后续轮次不得对 20cm 加风险闸门/降权——会砍掉最强分段、损害整体 D 项胜率。
    bd = _compute_d_board_breakdown(rows)
    _fmt_d_board('D 项(板块拆分)', bd)
    _20 = bd.get("20cm") or {}
    _10 = bd.get("10cm") or {}
    if _20 and _10 and _20.get("win_rate", 0) > _10.get("win_rate", 0):
        print(f'  ⚠️ 护栏: 20cm 胜率({_20.get("win_rate")}%)高于10cm({_10.get("win_rate")}%)'
              f'— 后续轮次禁止对 20cm 加风险闸门/降权（会损害 D 项）')

    # T5 一致性护栏：market_regime_score 必须保持逆势立场（强牛返分<弱市返分）。
    # 若被"修正校准"翻转会放行更差票、D 项恶化（过拟合，canonical L-003 已锁）。
    _calib = _check_market_regime_calibration()
    if _calib:
        print(f'  {_calib}')

    # 数据质量影响诊断：RSI 污染样本是历史 stk_factor 缺失产物（feature_builder 已加守卫），
    # 不剔除主口径，但报告干净 vs 污染胜率差——胜率下滑时区分「策略退化」vs「数据污染扭曲」。
    rsi_impact = _d_rsi_pollution_impact(db)
    if rsi_impact:
        clean_wr, pol_wr, clean_n, pol_n = rsi_impact
        delta = round(clean_wr - pol_wr, 1)
        if delta > 3:
            print(f'  ℹ️ 数据质量影响：RSI 污染样本（rsi_6=0&rsi_12=50，历史 stk_factor 缺失）'
                  f'WR {pol_wr}% (n={pol_n}) vs 干净样本 WR {clean_wr}% (n={clean_n})，差 {delta}pp')
            print(f'     ——污染样本不剔除（避免刷数字），但胜率下滑时先排查是否数据污染扭曲'
                  f'而非策略退化（feature_builder 已加守卫，新数据不污染）')

    # 低 score_line formal 污染护栏 + clean≥floor 净成本口径
    # （污染 WR 差不够：clean 近10日 PL 仍可低于基线，需并列暴露）
    _print_low_score_line_pollution(db, last10=last10)
    # soft@震荡 历史污染护栏（aggregator 已禁，历史票仍拖近10日 PL）
    _print_soft_regime_pollution(db)
    # 契约层地板生产态不变量断言（T5/Contract 一致性：地板强制仍 intact）
    _print_floor_enforcement(db)
    # 两道污染合并去污染反事实：近10日 WR vs PL 是否同向回升（防误判 PL=污染）
    _print_clean_d_counterfactual(db)
    # phase 信息量诊断（T5）：regime/sentiment 对 outcome 是否有统计显著信息量
    # —— 独立脚本 diagnose_phase_information 每轮 D 项复用，避免「只跑一次就遗忘」
    _print_phase_information(db)

    # 单日集中度诊断（独立股票口径）：防止单日异常高量扭曲 D 项判断。
    # 已改用独立股票数（同股同日多 run 只算 1 只），避免"单日 N 笔"假警报——
    # 2026-07-08 笔口径 126 笔占 71%，独立股票口径仅 36 只占 21%，不再是扭曲信号。
    total_n = db.execute(text("""
        SELECT COUNT(DISTINCT CONCAT(r.code,'_',r.trade_date))
        FROM recommendation_outcomes o
        JOIN recommendations r ON r.recommendation_id = o.recommendation_id
        JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
        WHERE o.outcome_label IN ('success','failed') AND r.recommendation_id LIKE 'rec_%'
    """)).fetchone()[0]
    top_day = db.execute(text("""
        SELECT r.trade_date AS d, COUNT(DISTINCT r.code) AS n
        FROM recommendation_outcomes o
        JOIN recommendations r ON r.recommendation_id = o.recommendation_id
        JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
        WHERE o.outcome_label IN ('success','failed') AND r.recommendation_id LIKE 'rec_%'
        GROUP BY d ORDER BY n DESC LIMIT 1
    """)).fetchone()
    if total_n and top_day:
        share = top_day[1] * 100 / total_n
        flag = (f'⚠️ 单日 {top_day[0]} 独立股票 {share:.0f}%（D 项可能被单日集中扭曲，'
                f'勿据此循环加规则）') if share >= 40 else '单日集中度正常'
        print(f'D 项单日集中度：最大单日 {top_day[0]} {top_day[1]} 只独立股票（{share:.0f}%）— {flag}')

    # 出场分布诊断（T3.5 业务模块护栏）：clean≥72 的 exit_reason 分布 + max vs exec 未吃高点。
    # 防 trailing stop「过早锁利」误判——2026-07-22 实证 trailing_stop_hit 未吃高点仅 +0.90%
    # （max 3.42% vs exec 2.52%，高点就在触发价附近），并非过早锁利，勿调 callback 参数过拟合。
    _check_exit_reason_breakdown(db)

    # 规则覆盖前瞻校验：区分"历史污染"vs"真退化"。
    # 注意口径：本校验跑的是「全部 formal」（含 historical_reconstruction），因此基线
    # 必须用同口径的 legacy-wide WR，不能借 canonical 的 strict WR 去比 —— 那会跨
    # evidence_class 汇总出假 Δ（L-094）。state 未登记同口径基线时只列残留毒区不算 Δ。
    _legacy_wr = ((_cb_base or {}).get("legacy_wide") or {}).get("win_rate_pct")
    if _legacy_wr is None:
        print('D 项规则覆盖：state 未登记「全部-formal」同口径基线'
              '（canonical strict 基线不可跨口径借用，L-094）——只列残留毒区、不算 Δ')
    check_d_rule_coverage(db, _legacy_wr)


def _exit_reason_breakdown_stats(items: list) -> dict[str, dict]:
    """纯函数：由 [(exit_reason, executed_return, max_return)] 列表算每 reason 的分布。

    返回 {reason: {n, avg_exec, avg_max, avg_min_unused(未吃高点)}}。未吃高点 = max - exec，
    衡量「触发出场后票还有多少没吃到」——trailing_stop 未吃高点小说明没过早锁利。
    供 _check_exit_reason_breakdown 单测，与 DB 解耦。
    """
    from collections import defaultdict
    buckets: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for reason, exec_ret, max_ret in items:
        if reason is None:
            continue
        buckets[reason].append((float(exec_ret or 0), float(max_ret or 0)))
    out: dict[str, dict] = {}
    for reason, vals in buckets.items():
        n = len(vals)
        if n == 0:
            continue
        avg_exec = sum(v[0] for v in vals) / n
        avg_max = sum(v[1] for v in vals) / n
        left_on_table = sum(v[1] - v[0] for v in vals) / n  # 未吃高点 = max - exec
        out[reason] = {
            "n": n,
            "avg_exec": round(avg_exec, 2),
            "avg_max": round(avg_max, 2),
            "left_on_table": round(left_on_table, 2),
        }
    return out


def _check_exit_reason_breakdown(db) -> None:
    """clean≥72 formal outcome 的 exit_reason 分布 + 未吃高点诊断。

    防 trailing stop「过早锁利」误判：未吃高点（max_return - executed_return）小 →
    trailing 触发时高点就在附近，非过早锁利。2026-07-22 实证 trailing_stop_hit 未吃高点
    仅 +0.90%，证伪上上轮基于虚构 max_return（算到 horizon 末）的过早锁利怀疑。
    """
    try:
        rows = db.execute(text("""
            SELECT ro.exit_reason, ro.executed_return, ro.max_return
            FROM recommendation_outcomes ro
            JOIN recommendations r ON r.recommendation_id = ro.recommendation_id
            JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
            WHERE ro.outcome_label IN ('success', 'failed')
              AND r.recommendation_id LIKE 'rec_%'
              AND r.final_score >= 72.0
              AND ro.exit_reason IS NOT NULL
        """)).fetchall()
    except Exception as exc:
        print(f'  ⚠️ 出场分布诊断查询失败: {exc}')
        return
    if not rows:
        return
    stats = _exit_reason_breakdown_stats([(r[0], r[1], r[2]) for r in rows])
    if not stats:
        return
    # 按 n 降序输出
    print('  出场分布（clean≥72 formal，未吃高点=max_return-executed_return）:')
    for reason, s in sorted(stats.items(), key=lambda x: -x[1]["n"]):
        print(f'    {reason}: n={s["n"]} exec={s["avg_exec"]:+.2f}% max={s["avg_max"]:+.2f}% 未吃高点={s["left_on_table"]:+.2f}%')
    trailing = stats.get("trailing_stop_hit")
    if trailing and trailing["n"] >= 5:
        if trailing["left_on_table"] <= 2.0:
            print(f'    ——trailing_stop 未吃高点 {trailing["left_on_table"]:+.2f}% ≤2%：触发时高点在附近，'
                  f'非过早锁利，勿调 callback 参数过拟合。')
        else:
            print(f'    ⚠️trailing_stop 未吃高点 {trailing["left_on_table"]:+.2f}% >2%：触发过早，'
                  f'可评估放宽 callback（须 P0 backtest 正式验证，勿直接改参数）。')


def _backtest_consistency_stats(trades: list) -> dict:
    """纯函数：由 [(strategy_id, outcome_label, net_return)] 算每策略 backtest 胜率/PL。

    供 check_backtest_consistency 单测，与 DB 解耦。返回 {strategy: {n, wr, avg, pl}}。
    """
    from collections import defaultdict
    buckets: dict[str, list[float]] = defaultdict(list)
    for strategy, label, net in trades:
        if strategy is None:
            continue
        # success=1, failed=0（按 outcome_label 计胜率）
        win = 1 if str(label).lower() == "success" else 0
        ret = float(net or 0)
        buckets[strategy].append((win, ret))
    out: dict[str, dict] = {}
    for strat, vals in buckets.items():
        n = len(vals)
        if n == 0:
            continue
        wins = sum(v[0] for v in vals)
        wr = wins / n * 100
        avg = sum(v[1] for v in vals) / n
        wsum = sum(v[1] for v in vals if v[1] > 0)
        lsum = sum(-v[1] for v in vals if v[1] <= 0)
        pl = wsum / lsum if lsum > 0 else 0.0
        out[strat] = {"n": n, "wr": round(wr, 1), "avg": round(avg, 2), "pl": round(pl, 2)}
    return out


def check_scheduler_health(db) -> list[str]:
    """盘后流水线调度健康（T12 可观测性）：报告 post_sync_formal_recommendation 的
    last_run_at/last_status，让用户知道流水线是否正常执行。返回告警行，供测试断言。

    根因（2026-07-23 调研）：07-22 推荐未结算（outcome=None），因为盘后流水线
    post_sync_formal_recommendation last_status=failed（07-21 10:20），07-22 17:35
    没跑。流水线含 outcome 结算步骤 → 不跑则前瞻样本无法积累（D 项阻塞）。
    """
    try:
        rows = db.execute(text("""
            SELECT task_id, task_type, cron_expression, enabled, last_run_at, last_status, last_error
            FROM scheduled_tasks WHERE enabled = 1 ORDER BY task_id
        """)).fetchall()
    except Exception as exc:
        print(f'  ⚠️ 调度健康诊断查询失败: {exc}')
        return []
    if not rows:
        return []
    print('  调度健康（enabled tasks）:')
    from datetime import datetime
    now = datetime.now()
    warnings: list[str] = []
    for r in rows:
        tid, ttype, cron, enabled, last_run, last_status, last_error = r
        # 盘后流水线 last_status=failed 或超过1交易日没跑 → 警告
        flag = ""
        if str(last_status) == "failed":
            flag = " ⚠️上次失败"
            warnings.append(f'{tid}: 上次失败')
        if last_run:
            try:
                last_dt = last_run if hasattr(last_run, 'date') else datetime.strptime(str(last_run), '%Y-%m-%d %H:%M:%S')
                days_ago = (now - last_dt).days
                if days_ago >= 2 and str(ttype) == "recommendation_run":
                    flag += f" ⚠️{days_ago}天未跑"
                    warnings.append(f'{tid}: {days_ago}天未跑')
            except Exception:
                pass
        err_str = f" err={str(last_error or '')[:60]}" if last_error else ""
        print(f'    {tid}: cron={cron} last={last_run} status={last_status}{flag}{err_str}')
    # 特别检查盘后流水线
    postclose = next((r for r in rows if str(r[0]) == "post_sync_formal_recommendation"), None)
    if postclose and str(postclose[5]) == "failed":
        print('    ——盘后流水线上次失败：outcome 结算 + formal 推荐未执行，前瞻样本无法积累（D 项阻塞）。')
        print('      查 app.log 排查失败原因；手动触发 label_pending_outcomes 结算 pending 推荐。')
        warnings.append('post_sync_formal_recommendation: 上次失败，outcome 结算 + formal 推荐未执行')
    return warnings


def check_registry_diagnostics(db) -> None:
    """报告当前策略注册链路的缺口；不修复、不改变推荐选择。

    preset 层已退役，注册权威改为 standalone_strategies：磁盘 manifest active
    → skill_registry.enabled → standalone_strategy_ids。三者不一致就是静默缺口。
    """
    from app.core.config import get_settings
    from app.engine.skill_loader import load_skills
    from app.services.standalone_strategies import (
        NON_PICKING_SKILL_IDS,
        RETIRED_STRATEGY_IDS,
        standalone_strategy_ids,
    )

    skills = load_skills(get_settings().skills_dir)
    by_id = {str(s.skill_id): s for s in skills}
    standalone = set(standalone_strategy_ids(skills))
    rows = db.execute(text('SELECT skill_id, enabled FROM skill_registry')).fetchall()
    enabled_db = {str(r[0]) for r in rows if r[1]}

    errors: list[str] = []
    info: list[str] = []
    for sid, skill in sorted(by_id.items()):
        active = str(getattr(skill, 'status', 'active') or 'active') == 'active'
        if not active:
            continue
        if sid in RETIRED_STRATEGY_IDS:
            info.append(f'{sid}: manifest active 但已在 RETIRED_STRATEGY_IDS，不参与出票')
            continue
        if sid in NON_PICKING_SKILL_IDS:
            info.append(f'{sid}: 纯风险提示技能，按设计不出票')
            continue
        if sid not in enabled_db:
            errors.append(f'{sid}: manifest active 但 skill_registry.enabled=0，每日独立运行不会选中')
            continue
        if getattr(skill, 'executable', True) is False:
            errors.append(f'{sid}: enabled 但 executable=False，规则门无法评估')
            continue
        if sid not in standalone:
            errors.append(f'{sid}: enabled 且可执行，却不在 standalone_strategy_ids')

    orphan = sorted(enabled_db - set(by_id))
    for sid in orphan:
        errors.append(f'{sid}: skill_registry.enabled=1 但 skills 目录未加载到该策略')

    print(f'  策略注册诊断：{"OK" if not errors else "BLOCKED"}，'
          f'errors={len(errors)} info={len(info)}，每日独立运行 {len(standalone)} 个')
    for msg in errors:
        print(f'    [error] {msg}')
    for msg in info:
        print(f'    [info] {msg}')


def check_backtest_consistency(db) -> None:
    """T2 回测一致性诊断：P0 backtest 胜率 vs LIVE formal，标注口径差异。

    防「backtest 低胜率误判策略差」：backtest 是单日 signal 回测（常含毒区日），
    与 LIVE formal 全市场多日口径不同。memory backtest-not-formal-evidence 警告：
    backtest 仅作因子方向参考，有效性以 LIVE formal 为准。
    本诊断报告 backtest_trades 胜率 + 标注口径，让用户知道差异是设计内非退化。
    """
    try:
        rows = db.execute(text("""
            SELECT v2.strategy_id, bt.outcome_label,
                   JSON_UNQUOTE(JSON_EXTRACT(bt.trade_json, '$.net_return_pct')) AS net
            FROM backtest_trades bt
            JOIN backtest_runs_v2 v2 ON bt.backtest_id = v2.backtest_id
            WHERE v2.status = 'completed'
        """)).fetchall()
    except Exception as exc:
        print(f'  ⚠️ backtest 一致性诊断查询失败: {exc}')
        return
    if not rows:
        return
    stats = _backtest_consistency_stats([(r[0], r[1], r[2]) for r in rows])
    if not stats:
        return
    print('  backtest 一致性（P0 RESEARCH vs LIVE formal，口径不同勿直接对比）:')
    for strat, s in sorted(stats.items(), key=lambda x: -x[1]["n"]):
        print(f'    {strat}: n={s["n"]} WR={s["wr"]:.1f}% avg={s["avg"]:+.2f}% PL={s["pl"]:.2f}')
    print('    ——backtest 是单日 signal 回测（常含毒区日），LIVE formal 是全市场多日 + '
          '规则覆盖 + LLM 审查；backtest 低胜率非策略退化，有效性以 LIVE formal 为准 '
          '（[[backtest-not-formal-evidence]]）。')


def check_d_rule_coverage(db, win_rate_baseline: float | None) -> None:
    """D 项规则覆盖前瞻校验：用当前 strategy.yaml 重跑所有 LIVE formal 失败样本，
    统计已被当前规则覆盖（会被 hard_veto / universe / prefilter 排除）的失败笔。

    目的：D 项胜率会被"规则加入前的历史失败样本"污染（规则晚于失败样本 commit），
    单看总胜率无法区分"历史污染"vs"真退化"，导致每轮误判持续恶化、循环加规则。
    本校验把失败样本拆成两段：
      - 已被当前规则覆盖：待前瞻验证（下一个交易日 formal run 会自动确认）
      - 未被覆盖：真残留毒区清单（下一轮 D 攻击的精确目标）

    注：用 feature_snapshot_json 重跑 stock，market_regime 在生产 run 时即写入快照
    （非事后补值），故 prefilter / phase 判断与生产一致。"已被覆盖"复刻生产
    evaluate_skill_prefilter（universe + prefilter.market.include/include_any/exclude）
    + run_strategy 的 hard_veto/排除 phase，覆盖口径与生产一致——能拦住的就是真拦住了。
    """
    skills = _load_skills_once()
    if not skills:
        return

    rows = db.execute(text("""
        SELECT r.recommendation_id, o.outcome_label, o.executed_return,
               r.feature_snapshot_json, r.skill_breakdown_json,
               o.exit_reason, o.max_return, r.trade_date, r.final_score
        FROM recommendation_outcomes o
        JOIN recommendations r ON r.recommendation_id = o.recommendation_id
        JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
        WHERE o.outcome_label IN ('success', 'failed')
          AND r.recommendation_id LIKE 'rec_%'
    """)).fetchall()
    if not rows:
        return

    blocked, new_total, wins, total = _classify_failed_coverage(rows, skills)
    new_wr = round(wins * 100 / new_total, 1) if new_total else 0.0
    # 基线未登记同口径值时只报反事实胜率，不算 Δ（L-094）。调用方已打印说明，
    # 这里必须同样短路：None 参与减法会抛 TypeError，把后面四项检查全部带崩。
    if win_rate_baseline is None:
        print(
            f'D 项规则覆盖：{blocked} 笔失败已被当前规则覆盖（待前瞻验证），'
            f'反事实胜率 {new_wr}% （n={new_total}，基线未登记，不算 Δ）'
        )
    else:
        delta = round(new_wr - win_rate_baseline, 1)
        tag = f'↑ 高于基线 {delta}pp' if delta >= 0 else f'⚠️ 真退化 {abs(delta)}pp'
        print(
            f'D 项规则覆盖：{blocked} 笔失败已被当前规则覆盖（待前瞻验证），'
            f'反事实胜率 {new_wr}% （n={new_total}，基线 {win_rate_baseline}%，{tag}）'
        )

    # 真残留毒区：未被当前任何规则覆盖的失败笔——下一轮 D 攻击的精确目标。
    # 旧实现只打印 blocked 而丢弃这段，导致每轮 D 攻击靠猜 targets（见函数 docstring）。
    uncovered = _collect_uncovered_failures(rows, skills)
    if uncovered:
        # 成功样本对照：供「失败 vs 成功特征可分性」护栏判定个股 entry 侧是否可解。
        success_items = [
            {'fs': json.loads(r[3]) if r[3] else {}}
            for r in rows if r[1] == 'success'
        ]
        _print_residual_poison_zone(uncovered, success_items=success_items)

    # 前瞻窗口规则覆盖反事实：剔除被当前 veto 覆盖的失败笔后重算胜率+盈亏比。
    # 解决"前瞻盈亏比低→误判需加规则"的循环：前瞻样本含 veto commit 前的 run（veto 还没生效），
    # 直接看前瞻盈亏比会误判"veto 没用"。本段剔除被覆盖失败笔，反映 veto 后的真实预期。
    _print_forward_veto_counterfactual(rows, skills, win_rate_baseline)


def _covered_by_soft_floor_ban(fs: dict) -> bool:
    """路 3：历史 soft floor 票若落在当前已禁用 soft 的 regime，算已被覆盖。

    背景（2026-07-21 T13）：aggregator 对 market_base=='震荡' 禁用 soft floor
    （高潮+活跃均净负，合 23 笔 WR30.4%）。旧覆盖口径只查 prefilter/veto，
    把 soft@震荡 失败仍报「真残留」→ 误导下轮 D 攻击去挖 entry 规则。
    本函数读 feature_snapshot.score_line_meta（run 时写入），不碰 DB。
    """
    meta = (fs or {}).get('score_line_meta') or {}
    if not meta.get('dynamic_soft_floor_applied'):
        return False
    return meta.get('market_base') == '震荡'


def _failure_is_covered(fs: dict, sb: list, skills: dict) -> bool:
    """单笔失败是否被当前规则覆盖（三路并查）。纯函数，便于单测。

    路 1: evaluate_skill_prefilter(market)
    路 2: run_strategy hard_veto / 排除 phase
    路 3: soft floor ban（震荡 regime 历史 soft 票）
    """
    if _covered_by_soft_floor_ban(fs):
        return True
    from app.engine.strategy_runner import run_strategy, evaluate_skill_prefilter

    for s in sb:
        sid = s.get('strategy_id')
        skill = skills.get(sid)
        if not skill:
            continue
        try:
            prefilter_pass, _reason = evaluate_skill_prefilter(skill, dict(fs), stage='market')
            sig = run_strategy(skill, dict(fs), [], skip_universe_check=False)
            if (not prefilter_pass) or sig.get('hard_veto') or (sig.get('phase') == '排除'):
                return True
        except Exception:
            continue
    return False


def _classify_failed_coverage(rows, skills) -> tuple[int, int, int, int]:
    """统计失败样本中被当前规则覆盖（hard_veto / universe / prefilter / soft ban）的笔数。

    纯函数（不碰 DB），便于单元测试。返回 (blocked_count, new_total, wins, total)：
      - blocked_count: 失败样本中会被当前规则拦截的去重 recommendation_id 数
      - new_total: total - blocked_count（剔除被覆盖失败笔后的样本数）
      - wins: 成功笔数（不变）
      - total: 样本总数

    覆盖口径复刻生产管线，三路并查任一命中即算覆盖：
      1. evaluate_skill_prefilter(stage='market')：universe + prefilter.market.include
         /include_any/exclude（生产 prefilter 全量，含 run_strategy._passes_universe 漏掉
         的 prefilter.market.include/include_any）。
      2. run_strategy：phases hard_veto（如弱市隔夜毒区）+ 排除 phase + setup hard_veto
         + risk rules。这些在 prefilter 之后、scoring 阶段才判定，evaluate_skill_prefilter 不查。
      3. soft floor ban：feature_snapshot.score_line_meta 显示历史 soft 且 market_base==震荡
         （aggregator 已禁 震荡 soft，见 _covered_by_soft_floor_ban）。
    三路并查确保与生产一致——只查 universe+prefilter.market.exclude（旧实现）会漏掉
    prefilter.market.include 覆盖（如 chip_loose），低估覆盖率、高估残留毒区。
    """
    total = len(rows)
    wins = sum(1 for r in rows if r[1] == 'success')

    blocked_rids: set = set()
    for row in rows:
        rid, label, _ret, fsj, sbj = row[0], row[1], row[2], row[3], row[4]
        if label != 'failed':
            continue
        fs = json.loads(fsj) if fsj else {}
        sb = json.loads(sbj) if sbj else []
        if _failure_is_covered(fs, sb, skills):
            blocked_rids.add(rid)

    blocked = len(blocked_rids)
    return blocked, total - blocked, wins, total


# --------------------------------------------------------------------------- #
# 真残留毒区采集 + 归因（D 项规则覆盖校验第二段，旧实现遗漏）
# --------------------------------------------------------------------------- #
def _collect_uncovered_failures(rows, skills) -> list[dict]:
    """采集失败样本中被当前规则「未」覆盖的笔。

    与 _classify_failed_coverage 同源、同覆盖口径（三路并查），只是收集未覆盖项。
    返回 list[dict]，每项含 rid / feature_snapshot(dict) / exit_reason / max_return /
    executed_return，供 _print_residual_poison_zone 做模式归因。纯函数，便于单测。
    """
    out: list[dict] = []
    for row in rows:
        rid, label, ret, fsj, sbj = row[0], row[1], row[2], row[3], row[4]
        exit_reason = row[5] if len(row) > 5 else None
        max_return = row[6] if len(row) > 6 else None
        if label != 'failed':
            continue
        fs = json.loads(fsj) if fsj else {}
        sb = json.loads(sbj) if sbj else []
        if not _failure_is_covered(fs, sb, skills):
            # trade_date / final_score：SQL 扩展列（index 7/8）；rid 回退
            td = str(row[7]) if len(row) > 7 and row[7] is not None else ''
            if not td:
                parts = str(rid).split('_')
                if len(parts) > 1 and len(parts[1]) == 8:
                    d = parts[1]
                    td = f'{d[:4]}-{d[4:6]}-{d[6:8]}'
            final_score = row[8] if len(row) > 8 else None
            if final_score is None:
                final_score = fs.get('final_score')
            out.append({
                'rid': rid,
                'fs': fs,
                'exit_reason': exit_reason,
                'max_return': max_return,
                'executed_return': ret,
                'trade_date': td,
                'final_score': final_score,
            })
    return out


def _classify_failure_mode_inline(
    *, exit_reason, executed_return, max_return, rsi_12, chg20, pos60, setup_type
) -> str:
    """内联镜像 failure_attribution.classify_failure_mode（纯函数、避免跨包导入脆弱性）。

    逻辑与 backend/scripts/failure_attribution.py 保持一致；若未来该模块可稳定导入，
    此处应改回调用其权威实现，避免漂移。
    """
    WEAK_SETUPS = {"分歧回封接力", "放量突破", "阶段高点蓄势观察"}
    if exit_reason == "stop_loss_gap":
        return "tail_gap"
    if (
        exit_reason in ("trailing_stop_hit", "stop_loss_hit")
        and (max_return is not None and max_return > 3.0)
        and (executed_return is not None and executed_return < 0.0)
    ):
        return "gap_roundtrip"
    if setup_type in WEAK_SETUPS:
        return "bad_setup"
    if rsi_12 is not None and rsi_12 < 45:
        return "weak_stock"
    if (
        max_return is not None
        and executed_return is not None
        and max_return <= 0.5
        and executed_return < 0.0
    ):
        return "no_follow_through"
    if (chg20 is not None and chg20 > 50) or (pos60 is not None and pos60 > 90):
        return "extension_chase"
    return "other"


def _residual_regime_sentiment_breakdown(
    uncovered: list[dict],
) -> list[tuple[tuple[str, str], dict]]:
    """真残留毒区按 (market_regime, market_sentiment_phase) 交叉分布。

    feature_snapshot 存 run 时由 aggregator _market_base/_market_sentiment 算出的
    market_regime + market_sentiment_phase（历史可能为单维度伪活跃）。

    T28 起 _market_sentiment 已双维度（涨停率 + lu/ld≥1.2）；本函数仍报历史标签分布，
    配合 _pseudo_active_sentiment_counterfactual 区分「历史伪活跃」vs 真活跃毒区。

    纯函数（仅读 uncovered），返回按 count 降序的 [(base, sent), {count, avg_return}]。
    """
    counts: Counter = Counter()
    rets_by_key: dict[tuple[str, str], list[float]] = {}
    for u in uncovered:
        fs = u.get('fs') or {}
        meta = fs.get('score_line_meta') or {}
        base = str(fs.get('market_regime') or meta.get('market_base') or '?')
        sent = str(
            fs.get('market_sentiment_phase')
            or meta.get('market_sentiment')
            or '?'
        )
        # market_regime 有时是「弱势·活跃」合体；拆开
        if '·' in base and sent in ('?', ''):
            parts = base.split('·', 1)
            base, sent = parts[0], parts[1]
        key = (base, sent)
        counts[key] += 1
        ret = u.get('executed_return')
        if ret is not None:
            rets_by_key.setdefault(key, []).append(float(ret))
    out: list[tuple[tuple[str, str], dict[str, Any]]] = []
    for key, c in counts.most_common():
        rets = rets_by_key.get(key, [])
        avg = round(sum(rets) / len(rets), 2) if rets else 0.0
        out.append((key, {"count": c, "avg_return": avg}))
    return out


def _pseudo_active_sentiment_counterfactual(
    uncovered: list[dict],
    market_snaps: dict[str, dict],
) -> dict | None:
    """用当前双维度 _market_sentiment 重判历史毒区票的情绪（纯函数）。

    market_snaps: trade_date -> {sample_count, up_count, limit_up_count, limit_down_count}
    返回 {
      weak_active_n, pseudo_n, still_active_n,
      would_raise_line_n,  # 伪活跃→平淡 且 final_score < new_eff@72 会被抬线挡住
      day_breakdown: {date: {n, pseudo, lu, ld, new_sent}},
    }
    无弱势·活跃票返回 None。
    """
    from app.engine.aggregator import (
        _market_sentiment,
        _market_base,
        resolve_score_line_context,
    )

    weak_active: list[dict] = []
    for u in uncovered:
        fs = u.get('fs') or {}
        meta = fs.get('score_line_meta') or {}
        base = str(fs.get('market_regime') or meta.get('market_base') or '?')
        sent = str(
            fs.get('market_sentiment_phase')
            or meta.get('market_sentiment')
            or '?'
        )
        if '·' in base and sent in ('?', ''):
            parts = base.split('·', 1)
            base, sent = parts[0], parts[1]
        # market_regime 有时已是合体标签
        if base == '弱势' and sent == '活跃':
            weak_active.append(u)
        elif base.startswith('弱势') and '活跃' in base:
            weak_active.append(u)

    if not weak_active:
        return None

    pseudo_n = 0
    still_n = 0
    would_block = 0
    days: dict[str, dict] = {}
    pseudo_rids: list[str] = []
    for u in weak_active:
        td = str(u.get('trade_date') or '')
        rid = str(u.get('rid') or '')
        # rid 回退
        if not td:
            parts = rid.split('_')
            if len(parts) > 1 and len(parts[1]) == 8:
                d = parts[1]
                td = f'{d[:4]}-{d[4:6]}-{d[6:8]}'
        snap = market_snaps.get(td) or {}
        if not snap:
            still_n += 1
            continue
        new_sent = _market_sentiment(snap)
        new_base = _market_base(snap)
        is_pseudo = new_sent != '活跃'
        if is_pseudo:
            pseudo_n += 1
            if rid:
                pseudo_rids.append(rid)
        else:
            still_n += 1
        day = days.setdefault(td, {
            "n": 0, "pseudo": 0, "lu": snap.get("limit_up_count"),
            "ld": snap.get("limit_down_count"), "up": snap.get("up_count"),
            "sample": snap.get("sample_count"), "new_sent": new_sent,
            "new_base": new_base,
        })
        day["n"] += 1
        if is_pseudo:
            day["pseudo"] += 1
        # 反事实：伪活跃→平淡时，base72 新有效线 vs 历史 final_score
        # 注：平淡 madj 更低（+2 vs +5），线更低；会挡的是 score < 新线 的低分票
        ctx = resolve_score_line_context(72.0, snap)
        score = u.get('final_score')
        if score is None:
            score = (u.get('fs') or {}).get('final_score')
        if is_pseudo and score is not None and float(score) < float(ctx['effective_score_line']):
            would_block += 1

    return {
        "weak_active_n": len(weak_active),
        "pseudo_n": pseudo_n,
        "still_active_n": still_n,
        "would_block_n": would_block,
        "day_breakdown": days,
        "pseudo_rids": sorted(set(pseudo_rids)),
    }


def _triage_residual_poison(
    uncovered: list[dict],
    *,
    pure_pollution_keys: set[tuple] | None = None,
    pseudo_active_rids: set[str] | None = None,
    day_share_floor: float = 0.40,
    day_min_n: int = 4,
) -> dict:
    """真残留毒区 triage（T34/T37）：拆不可攻 vs 可关注。

    分层（互斥，按优先级）：
      1. pure_pollution — (code, trade_date) 落在 pure 低线/soft@震荡 污染键
      2. pseudo_active — T28 双维度重判为伪活跃的 rid
      3. soft_allowed — soft floor 放行失败但非 pure_soft（如 soft@弱势，仍允许档）
      4. day_clustered — 所在交易日 residual 占比 ≥ day_share_floor 且日 n≥day_min_n
      5. sparse — 其余（跨日/未解释；仍禁盲目 entry，仅可关注）

    返回 {n, buckets, counts, clustered_days, sparse_rids, note}。
    纯函数便于单测；不修改 uncovered。
    """
    pure_pollution_keys = pure_pollution_keys or set()
    pseudo_active_rids = pseudo_active_rids or set()
    n = len(uncovered)
    by_day: Counter = Counter()
    for u in uncovered:
        td = str(u.get("trade_date") or "")
        if not td:
            rid = str(u.get("rid") or "")
            parts = rid.split("_")
            if len(parts) > 1 and len(parts[1]) == 8:
                d = parts[1]
                td = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        by_day[td] += 1

    clustered_days = {
        td for td, c in by_day.items()
        if n > 0 and c >= day_min_n and c / n >= day_share_floor
    }

    def _soft_on(fs: dict) -> bool:
        meta = (fs or {}).get("score_line_meta") or {}
        soft = meta.get("dynamic_soft_floor_applied")
        return soft is not None and str(soft).lower() in ("1", "true", "yes")

    buckets: dict[str, list[str]] = {
        "pure_pollution": [],
        "pseudo_active": [],
        "soft_allowed": [],
        "day_clustered": [],
        "sparse": [],
    }
    for u in uncovered:
        rid = str(u.get("rid") or "")
        fs = u.get("fs") or {}
        code = str(fs.get("code") or "")
        td = str(u.get("trade_date") or "")
        if not td:
            parts = rid.split("_")
            if len(parts) > 1 and len(parts[1]) == 8:
                d = parts[1]
                td = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        key = (code, td)
        if key in pure_pollution_keys:
            buckets["pure_pollution"].append(rid)
        elif rid in pseudo_active_rids:
            buckets["pseudo_active"].append(rid)
        elif _soft_on(fs):
            # soft@弱势/偏多 等仍允许档：失败不进 sparse「可关注 entry」
            buckets["soft_allowed"].append(rid)
        elif td in clustered_days:
            buckets["day_clustered"].append(rid)
        else:
            buckets["sparse"].append(rid)

    counts = {k: len(v) for k, v in buckets.items()}
    ban_n = (
        counts["pure_pollution"]
        + counts["pseudo_active"]
        + counts["soft_allowed"]
        + counts["day_clustered"]
    )
    note = (
        f"triage residual {n}="
        f"污染{counts['pure_pollution']}+伪活跃{counts['pseudo_active']}"
        f"+允许soft{counts['soft_allowed']}"
        f"+单日簇{counts['day_clustered']}+稀疏{counts['sparse']}；"
        f"前四类禁止加 entry；稀疏仅可关注仍须跨日可分"
    )
    return {
        "n": n,
        "buckets": buckets,
        "counts": counts,
        "clustered_days": sorted(clustered_days),
        "sparse_rids": buckets["sparse"],
        "soft_allowed_rids": buckets["soft_allowed"],
        "ban_n": ban_n,
        "note": note,
    }


def _sparse_residual_items(
    uncovered: list[dict],
    sparse_rids: list[str],
) -> list[dict]:
    """稀疏 residual 明细（纯函数）：供 self_check / d-diagnostics 一屏列出。

    每项含 trade_date/code/mode/regime/sentiment/ret/soft_applied/note。
    soft@弱势 等仍允许的 soft 不进 pure_soft，须在 note 标出以免误当「未解释」。
    """
    by_rid = {str(u.get("rid") or ""): u for u in uncovered}
    out: list[dict] = []
    for rid in sparse_rids:
        u = by_rid.get(rid)
        if not u:
            continue
        fs = u.get("fs") or {}
        meta = fs.get("score_line_meta") or {}
        base = str(fs.get("market_regime") or meta.get("market_base") or "?")
        sent = str(
            fs.get("market_sentiment_phase")
            or meta.get("market_sentiment")
            or "?"
        )
        if "·" in base and sent in ("?", ""):
            parts = base.split("·", 1)
            base, sent = parts[0], parts[1]
        mode = _classify_failure_mode_inline(
            exit_reason=u.get("exit_reason") or "",
            executed_return=u.get("executed_return"),
            max_return=u.get("max_return"),
            rsi_12=fs.get("rsi_12"),
            chg20=fs.get("chg20"),
            pos60=fs.get("pos60"),
            setup_type=fs.get("setup_type"),
        )
        soft = meta.get("dynamic_soft_floor_applied")
        soft_on = soft is not None and str(soft).lower() in ("1", "true", "yes")
        notes: list[str] = []
        if soft_on:
            notes.append(f"soft@{base}（非 pure_soft，仅震荡 soft 计入污染）")
        if base.startswith("弱势") and sent == "活跃":
            notes.append("弱势·活跃·仍活跃（T28 双维度未改判）")
        if mode == "extension_chase":
            notes.append("追高延伸·跨日不可泛化 entry")
        if mode == "gap_roundtrip":
            notes.append("跳空往返·市场风险非个股因子")
        td = str(u.get("trade_date") or "")
        if not td:
            parts = rid.split("_")
            if len(parts) > 1 and len(parts[1]) == 8:
                d = parts[1]
                td = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        out.append(
            {
                "rid": rid,
                "trade_date": td,
                "code": str(fs.get("code") or ""),
                "mode": mode,
                "regime": base,
                "sentiment": sent,
                "ret": u.get("executed_return"),
                "score": u.get("final_score") or fs.get("final_score"),
                "soft_applied": soft_on,
                "note": "；".join(notes) if notes else "跨日稀疏·须可分特征再谈 entry",
            }
        )
    return out



def _entry_separability_falsified(fail_items: list[dict], success_items: list[dict],
                                  feature_keys: tuple = ("vol5_20", "pos60"),
                                  tol: float = 0.20) -> dict | None:
    """纯函数：判定某毒区模式在「干净个股特征」上失败 vs 成功是否中位数全重叠。

    背景（第192轮 T3 实证）：no_follow_through low_vol 失败笔与同窗口成功笔在
    vol5_20(1.18 vs 1.38)、pos60(77.3 vs 78.3) 中位数几乎完全重叠（rel_gap 0.14/0.01）。
    这两个是最干净的维度——量能(vol5_20)与位置(pos60)误伤率低；而 turnover/chg20 虽有
    中等 gap(0.44/0.36)但 canonical L-004 已证伪其阈值误伤 40%+（误删最佳股票），不可用。
    干净维度全重叠 + 中等维度误伤过高 → 无高特异性 entry 规则可加，失败由 regime 驱动
    而非个股特征，entry 侧不可解。

    判定：对 feature_keys（默认仅 vol5_20/pos60 两干净维度）算失败/成功中位数相对差异，
    全部 < tol（默认 20%）视为「干净特征全重叠、无干净可分维度」，返回 {feature_gap}；
    任一 >= tol 则返回 None。fail/success_items 需含 fs。样本不足返回 None。
    """
    import statistics

    def _med(items, key):
        vals = [float((it.get('fs') or {}).get(key)) for it in items
                if (it.get('fs') or {}).get(key) is not None]
        return statistics.median(vals) if vals else None

    if len(fail_items) < 3 or len(success_items) < 5:
        return None
    gap: dict[str, float] = {}
    for k in feature_keys:
        fm = _med(fail_items, k)
        sm = _med(success_items, k)
        if fm is None or sm is None:
            continue
        denom = abs(sm) if abs(sm) > 1e-6 else 1.0
        gap[k] = round(abs(fm - sm) / denom, 2)
    if gap and all(g < tol for g in gap.values()):
        return {"feature_gap": gap}
    return None


def _print_residual_poison_zone(uncovered: list[dict], success_items: list[dict] | None = None) -> None:
    """打印真残留毒区：未覆盖失败笔数 + 模式分布 + 各模式平均净收益 + 集中度提示。

    目的：把"下一轮 D 攻击的精确目标"显式化，避免每轮靠猜（历史污染已用 blocked 段处理，
    本段专盯真退化毒区）。模式映射复用 failure_attribution.classify_failure_mode 口径。
    """
    # 尝试用权威实现；失败（跨包导入脆弱）则回退内联镜像。
    classify = None
    try:
        import importlib.util
        import sys as _sys
        fa_path = os.path.join(BACKEND_DIR, 'scripts', 'failure_attribution.py')
        if os.path.exists(fa_path):
            spec = importlib.util.spec_from_file_location('failure_attribution_lazy', fa_path)
            mod = importlib.util.module_from_spec(spec)
            # 必须先注册到 sys.modules 再 exec_module：failure_attribution 用 dataclass，
            # dataclass._is_type 通过 sys.modules[cls.__module__] 解析类型注解；
            # 未注册时该查找返回 None → 'NoneType' has no '__dict__' → 整个模块加载失败，
            # 静默回退内联镜像（与权威实现漂移，归因口径不可信）。
            _sys.modules['failure_attribution_lazy'] = mod
            spec.loader.exec_module(mod)
            classify = mod.classify_failure_mode
    except Exception:
        classify = None

    modes: Counter = Counter()
    mode_rets: dict[str, list[float]] = {}
    mode_dates: dict[str, list[str]] = {}
    by_date: Counter = Counter()
    for u in uncovered:
        fs = u['fs']
        if classify is not None:
            mode = classify(
                exit_reason=u.get('exit_reason') or '',
                executed_return=u.get('executed_return'),
                max_return=u.get('max_return'),
                rsi_12=fs.get('rsi_12'),
                chg20=fs.get('chg20'),
                pos60=fs.get('pos60'),
                setup_type=fs.get('setup_type'),
            )
        else:
            mode = _classify_failure_mode_inline(
                exit_reason=u.get('exit_reason') or '',
                executed_return=u.get('executed_return'),
                max_return=u.get('max_return'),
                rsi_12=fs.get('rsi_12'),
                chg20=fs.get('chg20'),
                pos60=fs.get('pos60'),
                setup_type=fs.get('setup_type'),
            )
        modes[mode] += 1
        ret = u.get('executed_return')
        if ret is not None:
            mode_rets.setdefault(mode, []).append(float(ret))
        rid = u.get('rid', '')
        # rid 形如 rec_20260707_003_xxxx → 提取交易日
        if '_' in rid:
            _d = rid.split('_')[1]
            by_date[_d] += 1
            mode_dates.setdefault(mode, []).append(_d)

    # T36：禁止「精确目标」措辞——多数 residual 已被污染/伪活跃/单日簇解释，
    # 直接当 entry 攻击目标会过拟合历史噪声（triage 分层见下方）。
    print(
        f'D 项真残留毒区（未被任何规则覆盖）：{len(uncovered)} 笔'
        f'（须先 triage 分层，禁止直接当 entry 精确目标）'
    )
    for m, c in modes.most_common():
        rets = mode_rets.get(m, [])
        avg = round(sum(rets) / len(rets), 2) if rets else 0.0
        print(f'  - {m}: {c} 笔（均净 {avg}%）')
    if by_date:
        top_date, top_n = by_date.most_common(1)[0]
        if top_n >= 3:
            print(f'  ⚠️ 单日集中：{top_date} {top_n} 笔（疑似单日 regime 风险，非个股因子可解）')

    # 单日集中度护栏：逐模式判定是否被单一交易日主导。单日（尤其情绪异常日）集中驱动的
    # 毒区，个股 entry 侧不可解，任何据此加的 entry 规则都是对一个交易日噪声的过拟合
    # （docs/lessons/LESSONS.md，历史第187轮：no_follow_through 18笔被多角度证伪，活跃档 up_ratio∈[0.50,0.65)
    # 28笔全部来自 07-16 单日，剔除后无其它日期样本）。把判定显式化，防每轮重复加规则。
    try:
        import importlib.util as _ilu
        _gpath = os.path.join(os.path.dirname(__file__), 'poison_zone_day_guard.py')
        if os.path.exists(_gpath):
            _gspec = _ilu.spec_from_file_location('poison_zone_day_guard_lazy', _gpath)
            _gmod = _ilu.module_from_spec(_gspec)
            _gspec.loader.exec_module(_gmod)
            _guard_lines = []
            for m, c in modes.most_common():
                if c < 3:
                    continue
                _r = _gmod.single_day_concentration(mode_dates.get(m, []))
                _verdict = '🚫禁止entry规则' if _r['single_day_driven'] else '✅可验证'
                # 失败 vs 成功特征可分性复检：模式级跨多日（✅可验证）仍可能「失败与成功
                # 在关键个股特征上中位数全重叠」——无可分阈值，失败由 regime 驱动而非个股，
                # entry 侧不可解。把 ✅ 降级为 🚫（no_follow_through 第192轮证伪先例）。
                # 排除 high_vol(vol5_20>=3)子簇：它已被下方子簇级单日集中护栏单独禁，混进来
                # 会偶然抬高 vol5_20 失败中位数、误判「可分」。只判 low_vol（模式级 ✅ 真子集）。
                if not _r['single_day_driven'] and success_items:
                    _mode_items = [u for u in uncovered
                                   if _classify_failure_mode_inline(
                                       exit_reason=u.get('exit_reason') or '',
                                       executed_return=u.get('executed_return'),
                                       max_return=u.get('max_return'),
                                       rsi_12=(u.get('fs') or {}).get('rsi_12'),
                                       chg20=(u.get('fs') or {}).get('chg20'),
                                       pos60=(u.get('fs') or {}).get('pos60'),
                                       setup_type=(u.get('fs') or {}).get('setup_type'),
                                   ) == m
                                   and ((u.get('fs') or {}).get('vol5_20') is None
                                        or float((u.get('fs') or {}).get('vol5_20')) < 3.0)]
                    _sep = _entry_separability_falsified(_mode_items, success_items)
                    if _sep is not None:
                        _verdict = '🚫个股特征与成功样本中位数全重叠(regime驱动非个股,entry侧不可解)'
                _guard_lines.append(
                    f'    - {m}: 独立日={_r["independent_days"]} top={_r["top_day"]}'
                    f'({_r["top_day_ratio"]:.0%}) → {_verdict}'
                )
            if _guard_lines:
                print('  毒区单日集中度护栏（单日主导→禁止据其加 entry 规则）:')
                for _ln in _guard_lines:
                    print(_ln)

            # 子簇级护栏：模式级绿灯（跨多日）仍可能掩盖「特征子簇集中单日」。
            # no_follow_through 18笔模式级 top=07-16(44%)→✅，但 vol5_20>=3 子簇 8/9
            # 集中 07-16（89%）。对最大模式按 vol5_20 高/低分子簇检测隐藏单日集中。
            if modes:
                _top_mode = modes.most_common(1)[0][0]
                _sub_items = []
                for u in uncovered:
                    _fs = u['fs']
                    _m = _classify_failure_mode_inline(
                        exit_reason=u.get('exit_reason') or '',
                        executed_return=u.get('executed_return'),
                        max_return=u.get('max_return'),
                        rsi_12=_fs.get('rsi_12'), chg20=_fs.get('chg20'),
                        pos60=_fs.get('pos60'), setup_type=_fs.get('setup_type'),
                    )
                    if _m != _top_mode or '_' not in u.get('rid', ''):
                        continue
                    _v = _fs.get('vol5_20')
                    _cl = 'high_vol(>=3)' if (_v is not None and _v >= 3) else 'low_vol(<3)'
                    _sub_items.append((_cl, u['rid'].split('_')[1]))
                _worst = _gmod.subcluster_day_concentration(_sub_items)
                if _worst:
                    print(f'  ⚠️ 子簇级单日集中：{_top_mode} 的 {_worst["cluster_key"]} 子簇 '
                          f'{_worst["n"]}笔中 {_worst["top_day_ratio"]:.0%} 集中 {_worst["top_day"]}'
                          f' — 模式级绿灯掩盖子簇单日风险，勿据该子簇加 entry 规则（过拟合单日）')
    except Exception:
        pass

    # base x sentiment 交叉分布：定位"弱势·活跃是真毒区"类 regime 误判根因。
    # feature_snapshot 存 run 时的历史标签（T28 前可能为伪活跃）。
    # T28 起 _market_sentiment 双维度；下方伪活跃反事实用当前规则重判。
    regime_sent_breakdown = _residual_regime_sentiment_breakdown(uncovered)
    if regime_sent_breakdown:
        print('  毒区 × (regime, sentiment) 分布（定位 regime 误判根因）:')
        for (base, sent), entry in regime_sent_breakdown:
            print(f'    - {base}·{sent}: {entry["count"]} 笔（均净 {entry["avg_return"]}%）')

    # T30：双维度情绪反事实——历史「弱势·活跃」有多少是伪活跃
    # T34：接 triage——污染/伪活跃/单日簇/稀疏分层，防 residual=13 被当可攻 entry 目标
    try:
        from app.db.session import SessionLocal as _SL
        _db = _SL()
        pure_keys: set = set()
        try:
            snap_rows = _db.execute(text("""
                SELECT trade_date, sample_count, up_count, limit_up_count, limit_down_count
                FROM market_snapshots
            """)).fetchall()
            market_snaps = {
                str(r[0]): {
                    "sample_count": r[1],
                    "up_count": r[2],
                    "limit_up_count": r[3],
                    "limit_down_count": r[4],
                }
                for r in snap_rows
            }
            poll_raw = _db.execute(text("""
                SELECT r.code, r.trade_date, o.outcome_label, o.executed_return, u.score_line,
                       JSON_EXTRACT(r.feature_snapshot_json,
                                    '$.score_line_meta.dynamic_soft_floor_applied') AS soft,
                       JSON_UNQUOTE(JSON_EXTRACT(r.feature_snapshot_json,
                                    '$.score_line_meta.market_base')) AS mbase
                FROM recommendation_outcomes o
                JOIN recommendations r ON r.recommendation_id = o.recommendation_id
                JOIN recommendation_runs u ON r.run_id = u.run_id AND u.run_mode = 'formal'
                WHERE o.outcome_label IN ('success', 'failed')
                  AND r.recommendation_id LIKE 'rec_%'
            """)).fetchall()
            pure_keys = set((_pure_pollution_keys(list(poll_raw)) or {}).get("union") or set())
        finally:
            _db.close()
        cf = _pseudo_active_sentiment_counterfactual(uncovered, market_snaps)
        if cf and cf["weak_active_n"] > 0:
            print(
                f'  ℹ️ 伪活跃反事实（T28 双维度重判历史弱势·活跃 {cf["weak_active_n"]} 笔）: '
                f'伪活跃 {cf["pseudo_n"]} / 仍活跃 {cf["still_active_n"]}'
                f'（不重标历史；新 formal 用双维度）'
            )
            # 按日摘要
            for td, d in sorted(cf["day_breakdown"].items()):
                flag = '伪活跃→' + str(d.get("new_sent")) if d.get("pseudo") else '仍活跃'
                print(
                    f'     · {td}: {d["n"]} 笔（{flag}，lu={d.get("lu")} ld={d.get("ld")} '
                    f'up={d.get("up")}/{d.get("sample")}）'
                )
            if cf["pseudo_n"] >= max(3, cf["weak_active_n"] // 2):
                print(
                    f'     ——弱势·活跃毒区主因是历史伪活跃（涨停孤岛+普跌），'
                    f'T28 已修情绪入口；勿对 residual 弱势·活跃加 entry 规则'
                )
        triage = _triage_residual_poison(
            uncovered,
            pure_pollution_keys=pure_keys,
            pseudo_active_rids=set((cf or {}).get("pseudo_rids") or []),
        )
        if triage and triage["n"] > 0:
            c = triage["counts"]
            print(
                f'  ℹ️ residual triage（T37）：污染{c["pure_pollution"]} + 伪活跃{c["pseudo_active"]}'
                f' + 允许soft{c.get("soft_allowed", 0)}'
                f' + 单日簇{c["day_clustered"]} + 稀疏{c["sparse"]}'
                f' = {triage["n"]}'
            )
            if triage.get("clustered_days"):
                print(f'     · 单日簇日: {triage["clustered_days"]}')
            if c.get("soft_allowed", 0) > 0:
                print(
                    f'     · 允许 soft 失败 {c["soft_allowed"]} 笔（soft@非震荡仍合法，'
                    f'如 soft@弱势；禁当 sparse entry 目标）'
                )
                soft_items = _sparse_residual_items(
                    uncovered, triage.get("soft_allowed_rids") or [],
                )
                for it in soft_items:
                    print(
                        f'       · [允许soft] {it["trade_date"]} {it["code"]} {it["mode"]} '
                        f'{it["regime"]}·{it["sentiment"]} ret={it["ret"]} '
                        f'— {it["note"]}'
                    )
            if c["sparse"] > 0:
                print(
                    f'     · 稀疏 {c["sparse"]} 笔可关注但仍须跨日可分特征；'
                    f'前四类（污染/伪活跃/允许soft/单日簇）禁止加 entry'
                )
                sparse_items = _sparse_residual_items(
                    uncovered, triage.get("sparse_rids") or [],
                )
                for it in sparse_items:
                    print(
                        f'       · {it["trade_date"]} {it["code"]} {it["mode"]} '
                        f'{it["regime"]}·{it["sentiment"]} ret={it["ret"]} '
                        f'— {it["note"]}'
                    )
                # T38：稀疏同日但未达 day_cluster(n≥4) 时仍禁止合并加 entry
                s_days = sorted({str(it.get("trade_date") or "") for it in sparse_items if it.get("trade_date")})
                if len(s_days) == 1 and len(sparse_items) >= 2:
                    print(
                        f'       ——稀疏同日 {s_days[0]} {len(sparse_items)} 笔'
                        f'（未达单日簇阈值 n≥4，仍禁合并 entry）'
                    )
            else:
                print(
                    f'     · 无稀疏可攻目标：residual 全被污染/伪活跃/允许soft/单日簇解释，'
                    f'禁止据此加 entry'
                )
    except Exception as _e:
        # 诊断失败不阻断主报告
        pass

    # 数据质量标记：RSI=0 是上游数据污染（_f(None,0.0) 写库 + rsi_6 缺守卫），
    # 不是策略可解毒区。统计残留毒区里 RSI 污染笔占比，提示勿当策略毒区循环加规则。
    rsi_polluted = [u for u in uncovered
                    if u['fs'].get('rsi_6') == 0.0 and u['fs'].get('rsi_12') == 50.0]
    if rsi_polluted:
        print(f'  ℹ️ 其中 {len(rsi_polluted)} 笔为 RSI 数据污染（rsi_6=0 & rsi_12=50，'
              f'上游 stk_factor 缺失被 _f 转 0）— 数据质量问题，非策略可解，'
              f'feature_builder 已加 rsi_6/rsi_24 守卫清洗，勿当毒区加规则')

    # 元护栏（第 7 轮）：point-biserial 单特征挖毒区在 n≈200 样本上全是伪影——头部候选
    # 多为「稀疏特征 × 单日 regime」乘积（holder_trade / dragon_tiger_nb / roe 三连证伪）。
    # 未来轮次挖到「高预测力特征」时，先用 feature_signal_guard.evaluate_feature_signal
    # 判其正例时间分布，trustworthy=False（小样本/单日集中/跨日过窄）即禁止据此加规则。
    print('  ℹ️ 特征信号护栏：point-biserial 单特征候选须先经 '
          'feature_signal_guard.evaluate_feature_signal 判正例时间分布，'
          '小样本(<12)/单日集中(≥40%)/跨日<3 一律禁止据此加规则（第7轮 holder_trade/'
          'dragon_tiger_nb/roe 三连伪影实证）')


def _base_score_line_from_fs(fs: dict) -> float | None:
    """从 feature_snapshot.score_line_meta.base_score_line 取 run 基线。

    生产写入与 recommendation_runs.score_line 一致（实证 mismatch=0）。
    用于在 7-tuple 覆盖口径下识别低线污染，无需扩展 SQL 行形状。
    """
    meta = (fs or {}).get("score_line_meta") or {}
    v = meta.get("base_score_line")
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _forward_veto_kept_stats(
    fwd_rows: list,
    blocked_rids: set,
    *,
    score_floor: float = FORMAL_SCORE_LINE_FLOOR,
) -> dict | None:
    """纯函数：前瞻窗口剔除 blocked 失败后算净 WR/PL，并拆 pure 低线残留。

    residual_low = kept 中 base_score_line < score_floor 的票（run 参数污染，
    不在 strategy 三路覆盖路径）。clean_kept = 剔除 residual_low 后的指标。
    n < 3 返回 None（噪声大）。
    """
    kept = [r for r in fwd_rows if not (r[1] == "failed" and r[0] in blocked_rids)]
    n = len(kept)
    if n < 3:
        return None

    def _net_metrics(items: list) -> dict:
        wins = [float(r[2]) - ADDITIONAL_COST_PCT for r in items if r[1] == "success"]
        losses = [float(r[2]) - ADDITIONAL_COST_PCT for r in items if r[1] == "failed"]
        nn = len(items)
        wr = round(len(wins) * 100 / nn, 1) if nn else 0.0
        win_avg = sum(wins) / len(wins) if wins else 0.0
        loss_avg = abs(sum(losses) / len(losses)) if losses else 0.0
        pl = round(win_avg / loss_avg, 2) if loss_avg else 0.0
        avg = round((sum(wins) + sum(losses)) / nn, 2) if nn else 0.0
        return {"n": nn, "wr": wr, "pl": pl, "avg": avg}

    # residual pure 低线：base_score_line < floor
    residual_low_rids: set = set()
    clean_kept: list = []
    for r in kept:
        fs = json.loads(r[3]) if r[3] else {}
        base = _base_score_line_from_fs(fs)
        if base is not None and base < score_floor:
            residual_low_rids.add(r[0])
        else:
            clean_kept.append(r)

    full = _net_metrics(kept)
    clean = _net_metrics(clean_kept) if clean_kept else None
    return {
        "n": full["n"],
        "wr": full["wr"],
        "pl": full["pl"],
        "avg": full["avg"],
        "blocked_n": len(blocked_rids),
        "residual_low_n": len(residual_low_rids),
        "clean_n": clean["n"] if clean else 0,
        "clean_wr": clean["wr"] if clean else None,
        "clean_pl": clean["pl"] if clean else None,
        "clean_avg": clean["avg"] if clean else None,
    }


def _collect_forward_blocked_rids(fwd_rows: list, skills: dict) -> set:
    """前瞻失败笔中被当前规则覆盖（三路）的 rid 集合。纯函数便于单测。"""
    blocked: set = set()
    for row in fwd_rows:
        rid, label, _ret, fsj, sbj = row[0], row[1], row[2], row[3], row[4]
        if label != "failed":
            continue
        fs = json.loads(fsj) if fsj else {}
        sb = json.loads(sbj) if sbj else []
        if _failure_is_covered(fs, sb, skills):
            blocked.add(rid)
    return blocked


def _print_forward_veto_counterfactual(rows, skills, win_rate_baseline: float) -> None:
    """前瞻窗口内，剔除被当前规则覆盖的失败笔后重算胜率 + 净盈亏比。

    解决"D 项前瞻盈亏比低→每轮误判需加规则"的循环：前瞻窗口(FORWARD_EPOCH 之后)的
    formal run 含 veto/soft-ban commit 前生成的样本。直接看前瞻盈亏比会误判。

    覆盖口径与 _classify_failed_coverage / _failure_is_covered 一致（三路：
    prefilter + hard_veto/排除 + soft@震荡 ban）。T19：旧实现漏 soft ban。

    T20：pure 低线污染不在 strategy 覆盖路径（是 run 参数污染）。剔除三路后
    若 kept 仍含 base_score_line < 72 票，显式 residual_low_n + clean 子集指标，
    指向去污染反事实而非再加 entry。实证 07-16 前瞻：剔除 11 后 kept 17 中
    12 为 pure 低线，clean 仅 5 笔仍单日、不足 OOS。
    """
    if not FORWARD_EPOCH:
        return

    fwd = {row[0]: row for row in rows if row[0].startswith("rec_")}
    fwd_rows = [r for r in fwd.values() if _rid_trade_date(r[0]) >= FORWARD_EPOCH]
    if not fwd_rows:
        return

    blocked_rids = _collect_forward_blocked_rids(fwd_rows, skills)
    stats = _forward_veto_kept_stats(fwd_rows, blocked_rids)
    if stats is None:
        return
    pl_tag = "✅" if stats["pl"] >= PL_RATIO_TARGET else ""
    print(
        f'D 项前瞻规则覆盖反事实：前瞻窗口剔除 {stats["blocked_n"]} 笔被覆盖失败'
        f'（veto/prefilter/soft@震荡）后 '
        f'WR={stats["wr"]}% (n={stats["n"]}) 净盈亏比={stats["pl"]} {pl_tag} '
        f'平均收益={stats["avg"]}% '
        f'（对照前瞻未剔除：见上方"D 项(前瞻)"行）'
    )
    if stats["residual_low_n"] > 0:
        share = round(stats["residual_low_n"] * 100 / stats["n"], 0)
        clean_note = ""
        if stats["clean_n"] > 0 and stats["clean_wr"] is not None:
            clean_note = (
                f'；再剔 pure 低线后 n={stats["clean_n"]} '
                f'WR={stats["clean_wr"]}% 净PL={stats["clean_pl"]}'
            )
        print(
            f'     ——kept 中 pure 低线残留 {stats["residual_low_n"]}/{stats["n"]}'
            f'={share:.0f}%（run score_line < {FORMAL_SCORE_LINE_FLOOR}，'
            f'不在 strategy 覆盖路径）{clean_note}'
        )
        if stats["clean_n"] < MIN_OOS_SAMPLE:
            print(
                f'     ——clean 仅 {stats["clean_n"]} 笔 <{MIN_OOS_SAMPLE}：'
                f'覆盖反事实后的低 PL 仍被低线污染/单日主导，'
                f'非「规则覆盖无效」；与上方去污染反事实交叉看，勿加 entry'
            )
    elif (win_rate_baseline is not None
          and stats["wr"] < win_rate_baseline - 10 and stats["n"] < 30):
        print(
            f'     ——覆盖反事实后 WR 仍低且 n 小：可能单日 regime；'
            f'与上方「去污染反事实·前瞻」交叉看，勿仅据此加 entry'
        )


def _rid_trade_date(rid: str) -> str:
    """rec_20260709_001_xxxx → '2026-07-09'（与 FORWARD_EPOCH 同格式，可直接字符串比较）。
    无法解析返回空串（排序时排到最前）。"""
    parts = rid.split('_')
    if len(parts) < 2 or len(parts[1]) != 8:
        return ''
    d = parts[1]
    return f'{d[:4]}-{d[4:6]}-{d[6:8]}'


def check_auxiliary_factor_data(db) -> None:
    """T1 新因子数据可用性诊断：扫描辅助数据源表，报告覆盖天数/最新日期/与 formal 推荐日重叠率。

    T1 研发新因子前需确认数据可用——margin/capital_flow/block_trades 等表常因「只补当天不补历史」
    覆盖不足，贸然加因子会用到缺失数据（启发式近似，违反第一性原理）。本诊断让未来 T1 轮次
    一眼看到哪些数据可做因子、覆盖多少天、是否与推荐日重叠，避免每轮重新发现「数据不够」。
    """
    # (表名, 因子用途, 是否需时间序列, 日期列)——margin_detail 是全市场批量（51天），
    # margin_data 是逐股票样本仅4天；holder_numbers 是季报用 end_date 非 trade_date
    sources = [
        ("margin_detail", "融资融券（rzmre 融资买入额，全市场批量）", True, "trade_date"),
        ("block_trades", "大宗交易（稀疏事件，formal重叠仅10笔<20，不适合做因子）", False, "trade_date"),
        ("capital_flow", "主力资金净流入（main_net_inflow_yi）", True, "trade_date"),
        ("holder_numbers", "股东人数变化（筹码集中度）", True, "end_date"),
    ]
    # 近 10 个 formal 推荐日（用于算重叠率）
    formal_dates = db.execute(text("""
        SELECT DISTINCT r.trade_date FROM recommendations r
        JOIN recommendation_runs rr ON r.run_id=rr.run_id
        WHERE rr.run_mode='formal' ORDER BY r.trade_date DESC LIMIT 10
    """)).fetchall()
    formal_date_set = {str(r[0]) for r in formal_dates}

    print('T1 新因子数据可用性（辅助数据源覆盖诊断）:')
    for table, usage, needs_ts, date_col in sources:
        try:
            r = db.execute(text(f"""
                SELECT COUNT(*) AS n, MAX({date_col}) AS last_d, MIN({date_col}) AS first_d,
                       COUNT(DISTINCT {date_col}) AS days
                FROM {table}
                WHERE {date_col} IS NOT NULL
            """)).fetchone()
            n, last_d, first_d, days = r[0], r[1], r[2], r[3]
            # 与近10 formal 推荐日的重叠（数据日 ≠ 推荐日时因子无法对齐 outcome）
            if formal_date_set:
                in_list = ",".join(f"'{d}'" for d in formal_date_set)
                ov = db.execute(text(f"SELECT COUNT(DISTINCT {date_col}) FROM {table} WHERE {date_col} IN ({in_list})")).fetchone()[0]
            else:
                ov = 0
            status = "✅可做因子" if (needs_ts and days and days >= 20) or (not needs_ts and n and n >= 200) else "⚠️覆盖不足"
            # capital_flow 数据质量校验：max(abs(main_net))<0.1 说明单位又错了（万元/亿=1e-4）
            # 2026-07-24 曾发生 80 天 ~0 值但覆盖诊断显示✅的漏检。backfill 已修(/1e4)，
            # 此校验防 Tushare 改单位/字段时回归。
            quality_tag = ""
            if table == "capital_flow" and n and n > 0:
                max_abs = db.execute(text(
                    "SELECT MAX(ABS(main_net_inflow_yi)) FROM capital_flow WHERE main_net_inflow_yi IS NOT NULL"
                )).fetchone()[0]
                if max_abs is not None and max_abs < 0.1:
                    quality_tag = " ⚠️数据质量异常(max_abs<0.1，疑单位错误/1e8)"
                    status = "⚠️数据质量异常"
                else:
                    quality_tag = f" 质量✅(max_abs={max_abs:.1f})" if max_abs is not None else ""
            # margin_detail 数据质量校验：rzye(融资余额,亿) 契约=亿元量级（千万~百亿）。
            # 2026-08-01 发现两段数据单位不一致：07-16 前 17.9 万行存「元」（avg 6.4e8 元
            # 应为 6.4 亿元），07-16 起存「亿元」（正确）。源头是 backfill_margin 曾写原始值
            # 未 /1e8。本护栏检测近 14 天「元」单位占比（rzye>1e8 即 >10 亿的异常量级，
            # 正常亿元契约下极少），与 capital_flow max_abs 同类防单位回归。
            if table == "margin_detail" and n and n > 0:
                raw_ratio = db.execute(text(
                    "SELECT SUM(CASE WHEN ABS(rzye) > 100000000 THEN 1 ELSE 0 END) / COUNT(*) "
                    "FROM margin_detail WHERE rzye IS NOT NULL "
                    "AND trade_date >= DATE_SUB(CURDATE(), INTERVAL 14 DAY)"
                )).fetchone()[0]
                if raw_ratio is None or float(raw_ratio) > 0.5:
                    quality_tag = f" ⚠️数据质量异常(近14天{r'%.0f%%' % (float(raw_ratio or 0)*100)}股票rzye>1e8，疑单位错误/未缩放)"
                    status = "⚠️数据质量异常"
                else:
                    quality_tag = f" 质量✅(近14天{r'%.0f%%' % (float(raw_ratio or 0)*100)}股票rzye>1e8)" if raw_ratio is not None else ""
            print(f'  {table:16} {usage}: n={n} days={days} {first_d}→{last_d} '
                  f'重叠formal {ov}/10 {status}{quality_tag}')
        except Exception as exc:
            print(f'  {table:16} {usage}: 查询失败 {str(exc)[:60]}')

    # 资金流因子预测力摘要：统一去重探索口径，并单列发现日之后的 untouched OOS。
    # 旧 r_pb 基线受重复 formal run 放大，不能继续用于“衰减/提升”判断。
    try:
        rows = fetch_dedup_live_formal_capital_flow(
            db,
            canonical_live_forward_run_ids(db),
        )
        rows = [r for r in rows if r['cumulative_inflow_3d_yi'] is not None
                and abs(float(r['cumulative_inflow_3d_yi'] or 0)) > 0.001]
        if len(rows) >= 20:
            y = [1 if r['outcome_label'] == 'success' else 0 for r in rows]
            x = [float(r['cumulative_inflow_3d_yi'] or 0) for r in rows]
            r_pb = point_biserial(x, y)
            pos = [yi for xi, yi in zip(x, y) if xi > 0]
            neg = [yi for xi, yi in zip(x, y) if xi <= 0]
            wr_pos = sum(pos) * 100 / len(pos) if pos else 0
            wr_neg = sum(neg) * 100 / len(neg) if neg else 0
            r_pb_str = f'{r_pb:+.4f}' if r_pb is not None else 'N/A'
            print(f'  资金流因子(3日累计主力净流入): n={len(rows)} r_pb={r_pb_str} | '
                  f'流入>0 WR={wr_pos:.1f}% 流入<=0 WR={wr_neg:.1f}% (Δ{wr_pos-wr_neg:+.1f}pp) | '
                  f'[code+trade_date去重；探索窗口，不与受重复样本污染的旧基线比较]')
        oos = summarize_discovery_oos(rows)
        signal = oos['positive']
        print(f'  资金流独立OOS(发现日{CAPITAL_FLOW_DISCOVERY_DATE}后, 3日流入>0): '
              f'n={signal["n"]} days={signal["trade_days"]} WR={signal["win_rate"]}% '
              f'净期望={signal["net_expectancy"]}% PF={signal["profit_factor"]} | {oos["verdict"]}')
    except Exception as exc:
        print(f'  资金流因子预测力查询失败: {str(exc)[:60]}')

    # 融资融券因子预测力（margin_detail rzmre 变化率 vs outcome）
    # 融资盘（散户杠杆）仅作探索诊断；与资金流一样，未通过独立 OOS 前不得晋级。
    try:
        rows = db.execute(text("""
            SELECT o.outcome_label, md.rzmre
            FROM recommendations r
            JOIN recommendation_runs rr ON r.run_id = rr.run_id
            JOIN recommendation_outcomes o ON o.recommendation_id = r.recommendation_id
            JOIN margin_detail md ON md.code = r.code AND md.trade_date = r.trade_date
            WHERE rr.run_mode='formal' AND o.outcome_label IN ('success','failed')
              AND md.rzmre IS NOT NULL AND md.rzmre > 0
        """)).fetchall()
        if len(rows) >= 20:
            x = [float(r[1] or 0) for r in rows]
            y = [1 if r[0] == 'success' else 0 for r in rows]
            r_pb = point_biserial(x, y)
            r_pb_str = f'{r_pb:+.4f}' if r_pb is not None else 'N/A'
            print(f'  融资融券因子(rzmre绝对值): n={len(rows)} r_pb={r_pb_str} | '
                  f'探索窗口（未切独立 OOS，不作与资金流的晋级比较）')
    except Exception as exc:
        print(f'  融资融券因子预测力查询失败: {str(exc)[:60]}')


def _nearest_rank_p95(values: list[int]) -> int | None:
    """小样本 p95（nearest-rank），避免引入 numpy 依赖。"""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(len(ordered) * 0.95))
    return ordered[rank - 1]


def _fetch_api_p95_seconds(db) -> dict[str, float | int | None] | None:
    """从 api_request_metrics 计算近期 /api/ GET 端点 p95（秒）及伴随诊断量。

    样本不足（<30 条）时返回 None，保持 G3「测量不完整」提示而非小样本误判。
    同时返回样本数与 p99，供 evaluate_g3 判定单点噪声（p99/p95 比值过大）时
    降级为 WARN 而非 FAIL——api_request_metrics 是被动记录前端访问，样本常集中在
    用户浏览的几分钟内，nearest-rank p95 在小样本下对单个异常值极敏感。
    """
    try:
        rows = db.execute(text("""
            SELECT duration_ms FROM api_request_metrics
            WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            ORDER BY created_at DESC LIMIT 2000
        """)).fetchall()
    except Exception:
        return None  # 表尚未创建（旧部署）时静默降级为测量不完整
    values = [float(r[0]) for r in rows if r[0] is not None]
    if len(values) < 30:
        return None
    p95_ms = _nearest_rank_p95([int(round(v)) for v in values])
    if p95_ms is None:
        return None
    import math as _math
    arr = sorted(int(round(v)) for v in values)
    n = len(arr)
    p99_rank = max(1, _math.ceil(0.99 * n))
    p99_ms = arr[min(p99_rank, n) - 1]
    return {
        "p95_seconds": round(p95_ms / 1000.0, 3),
        "sample": n,
        "p99_seconds": round(p99_ms / 1000.0, 3),
    }


def build_north_star_snapshot(db) -> dict[str, dict]:
    """收集并判定 G0-G4；只读，不调用真实 LLM。

    遗留 A-E/D 仍保留为深度诊断，但任务选择只读本快照和 NEXT_ACTION。
    """
    latest_core_date = db.execute(text("SELECT MAX(trade_date) FROM daily_kbars")).scalar()
    core_rows = 0
    if latest_core_date:
        core_rows = int(db.execute(text(
            "SELECT COUNT(*) FROM daily_kbars WHERE trade_date=:d"
        ), {"d": latest_core_date}).scalar() or 0)
    latest_formal_date = db.execute(text("""
        SELECT MAX(r.trade_date) FROM recommendations r
        JOIN recommendation_runs u ON u.run_id=r.run_id
        WHERE u.run_mode='formal' AND u.evaluation_scope='live_forward'
          AND u.status='completed' AND u.data_as_of IS NOT NULL
          AND u.data_as_of<=r.trade_date AND u.source_snapshot_id IS NOT NULL
          AND DATE(DATE_ADD(r.recommended_at, INTERVAL 8 HOUR))=r.trade_date
    """)).scalar()
    orphan_outcomes = int(db.execute(text("""
        SELECT COUNT(*) FROM recommendation_outcomes o
        LEFT JOIN recommendations r ON r.recommendation_id=o.recommendation_id
        WHERE r.recommendation_id IS NULL
    """)).scalar() or 0)
    factor_rows = fetch_dedup_live_formal_capital_flow(
        db,
        canonical_live_forward_run_ids(db),
    )
    factor_keys = [(str(r["code"]), str(r["trade_date"])) for r in factor_rows]
    g0 = evaluate_g0(
        core_rows=core_rows,
        latest_core_date=str(latest_core_date) if latest_core_date else None,
        latest_formal_date=str(latest_formal_date) if latest_formal_date else None,
        orphan_outcomes=orphan_outcomes,
        evidence_keys_unique=len(factor_keys) == len(set(factor_keys)),
    )

    outcome_rows = _fetch_dedup_live_formal(db)
    full = _compute_d_cost(outcome_rows)
    forward = _compute_d_cost(outcome_rows, since_date=FORWARD_EPOCH) if FORWARD_EPOCH else None
    forward_days = len({str(r[1]) for r in outcome_rows
                        if FORWARD_EPOCH and str(r[1]) >= FORWARD_EPOCH})
    version_rows = db.execute(text("""
        SELECT COUNT(DISTINCT u.execution_version),
               SUM(CASE WHEN u.execution_version IS NULL THEN 1 ELSE 0 END)
        FROM recommendations r
        JOIN recommendation_runs u ON u.run_id=r.run_id
        JOIN recommendation_outcomes o ON o.recommendation_id=r.recommendation_id
        WHERE o.outcome_label IN ('success','failed')
          AND {official_scope}
          AND (:epoch IS NULL OR r.trade_date>=:epoch)
    """.format(official_scope=OFFICIAL_SAMPLE_SQL)), {"epoch": FORWARD_EPOCH}).one()
    version_isolated = int(version_rows[0] or 0) == 1 and int(version_rows[1] or 0) == 0
    g1 = evaluate_g1(
        full=full,
        forward=forward,
        forward_trade_days=forward_days,
        version_isolated=version_isolated,
    )

    trade_dates = [str(r[0]) for r in db.execute(text("""
        SELECT DISTINCT trade_date FROM daily_kbars ORDER BY trade_date DESC LIMIT 5
    """)).fetchall()]
    completed_dates = {str(r[0]) for r in db.execute(text("""
        SELECT DISTINCT trade_date FROM recommendation_runs
        WHERE run_mode='formal' AND evaluation_scope='live_forward' AND status='completed'
          AND trade_date IN (SELECT d.trade_date FROM (
              SELECT DISTINCT trade_date FROM daily_kbars ORDER BY trade_date DESC LIMIT 5
          ) d)
    """)).fetchall()}
    missing_formal_dates = [d for d in trade_dates if d not in completed_dates]
    # 安全网补跑漏跑日产出 historical_replay completed run：闭合 G2 断档
    # （与 check_formal_recommendation_gap 同口径，否则安全网认为已修而 G2 永远
    # FAIL 成不可清除假警报），但 replay 不入 OOS（OFFICIAL_SAMPLE_SQL 仍只认
    # live_forward），日期在 G2 summary 中标注保留可见性。
    replay_recovered_dates: list[str] = []
    if missing_formal_dates:
        from sqlalchemy import bindparam
        replay_recovered_dates = [str(r[0]) for r in db.execute(text("""
            SELECT DISTINCT trade_date FROM recommendation_runs
            WHERE run_mode='formal' AND status='completed'
              AND evaluation_scope='historical_replay'
              AND trade_date IN :dates
        """).bindparams(bindparam("dates", expanding=True)),
            {"dates": list(missing_formal_dates)}).fetchall()]
        missing_formal_dates = [d for d in missing_formal_dates if d not in replay_recovered_dates]
    failed_task_rows = [(str(r[0]), r[1]) for r in db.execute(text("""
        SELECT task_id, last_run_at
        FROM scheduled_tasks
        WHERE enabled=1 AND last_status='failed'
    """)).fetchall()]
    stale_running_runs = int(db.execute(text("""
        SELECT COUNT(*) FROM recommendation_runs
        WHERE status='running' AND COALESCE(heartbeat_at, started_at)<DATE_SUB(NOW(), INTERVAL 20 MINUTE)
    """)).scalar() or 0)
    safety_net = db.execute(text("""
        SELECT last_status, last_run_at
        FROM scheduled_tasks
        WHERE task_id='formal_run_safety_net'
    """)).one_or_none()
    failed_scheduler_tasks, recovered_scheduler_tasks = split_recovered_scheduler_failures(
        failed_tasks=failed_task_rows,
        missing_formal_dates=missing_formal_dates,
        stale_running_runs=stale_running_runs,
        safety_net_status=str(safety_net[0]) if safety_net else None,
        safety_net_last_run_at=safety_net[1] if safety_net else None,
    )
    g2 = evaluate_g2(
        missing_formal_dates=missing_formal_dates,
        failed_scheduler_tasks=failed_scheduler_tasks,
        stale_running_runs=stale_running_runs,
        recovered_scheduler_tasks=recovered_scheduler_tasks,
        replay_recovered_dates=replay_recovered_dates,
    )

    runtimes = [int(r[0]) for r in db.execute(text("""
        SELECT TIMESTAMPDIFF(SECOND, started_at, finished_at)
        FROM recommendation_runs
        WHERE run_mode='formal' AND status='completed' AND finished_at IS NOT NULL
          AND universe_count>=3000
        ORDER BY started_at DESC LIMIT 20
    """)).fetchall() if r[0] is not None]
    api_metrics = _fetch_api_p95_seconds(db) or {}
    g3 = evaluate_g3(
        formal_p95_seconds=_nearest_rank_p95(runtimes),
        api_p95_seconds=api_metrics.get("p95_seconds"),
        api_p95_sample=api_metrics.get("sample"),
        api_p99_seconds=api_metrics.get("p99_seconds"),
    )

    candidate_oos = summarize_discovery_oos(factor_rows).get("positive")
    g4 = evaluate_g4(prerequisites=[g0, g2, g3], candidate_oos=candidate_oos)
    return {"G0": g0, "G1": g1, "G2": g2, "G3": g3, "G4": g4}


def print_north_star_snapshot(snapshot: dict[str, dict]) -> None:
    print('=== G0-G4 北极星快照（任务选择入口，L0只读/0 LLM）===')
    for key in ("G0", "G1", "G2", "G3", "G4"):
        item = snapshot[key]
        print(f'{key} [{item["status"]}]: {item["summary"]}')
    print(f'NEXT_ACTION: {choose_next_action(snapshot)}')
    print('--- 以下 A-E/D 为遗留深度诊断，不单独决定任务 ---')


def main() -> None:
    global FORWARD_EPOCH, PL_RATIO_BASELINE
    db = SessionLocal()
    try:
        # D 项基线口径守卫：启动时一次性解析并显式暴露结果，避免「基线恒为 None →
        # check_d_rule_coverage / 前瞻验证护栏永久短路」这类静默失效（L-002 / L-094）。
        _baseline_res = print_canonical_baseline_status()
        if _baseline_res["ok"]:
            # 基线 PF 为毛口径；_print_low_score_line_pollution 的 clean 块只把它当
            # 「是否达标」参考位（其 Δ 需同口径 WR 基线，故仍不参与相减）。
            PL_RATIO_BASELINE = _baseline_res["baseline"]["profit_factor"]
        FORWARD_EPOCH = _resolve_forward_epoch(db)
        print_north_star_snapshot(build_north_star_snapshot(db))
        check_a_item(db)
        check_b_item(db)
        hit_skills = check_c_item(db)
        check_e_item(db, hit_skills)
        check_d_item(db)
        check_auxiliary_factor_data(db)
        check_scheduler_health(db)
        check_registry_diagnostics(db)
        check_backtest_consistency(db)
    finally:
        db.close()


if __name__ == '__main__':
    main()
