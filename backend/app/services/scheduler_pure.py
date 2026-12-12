"""Pure helpers extracted from app.services.scheduler_service (no monkeypatched names; re-exported there)."""
from __future__ import annotations
import asyncio
import json
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from sqlalchemy import select
from app.db.session import SessionLocal
from app.models.tables import RecommendationRun, ScheduledTask, ScheduledTaskRun
from app.services.cost_service import finish_task_run, serialize_scheduled_task_run, start_task_run
from app.engine.trading_calendar import latest_allowed_bar_date as _latest_allowed_bar_date
from app.engine.trading_calendar import previous_weekday
from app.services.registry.data_source import DATA_SOURCE_LOCAL_POOL
import logging

logger = logging.getLogger('app.services.scheduler_service')


_running_lock = threading.Lock()


_running_tasks: set[str] = set()


TASK_TYPE_FORMAL_SAFETY_NET = "formal_safety_net"


TASK_TYPE_STRATEGY_EXPOSURE_RUN = "strategy_exposure_run"


TASK_TYPE_OUTCOME_LABEL = "outcome_label"


MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID = "manual_data_health_remediation"


SAFETY_NET_TASK_ID = "formal_run_safety_net"


# Kept as a compatibility/export constant for callers that display the old
# retry budget.  Missing trading sessions are no longer abandoned permanently
# after this many failed runs; the safety net suppresses only an in-flight retry.
SAFETY_NET_MAX_ATTEMPTS = 3


POSTCLOSE_PIPELINE_TASK_ID = "post_sync_formal_recommendation"


POSTCLOSE_LATE_DATA_REPAIR_TASK_ID = "postclose_late_data_repair"


# 工作日使用 mon-fri，避免不同 cron 实现对数字星期的解释差异。
# 与标准 crontab 的 0=Sunday 差一天，"1-5" 会被解析成「周二到周六」——周一永不触发、
# 周六反而跑。名称形式在两种语义下都无歧义，是唯一安全写法。
# 21:30：必须晚于 21:00 晚间补数。就绪闸门要求 index_daily / limit_up_board 覆盖当日，
# 而这两张表由 21:00 补数任务自己写入（实测 index_daily 入库 21:02~21:04，补数整体
# 230~1012s 结束）。旧的 17:35 早于数据到齐两小时，有界重试 19:02 耗尽，近两周
# 27 failed / 6 completed，每天的票实际由补数任务内的 late_repick 产出（L-208）。
# 排在补数之后，主路径自己就能过闸门，late_repick 退回真正的兜底角色。
POSTCLOSE_PIPELINE_CRON = "30 21 * * mon-fri"


POSTCLOSE_LATE_DATA_REPAIR_CRON = "0 21 * * mon-fri"


LEGACY_POSTCLOSE_TASK_IDS = (
    "postclose_quote_refresh",
    "postclose_daily_kbar_batch",
    "postclose_data_health_remediation",
    "postclose_auxiliary_data_sync",
    "postclose_outcome_label",
)


# 仅这两类当日辅助数据存在盘后上游延迟，允许交给 Prefect 有界重试。
# daily_kbar/stock_quote 以及历史覆盖缺口都属于硬阻断，不能靠重复刷新掩盖。
_RECOVERABLE_POSTCLOSE_AUX_TABLES = frozenset({"index_daily", "limit_up_board"})


class RetryablePostcloseReadinessError(RuntimeError):
    """盘后辅助数据尚未发布；由 Prefect 在新短会话中有界重试。"""

    def __init__(self, result: dict[str, Any]):
        self.result = result
        super().__init__(str(result.get("summary_text") or "盘后辅助数据暂未就绪"))


# 已退役：策略曝光补跑（experiment 模式样本补齐，2026-10-19 移除）。保留 ID 仅用于启动时禁用旧行
# 与识别历史 task_run；21:30 盘后流水线已为每个现役策略独立出 formal 票，正式 KPI 只认 formal。
EXPOSURE_TASK_ID = "strategy_exposure_run"


# [中线] mid-block-trade-premium 盘前备份出票：主触发是 21:00 晚间补数钩子；
# 若 Tushare 大宗交易发布延迟/21:00 任务失败，08:03 再对上一交易日补跑一次（幂等）。
TASK_TYPE_BLOCK_TRADE_BACKUP = "midterm_block_trade_backup"
BLOCK_TRADE_BACKUP_TASK_ID = "midterm_block_trade_premarket"
BLOCK_TRADE_BACKUP_CRON = "3 8 * * mon-fri"  # 周一到周五 08:03（开盘前，T=上一交易日）
TASK_TYPE_DATA_FRESHNESS_CHECK = "data_freshness_check"
DATA_FRESHNESS_TASK_ID = "data_freshness_check_daily"
# 股票身份（stocks + stock_metadata_history）每日增量刷新：08:10 盘前一次（新股 / ST 戴帽摘帽通常前一晚公告），
# 17:10 盘后一次（在 21:00 晚间补数与 21:30 出票之前补齐当天新股，让日更和对账看到最新身份）。只读上游、只写 stocks / 元数据区间。
TASK_TYPE_STOCK_IDENTITY_REFRESH = "stock_identity_refresh"
STOCK_IDENTITY_TASK_ID = "stock_identity_refresh_daily"
STOCK_IDENTITY_CRON = "10 8,17 * * mon-fri"
# 策略版本回测画像补跑：策略出新版本后 current_target 的 strategy_version 变了，旧版本画像不能跨版本复用，
# 页面会一直 pending_backtest（2026-10-25 审计：5 个短线策略里 4 个）。每个交易日 19:40（收盘后、
# 21:00 晚间补数之前的空档）只给「没有任何可用画像」的当前版本补跑，每次最多 1 个，避免 16GB 内存下批量回测。
TASK_TYPE_STRATEGY_PROFILE_REFRESH = "strategy_profile_refresh"
STRATEGY_PROFILE_TASK_ID = "strategy_profile_refresh_daily"
STRATEGY_PROFILE_CRON = "40 19 * * mon-fri"
DATA_FRESHNESS_CRON = "50 21 * * mon-fri"  # 周一到周五 21:50：晚于 21:00 补数与 21:30 出票，避免同刻抢队列
# 统一数据质量巡检（data_quality_monitor：数据库表 + data/ 文件数据集 + research 静态文件 + 调度/日志静默失败，只读）：
# 盘前 08:50（隔夜失败/停更在开盘前暴露）、22:50（21:00 补数、21:30 出票、22:15 watchdog 之后验收；
# 22:50 也是 daily_output_check.OUTPUT_DEADLINE，从这一轮起当天没出齐票才报红）。
# 21:50 的 data_freshness 已经覆盖「晚间补数是否到齐」，质量巡检再早于补跑只会把已修好的项记成红
# （2026-11-23 实测：21:40 记红，22:43 自愈补跑后转绿，看板挂着一整夜）。
DATA_QUALITY_CHECKS = (
    ("data_quality_check_morning", "盘前数据质量巡检（只读：文件数据集/research 文件/调度/日志）", "50 8 * * mon-fri"),
    ("data_quality_check_evening", "晚间补数后数据质量验收（只读）", "50 22 * * mon-fri"),
)
# 数据健康分每日快照：22:55（21:00 晚间补数、21:30 出票、22:15 watchdog 与 22:50 出票截止之后）重跑一次统一巡检，按页面同一公式算分，
# 连同红/黄项、当天盘后出票是否成功存一行，供近 20 个交易日均值 / 出票成功率（data_health_snapshot）。
# 原 18:40 取样时当日指数日线/涨停板还没入库、出票也还没补跑，original 恒为失败项，快照只能靠次日
# 08:55 的 recheck 修正（2026-11-22 审计 P0②；2026-11-23 体检确认数据入库在 21:02 之后）。
TASK_TYPE_DATA_HEALTH_SNAPSHOT = "data_health_snapshot"
DATA_HEALTH_SNAPSHOT_TASK_ID = "data_health_snapshot_daily"
DATA_HEALTH_SNAPSHOT_CRON = "55 22 * * mon-fri"
# 次日复核：只写复核字段（大宗交易约 21:00 才发布，08:03 盘前备份出票后再核对）。08:55 而不是 08:50，
# 错开 08:50 的盘前数据质量巡检，避免两次巡检同时写报告。
DATA_HEALTH_RECHECK_TASK_ID = "data_health_snapshot_recheck"
DATA_HEALTH_RECHECK_CRON = "55 8 * * mon-fri"
# 现役策略近12个月指标每月滚动重算（rolling_r12）：每个交易日 22:30 触发，本月已算过就跳过，
# 所以实际是每月第一个交易日晚上算一次（失败次日自动再试）。避开 09:15–15:05 交易时段，也在 21:00 晚间补数与 21:30 出票之后。
TASK_TYPE_ROLLING_R12 = "rolling_r12_recompute"
ROLLING_R12_TASK_ID = "rolling_r12_monthly"
ROLLING_R12_CRON = "30 22 * * mon-fri"

# 每月 03:20 执行一次。机器休眠或作业失败时，后续夜间继续尝试。
TASK_TYPE_BACKTEST_ARTIFACT_PRUNE = "backtest_artifact_prune"
BACKTEST_ARTIFACT_PRUNE_TASK_ID = "backtest_artifact_prune_monthly"
BACKTEST_ARTIFACT_PRUNE_CRON = "20 3 * * *"

# 研究缓存日更（开盘啦涨停榜 kpl_list，data/research_cache/kpl_list/kpl_YYYY.parquet）。
# 上游当日榜单发布时间不固定（实测 16:00 之后、常常 22:20 仍返回空、有时到 23:30 之后才出），此前没有任何
# 定时任务调用 fetch_kpl_list.py，只能靠手工补，缓存一度停在 10-21（滞后 15 个交易日），巡检长期挂黄。
# 23:30 跑（在 21:00 晚间补数、21:30 出票与 22:15 watchdog 补跑之后）。脚本自带断点：已有日期跳过、空日记 _empty_days.txt；
# 任务层把「当日上游仍为空」记成 skipped_empty 而不是 completed，避免「成功但没数据」的静默失败。
TASK_TYPE_RESEARCH_CACHE_REFRESH = "research_cache_refresh"
KPL_LIST_TASK_ID = "research_kpl_list_daily"
KPL_LIST_CRON = "30 23 * * mon-fri"

# 市场级波动率 QVIX（落在 index_daily 的 QVIX50.SH / QVIX300.SH / QVIX300IDX.SH 三行）。
# rsi6-capitulation 的「价格恐慌 OR QVIX 尖峰」双门里，QVIX 一支长期失效：2026-11-23 体检发现数据停在
# 11-13（缺 8 个交易日），backfill_qvix.py 自己的注释就是「默认不挂常驻定时任务」，巡检也不覆盖它
# （data_quality_monitor.INDEX_CODES 只有 6 个真实指数）——于是策略静默降级成「仅价格门」而无人知道。
# 上游 akshare 无 token、收盘后即可取；21:10 在 21:00 晚间补数之后、出票补跑之前增量同步最近 10 天。
TASK_TYPE_QVIX_REFRESH = "qvix_refresh"
QVIX_TASK_ID = "qvix_daily_refresh"
QVIX_CRON = "10 21 * * mon-fri"

# 周度基本面快照 data/midterm/basic_<年>.parquet（线上 小盘高股息 / 小盘低市销率 / 红利低波 会读它）。
# 此前只由 scripts/midterm/backfill_longterm.py 手动跑：2026-11-23 体检发现停在 11-11（滞后 8 个交易日，
# 巡检允许 5），而同一批「研究 parquet」里其余几张已由 21:00 晚补后的重导覆盖。该脚本的 basic_full 阶段
# 带 STATE 断点、只补缺失日期（weekly=True），增量调用很轻；周六 10:00 跑一次，避开交易时段与上游配额高峰。
# 周六恒为非交易日，_execute_task 的休市闸门会把每个周六的计划触发记成 skipped（2026-12-05 / 12-12 两次
# 记录均为「非交易日跳过」），任务自注册以来一次都没真正执行。脚本自己按 trade_cal 取交易日，所以
# TASK_TYPE_MIDTERM_BASIC_SNAPSHOT 与 backtest_artifact_prune 一样不受休市闸门约束。
TASK_TYPE_MIDTERM_BASIC_SNAPSHOT = "midterm_basic_snapshot"
MIDTERM_BASIC_TASK_ID = "midterm_basic_snapshot_weekly"
MIDTERM_BASIC_CRON = "0 10 * * sat"
# 不受「非交易日跳过」闸门约束的任务类型：这些任务自身按日历决定取哪些日期（backtest_artifact_prune
# 按自然月、midterm_basic_snapshot_weekly 按 trade_cal 的周末交易日），计划日休市不影响其正确性。
SCHEDULE_GATE_EXEMPT_TASK_TYPES = frozenset({
    TASK_TYPE_BACKTEST_ARTIFACT_PRUNE,
    TASK_TYPE_MIDTERM_BASIC_SNAPSHOT,
})


# ── 盘中锁利影子链路（只记录不交易，见 intraday_lock_service）────────────────
# 调度时机由 outcome 出入场时序决定（见 outcome_simulation.py §51-53 + T+1 锁仓）：
# 盘后推荐（post_sync_formal_recommendation 21:30）→ T+1 入场（当天锁仓不可卖，
# outcome 暂记 provisional=今收占位）→ T+2 才是首个可卖日。因此：
#   create  每日 09:20 盘前建监控，目标=trade_date 为前天（T+2）的已入场持仓
#           —— 昨天入场、今天首个可卖日，正是盘中冲高回落的高发日；
#   poll    交易时段每 5min 由 Prefect intraday-lock-poll flow 轮询，
#           内部自判交易时段+交易日，跨过午休，无需 cron 罗列交易时刻；
#   settle  每日 17:40 盘后回填今日触发信号的 post_trigger 走势 + 当时实际出场占位
#           （持仓未结时占位=provisional 今收；待 outcome 翻新为真实 exit 后重算 lock_delta）。
TASK_TYPE_INTRADAY_LOCK_SHADOW = "intraday_lock_shadow"


LOCK_CREATE_TASK_ID = "intraday_lock_create_monitors"


LOCK_CREATE_CRON = "20 9 * * mon-fri"   # 盘前 09:20 建监控（当天首个可卖日持仓）


LOCK_SETTLE_TASK_ID = "intraday_lock_settle_signals"


LOCK_SETTLE_CRON = "40 17 * * mon-fri"  # 盘后 17:40 回填（当日K已就绪，outcome 占位可读）


# 盘中轮询间隔（秒）：与 stk_mins 5min 频率对齐。
LOCK_POLL_INTERVAL_SECONDS = 300


def _is_task_running(task_id: str) -> bool:
    with _running_lock:
        return task_id in _running_tasks


def _mark_running_memory(task_id: str) -> None:
    with _running_lock:
        _running_tasks.add(task_id)


def _try_mark_running_memory(task_id: str) -> bool:
    with _running_lock:
        if task_id in _running_tasks:
            return False
        _running_tasks.add(task_id)
        return True


def _mark_done_memory(task_id: str) -> None:
    with _running_lock:
        _running_tasks.discard(task_id)


def _postclose_pipeline_payload(existing: dict[str, Any] | None = None) -> dict[str, Any]:
    from app.services.data_gap_remediation_service import (
        AUXILIARY_REMEDIATION_TABLES,
        HEALTH_REMEDIATION_TABLES,
    )

    payload = dict(existing or {})
    payload.update(
        {
            "pre_run_full_sync": True,
            "sync_scope": "all",
            "run_name": payload.get("run_name") or "盘后全量同步后正式推荐",
            "run_mode": "formal",
            # 同步和健康闸门已在推荐前完成；正式推荐只读本地池，
            # 避免 local_pool_preferred 在查询阶段再次访问上游。
            "data_source": DATA_SOURCE_LOCAL_POOL,
            "risk_template": payload.get("risk_template") or "balanced",
            "score_line": float(payload.get("score_line") or 72),
            "output_count": int(payload.get("output_count") or 6),
            "skip_aux_refresh": True,
            # 两份清单从服务侧权威定义派生，不写字面量：往 DEFAULT_REMEDIABLE_TABLES
            # 新登记可修复项时自动生效，避免自动作业规划不出动作（L-150）。
            "health_remediation_tables": list(HEALTH_REMEDIATION_TABLES),
            "auxiliary_remediation_tables": list(AUXILIARY_REMEDIATION_TABLES),
            "health_post_diagnosis": True,
            "auxiliary_post_diagnosis": False,
            "horizon_days": int(payload.get("horizon_days") or 5),
            "recommendation_wait_timeout_seconds": int(
                payload.get("recommendation_wait_timeout_seconds") or 3600
            ),
        }
    )
    return payload


def _late_data_repair_payload(existing: dict[str, Any] | None = None) -> dict[str, Any]:
    from app.services.data_gap_remediation_service import (
        AUXILIARY_REMEDIATION_TABLES,
        HEALTH_REMEDIATION_TABLES,
    )

    payload = dict(existing or {})
    payload.update(
        {
            "sync_scope": "all",
            # 与盘后推荐同一口径，从服务侧权威定义派生（L-150）。
            "health_remediation_tables": list(HEALTH_REMEDIATION_TABLES),
            "auxiliary_remediation_tables": list(AUXILIARY_REMEDIATION_TABLES),
            "health_post_diagnosis": True,
            "auxiliary_post_diagnosis": False,
        }
    )
    return payload


# 安全网任务 cron（每日 08:30 检查最近 5 个交易日的 formal 缺口并补跑）。
SAFETY_NET_CRON = "30 8 * * mon-fri"


# 无可运行策略（全部禁用/退役）时抛出的错误文案。
# 这是「预期跳过」而非「故障」：定时任务不应因此污染 ERROR 日志或标记为 failed。
_NO_RUNNABLE_SKILL_MSG = "没有可运行的 Skill"


def _recommendation_run_error_to_skip(task_id: str, payload: dict, exc: Exception) -> dict | None:
    """将『无可用 Skill』的 ValueError 转化为优雅跳过结果。

    返回 skip 结果 dict（调用方应直接使用），或 None（表示异常需继续抛出）。
    仅匹配无可用 Skill 这一特定、可预期的配置态；其它 ValueError 一律透传。
    """
    if isinstance(exc, ValueError) and _NO_RUNNABLE_SKILL_MSG in str(exc):
        logger.warning(
            "调度任务 %s 跳过：无可用(已启用) Skill，属预期跳过而非故障",
            task_id,
        )
        return {
            "status": "skipped",
            "skipped": True,
            "summary_text": "无可用 Skill（已禁用/退役），已跳过",
        }
    return None


def _default_data_health_remediation_payload(payload: dict) -> dict:
    from app.services.data_gap_remediation_service import DEFAULT_DAILY_KBAR_CODE_LIMIT, DEFAULT_REMEDIABLE_TABLES

    return {
        "target_tables": payload.get("target_tables") or list(DEFAULT_REMEDIABLE_TABLES),
        "capital_flow_code_limit": int(payload.get("capital_flow_code_limit", 200)),
        "daily_kbar_code_limit": int(payload.get("daily_kbar_code_limit", DEFAULT_DAILY_KBAR_CODE_LIMIT)),
        "minute_kbar_code_limit": int(payload.get("minute_kbar_code_limit", 300)),
        "post_diagnosis": bool(payload.get("post_diagnosis", True)),
    }


def _data_health_remediation_summary(result: dict) -> str:
    actions = result.get("actions") if isinstance(result, dict) else None
    action_count = len(actions) if isinstance(actions, list) else 0
    summary = result.get("action_summary") or {} if isinstance(result, dict) else {}
    failed_count = int(summary.get("failed_count") or 0)
    empty_count = int(summary.get("empty_count") or 0)
    comparison = result.get("comparison") if isinstance(result, dict) else None
    empty_suffix = f"，空结果待重试 {empty_count}" if empty_count else ""
    # 结果状态是 partial_failed / failed 而 action 计数为 0 时（失败发生在 action 之外），摘要不能写「失败 0」
    result_status = str(result.get("status") or "") if isinstance(result, dict) else ""
    if result_status in {"partial_failed", "failed"} and not failed_count:
        failed_count = 1
        empty_suffix += f"（状态 {result_status}，失败发生在 action 之外）"
    if isinstance(comparison, dict) and comparison.get("status") != "skipped":
        resolved = int(comparison.get("resolved_missing_day_count") or 0)
        target = int(comparison.get("target_missing_day_count") or 0)
        unresolved = int(comparison.get("unresolved_missing_day_count") or 0)
        unresolved_suffix = f"，仍缺 {unresolved}" if unresolved else ""
        return f"数据补数完成 {action_count} 项，修复缺口 {resolved}/{target}{unresolved_suffix}，失败 {failed_count}{empty_suffix}"
    return f"数据补数完成 {action_count} 项，失败 {failed_count}{empty_suffix}"


# Restored helpers (dropped by 9c308a6 while still referenced -> NameError at runtime).
def _default_sync_scope(task_type: str) -> str:
    if task_type == "data_backfill":
        return "daily_bars"
    if task_type == "pool_refresh":
        return "quotes"
    return "all"


def _parse_backfill_stdout(stdout: str) -> dict:
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    parsed_scope = _parse_stats_line(next((line for line in lines if line.startswith("scope=")), ""))
    parsed_result = _parse_stats_line(next((line for line in reversed(lines) if line.startswith("processed=")), ""))
    processed = _to_int(parsed_result.get("processed"))
    persisted = _to_int(parsed_result.get("persisted"))
    short_history = _to_int(parsed_result.get("short_history"))
    failed = _to_int(parsed_result.get("failed"))
    summary_text = (
        f"处理 {processed}，入库 {persisted}，短历史 {short_history}，失败 {failed}"
        if processed is not None
        else (lines[-1] if lines else "日K回填完成")
    )
    return {
        "scope": parsed_scope.get("scope"),
        "universe": _to_int(parsed_scope.get("universe")),
        "ready_or_progress": _to_int(parsed_scope.get("ready_or_progress")),
        "pending": _to_int(parsed_scope.get("pending")),
        "processed": processed,
        "persisted": persisted,
        "short_history": short_history,
        "failed": failed,
        "elapsed_seconds": _to_float(parsed_result.get("elapsed")),
        "stdout_tail": "\n".join(lines[-10:]),
        "summary_text": summary_text,
    }


def _parse_stats_line(line: str) -> dict[str, str]:
    if not line:
        return {}
    parts: dict[str, str] = {}
    for token in line.replace("|", " ").split():
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        parts[key.strip()] = value.strip()
    return parts


def _to_int(value: str | None) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def _to_float(value: str | None) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value.rstrip("s"))
    except ValueError:
        return None


# 已知的长期数据源缺口：上游永久无权限或接口长期不可用，且已有替代来源。
# 这些数据集失败只告警（status=known_gap），不再把整次补数任务记为 partial_failed；
# 其余数据集失败（含可重试的覆盖不足）仍按 failed 处理。
_KNOWN_AUX_SOURCE_GAPS: dict[str, str] = {
    "share_float": "promax share_float invalid_params、官方无权限；改由 xiaoshi restricted_unlock 兜底",
    "broker_recommend": "promax invalid_params、官方无权限，已从这两源路由排除；仅 quantdata 可用但该源在数据源管理中停用（未被任何策略使用）",
}


# 已知长期缺口中耗时显著的数据集（实测 2026-10-15：holder_trade 单独约 17.5s，结果恒为 0 行失败）。
# 非周一跳过（DB 输出不变：失败时本就 0 行写入）；周一照常请求，用于发现上游恢复。
# 2026-10-19：holder_trade 修复（contract 接受上游 11 字段 schema）后移出已知缺口，每日照常请求、失败如实计失败；
# news_announcement 同日修复（raw 快照路径接 akshare 备源），也移出。
_SLOW_KNOWN_GAPS: frozenset[str] = frozenset()


def _skip_slow_known_gaps(datasets: tuple[str, ...], trade_date: str) -> tuple[tuple[str, ...], list[str]]:
    from datetime import date as _date

    try:
        probe_day = _date.fromisoformat(str(trade_date)[:10]).weekday() == 0
    except ValueError:
        probe_day = True
    if probe_day:
        return datasets, []
    skipped = [d for d in datasets if d in _SLOW_KNOWN_GAPS and d in _KNOWN_AUX_SOURCE_GAPS]
    return tuple(d for d in datasets if d not in skipped), skipped


_SNAPSHOT_FALLBACK_CODES = frozenset({"snapshot_publish_blocked", "snapshot_pointer_missing"})
# 「上游当日尚未全量发布」的覆盖不足：系统已问遍启用的源、仍只拿到一部分，
# 且该日已在待补清单里等下一周期重试。它不是取数/写入失败。
_COVERAGE_PENDING_CODE = "coverage_insufficient"
# 自带「待补清单 + 下周期重试」的数据集：覆盖不足时由 margin_detail_fill 跟进，
# 不把整条补数流水线记成失败。判定见 margin_detail_fill.upstream_pending。
_AUX_FILL_PENDING_DATASETS = frozenset({"margin_detail"})


def _error_code(error) -> str:
    code = getattr(error, "code", error)
    return str(getattr(code, "value", code))


def _batch_sync_item_status(dataset_key: str, errors, *, fallback_covered: bool = False,
                            upstream_pending: bool = False) -> str:
    if not errors:
        return "success"
    # 事件快照指针缺失（主源熔断）但 MySQL 主表当日行数已达下限：兜底数据可用，
    # 记 degraded 而不是 failed，避免每晚把整条补数流水线标成 partial_failed。
    if fallback_covered and all(_error_code(error) in _SNAPSHOT_FALLBACK_CODES for error in errors):
        return "degraded"
    # 覆盖不足 + 该日已在待补清单且最近一次补缺是「问遍启用源仍不全」（2026-12-11 两融：
    # teajoin 与东财都只发沪市 2020 行、深交所原始报表 0 行）：记 pending_upstream，
    # 整条流水线不再因此变 partial_failed；db:margin_detail 红项照常如实计红。
    if upstream_pending and all(_error_code(error) == _COVERAGE_PENDING_CODE for error in errors):
        return "pending_upstream"
    return "known_gap" if dataset_key in _KNOWN_AUX_SOURCE_GAPS else "failed"


def _task_result_status(result: dict | None) -> str:
    if not isinstance(result, dict):
        return "completed"
    status = str(result.get("status") or "").strip()
    if status == "skipped":
        return "skipped"
    if status == "completed_post_diagnosis_failed":
        return "partial_completed"
    if status in {"failed", "partial_failed", "partial_completed", "diagnosis_failed", "post_diagnosis_failed"}:
        return status
    step_statuses = [
        str(step.get("status") or "").strip()
        for step in (result.get("steps") or [])
        if isinstance(step, dict)
    ]
    if any(status == "failed" for status in step_statuses):
        return "failed"
    if any(status in {"partial_failed", "diagnosis_failed", "post_diagnosis_failed"} for status in step_statuses):
        return "partial_failed"
    if any(status in {"partial_completed", "completed_post_diagnosis_failed"} for status in step_statuses):
        return "partial_completed"
    if any(_action_summary_count(result.get(key), "empty_count") for key in ("daily_kbar_batch", "health_remediation", "auxiliary")):
        return "partial_completed"
    return "completed"


def _task_result_error(result: dict | None) -> str | None:
    """Preserve a returned failure's cause in scheduler lifecycle columns.

    Pipeline stages intentionally return structured ``status=failed`` results so
    completed sync/readiness evidence is not lost.  Treating that as a normal
    return previously left ``scheduled_tasks.last_error`` empty, making the next
    recovery pass unable to distinguish a data gate from a worker timeout.
    """
    if _task_result_status(result) not in {
        "failed",
        "partial_failed",
        "diagnosis_failed",
        "post_diagnosis_failed",
    }:
        return None
    if not isinstance(result, dict):
        return None
    return str(result.get("error") or result.get("summary_text") or "调度任务返回失败")


def _sync_step_summary(label: str, result: dict) -> str:
    summary = result.get("action_summary") or {}
    completed = int(summary.get("completed_count") or 0)
    failed = int(summary.get("failed_count") or 0)
    empty = int(summary.get("empty_count") or 0)
    skipped = int(summary.get("skipped_count") or 0)
    parts = [f"{label} {completed}"]
    if empty:
        parts.append(f"空结果待重试 {empty}")
    if skipped:
        parts.append(f"跳过 {skipped}")
    # batch_sync 数据集级失败（如 margin_detail fetch_failed）不进 action_summary；之前状态
    # partial_failed 而摘要写"失败 0"。这里把失败/已知缺口/待上游补发数据集如实列出
    # （known_gap 与 pending_upstream 不计失败）。
    batch = result.get("batch_sync") if isinstance(result.get("batch_sync"), dict) else {}
    failed_sets = sorted(k for k, v in batch.items() if isinstance(v, dict) and v.get("status") == "failed")
    known_sets = sorted(k for k, v in batch.items() if isinstance(v, dict) and v.get("status") == "known_gap")
    pending_sets = sorted(k for k, v in batch.items() if isinstance(v, dict) and v.get("status") == "pending_upstream")
    step_bad = str(result.get("status") or "") in {"partial_failed", "failed"} and not (failed or failed_sets)
    parts.append(f"失败 {failed + len(failed_sets) + (1 if step_bad else 0)}")
    text = " / ".join(parts)
    if step_bad:
        text += f"（步骤状态 {result.get('status')}，失败发生在 action 之外）"
    if failed_sets:
        text += f"（失败数据集: {','.join(failed_sets)}）"
    if known_sets:
        text += f"（已知缺口不计失败: {','.join(known_sets)}）"
    if pending_sets:
        text += f"（上游未发全、待补不计失败: {','.join(pending_sets)}）"
    return text


def _action_summary_count(result: object, key: str) -> int:
    if not isinstance(result, dict):
        return 0
    summary = result.get("action_summary")
    if not isinstance(summary, dict):
        return 0
    return int(summary.get(key) or 0)


# 按 trade_date 批量拉取的数据集：state_adapters 对这些数据集用
# pro.xxx(trade_date=target) 一次拉全市场，天然支持逐日回填。
# 排除事件型/月度型/季频数据集（broker_recommend/holder_number/fina_indicator/
# pledge_stat/share_float/holder_trade/news_announcement/auction），它们不适合
# 也不需要按交易日逐日批量回填。auction 受 API 权限限制，单独跳过。
_AUXILIARY_TRADE_DATE_BATCH_DATASETS = (
    "limit_up_board",
    "concept_sector",
    "concept_sector_stock",
    "capital_flow",
    "dragon_tiger",
    "margin_detail",
    "hsgt_flow",
    "hsgt_top10",
    "block_trade",
)


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        import math
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _classify_postclose_blockers(
    readiness: dict[str, Any],
    *,
    trade_date: str,
) -> dict[str, Any]:
    """按结构化契约区分可恢复的当日辅助缺口与硬阻断。

    仅 ``table_not_current`` 不足以证明是发布滞后；同一辅助表还必须有最近覆盖
    诊断，且明确显示唯一缺失日期就是本次 ``trade_date``。
    """
    details = list(readiness.get("blocker_details") or [])
    if not details:
        return {
            "recoverable_tables": [],
            "hard_blockers": [
                {
                    "code": "unstructured_blocker",
                    "message": message,
                }
                for message in (readiness.get("blockers") or ["未知数据健康问题"])
            ],
        }

    by_table: dict[str, list[dict[str, Any]]] = {}
    hard_blockers: list[dict[str, Any]] = []
    for detail in details:
        table = str(detail.get("table") or "")
        if not table:
            hard_blockers.append(detail)
            continue
        by_table.setdefault(table, []).append(detail)

    recoverable_tables: list[str] = []
    for table, table_details in by_table.items():
        current_detail = next(
            (
                detail
                for detail in table_details
                if detail.get("code") == "table_not_current"
                and str(detail.get("expected_trade_date") or "") == trade_date
            ),
            None,
        )
        coverage_detail = next(
            (
                detail
                for detail in table_details
                if detail.get("code") == "recent_coverage_gap"
                and str(detail.get("expected_trade_date") or "") == trade_date
                and set(detail.get("missing_dates") or []) == {trade_date}
                and not detail.get("incomplete_dates")
            ),
            None,
        )
        allowed_codes = {"table_not_current", "recent_coverage_gap"}
        only_expected_codes = all(detail.get("code") in allowed_codes for detail in table_details)
        if (
            table in _RECOVERABLE_POSTCLOSE_AUX_TABLES
            and current_detail is not None
            and coverage_detail is not None
            and only_expected_codes
        ):
            recoverable_tables.append(table)
        else:
            hard_blockers.extend(table_details)

    return {
        "recoverable_tables": sorted(recoverable_tables),
        "hard_blockers": hard_blockers,
    }


# 单策略独立运行：同时最多并发几个全市场扫描子进程（避免 CPU 争用/心跳超时）。
STANDALONE_BATCH_SIZE = 4
