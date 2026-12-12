"""ScheduledTask 业务执行函数；进程编排由 Prefect 独占。

本模块不创建 scheduler、worker 或后台调度线程。
支持任务类型:
  - data_sync: 同步行情数据（刷新报价池 + 按日批量日K + 健康补数 + 辅助数据）
  - recommendation_run: 执行推荐流水线（单策略独立正式推荐）
  - midterm_block_trade_backup: 08:03 盘前大宗交易溢价备份出票（主触发为 21:00 晚间补数钩子）
"""

from __future__ import annotations

import asyncio
import json
import os
import datetime as _dt_mod
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select, text

from app.db.session import SessionLocal
from app.models.tables import (
    RecommendationRun,
    ScheduledTask,
    ScheduledTaskRun,
)
from app.services.cost_service import finish_task_run, serialize_scheduled_task_run, start_task_run
from app.engine.trading_calendar import latest_allowed_bar_date as _latest_allowed_bar_date
from app.engine.trading_calendar import previous_weekday
from app.services.registry.data_source import (
    DATA_SOURCE_LOCAL_POOL,
    DEFAULT_RECOMMENDATION_DATA_SOURCE,
)
from app.services.scheduler_pure import (  # noqa: F401,E402  re-export (split)
    BACKTEST_ARTIFACT_PRUNE_CRON,
    BACKTEST_ARTIFACT_PRUNE_TASK_ID,
    BLOCK_TRADE_BACKUP_CRON,
    DATA_FRESHNESS_CRON,
    DATA_QUALITY_CHECKS,
    DATA_FRESHNESS_TASK_ID,
    STOCK_IDENTITY_CRON,
    STOCK_IDENTITY_TASK_ID,
    STRATEGY_PROFILE_CRON,
    STRATEGY_PROFILE_TASK_ID,
    TASK_TYPE_STRATEGY_PROFILE_REFRESH,
    DATA_HEALTH_RECHECK_CRON,
    DATA_HEALTH_RECHECK_TASK_ID,
    DATA_HEALTH_SNAPSHOT_CRON,
    DATA_HEALTH_SNAPSHOT_TASK_ID,
    TASK_TYPE_DATA_HEALTH_SNAPSHOT,
    TASK_TYPE_BACKTEST_ARTIFACT_PRUNE,
    SCHEDULE_GATE_EXEMPT_TASK_TYPES,
    ROLLING_R12_CRON,
    ROLLING_R12_TASK_ID,
    TASK_TYPE_ROLLING_R12,
    KPL_LIST_CRON,
    KPL_LIST_TASK_ID,
    TASK_TYPE_RESEARCH_CACHE_REFRESH,
    TASK_TYPE_QVIX_REFRESH,
    QVIX_CRON,
    QVIX_TASK_ID,
    TASK_TYPE_MIDTERM_BASIC_SNAPSHOT,
    MIDTERM_BASIC_CRON,
    MIDTERM_BASIC_TASK_ID,
    TASK_TYPE_DATA_FRESHNESS_CHECK,
    TASK_TYPE_STOCK_IDENTITY_REFRESH,
    BLOCK_TRADE_BACKUP_TASK_ID,
    TASK_TYPE_BLOCK_TRADE_BACKUP,
    EXPOSURE_TASK_ID,
    LEGACY_POSTCLOSE_TASK_IDS,
    LOCK_CREATE_CRON,
    LOCK_CREATE_TASK_ID,
    LOCK_POLL_INTERVAL_SECONDS,
    LOCK_SETTLE_CRON,
    LOCK_SETTLE_TASK_ID,
    MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID,
    POSTCLOSE_LATE_DATA_REPAIR_CRON,
    POSTCLOSE_LATE_DATA_REPAIR_TASK_ID,
    POSTCLOSE_PIPELINE_CRON,
    POSTCLOSE_PIPELINE_TASK_ID,
    RetryablePostcloseReadinessError,
    SAFETY_NET_CRON,
    SAFETY_NET_MAX_ATTEMPTS,
    SAFETY_NET_TASK_ID,
    STANDALONE_BATCH_SIZE,
    TASK_TYPE_FORMAL_SAFETY_NET,
    TASK_TYPE_INTRADAY_LOCK_SHADOW,
    TASK_TYPE_OUTCOME_LABEL,
    TASK_TYPE_STRATEGY_EXPOSURE_RUN,
    _AUXILIARY_TRADE_DATE_BATCH_DATASETS,
    _AUX_FILL_PENDING_DATASETS,
    _KNOWN_AUX_SOURCE_GAPS,
    _NO_RUNNABLE_SKILL_MSG,
    _RECOVERABLE_POSTCLOSE_AUX_TABLES,
    _SLOW_KNOWN_GAPS,
    _action_summary_count,
    _batch_sync_item_status,
    _classify_postclose_blockers,
    _data_health_remediation_summary,
    _default_data_health_remediation_payload,
    _default_sync_scope,
    _is_task_running,
    _late_data_repair_payload,
    _mark_done_memory,
    _mark_running_memory,
    _parse_backfill_stdout,
    _parse_stats_line,
    _postclose_pipeline_payload,
    _recommendation_run_error_to_skip,
    _running_lock,
    _running_tasks,
    _safe_float,
    _skip_slow_known_gaps,
    _sync_step_summary,
    _task_result_error,
    _task_result_status,
    _to_float,
    _to_int,
    _try_mark_running_memory,
)

from app.core import metrics as _metrics  # noqa: E402

logger = logging.getLogger("scheduler")


# 曝光补跑默认阈值：近30天已兑现样本 < 此值的 enabled 策略才补跑。
# 取 20 与北极星 E 项样本置信度下限对齐——样本 <20 时胜率统计不可信（置信区间过宽），
# 补跑持续喂到此值才让每个策略胜率可被信任，进而能按胜率选策略。
DEFAULT_EXPOSURE_MIN_SAMPLE = 20


def _mark_running(task_id: str) -> None:
    with _running_lock:
        _running_tasks.add(task_id)
    _set_db_running(task_id, True)


def _mark_done(task_id: str) -> None:
    with _running_lock:
        _running_tasks.discard(task_id)
    _set_db_running(task_id, False)


def _set_db_running(task_id: str, running: bool) -> None:
    try:
        db = SessionLocal()
        task = db.get(ScheduledTask, task_id)
        if task:
            task.is_running = running
            db.commit()
        db.close()
    except Exception:
        logger.exception("更新 is_running 失败: %s", task_id)


BLOCK_TRADE_HOOK_TASK_IDS = frozenset({POSTCLOSE_LATE_DATA_REPAIR_TASK_ID, BLOCK_TRADE_BACKUP_TASK_ID})


def _run_block_trade_picks_hook(db, task_id: str) -> dict[str, Any]:
    """Call midterm_service.generate_block_trade_picks(db, T); never raises into the parent job.

    T = latest_allowed_bar_date(): at 21:00 this is the same trading day, at 08:03 the previous one.
    """
    trade_date = ""
    try:
        trade_date = _latest_allowed_bar_date()
        from app.services.midterm_service import generate_block_trade_picks

        out = generate_block_trade_picks(db, trade_date, apply_daily_cap=True, data_gate=True)
        logger.warning("midterm block-trade picks (%s, T=%s): %s", task_id, trade_date, out)
        return {"trade_date": trade_date, "trigger": task_id, "result": out}
    except Exception as exc:  # noqa: BLE001 - must not break the parent job
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 - 恢复动作，抛出会盖掉原始错误
            logger.warning("大宗交易备份出票失败后回滚失败 (%s)", task_id, exc_info=True)
        logger.warning("midterm block-trade picks failed (%s, T=%s): %s", task_id, trade_date, exc, exc_info=True)
        return {"trade_date": trade_date, "trigger": task_id, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}


LATE_REPICK_HOOK_TASK_IDS = frozenset({POSTCLOSE_LATE_DATA_REPAIR_TASK_ID})


def _formal_inflight_count(db, trade_date: str) -> int:
    from sqlalchemy import text as _text

    return int(db.execute(_text(
        "SELECT COUNT(*) FROM recommendation_runs WHERE run_mode='formal' AND trade_date=:d "
        "AND status IN ('queued','running')"
    ), {"d": trade_date}).scalar() or 0)


async def _late_repair_repick(db, task_id: str) -> dict[str, Any]:
    """21:00 晚间补数完成后，补跑当天正式出票。

    由来：10-30/11-03/11-04 出票还在 17:35，当天日K/涨停板未到，闸门硬阻断，短线 0/4 出票；21:00 补数把日K补上后
    没人重跑，要等次日 08:30 安全网。2026-11-24 主流水线挪到 21:30 后，闸门一过这里就先出当天的票
    （11-24 实测 21:04–21:08 出齐 5/5），21:30 主流水线见各策略已有 completed 批次就不再重复出票
    （11-25 21:30 记「4/4 完成」、没有新建批次）；21:00 补数失败或闸门未过时，才轮到 21:30 主流水线和 22:15 watchdog。

    条件（全部满足才跑，否则只记原因跳过）：
    - 当天还有有效短线策略缺 completed formal 批次（含被出票前数据闸门拦下、没建 run 的），
      或中长线有 data_error / data_not_ready（已出齐就不动）；
    - 当天没有在途（queued/running）的 formal run；
    - 现在仍在入场日 09:15 之前（实盘判定规则不变：之后生成的不算实盘，交给 08:30 安全网也没意义）；
    - 健康闸门现在已通过（与 21:30 主流水线同一个 _diagnose_postclose_readiness）。
    复用入口：中长线走 _safety_net_midlong_repair（只补 data_error / data_not_ready / 未记录的策略），短线走
    _run_standalone_recommendations（已 completed 的策略自动跳过，不重复出票），payload 与安全网同口径
    （post_sync_formal_recommendation 的 payload + trade_date_override + 纯本地池）。非致命：异常只记录并告警。
    """
    out: dict[str, Any] = {"trigger": task_id}
    try:
        from app.services.midterm_live_seal import generated_before_entry_open

        trade_date = str(_latest_allowed_bar_date())[:10]
        out["trade_date"] = trade_date
        missing = _missing_standalone_strategies(db, trade_date)
        done = _completed_standalone_runs(db, {"trade_date_override": trade_date})
        out["missing_strategies"] = missing
        midlong_todo = _midlong_error_strategies(trade_date)
        out["midlong_todo"] = midlong_todo
        if done and not missing and not midlong_todo:
            out.update(status="skipped", reason="already_completed")
            return out
        if not generated_before_entry_open(trade_date, datetime.now(timezone.utc)):
            out.update(status="skipped", reason="past_entry_open")
            return out
        inflight = _formal_inflight_count(db, trade_date)
        if inflight:
            out.update(status="skipped", reason="inflight", inflight=inflight)
            return out
        readiness = _diagnose_postclose_readiness(db, trade_date, fresh_session=True)
        if not readiness.get("can_run_local_recommendation"):
            out.update(status="skipped", reason="gate_blocked", blockers=list(readiness.get("blockers") or [])[:10])
            logger.warning("晚间补数后补跑 %s 跳过：健康闸门仍未通过：%s", trade_date, out["blockers"])
            return out

        logger.warning("晚间补数后健康闸门已通过，补跑 %s 当天出票：短线缺 %s，中长线待补（数据异常/未就绪/未记录） %s",
                       trade_date, missing or ("全部" if not done else "无"), midlong_todo)
        # 与 21:30 主流水线闸门通过后的顺序一致：先结算到期推荐、刷新日K缓存，再出票。
        try:
            out["outcome"] = _run_outcome_label(db, {"horizon_days": 5})
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            out["outcome"] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        try:
            from app.services.market_pool import kbar_cache

            if kbar_cache.enabled():
                out["kbar_cache_refresh"] = kbar_cache.refresh_kbar_cache(db)
        except Exception as exc:  # noqa: BLE001 - 读取端会回退 SQL
            db.rollback()
            out["kbar_cache_refresh"] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}

        if midlong_todo:
            out["midlong_repair"] = _safety_net_midlong_repair(db)

        if missing or not done:
            task = db.get(ScheduledTask, POSTCLOSE_PIPELINE_TASK_ID)
            run_payload = json.loads(task.payload_json) if task and task.payload_json else {}
            run_payload.update({
                "run_name": f"晚间补数后补跑 {trade_date}",
                "trade_date_override": trade_date,
                "data_source": DATA_SOURCE_LOCAL_POOL,
                "skip_aux_refresh": True,
                "run_mode": "formal",
            })
            run_payload.pop("pre_run_full_sync", None)
            if missing and done:
                run_payload["standalone_skill_ids"] = list(missing)
            try:
                rec = await _run_standalone_recommendations(db, run_payload)
            except ValueError as exc:
                if _NO_RUNNABLE_SKILL_MSG not in str(exc):
                    raise
                out.update(status="skipped", reason="no_runnable_skill")
                return out
            out["recommendation"] = {k: rec.get(k) for k in (
                "related_run_ids", "strategy_runs", "strategy_count", "completed_count", "recommended_count", "final_run")}
            final_status = str((rec.get("final_run") or {}).get("status") or "failed")
            out["status"] = final_status if final_status in {"completed", "skipped"} else "failed"
        else:
            out["status"] = "completed"
        still = out.get("midlong_repair", {}).get("still_error") or []
        if out["status"] not in {"completed", "skipped"} or still:
            from app.core.alerts import emit_alert

            emit_alert("late_repick_failed", trade_date,
                       f"晚间补数后补跑 {trade_date} 未全部成功：短线 {out['status']}"
                       + (f"；中长线仍数据异常/未就绪：{','.join(still)}" if still else ""))
        return out
    except Exception as exc:  # noqa: BLE001 - must not break the parent job
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 - 恢复动作，抛出会盖掉原始错误
            logger.warning("晚间补数后补跑失败后回滚失败 (%s)", task_id, exc_info=True)
        logger.warning("晚间补数后补跑失败（非阻塞）(%s): %s", task_id, exc, exc_info=True)
        out.update(status="failed", error=f"{type(exc).__name__}: {str(exc)[:200]}")
        try:
            from app.core.alerts import emit_alert

            emit_alert("late_repick_failed", str(out.get("trade_date") or ""), f"晚间补数后补跑异常：{out['error']}")
        except Exception:  # noqa: BLE001
            logger.debug("late repick alert failed", exc_info=True)
        return out


# 研究/回测用的 data/midterm/*.parquet 由 scripts/midterm/export_data.py 从库导出，此前没有任何定时任务调用它，
# 只靠手动跑：10-25 导出后 stk_limits.parquet 一直停在 2026-10-23（库里 stk_limits 每天盘后已补到当天），
# daily_basic/index_daily/hk_holdings 同样停在 10-25。只读本地 MySQL、不调上游；增量（已有最大日期回看 7 天）+ 原子替换。
RESEARCH_PARQUET_EXPORT_TABLES = ("stk_limits", "daily_basic", "index_daily", "hk_holdings")
RESEARCH_PARQUET_EXPORT_TIMEOUT_SECONDS = 900


def _export_research_parquets(task_id: str) -> dict[str, Any]:
    """晚间补数后增量重导研究 parquet（独立子进程，内存随进程释放）；非致命，失败告警不改父任务状态。"""
    import os as _os
    import subprocess
    import sys as _sys
    from pathlib import Path as _Path

    tables = ",".join(RESEARCH_PARQUET_EXPORT_TABLES)
    if _os.environ.get("PYTEST_CURRENT_TEST"):
        return {"status": "skipped", "reason": "pytest", "tables": tables}
    backend = _Path(__file__).resolve().parents[2]
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            [_sys.executable, "-m", "scripts.midterm.export_data", "--only", tables],
            cwd=str(backend), capture_output=True, text=True,
            timeout=RESEARCH_PARQUET_EXPORT_TIMEOUT_SECONDS, check=False,
        )
        out = {"status": "completed" if proc.returncode == 0 else "failed", "returncode": proc.returncode,
               "tables": tables, "seconds": round(time.monotonic() - t0, 1),
               "stdout_tail": (proc.stdout or "")[-1500:], "stderr_tail": (proc.stderr or "")[-800:]}
    except Exception as exc:  # noqa: BLE001 - 超时等也只告警
        out = {"status": "failed", "tables": tables, "seconds": round(time.monotonic() - t0, 1),
               "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    if out["status"] != "completed":
        logger.warning("研究 parquet 增量导出失败 (%s): %s", task_id, out.get("error") or out.get("stderr_tail"))
        try:
            from app.core.alerts import emit_alert

            emit_alert("research_parquet_export_failed", datetime.now().strftime("%Y-%m-%d"),
                       f"研究 parquet（{tables}）增量导出失败：{str(out.get('error') or out.get('stderr_tail'))[:200]}")
        except Exception:  # noqa: BLE001
            logger.debug("research parquet export alert failed", exc_info=True)
    return out


# 研究缓存日更：开盘啦涨停榜 kpl_list（data/research_cache/kpl_list/kpl_YYYY.parquet）。
# 上游当日榜单发布晚且不稳定，此前没有任何任务调用 fetch_kpl_list.py，缓存曾停在 10-21（滞后 15 个交易日），
# 数据质量巡检长期挂黄。脚本自带断点（已有日期跳过、空日写 _empty_days.txt），给最近 25 天窗口即可自愈漏补。
KPL_LIST_REFRESH_TIMEOUT_SECONDS = 600


def _refresh_kpl_list_cache(task_id: str) -> dict[str, Any]:
    """独立子进程增量补 kpl_list；非致命，失败只告警，不改父任务自身状态。"""
    import os as _os
    import subprocess
    import sys as _sys
    from pathlib import Path as _Path

    if _os.environ.get("PYTEST_CURRENT_TEST"):
        return {"status": "skipped", "reason": "pytest"}
    backend = _Path(__file__).resolve().parents[2]
    # 只补到「最近已收盘交易日」：盘中或当日数据尚未发布时拉当天只会拿到空表。
    end_day = _latest_allowed_bar_date()
    end = end_day.replace("-", "")
    start = (datetime.strptime(end_day, "%Y-%m-%d") - timedelta(days=25)).strftime("%Y%m%d")
    t0 = time.monotonic()
    try:
        # 脚本用法写明 PYTHONPATH=backend：直接以文件路径启动子进程时，sys.path[0]
        # 是 scripts/shortline_research，不是 cwd，`from app...` 必然 ModuleNotFoundError。
        # 此前这个日更任务每次都失败，kpl_list 缓存长期滞后却只被记成黄项。
        env = {**_os.environ, "PYTHONPATH": _os.pathsep.join(
            p for p in (str(backend), _os.environ.get("PYTHONPATH", "")) if p)}
        proc = subprocess.run(
            [_sys.executable, "scripts/shortline_research/fetch_kpl_list.py", start, end],
            cwd=str(backend), env=env, capture_output=True, text=True,
            timeout=KPL_LIST_REFRESH_TIMEOUT_SECONDS, check=False,
        )
        out = {"status": "completed" if proc.returncode == 0 else "failed",
               "window": f"{start}~{end}", "seconds": round(time.monotonic() - t0, 1),
               "stdout_tail": (proc.stdout or "")[-800:], "stderr_tail": (proc.stderr or "")[-500:]}
        # 上游当日榜单未发布时脚本返回 0 且只打印 "YYYYMMDD empty（尚未发布…）"。此前一律记 completed，
        # 于是「任务成功但缓存仍停在昨天」的静默失败永远只在数据质量巡检里以黄项暴露（2026-11-23 体检：
        # 11-19/11-20/11-23 连续三天都是 empty，任务状态一直是 completed）。这里显式区分，便于排查。
        if out["status"] == "completed" and "empty（尚未发布" in out["stdout_tail"]:
            out["status"] = "skipped_empty"
            out["reason"] = "上游当日榜单尚未发布，已记 _empty_days.txt，由次日任务续补"
    except Exception as exc:  # noqa: BLE001 - 超时等也只告警
        out = {"status": "failed", "window": f"{start}~{end}", "seconds": round(time.monotonic() - t0, 1),
               "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    if out["status"] in ("failed",):
        logger.warning("kpl_list 日更失败 (%s): %s", task_id, out.get("error") or out.get("stderr_tail"))
        try:
            from app.core.alerts import emit_alert

            emit_alert("research_cache_refresh_failed", datetime.now().strftime("%Y-%m-%d"),
                       f"kpl_list 日更失败（{start}~{end}）：{str(out.get('error') or out.get('stderr_tail'))[:200]}")
        except Exception:  # noqa: BLE001
            logger.debug("kpl list alert failed", exc_info=True)
    elif out["status"] == "skipped_empty":
        logger.info("kpl_list 当日上游仍为空 (%s): %s", task_id, out.get("reason"))
    return out


QVIX_REFRESH_TIMEOUT_SECONDS = 300
MIDTERM_BASIC_TIMEOUT_SECONDS = 1800


def _refresh_midterm_basic(task_id: str) -> dict[str, Any]:
    """独立子进程跑 backfill_longterm.py 的 basic_full 阶段（只补缺失日期）；非致命，失败只告警。"""
    import os as _os
    import subprocess
    import sys as _sys
    from pathlib import Path as _Path

    if _os.environ.get("PYTEST_CURRENT_TEST"):
        return {"status": "skipped", "reason": "pytest"}
    backend = _Path(__file__).resolve().parents[2]
    t0 = time.monotonic()
    try:
        env = {**_os.environ, "PYTHONPATH": _os.pathsep.join(
            p for p in (str(backend), _os.environ.get("PYTHONPATH", "")) if p)}
        proc = subprocess.run(
            [_sys.executable, "scripts/midterm/backfill_longterm.py", "basic_full"],
            cwd=str(backend), env=env, capture_output=True, text=True,
            timeout=MIDTERM_BASIC_TIMEOUT_SECONDS, check=False,
        )
        out = {"status": "completed" if proc.returncode == 0 else "failed",
               "seconds": round(time.monotonic() - t0, 1),
               "stdout_tail": (proc.stdout or "")[-800:], "stderr_tail": (proc.stderr or "")[-500:]}
    except Exception as exc:  # noqa: BLE001 - 超时等也只告警
        out = {"status": "failed", "seconds": round(time.monotonic() - t0, 1),
               "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    if out["status"] != "completed":
        logger.warning("周度基本面快照补齐失败 (%s): %s", task_id, out.get("error") or out.get("stderr_tail"))
        try:
            from app.core.alerts import emit_alert

            emit_alert("midterm_basic_snapshot_failed", datetime.now().strftime("%Y-%m-%d"),
                       f"basic_<年>.parquet 周度补齐失败：{str(out.get('error') or out.get('stderr_tail'))[:200]}")
        except Exception:  # noqa: BLE001
            logger.debug("basic snapshot alert failed", exc_info=True)
    return out


def _refresh_qvix(task_id: str) -> dict[str, Any]:
    """独立子进程增量补 QVIX（写 index_daily 的 QVIX* 行）；非致命，失败只告警。

    为什么需要：rsi6-capitulation 的触发条件是「价格恐慌 OR QVIX 尖峰」，QVIX 缺数时 market_trend 按 0
    处理（静默降级成仅价格门）。2026-11-23 体检发现它停在 11-13、缺 8 个交易日，而 backfill_qvix.py
    从未挂过定时任务、巡检也不覆盖 QVIX——策略的一半触发条件实际上长期不存在。
    """
    import os as _os
    import subprocess
    import sys as _sys
    from pathlib import Path as _Path

    if _os.environ.get("PYTEST_CURRENT_TEST"):
        return {"status": "skipped", "reason": "pytest"}
    backend = _Path(__file__).resolve().parents[2]
    since = (datetime.now(timezone(timedelta(hours=8))) - timedelta(days=12)).strftime("%Y-%m-%d")
    t0 = time.monotonic()
    try:
        env = {**_os.environ, "PYTHONPATH": _os.pathsep.join(
            p for p in (str(backend), _os.environ.get("PYTHONPATH", "")) if p)}
        proc = subprocess.run(
            [_sys.executable, "scripts/backfill_qvix.py", "--since", since],
            cwd=str(backend), env=env, capture_output=True, text=True,
            timeout=QVIX_REFRESH_TIMEOUT_SECONDS, check=False,
        )
        out = {"status": "completed" if proc.returncode == 0 else "failed",
               "since": since, "seconds": round(time.monotonic() - t0, 1),
               "stdout_tail": (proc.stdout or "")[-800:], "stderr_tail": (proc.stderr or "")[-500:]}
    except Exception as exc:  # noqa: BLE001 - 超时等也只告警
        out = {"status": "failed", "since": since, "seconds": round(time.monotonic() - t0, 1),
               "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    if out["status"] != "completed":
        logger.warning("QVIX 日更失败 (%s): %s", task_id, out.get("error") or out.get("stderr_tail"))
        try:
            from app.core.alerts import emit_alert

            emit_alert("qvix_refresh_failed", datetime.now().strftime("%Y-%m-%d"),
                       f"QVIX 日更失败（since {since}）：{str(out.get('error') or out.get('stderr_tail'))[:200]}")
        except Exception:  # noqa: BLE001
            logger.debug("qvix alert failed", exc_info=True)
    return out


def _refresh_holdertrade_de(db, task_id: str) -> dict[str, Any]:
    """21:00 晚间补数后、出票前增量拉股东减持事件（L-252；mid-reduce-dip 暂停日频，复核与研究仍要用）；非致命，失败与工作日 0 行都告警。"""
    trade_date = ""
    try:
        trade_date = str(_latest_allowed_bar_date())[:10]
        from app.services import data_quality_monitor as _dq
        from app.services.holdertrade_de_refresh import refresh

        out = refresh(trade_date, trade_date in set(_dq.load_open_days(db)))
    except Exception as exc:  # noqa: BLE001 - 不能打断补数主任务，但必须告警
        logger.warning("股东减持事件日更异常 (%s): %s", task_id, exc, exc_info=True)
        out = {"status": "failed", "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        try:
            from app.core.alerts import emit_alert

            emit_alert("holdertrade_de_refresh_failed", trade_date or datetime.now().strftime("%Y-%m-%d"),
                       f"股东减持事件日更异常：{out['error']}")
        except Exception:  # noqa: BLE001
            logger.debug("holdertrade_de alert failed", exc_info=True)
    if out.get("status") != "completed":
        logger.warning("股东减持事件日更 (%s, T=%s): %s", task_id, trade_date, out)
    return out


# 本地逐股财务指标库 data/midterm/fina：10-17 一次性补数后没有任何任务更新（三季报只 47 只），rolling_r12 本地优先、
# SUE 家族的历史、fina_fallback 基线都读它。每晚补数后按报告期增量追加（最近 4 期，每期 1~2 次网关调用，只追加新公告版本）。
LOCAL_FINA_REFRESH_TIMEOUT_SECONDS = 1800


def _refresh_local_fina(task_id: str) -> dict[str, Any]:
    """独立子进程跑 scripts.midterm.refresh_local_fina（research 命名空间：熔断不影响实盘）；非致命，失败告警。"""
    import json as _json
    import os as _os
    import subprocess
    import sys as _sys
    from pathlib import Path as _Path

    if _os.environ.get("PYTEST_CURRENT_TEST"):
        return {"status": "skipped", "reason": "pytest"}
    backend = _Path(__file__).resolve().parents[2]
    env = {**_os.environ, "ASHARE_BREAKER_NAMESPACE": "research"}
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            [_sys.executable, "-m", "scripts.midterm.refresh_local_fina"],
            cwd=str(backend), capture_output=True, text=True, env=env,
            timeout=LOCAL_FINA_REFRESH_TIMEOUT_SECONDS, check=False,
        )
        out: dict[str, Any] = {"returncode": proc.returncode, "seconds": round(time.monotonic() - t0, 1),
                               "stderr_tail": (proc.stderr or "")[-800:]}
        last = next((ln for ln in reversed((proc.stdout or "").splitlines()) if ln.startswith("{")), "")
        try:
            out["result"] = _json.loads(last) if last else None
        except ValueError:
            out["result"] = None
        out["status"] = "completed" if proc.returncode == 0 else "failed"
    except Exception as exc:  # noqa: BLE001 - 超时等也只告警
        out = {"status": "failed", "seconds": round(time.monotonic() - t0, 1),
               "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    if out["status"] != "completed":
        res = out.get("result") or {}
        why = out.get("error") or (f"失败报告期 {res.get('failed_periods')}" if res else out.get("stderr_tail"))
        logger.warning("本地财务指标库刷新失败 (%s): %s", task_id, why)
        try:
            from app.core.alerts import emit_alert

            emit_alert("local_fina_refresh_failed", datetime.now().strftime("%Y-%m-%d"),
                       f"本地逐股财务指标库 data/midterm/fina 增量刷新失败：{str(why)[:200]}（覆盖日不前移，重算会改走网关）")
        except Exception:  # noqa: BLE001
            logger.debug("local fina refresh alert failed", exc_info=True)
    return out


# 中长线需要补跑的当日状态：从未记录 / 取数失败 / 出票前数据闸门拦下。晚间补跑与盘前安全网共用这一份口径。
MIDLONG_RETRY_STATUSES: tuple[str | None, ...] = (None, "data_error", "data_not_ready")


def _midlong_error_strategies(trade_date: str) -> list[str]:
    """当天中长线状态文件里 data_error / data_not_ready（或从未记录）的现役策略；读不到返回空 = 不触发。
    与 _safety_net_midlong_repair 同口径（MIDLONG_RETRY_STATUSES）。"""
    try:
        from app.services import midterm_service as ms

        f = ms._status_dir() / f"{trade_date}.json"
        stored = json.loads(f.read_text()) if f.exists() else {}
        return [sid for sid in ms.STRATEGIES if (stored.get(sid) or {}).get("status") in MIDLONG_RETRY_STATUSES]
    except Exception:  # noqa: BLE001
        logger.debug("_midlong_error_strategies failed", exc_info=True)
        return []


def _configure_late_data_repair_task(db) -> None:
    task = db.get(ScheduledTask, POSTCLOSE_LATE_DATA_REPAIR_TASK_ID)
    existing_payload: dict[str, Any] = {}
    if task is None:
        task = ScheduledTask(task_id=POSTCLOSE_LATE_DATA_REPAIR_TASK_ID)
        db.add(task)
    else:
        try:
            existing_payload = json.loads(task.payload_json or "{}")
        except (TypeError, ValueError, json.JSONDecodeError):
            existing_payload = {}
    task.name = "晚间全域数据补数"
    task.task_type = "data_backfill"
    task.cron_expression = POSTCLOSE_LATE_DATA_REPAIR_CRON
    task.payload_json = json.dumps(_late_data_repair_payload(existing_payload), ensure_ascii=False)
    task.enabled = True


def _configure_postclose_pipeline_tasks(db) -> None:
    """幂等收敛旧盘后 cron，避免同步阶段与推荐再次并发。"""
    task = db.get(ScheduledTask, POSTCLOSE_PIPELINE_TASK_ID)
    existing_payload: dict[str, Any] = {}
    if task is None:
        task = ScheduledTask(task_id=POSTCLOSE_PIPELINE_TASK_ID)
        db.add(task)
    else:
        try:
            existing_payload = json.loads(task.payload_json or "{}")
        except (TypeError, ValueError, json.JSONDecodeError):
            existing_payload = {}
    task.name = "盘后全量同步、健康检查与正式推荐"
    task.task_type = "recommendation_run"
    task.cron_expression = POSTCLOSE_PIPELINE_CRON
    task.payload_json = json.dumps(_postclose_pipeline_payload(existing_payload), ensure_ascii=False)
    task.enabled = True

    for task_id in LEGACY_POSTCLOSE_TASK_IDS:
        legacy = db.get(ScheduledTask, task_id)
        if legacy is not None:
            legacy.enabled = False
    _configure_late_data_repair_task(db)
    db.commit()


def _ensure_postclose_pipeline_task() -> None:
    try:
        db = SessionLocal()
        try:
            _configure_postclose_pipeline_tasks(db)
        finally:
            db.close()
    except Exception:
        logger.exception("注册盘后全量同步流水线失败")


def _ensure_block_trade_backup_task() -> None:
    """注册 08:03 盘前大宗交易备份出票任务，并禁用已退役的策略曝光补跑旧行（幂等）。

    曝光补跑（strategy_exposure_run）于 2026-10-19 退役：它在盘前对近30天样本<20 的策略
    额外跑 experiment 模式推荐，只为喂样本数；盘后流水线已为每个现役策略独立出 formal 票，
    正式胜率/KPI 只认 formal（outcome_settlement.OFFICIAL_RUN_MODE），且同一信号日重复跑会制造
    相关性很强的重复样本。原 08:03 任务上挂的大宗交易备份钩子迁到本独立任务。
    """
    try:
        db = SessionLocal()
        try:
            legacy = db.get(ScheduledTask, EXPOSURE_TASK_ID)
            if legacy is not None and legacy.enabled:
                legacy.enabled = False
                logger.info("已禁用退役的策略曝光补跑任务: %s", EXPOSURE_TASK_ID)
            if db.get(ScheduledTask, BLOCK_TRADE_BACKUP_TASK_ID) is None:
                db.add(
                    ScheduledTask(
                        task_id=BLOCK_TRADE_BACKUP_TASK_ID,
                        name="中线大宗交易溢价盘前备份出票",
                        task_type=TASK_TYPE_BLOCK_TRADE_BACKUP,
                        cron_expression=BLOCK_TRADE_BACKUP_CRON,
                        payload_json=json.dumps({}),
                        enabled=True,
                    )
                )
                logger.info("已注册大宗交易盘前备份任务: %s (cron=%s)", BLOCK_TRADE_BACKUP_TASK_ID, BLOCK_TRADE_BACKUP_CRON)
            db.commit()
        finally:
            db.close()
    except Exception:
        logger.exception("注册大宗交易盘前备份任务失败")


def _ensure_intraday_lock_tasks() -> None:
    """确保盘中锁利影子链路的两个表驱动任务存在（建监控 / 盘后回填）。

    盘中 poll 不走 ScheduledTask 表（cron 无法干净表达跨午休的交易时段轮询），
    由 Prefect intraday-lock-poll deployment 承担。幂等注册：已存在则不覆盖
    用户手动调整的 cron/payload。
    """
    try:
        db = SessionLocal()
        try:
            for task_id, name, cron, payload in (
                (
                    LOCK_CREATE_TASK_ID,
                    "盘中锁利建监控（盘前，首个可卖日持仓）",
                    LOCK_CREATE_CRON,
                    {"action": "create"},
                ),
                (
                    LOCK_SETTLE_TASK_ID,
                    "盘中锁利盘后回填（触发后走势+实际出场）",
                    LOCK_SETTLE_CRON,
                    {"action": "settle"},
                ),
            ):
                if db.get(ScheduledTask, task_id):
                    continue
                db.add(
                    ScheduledTask(
                        task_id=task_id,
                        name=name,
                        task_type=TASK_TYPE_INTRADAY_LOCK_SHADOW,
                        cron_expression=cron,
                        payload_json=json.dumps(payload),
                        enabled=True,
                    )
                )
                logger.info("已注册盘中锁利调度任务: %s (cron=%s)", task_id, cron)
            db.commit()
        finally:
            db.close()
    except Exception:
        logger.exception("注册盘中锁利调度任务失败")


def _ensure_formal_safety_net_task() -> None:
    """确保 formal 安全网任务存在（启动注册接线，2026-08-02 修复）。

    此前 safety_net 无 _ensure 注册函数，全新部署只能人工建行；本函数幂等
    注册：已存在则不覆盖用户手动调整的 cron/payload。
    """
    try:
        db = SessionLocal()
        try:
            if db.get(ScheduledTask, SAFETY_NET_TASK_ID):
                return
            db.add(
                ScheduledTask(
                    task_id=SAFETY_NET_TASK_ID,
                    name="正式推荐安全网（缺口补跑 + outcome 结算兜底）",
                    task_type=TASK_TYPE_FORMAL_SAFETY_NET,
                    cron_expression=SAFETY_NET_CRON,
                    payload_json=json.dumps({}),
                    enabled=True,
                )
            )
            db.commit()
            logger.info("已注册 formal 安全网调度任务: %s (cron=%s)", SAFETY_NET_TASK_ID, SAFETY_NET_CRON)
        finally:
            db.close()
    except Exception:
        logger.exception("注册 formal 安全网任务失败")


def _converge_task_cron(db, task: ScheduledTask, cron: str, name: str | None = None) -> None:
    """cron/name 以代码定义为准做幂等收敛（不同才写，记一条 INFO）。

    此前注册函数一律「已存在就不动」，于是改 ``scheduler_pure`` 里的 cron 常量对线上毫无作用：
    2026-11-23 体检发现 data_freshness / 质量巡检 / 健康快照 / kpl 四个任务仍跑在旧时点，正是
    「每天都报健康问题」的根因之一。调度时点是代码契约，不该在 DB 里静默漂移；需要临时改期请改代码。

    改期时在 payload 里记 ``_cron_changed_at``：质量巡检按新时点算「应运行时刻」时，晚于该时刻的计划
    才需要判断是否漏跑。否则改期当天（旧时点已跑过、新时点还没到）会立刻报 4 条「漏跑」误报，
    把一次正确的修复显示成新的故障。
    """
    changed = []
    if task.cron_expression != cron:
        changed.append(f"cron {task.cron_expression} → {cron}")
        task.cron_expression = cron
    if name and task.name != name:
        changed.append(f"name {task.name!r} → {name!r}")
        task.name = name
    try:
        payload = json.loads(task.payload_json or "{}")
    except (TypeError, ValueError):
        payload = {}
    if changed or "_cron_changed_at" not in payload:
        # 首次接入或本次改期：记下时间基线，供巡检判定「漏跑」时豁免早于该时刻的计划时点。
        payload["_cron_changed_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        task.payload_json = json.dumps(payload, ensure_ascii=False)
    if changed:
        logger.info("调度任务收敛 %s: %s（改期宽限至次日）", task.task_id, "；".join(changed))


def _ensure_data_freshness_task() -> None:
    """注册 21:30 每日数据新鲜度只读巡检（幂等，cron 以代码为准收敛）。"""
    try:
        db = SessionLocal()
        try:
            task = db.get(ScheduledTask, DATA_FRESHNESS_TASK_ID)
            if task is None:
                task = ScheduledTask(
                    task_id=DATA_FRESHNESS_TASK_ID,
                    name="每日数据新鲜度巡检（滞后/行数异常/关键列失效，只读）",
                    task_type=TASK_TYPE_DATA_FRESHNESS_CHECK,
                    cron_expression=DATA_FRESHNESS_CRON,
                    payload_json=json.dumps({}),
                    enabled=True,
                )
                db.add(task)
                logger.info("已注册数据新鲜度巡检任务: %s (cron=%s)", DATA_FRESHNESS_TASK_ID, DATA_FRESHNESS_CRON)
            else:
                _converge_task_cron(db, task, DATA_FRESHNESS_CRON)
            db.commit()
        finally:
            db.close()
    except Exception:
        logger.exception("注册数据新鲜度巡检任务失败")


def _ensure_data_quality_tasks() -> None:
    """注册盘前 08:50 / 晚间 22:50 统一数据质量巡检（幂等，cron 以代码为准收敛；payload quality_only）。"""
    try:
        db = SessionLocal()
        try:
            for task_id, name, cron in DATA_QUALITY_CHECKS:
                task = db.get(ScheduledTask, task_id)
                if task is None:
                    db.add(ScheduledTask(task_id=task_id, name=name, task_type=TASK_TYPE_DATA_FRESHNESS_CHECK,
                                         cron_expression=cron, payload_json=json.dumps({"quality_only": True}), enabled=True))
                    logger.info("已注册数据质量巡检任务: %s (cron=%s)", task_id, cron)
                else:
                    _converge_task_cron(db, task, cron, name)
            db.commit()
        finally:
            db.close()
    except Exception:
        logger.exception("注册数据质量巡检任务失败")


def _ensure_simple_task(task_id: str, name: str, task_type: str, cron: str, payload: dict | None = None) -> None:
    """注册一个普通定时任务（幂等；已存在时 cron/name 向代码收敛，payload 保持不动）。"""
    try:
        db = SessionLocal()
        try:
            task = db.get(ScheduledTask, task_id)
            if task is None:
                db.add(ScheduledTask(task_id=task_id, name=name, task_type=task_type, cron_expression=cron,
                                     payload_json=json.dumps(payload or {}), enabled=True))
                logger.info("已注册调度任务: %s (cron=%s)", task_id, cron)
            else:
                _converge_task_cron(db, task, cron, name)
            db.commit()
        finally:
            db.close()
    except Exception:
        logger.exception("注册调度任务失败: %s", task_id)


def _ensure_health_snapshot_task() -> None:
    _ensure_simple_task(DATA_HEALTH_SNAPSHOT_TASK_ID, "数据健康分每日快照（22:55 原始记录：健康分、红黄项、盘后出票是否成功）",
                        TASK_TYPE_DATA_HEALTH_SNAPSHOT, DATA_HEALTH_SNAPSHOT_CRON, {"mode": "original"})
    _ensure_simple_task(DATA_HEALTH_RECHECK_TASK_ID, "数据健康快照次日复核（08:55：只写复核字段，含大宗交易等晚发布数据）",
                        TASK_TYPE_DATA_HEALTH_SNAPSHOT, DATA_HEALTH_RECHECK_CRON, {"mode": "recheck"})


def _ensure_rolling_r12_task() -> None:
    _ensure_simple_task(ROLLING_R12_TASK_ID, "现役策略近12个月指标每月滚动重算（每月第一个交易日 22:30）",
                        TASK_TYPE_ROLLING_R12, ROLLING_R12_CRON)


def _ensure_backtest_artifact_prune_task() -> None:
    _ensure_simple_task(BACKTEST_ARTIFACT_PRUNE_TASK_ID, "每月清理未引用的回测输入文件",
                        TASK_TYPE_BACKTEST_ARTIFACT_PRUNE, BACKTEST_ARTIFACT_PRUNE_CRON)


def _ensure_research_cache_task() -> None:
    _ensure_simple_task(KPL_LIST_TASK_ID, "研究缓存：开盘啦涨停榜 kpl_list 每交易日增量补齐（23:30，上游发布晚）",
                        TASK_TYPE_RESEARCH_CACHE_REFRESH, KPL_LIST_CRON)


def _ensure_qvix_task() -> None:
    _ensure_simple_task(QVIX_TASK_ID, "市场波动率 QVIX 每日增量（21:10，rsi6-capitulation 的 QVIX 尖峰门依赖）",
                        TASK_TYPE_QVIX_REFRESH, QVIX_CRON)


def _ensure_midterm_basic_task() -> None:
    _ensure_simple_task(MIDTERM_BASIC_TASK_ID, "周度基本面快照 basic_<年>.parquet 增量补齐（周六 10:00）",
                        TASK_TYPE_MIDTERM_BASIC_SNAPSHOT, MIDTERM_BASIC_CRON)


def _run_data_health_snapshot(db, payload: dict | None = None) -> dict:
    """任务本身跑完即 completed；红项 / 出票失败 / 巡检失败写进摘要并单独告警，不把业务结果变成任务失败（否则又去扣健康分）。"""
    from app.core.alerts import emit_alert
    from app.services.data_health_snapshot import summarize, take_snapshot

    from app.services.data_health_snapshot import recheck_too_late
    from app.services.data_quality_monitor import _now as _dq_now
    from app.services.honest_alerts import expire_stale, reemit_persistent, resolve_recovered

    mode = str((payload or {}).get("mode") or "original")
    now = _dq_now()
    expired = expire_stale(now)
    try:
        expired_reemit = reemit_persistent(db, now)  # 条件还在的告警每天重发，不让它在自动解除后悄悄消失
    except Exception:  # noqa: BLE001 - 重发失败不影响快照
        logger.warning("持续告警重发失败", exc_info=True)
        expired_reemit = []
    if mode == "recheck" and recheck_too_late(now):
        return {"status": "skipped", "expired_alerts": expired, "reemitted_alerts": expired_reemit,
                "summary_text": f"次日复核 {now:%H:%M} 才开始，已过 09:15，跳过（不和交易时段抢资源）"}
    res = take_snapshot(db, mode=mode)
    s, td = res["sample"], res["trade_date"]
    summ = summarize(20)
    score_txt = f"健康分 {s['score']}（红 {len(s['red'])} / 黄 {len(s['yellow'])}）" if s["quality_ok"] else "巡检失败，本次不算分"
    out_txt = {"ok": "盘后出票成功", "pending": "盘后出票待数据、未到点",
               "failed": "盘后出票失败：" + s["output"]["reason"]}[s["output_status"]]
    text_ = (f"{td} {'原始记录' if res['written'] == 'original' else '复核'}：{score_txt}，{out_txt}；"
             f"近 {summ['days_with_original']} 个交易日均值 {summ['avg_score']}，出票成功率 {summ['output_success_rate']}"
             + (f"，巡检失败 {summ['quality_failed_days']} 天" if summ["quality_failed_days"] else ""))
    try:
        # 告警 key=交易日：复核恢复时立即解除；一直不再触发的 24 小时后由 expire_stale 自动解除
        if s["output_status"] == "failed":
            emit_alert("daily_output_failed", td, f"{td} 盘后出票失败（{res['written']}）：{s['output']['reason']}")
        else:
            resolve_recovered("daily_output_failed", td, f"{td} {res['written']} 复核：盘后出票{s['output_status']}")
        if not s["quality_ok"]:
            emit_alert("data_health_snapshot", td, f"{td} 健康快照：数据质量巡检失败，本次不算分")
        else:
            resolve_recovered("data_health_snapshot", td, f"{td} {res['written']}：巡检恢复正常")
    except Exception:  # noqa: BLE001 - 告警失败不影响任务
        logger.warning("健康快照告警写入失败", exc_info=True)
    return {"expired_alerts": expired, "reemitted_alerts": expired_reemit, "snapshot": {"trade_date": td, "written": res["written"],
                         **{k: s.get(k) for k in ("quality_ok", "score", "score_db", "penalty", "output_status")}},
            "summary_20d": {k: summ[k] for k in ("days_with_original", "avg_score", "output_success_rate",
                                                 "red_days", "quality_failed_days")},
            "status": "completed", "summary_text": text_}


def _run_rolling_r12(db, payload: dict | None = None) -> dict:
    from app.services.honest_alerts import expire_stale, reemit_persistent
    from app.services.rolling_r12 import run_monthly

    expired = expire_stale()
    out = run_monthly(db, force=bool((payload or {}).get("force")))
    out["expired_alerts"] = expired
    out["reemitted_alerts"] = reemit_persistent(db)  # 每个交易日 22:30：条件还在就重发（读结果文件，不重算）
    return out


def _run_backtest_artifact_prune(db, *, trigger_source: str) -> dict[str, Any]:
    import subprocess
    import sys
    from pathlib import Path

    from app.services.schedule_gate import CST

    now = datetime.now(CST)
    if trigger_source == "schedule":
        if now.hour >= 6:
            return {"status": "skipped", "summary_text": "已过夜间维护窗口"}
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        month_start_utc = month_start.astimezone(timezone.utc).replace(tzinfo=None)
        completed = db.scalar(select(ScheduledTaskRun.task_run_id).where(
            ScheduledTaskRun.task_id == BACKTEST_ARTIFACT_PRUNE_TASK_ID,
            ScheduledTaskRun.status == "completed",
            ScheduledTaskRun.finished_at >= month_start_utc,
        ).limit(1))
        if completed:
            return {"status": "skipped", "summary_text": "本月回测输入文件清理已完成"}
    script = Path(__file__).resolve().parents[2] / "scripts" / "prune_backtest_artifacts.py"
    process = subprocess.run(
        [sys.executable, str(script), "--artifacts-only", "--apply", "--optimize"],
        capture_output=True, text=True, timeout=2400, check=False,
    )
    result = {"stdout_tail": process.stdout[-3000:]}
    if process.returncode:
        return {**result, "status": "failed", "summary_text": "回测输入文件清理失败",
                "error": process.stderr[-1000:] or f"退出码 {process.returncode}"}
    return {**result, "status": "completed", "summary_text": "回测输入文件清理完成"}


def _ensure_stock_identity_task() -> None:
    """注册每日股票身份刷新任务（幂等，不覆盖手动调整）。"""
    try:
        db = SessionLocal()
        try:
            if db.get(ScheduledTask, STOCK_IDENTITY_TASK_ID) is None:
                db.add(
                    ScheduledTask(
                        task_id=STOCK_IDENTITY_TASK_ID,
                        name="股票身份每日刷新（stocks + 元数据区间：新股 / ST 状态 / 有效期）",
                        task_type=TASK_TYPE_STOCK_IDENTITY_REFRESH,
                        cron_expression=STOCK_IDENTITY_CRON,
                        payload_json=json.dumps({}),
                        enabled=True,
                    )
                )
                db.commit()
                logger.info("已注册股票身份刷新任务: %s (cron=%s)", STOCK_IDENTITY_TASK_ID, STOCK_IDENTITY_CRON)
        finally:
            db.close()
    except Exception:
        logger.exception("注册股票身份刷新任务失败")


def _ensure_strategy_profile_task() -> None:
    """注册每日策略回测画像补跑任务（幂等，不覆盖手动调整）。"""
    try:
        db = SessionLocal()
        try:
            if db.get(ScheduledTask, STRATEGY_PROFILE_TASK_ID) is None:
                db.add(
                    ScheduledTask(
                        task_id=STRATEGY_PROFILE_TASK_ID,
                        name="策略回测画像补跑（新策略版本无画像时，每次最多补 1 个）",
                        task_type=TASK_TYPE_STRATEGY_PROFILE_REFRESH,
                        cron_expression=STRATEGY_PROFILE_CRON,
                        payload_json=json.dumps({"max_runs": 1}),
                        enabled=True,
                    )
                )
                db.commit()
                logger.info("已注册策略画像补跑任务: %s (cron=%s)", STRATEGY_PROFILE_TASK_ID, STRATEGY_PROFILE_CRON)
        finally:
            db.close()
    except Exception:
        logger.exception("注册策略画像补跑任务失败")


def _run_strategy_profile_refresh(db, payload: dict | None = None) -> dict:
    """给「当前版本没有任何可用画像（精确或向后滚动）」的策略补跑 180 天 canonical 回测，每次最多 max_runs 个。

    已有画像的策略（含窗口随日滚动的）不重跑，所以稳态下这个任务几乎是空操作。
    """
    from app.services.backtest.strategy_profile import StrategyBacktestProfiles

    from app.engine.skill_loader import lenient_missing_manifest

    max_runs = max(0, int((payload or {}).get("max_runs", 1)))
    profiles = StrategyBacktestProfiles(db)
    # 缺 manifest.json 的策略目录（退役残留空壳/半成品，2026-10-26 main-line-leader-resonance 曾令整个任务 failed）：
    # 本任务里跳过并告警，其余策略照常补画像；主链路加载器的严格契约不变。
    skipped_dirs: list[str] = []
    with lenient_missing_manifest(skipped_dirs):
        pending = [t for t in profiles.current_targets() if profiles.read_rolled(t) is None]
        results = _refresh_pending_profiles(db, profiles, pending, max_runs)
    skipped_dirs = sorted(set(skipped_dirs))
    try:
        from app.core.alerts import emit_alert, resolve_alert

        if skipped_dirs:
            names = ",".join(os.path.basename(p) for p in skipped_dirs)
            emit_alert("strategy_profile_missing_manifest", "skills", f"策略目录缺少 manifest.json，已跳过其画像补跑：{names}")
        else:
            resolve_alert("strategy_profile_missing_manifest", "skills", "所有策略目录均有 manifest.json")
    except Exception:  # noqa: BLE001 - 告警失败不影响任务
        logger.warning("缺 manifest 告警同步失败", exc_info=True)
    return _summarize_profile_refresh(pending, results, skipped_dirs)


def _refresh_pending_profiles(db, profiles, pending, max_runs) -> list[dict]:
    results = []
    for target in pending[:max_runs]:
        try:
            outcome = profiles.refresh(target)
            results.append({"strategy_id": target.strategy_id, "strategy_version": target.strategy_version,
                            "status": outcome.get("status"), "reused": bool(outcome.get("reused"))})
        except Exception as exc:  # noqa: BLE001 - 单个策略失败不影响其余，记入结果
            db.rollback()
            logger.warning("策略画像补跑失败 %s: %s", target.strategy_id, exc, exc_info=True)
            results.append({"strategy_id": target.strategy_id, "strategy_version": target.strategy_version,
                            "status": "failed", "error": f"{type(exc).__name__}: {str(exc)[:200]}"})
    return results


def _summarize_profile_refresh(pending, results, skipped_dirs) -> dict:
    failed = [r for r in results if r["status"] != "completed"]
    deferred = max(0, len(pending) - len(results))
    summary = f"策略画像补跑：待补 {len(pending)}，本次执行 {len(results)}，失败 {len(failed)}，顺延 {deferred}"
    if skipped_dirs:
        summary += f"，跳过缺 manifest 目录 {len(skipped_dirs)}"
    out = {
        "pending_before": len(pending), "executed": len(results), "deferred": deferred, "results": results,
        "skipped_missing_manifest": sorted(skipped_dirs),
        "summary_text": summary,
    }
    if failed:
        out["status"] = "partial_failed"
    return out


def _run_stock_identity_refresh(db) -> dict:
    """刷新 stocks / stock_metadata_history，并立即做三方对账；对账有问题走 emit_alert。"""
    from app.core.alerts import emit_alert
    from app.services.stock_identity import StockIdentityError, reconcile_stock_identity, refresh_stock_identity

    try:
        out = refresh_stock_identity(db)
    except StockIdentityError as exc:
        emit_alert("stock_identity_refresh_failed", datetime.now().strftime("%Y-%m-%d %H"), f"股票身份刷新放弃: {exc}")
        return {"status": "failed", "error": str(exc), "summary_text": f"股票身份刷新放弃: {exc}"}
    except Exception as exc:  # noqa: BLE001 - 取数/写库异常：告警并让任务记失败
        db.rollback()
        emit_alert("stock_identity_refresh_failed", datetime.now().strftime("%Y-%m-%d %H"), f"股票身份刷新失败: {exc}")
        return {"status": "failed", "error": f"{type(exc).__name__}: {exc}", "summary_text": f"股票身份刷新失败: {exc}"}
    rec = reconcile_stock_identity(db)
    out["reconcile"] = rec
    # 研究用 st_hist.parquet 以 stock_metadata_history.is_st 为唯一权威，刷新后随手重导，否则文件会与库漂移
    from scripts.midterm.export_data import OUT as ST_HIST_DIR, write_st_hist

    out["st_hist"] = write_st_hist(db.connection(), ST_HIST_DIR)
    for warning in out.get("warnings") or []:
        emit_alert("stock_identity_refresh_warning", datetime.now().strftime("%Y-%m-%d %H"), warning)
    # key 不带日期，与 run_freshness_check 的「每表一条」一致；对账恢复正常自动解除
    if rec["issues"]:
        emit_alert("data_freshness", "stock_identity:reconcile", f"stock_identity:{rec['latest']}: " + "；".join(rec["issues"][:5]))
    else:
        from app.core.alerts import resolve_alert

        resolve_alert("data_freshness", "stock_identity:reconcile", f"stock_identity 对账恢复正常（{rec['latest']}）")
    stocks, intervals = out["stocks"], out["intervals"]
    out["summary_text"] = (
        f"股票身份刷新：stocks +{stocks['insert']}/~{stocks['update']}，区间 +{intervals['insert']}/~{intervals['update']}/-{intervals['delete']}；"
        f"对账 {'正常' if not rec['issues'] else '异常 ' + str(len(rec['issues'])) + ' 项'}"
    )
    if out.get("warnings"):
        out["status"] = "partial_completed"
    return out


_BAD_TASK_STATUSES = frozenset({"failed", "partial_failed", "diagnosis_failed", "post_diagnosis_failed"})


def _sync_task_status_alert(task_id: str, task_run_id: str | None, status: str, summary: str) -> None:
    """partial_failed / failed 作为一等告警：任务业务状态不好就 emit_alert，恢复（completed）后自动解除。

    skipped 不改变告警状态。告警写入失败不影响任务本身。
    """
    try:
        from app.core.alerts import emit_alert, resolve_alert

        if status in _BAD_TASK_STATUSES:
            emit_alert("task_status", task_id, f"调度任务 {task_id} 状态 {status}: {summary[:300]}（task_run_id={task_run_id}）")
        elif status in {"completed", "partial_completed"}:
            resolve_alert("task_status", task_id, f"调度任务 {task_id} 恢复为 {status}")
    except Exception:  # noqa: BLE001
        logger.warning("任务状态告警同步失败: %s", task_id, exc_info=True)


def _run_data_freshness_check(db, payload: dict | None = None) -> dict:
    from app.services.data_freshness import run_freshness_check

    quality_only = bool((payload or {}).get("quality_only"))
    out: dict = {"problems": {}} if quality_only else run_freshness_check(db)
    problems = out.get("problems") or {}
    # 巡检作业「跑成功」与「巡检结果有红黄」是两件事：红黄项已经在 db:*/file:*/formal:* 各自的检查项里
    # 计过分，再把它写成任务 partial_failed 就多出一条 job:* 黄项（2026-11-23 体检：该项 16 天 37 次黄，
    # 而同期真问题只有其中一小部分）。状态保持 completed，发现的问题照旧写进摘要并各自 emit_alert。
    if problems:
        out["freshness_issue_tables"] = len(problems)
    out["summary_text"] = (
        ("数据新鲜度正常" if not problems
         else f"数据新鲜度异常 {len(problems)} 张表: " + "；".join(f"{t}: {v[0]}" for t, v in list(problems.items())[:8]))
        if not quality_only else ""
    )
    # 统一数据质量巡检（只读，覆盖文件数据集/research 文件/调度/日志）：失败只记日志，绝不影响任务和选股主流程
    try:
        from app.services.data_quality_monitor import run_data_quality_check

        dq = run_data_quality_check(db)
        s = dq.get("summary") or {}
        out["data_quality"] = {"overall": dq.get("overall"), "summary": s, "expected_trade_date": dq.get("expected_trade_date"),
                               "red": [i["key"] for i in dq.get("items", []) if i["severity"] == "red"],
                               "yellow": [i["key"] for i in dq.get("items", []) if i["severity"] == "yellow"]}
        out["summary_text"] = (out["summary_text"] + "；" if out["summary_text"] else "") + (
            f"数据质量巡检 红 {s.get('red', 0)} / 黄 {s.get('yellow', 0)} / 绿 {s.get('green', 0)}")
        # 同上：红项已经作为独立检查项计分 + 单独告警，不再把作业本身标成 partial_failed。
    except Exception:  # noqa: BLE001
        logger.warning("数据质量巡检异常（已忽略，不影响主流程）", exc_info=True)
    return out


def ensure_scheduled_task_registrations() -> None:
    """启动接线入口：注册全部关键调度任务（幂等）。

    2026-08-02 系统诊断发现：_ensure_postclose_pipeline_task /
    _ensure_block_trade_backup_task / _ensure_intraday_lock_tasks /
    _configure_postclose_pipeline_tasks 在生产代码中零调用点，全新部署依赖
    人工建行；safety_net 连 _ensure 函数都没有。此处统一接线，由 FastAPI
    startup 调用，确保新部署自动获得完整调度。
    """
    _ensure_postclose_pipeline_task()
    _ensure_block_trade_backup_task()
    _ensure_intraday_lock_tasks()
    _ensure_formal_safety_net_task()
    _ensure_data_freshness_task()
    _ensure_data_quality_tasks()
    _ensure_stock_identity_task()
    _ensure_strategy_profile_task()
    _ensure_health_snapshot_task()
    _ensure_rolling_r12_task()
    _ensure_backtest_artifact_prune_task()
    _ensure_research_cache_task()
    _ensure_qvix_task()
    _ensure_midterm_basic_task()


def _current_code_revision() -> str:
    """当前主工作树 git HEAD（不走进程缓存：worker 每个任务从磁盘加载代码，HEAD 可能在任务运行中移动）。"""
    try:
        from app.core.deployment_identity import _git_head_revision

        return _git_head_revision() or "unknown"
    except Exception:  # noqa: BLE001 - 观测字段，失败不影响任务
        return "unknown"


def _stamp_code_revision(result: dict, start_revision: str) -> None:
    """把任务开始/结束时的 code_revision 写进 result_json（scheduled_task_runs），暴露 worker 版本混用。

    worker 常驻，每个任务从磁盘主工作树加载代码；合并/切分支发生在任务中间时，同一次运行前后半段会跑不同版本。
    """
    if not isinstance(result, dict):
        return
    end_revision = _current_code_revision()
    result.setdefault("code_revision", start_revision)
    if end_revision != start_revision:
        result["code_revision_end"] = end_revision
        result["code_revision_changed_during_run"] = True
        logger.warning("调度任务运行期间 code_revision 变化: %s -> %s", start_revision[:12], end_revision[:12])


def _execute_task(
    task_id: str,
    *,
    force: bool = False,
    trigger_source: str = "schedule",
    scheduled_at: datetime | None = None,
) -> None:
    """执行单个调度任务（同步包装异步）。

    trigger_source=schedule 时必须带上 Prefect 计划触发时刻 scheduled_at，
    用它判定休市日和迟到超时（见 schedule_gate）。手动触发不受这两条限制。
    """
    if trigger_source == "schedule" and scheduled_at is None:
        raise ValueError(f"定时触发的调度任务 {task_id} 缺少计划触发时刻 scheduled_at")
    if _is_task_running(task_id):
        logger.warning("调度任务 %s 正在执行中，跳过重复触发", task_id)
        return

    start_revision = _current_code_revision()
    logger.info("调度任务开始: %s（code_revision=%s）", task_id, start_revision[:12])
    _mark_running(task_id)

    db = SessionLocal()
    task_run_id: str | None = None
    try:
        task = db.get(ScheduledTask, task_id)
        if not task or (not task.enabled and not force):
            logger.info("调度任务 %s 已禁用或不存在，跳过", task_id)
            return

        payload = json.loads(task.payload_json or "{}")
        task_type = task.task_type
        task_run_id = start_task_run(db, task, trigger_source=trigger_source).task_run_id

        if trigger_source == "schedule" and task_type not in SCHEDULE_GATE_EXEMPT_TASK_TYPES:
            from app.services.schedule_gate import schedule_skip_reason
            from app.services.tushare_client import is_open_trade_date

            skip_reason = schedule_skip_reason(
                scheduled_at, datetime.now(timezone.utc), is_open_trade_date
            )
            if skip_reason is not None:
                logger.info("调度任务 %s %s", task_id, skip_reason)
                finish_task_run(
                    db,
                    task_run_id,
                    status="skipped",
                    summary=skip_reason,
                    result={
                        "status": "skipped",
                        "skipped": True,
                        "reason": skip_reason,
                        "scheduled_at": scheduled_at.isoformat(),
                        "summary_text": skip_reason,
                    },
                )
                return

        # 正式链路（出票/中长线/大宗钩子/结算/日更）：数据网关一律拒绝旧缓存（stale）数据。
        from app.services.datasource.cache import formal_chain

        with formal_chain():
            if task_type == "recommendation_run":
                try:
                    result = asyncio.run(
                        _run_postclose_pipeline(db, payload)
                        if payload.get("pre_run_full_sync")
                        else _run_standalone_recommendation_task(db, payload)
                    )
                except ValueError as ve:
                    # 无可运行 Skill（全部禁用/退役）→ 优雅跳过而非报错。其它 ValueError 透传。
                    skip = _recommendation_run_error_to_skip(task_id, payload, ve)
                    if skip is not None:
                        result = skip
                    else:
                        raise
            elif task_type == TASK_TYPE_FORMAL_SAFETY_NET:
                result = asyncio.run(_safety_net_run(db, payload))
            elif task_type == TASK_TYPE_BLOCK_TRADE_BACKUP:
                # 实际出票由下方 BLOCK_TRADE_HOOK_TASK_IDS 钩子完成（T=上一交易日，幂等）。
                result = {"summary_text": "盘前大宗交易备份出票"}
            elif task_type == TASK_TYPE_STRATEGY_EXPOSURE_RUN:
                result = {"skipped": True, "status": "skipped", "summary_text": "策略曝光补跑已退役（2026-10-19）"}
            elif task_type == TASK_TYPE_OUTCOME_LABEL:
                result = _run_outcome_label(db, payload)
            elif task_type == TASK_TYPE_DATA_FRESHNESS_CHECK:
                result = _run_data_freshness_check(db, payload)
            elif task_type == TASK_TYPE_STOCK_IDENTITY_REFRESH:
                result = _run_stock_identity_refresh(db)
            elif task_type == TASK_TYPE_STRATEGY_PROFILE_REFRESH:
                result = _run_strategy_profile_refresh(db, payload)
            elif task_type == TASK_TYPE_DATA_HEALTH_SNAPSHOT:
                result = _run_data_health_snapshot(db, payload)
            elif task_type == TASK_TYPE_ROLLING_R12:
                result = _run_rolling_r12(db, payload)
            elif task_type == TASK_TYPE_BACKTEST_ARTIFACT_PRUNE:
                result = _run_backtest_artifact_prune(db, trigger_source=trigger_source)
            elif task_type == TASK_TYPE_RESEARCH_CACHE_REFRESH:
                result = _refresh_kpl_list_cache(task_id)
            elif task_type == TASK_TYPE_QVIX_REFRESH:
                result = _refresh_qvix(task_id)
            elif task_type == TASK_TYPE_MIDTERM_BASIC_SNAPSHOT:
                result = _refresh_midterm_basic(task_id)
            elif task_type == TASK_TYPE_INTRADAY_LOCK_SHADOW:
                result = _run_intraday_lock_shadow(db, payload)
            elif task_type in ("data_sync", "pool_refresh", "data_backfill"):
                result = _run_data_sync(db, payload, task_type=task_type)
            else:
                raise RuntimeError(f"未知任务类型: {task_type}")

            # [中线] mid-block-trade-premium：Tushare 大宗交易约 21:00 发布。
            # 主：21:00 晚间全域数据补数完成后跑当日；备：08:03 midterm_block_trade_premarket 补跑上一交易日（幂等）。
            if task_id in BLOCK_TRADE_HOOK_TASK_IDS and isinstance(result, dict):
                result["midterm_block_trade"] = _run_block_trade_picks_hook(db, task_id)
            # 21:00 补数后：当天还缺出票且闸门已通过就出票（早于 21:30 主流水线，通常由这里先出齐；幂等，不改补数任务自身状态）。
            if task_id in LATE_REPICK_HOOK_TASK_IDS and isinstance(result, dict):
                # QVIX 增量必须排在出票之前：rsi6-capitulation 的「价格恐慌 OR QVIX 尖峰」
                # 在 QVIX 缺数时静默降级成仅价格门。独立的 21:10 定时任务晚于这里的出票，
                # 只靠它当日出票永远读不到当日 QVIX。非致命，失败只告警不改补数任务状态。
                result["qvix_refresh"] = _refresh_qvix(task_id)
                # 股东减持事件排在出票之前：mid-reduce-dip 恢复日频时读当天减持公告（L-252）。
                result["holdertrade_de_refresh"] = _refresh_holdertrade_de(db, task_id)
                result["late_repick"] = asyncio.run(_late_repair_repick(db, task_id))
                lr = result["late_repick"]
                if lr.get("status") == "completed" and lr.get("recommendation"):
                    result["summary_text"] = (str(result.get("summary_text") or "")
                                              + f"；补跑 {lr.get('trade_date')} 正式出票 "
                                              f"{lr['recommendation'].get('completed_count')}/{lr['recommendation'].get('strategy_count')}")
                # 出票之后再重导研究 parquet（不抢出票时间）
                result["research_parquet_export"] = _export_research_parquets(task_id)
                result["local_fina_refresh"] = _refresh_local_fina(task_id)

        _stamp_code_revision(result, start_revision)
        finish_task_run(
            db,
            task_run_id,
            status=_task_result_status(result),
            error=_task_result_error(result),
            summary=str(result.get("summary_text") or ""),
            result=result,
        )
        logger.info("调度任务完成: %s", task_id)
        _sync_task_status_alert(task_id, task_run_id, _task_result_status(result), str(result.get("summary_text") or ""))
    except RetryablePostcloseReadinessError as exc:
        # 只把结构化确认的当日辅助数据滞后传播给 Prefect。每次重试都会重新进入
        # _execute_task、创建新 Session；这里先完整落盘本次同步/刷新证据。
        logger.warning("盘后辅助数据暂未就绪，等待 Prefect 重试: %s", exc)
        db.rollback()
        try:
            if task_run_id:
                finish_task_run(
                    db,
                    task_run_id,
                    status="failed",
                    error=str(exc),
                    summary=str(exc),
                    result=exc.result,
                )
        except Exception:
            logger.exception("记录盘后可重试失败状态时出错: %s", task_id)
        _sync_task_status_alert(task_id, task_run_id, "failed", str(exc))
        raise
    except Exception as e:
        logger.exception("调度任务失败: %s", task_id)
        db.rollback()
        try:
            if task_run_id:
                finish_task_run(
                    db,
                    task_run_id,
                    status="failed",
                    error=str(e),
                    summary=str(e),
                    result={"summary_text": str(e)},
                )
        except Exception as exc:  # noqa: BLE001 - intentionally non-blocking
            logger.warning("_execute_task: ignored non-fatal error: %s", exc)
        # 抛异常路径此前只落库、不发 task_status 告警：任务连续异常时看板仍显示上一次
        # 成功状态。与正常返回 failed 的路径保持同一告警语义。
        _sync_task_status_alert(task_id, task_run_id, "failed", str(e))
    finally:
        db.close()
        _mark_done(task_id)


def start_data_health_remediation_now(payload: dict | None = None) -> dict:
    """异步启动一次手工数据健康补数，立即返回任务运行状态。"""
    if not _try_mark_running_memory(MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID):
        running = get_latest_data_health_remediation_task_run()
        if running and running.get("status") == "running":
            return {"started": False, "task_run": running}
        raise RuntimeError("数据补数正在执行中，请等待当前批次完成")

    run_payload = _default_data_health_remediation_payload(payload or {})
    db = SessionLocal()
    task_run_id: str | None = None
    try:
        existing_running = _latest_running_task_run(db, MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID)
        if existing_running is not None:
            _mark_done_memory(MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID)
            return {"started": False, "task_run": serialize_scheduled_task_run(existing_running)}

        task = _manual_data_health_remediation_task(run_payload)
        task_run = start_task_run(db, task, trigger_source="manual")
        task_run_id = task_run.task_run_id
    except Exception:
        _mark_done_memory(MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID)
        raise
    finally:
        db.close()

    from app.orchestration import trigger_manual_remediation
    trigger_manual_remediation(task_run_id, run_payload)
    latest = get_latest_data_health_remediation_task_run()
    return {"started": True, "task_run": latest}


def get_latest_data_health_remediation_task_run() -> dict | None:
    db = SessionLocal()
    try:
        run = db.scalars(
            select(ScheduledTaskRun)
            .where(ScheduledTaskRun.task_id == MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID)
            .order_by(ScheduledTaskRun.started_at.desc())
            .limit(1)
        ).first()
        return serialize_scheduled_task_run(run) if run is not None else None
    finally:
        db.close()


def _latest_running_task_run(db, task_id: str) -> ScheduledTaskRun | None:
    return db.scalars(
        select(ScheduledTaskRun)
        .where(
            ScheduledTaskRun.task_id == task_id,
            ScheduledTaskRun.status == "running",
            ScheduledTaskRun.finished_at.is_(None),
        )
        .order_by(ScheduledTaskRun.started_at.desc())
        .limit(1)
    ).first()


def _execute_manual_data_health_remediation(task_run_id: str, payload: dict) -> None:
    db = SessionLocal()
    try:
        result = _run_manual_data_health_remediation(db, payload)
        finish_task_run(
            db,
            task_run_id,
            status=_task_result_status(result),
            summary=str(result.get("summary_text") or ""),
            result=result,
        )
    except Exception as exc:
        logger.exception("手工数据健康补数失败")
        db.rollback()
        try:
            finish_task_run(
                db,
                task_run_id,
                status="failed",
                error=str(exc),
                summary=str(exc),
                result={"summary_text": str(exc), "remediation_type": "data_health"},
            )
        except Exception:
            logger.exception("手工数据健康补数失败状态写入失败")
    finally:
        db.close()
        _mark_done_memory(MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID)


def _run_manual_data_health_remediation(db, payload: dict) -> dict:
    from app.services.data_gap_remediation_service import (
        DEFAULT_DAILY_KBAR_CODE_LIMIT,
        DEFAULT_REMEDIABLE_TABLES,
        remediate_data_health_gaps,
    )

    target_tables = payload.get("target_tables")
    result = remediate_data_health_gaps(
        db,
        target_tables=list(target_tables) if target_tables is not None else None,
        dry_run=False,
        capital_flow_code_limit=int(payload.get("capital_flow_code_limit", 200)),
        daily_kbar_code_limit=int(payload.get("daily_kbar_code_limit", DEFAULT_DAILY_KBAR_CODE_LIMIT)),
        minute_kbar_code_limit=int(payload.get("minute_kbar_code_limit", 300)),
        post_diagnosis=bool(payload.get("post_diagnosis", True)),
    )
    return {
        **result,
        "summary_text": _data_health_remediation_summary(result),
        "remediation_type": "data_health",
        "target_tables": target_tables or list(DEFAULT_REMEDIABLE_TABLES),
    }


def _manual_data_health_remediation_task(payload: dict) -> ScheduledTask:
    task = ScheduledTask(task_id=MANUAL_DATA_HEALTH_REMEDIATION_TASK_ID)
    task.name = "手动数据补数"
    task.task_type = "data_backfill"
    task.cron_expression = "0 0 * * *"
    task.payload_json = json.dumps(payload, ensure_ascii=False)
    task.enabled = False
    task.is_running = True
    return task


def _run_outcome_label(db, payload: dict) -> dict:
    """结算 pending 推荐 outcome（D 项前瞻验证前置基础设施）。

    收盘后日K同步完成（postclose_daily_kbar_batch 17:40 + auxiliary 18:05）后触发，
    调 label_pending_outcomes 用 T+1 日K结算昨日推荐的执行收益/胜负标签。
    无此前置：自检 D 项前瞻窗口永远报"等结算"，上几轮毒区改动无法前瞻确认。
    """
    from app.services.outcome_service import label_pending_outcomes

    horizon_days = int(payload.get("horizon_days") or 5)
    result = label_pending_outcomes(db, horizon_days=horizon_days)
    labeled = int(result.get("labeled") or 0)
    logger.info("outcome 结算完成: %d 笔（horizon=%d）", labeled, horizon_days)
    return {
        "summary_text": f"结算 {labeled} 笔",
        "labeled": labeled,
        "horizon_days": horizon_days,
    }


def _run_intraday_lock_shadow(db, payload: dict) -> dict:
    """盘中锁利影子链路调度入口（只记录不交易）。

    按 payload.action 分发两个表驱动入口（盘中 poll 走 Prefect deployment 的
    interval job，不经此 handler）：
      - create: 盘前为「前天推荐、昨天入场、今天首个可卖日」的持仓建监控。
                trade_date 缺省取前一工作日（推荐日）——昨天是 T+1 入场日、今天 T+2 可卖；
                outcome 入场的 17:30 数据闸门由 service 内 create_monitors_for_trade_date
                空结果兜底（未确认入场则不建，幂等，下一可卖日补建）。
      - settle: 盘后回填今日触发信号的 post_trigger 走势 + 当时实际出场占位。
    """
    from app.services.intraday_lock_service import (
        create_monitors_for_trade_date,
        settle_signals,
    )
    from app.services.tushare_client import get_pro

    action = str(payload.get("action") or "").strip().lower()
    if action == "create":
        trade_date = str(
            payload.get("trade_date") or previous_weekday(datetime.now().date()).isoformat()
        )
        created = create_monitors_for_trade_date(db, trade_date)
        logger.info("盘中锁利建监控完成: trade_date=%s 新建 %d 个", trade_date, created)
        return {
            "summary_text": f"建监控 {created} 个（{trade_date}）",
            "action": action,
            "trade_date": trade_date,
            "created": created,
        }
    if action == "settle":
        stats = settle_signals(db, get_pro())
        logger.info("盘中锁利盘后回填完成: %s", stats)
        return {
            "summary_text": (
                f"回填 {stats.get('settled', 0)} 个信号"
                f"（跳过 {stats.get('skipped', 0)} / 错误 {stats.get('errors', 0)}）"
            ),
            "action": action,
            **stats,
        }
    raise RuntimeError(f"未知盘中锁利 action: {action!r}（支持 create/settle）")


def _run_data_sync(db, payload: dict, *, task_type: str = "data_sync") -> dict:
    """统一数据同步入口，按 sync_scope 执行可恢复的小阶段。"""
    from app.services.cache_hooks import invalidate as _invalidate_cache

    def invalidate_pool_status_cache() -> None:
        _invalidate_cache("pool_status")
    from app.services.data_health_service import clear_data_health_cache
    from app.services.market_pool import refresh_quote_pool

    sync_scope = str(payload.get("sync_scope") or _default_sync_scope(task_type))
    result: dict[str, object] = {"sync_scope": sync_scope, "steps": []}
    step_timings: dict[str, float] = {}
    summary_parts: list[str] = []
    # 纯观测：每阶段耗时（秒），不影响任何写库逻辑，用于盘后流水线 profile。
    import time as _time

    _t0 = _time.perf_counter()

    def _lap() -> float:
        nonlocal _t0
        now = _time.perf_counter()
        elapsed, _t0 = round(now - _t0, 1), now
        return elapsed

    # 1. 刷新行情池
    if sync_scope in ("quotes", "all"):
        _lap()
        quotes, meta = refresh_quote_pool(db)
        invalidate_pool_status_cache()
        clear_data_health_cache()
        logger.info("行情池刷新: %d 条行情, %s", len(quotes), meta)
        result["quotes"] = {"refreshed": len(quotes), "meta": meta}
        quote_trade_dates = [str(row.get("trade_date") or "") for row in quotes if row.get("trade_date")]
        if quote_trade_dates:
            result["trade_date"] = max(quote_trade_dates)
        summary_parts.append(f"行情池 {len(quotes)} 条")
        result["steps"].append({"name": "quotes", "status": "completed", "row_count": len(quotes)})
        step_timings["quotes"] = _lap()

    # 2. 按交易日批量回填日K，避免逐股票脚本在全市场 force 模式下长时间超时。
    if sync_scope in ("daily_bars", "all"):
        _lap()
        daily_payload = dict(payload)
        if sync_scope == "all":
            daily_payload["health_post_diagnosis"] = False
        daily_kbar_batch = _run_daily_kbar_batch(daily_payload)
        invalidate_pool_status_cache()
        clear_data_health_cache()
        result["daily_kbar_batch"] = daily_kbar_batch
        summary_parts.append(_sync_step_summary("日K按日批量补数", daily_kbar_batch))
        result["steps"].append({"name": "daily_kbar_batch", "status": daily_kbar_batch.get("status")})
        step_timings["daily_kbar_batch"] = _lap()

    # 3. 回填辅助数据。all 模式必须先完成辅助数据，再做最终健康诊断。
    if sync_scope in ("auxiliary", "all"):
        _lap()
        auxiliary_payload = dict(payload)
        auxiliary_payload["trade_date"] = _bounded_auxiliary_trade_date(
            auxiliary_payload.get("trade_date"),
            _latest_allowed_bar_date(),
        )
        auxiliary = _run_auxiliary_remediation(auxiliary_payload)
        invalidate_pool_status_cache()
        clear_data_health_cache()
        result["auxiliary"] = auxiliary
        summary_parts.append(_sync_step_summary("辅助数据补数完成", auxiliary))
        result["steps"].append({"name": "auxiliary", "status": auxiliary.get("status")})
        step_timings["auxiliary"] = _lap()
        # 小石另类数据回退（margin_detail 缺口 / 解禁日历）已于 2026-11-15 随该源退役停止：
        # 端点不可达，每日调用只是把失败写进 result。恢复订阅后从 retired.py 去掉即可。
        from app.services.datasource.retired import is_retired

        if not is_retired("xiaoshi"):
            try:
                from app.services.xiaoshi_alt_data import sync_xiaoshi_alt_data

                result["xiaoshi_alt"] = sync_xiaoshi_alt_data(db)
            except Exception as exc:  # pragma: no cover - 防御  # noqa: BLE001
                result["xiaoshi_alt"] = {"errors": [str(exc)[:160]]}
        step_timings["xiaoshi_alt"] = _lap()
        # 东财另类数据备份（margin_detail 缺口 / 未来解禁日历），flag eastmoney.alt 默认关闭。
        try:
            from app.services.datasource.eastmoney import sync_eastmoney_alt

            result["eastmoney_alt"] = sync_eastmoney_alt(db, str(payload.get("trade_date") or datetime.now().strftime("%Y%m%d")))
        except Exception as exc:  # pragma: no cover  # noqa: BLE001
            result["eastmoney_alt"] = {"errors": [str(exc)[:160]]}
        # margin_detail 截断补缺（promax 分页上限 2001 行只有沪市）：独立于 eastmoney.alt 总开关，
        # 只插缺失代码、不覆盖已有行；盘中只记待补，盘后处理。开关 ASHARE_MARGIN_FILL_ENABLED（默认开）。
        try:
            from app.services.margin_detail_fill import run_margin_detail_fill

            result["margin_detail_fill"] = run_margin_detail_fill(
                db, str(payload.get("trade_date") or datetime.now().strftime("%Y%m%d"))
            )
        except Exception as exc:  # pragma: no cover  # noqa: BLE001
            result["margin_detail_fill"] = {"errors": [str(exc)[:160]]}

    # 4. 最终健康补数与诊断，确保后续推荐读取的是所有同步阶段之后的快照。
    if sync_scope in ("health_remediation", "all") and not bool(payload.get("skip_health_remediation")):
        _lap()
        health_remediation = _run_data_health_remediation(payload)
        invalidate_pool_status_cache()
        clear_data_health_cache()
        result["health_remediation"] = health_remediation
        summary_parts.append(_sync_step_summary("健康补数完成", health_remediation))
        result["steps"].append({"name": "health_remediation", "status": health_remediation.get("status")})
        step_timings["health_remediation"] = _lap()
        if isinstance(health_remediation.get("timings_seconds"), dict):
            result["health_remediation_timings_seconds"] = health_remediation["timings_seconds"]

    result["status"] = _task_result_status(result)
    result["summary_text"] = "；".join(summary_parts) if summary_parts else "自动任务执行完成"
    if step_timings:
        result["step_timings_seconds"] = step_timings
    return result


def _bounded_auxiliary_trade_date(requested: object, latest_closed: object) -> str:
    def normalize(value: object) -> str:
        raw = str(value or "").strip()
        if len(raw) == 8 and raw.isdigit():
            raw = f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
        return datetime.strptime(raw, "%Y-%m-%d").date().isoformat()

    closed = normalize(latest_closed)
    if requested in (None, ""):
        return closed
    return min(normalize(requested), closed)


def _run_daily_kbar_batch(payload: dict) -> dict:
    from app.services.data_gap_remediation_service import (
        DEFAULT_DAILY_KBAR_CODE_LIMIT,
        remediate_data_health_gaps,
    )

    db = SessionLocal()
    try:
        result = remediate_data_health_gaps(
            db,
            target_tables=["daily_kbar"],
            daily_kbar_code_limit=int(payload.get("health_daily_kbar_code_limit") or DEFAULT_DAILY_KBAR_CODE_LIMIT),
            post_diagnosis=bool(payload.get("health_post_diagnosis", True)),
        )
        # K 线同步后修本地可算指标（ma5/ma10/ma20/vol_ratio/bias/breakout/max_dd）。
        # remediate_data_health_gaps 只检测行数缺失，不检测 ma5=0——批量同步写入 0 指标时
        # 不会被自动修复，导致 _build_stock_from_bars fallback 重算（策略能跑但数据质量差）。
        # try/except 保护：指标补齐是 best-effort 增强，不能因它失败而让 K 线同步整体失败。
        try:
            indicator_fix = _backfill_missing_local_indicators(db, days=7)
            if indicator_fix.get("fixed_dates"):
                result.setdefault("indicator_backfill", indicator_fix)
                logger.info("daily_kbar_batch 后补本地指标: %s", indicator_fix)
        except Exception as exc:  # noqa: BLE001 - logged or recorded, non-blocking by design
            logger.warning("daily_kbar_batch 后补本地指标失败（不影响 K 线同步）: %s", exc)
        return result
    finally:
        db.close()


def _backfill_missing_local_indicators(db, days: int = 7) -> dict:
    """检测最近 N 天 ma5=0 占比 >50% 的交易日，调 backfill_indicators.backfill_date 修复。

    与 scripts/backfill_indicators.py 同逻辑，供 scheduler 在 K 线同步后自动调用，
    避免 ma5=0 全市场缺失（07-07/07-03 曾发生 5505 只全 0）。
    """
    import sys as _sys
    from pathlib import Path as _Path
    scripts_dir = _Path(__file__).resolve().parent.parent.parent / "scripts"
    if str(scripts_dir) not in _sys.path:
        _sys.path.insert(0, str(scripts_dir))
    from backfill_indicators import _dates_needing_indicators, backfill_date

    dates = _dates_needing_indicators(db, days)
    fixed: list[dict] = []
    for trade_date in dates:
        stats = backfill_date(db, trade_date)
        fixed.append({"trade_date": trade_date, **stats})
    return {"fixed_dates": fixed}


def _run_data_health_remediation(payload: dict) -> dict:
    from app.services.data_gap_remediation_service import (
        DEFAULT_DAILY_KBAR_CODE_LIMIT,
        HEALTH_REMEDIATION_TABLES,
        remediate_data_health_gaps,
    )

    target_tables = payload.get("health_remediation_tables")
    if target_tables is None:
        target_tables = list(HEALTH_REMEDIATION_TABLES)
    db = SessionLocal()
    try:
        return remediate_data_health_gaps(
            db,
            target_tables=list(target_tables),
            capital_flow_code_limit=int(payload.get("health_capital_flow_code_limit") or payload.get("flow_top_n") or 300),
            daily_kbar_code_limit=int(payload.get("health_daily_kbar_code_limit") or DEFAULT_DAILY_KBAR_CODE_LIMIT),
            minute_kbar_code_limit=int(payload.get("health_minute_kbar_code_limit") or payload.get("tushare_aux_top_n") or 300),
            post_diagnosis=bool(payload.get("health_post_diagnosis", True)),
        )
    finally:
        db.close()


def _aux_snapshot_fallback_covered(db, dataset_key: str, errors, trade_date: str) -> bool:
    """快照指针类错误且 MySQL 主表当日行数达到 inventory 下限时，判定兜底数据可用。"""
    from app.services.auxiliary.production import AUXILIARY_DATASET_INVENTORY

    codes = {str(getattr(getattr(error, "code", error), "value", getattr(error, "code", error))) for error in errors}
    if not codes or not codes <= {"snapshot_publish_blocked", "snapshot_pointer_missing"}:
        return False
    entry = next((row for row in AUXILIARY_DATASET_INVENTORY if row.key == dataset_key), None)
    if entry is None or entry.minimum_record_count <= 0:
        return False
    day = str(trade_date).replace("-", "")[:8]
    if len(day) != 8:
        return False
    iso = f"{day[:4]}-{day[4:6]}-{day[6:8]}"
    # 不用 DATE(col)=:d 包裹：这些表的 freshness_field 都是 YYYY-MM-DD 字符串列，
    # 函数包裹会让索引失效。实测 capital_flow（550 万行）从 6765ms 降到 2ms。
    count = db.execute(
        text(f"SELECT COUNT(*) FROM {entry.model.__tablename__} WHERE {entry.freshness_field} = :d"),
        {"d": iso},
    ).scalar()
    return int(count or 0) >= entry.minimum_record_count


def _aux_upstream_pending(dataset_key: str, trade_date: str) -> bool:
    """该数据集当日是否处于「上游未发全、已排队等下一周期补」的状态。

    只有自带待补清单的数据集才问（见 _AUX_FILL_PENDING_DATASETS）。margin_detail_fill 的
    upstream_pending 要求日期在清单里且最近一次补缺记录是 incomplete（问遍启用的源仍不全）。
    2026-12-11 实测：teajoin 与东财都只发沪市 2020 行，深交所原始报表 0 行，属于上游 T+1 未发全。
    """
    if dataset_key not in _AUX_FILL_PENDING_DATASETS:
        return False
    from app.services.margin_detail_fill import upstream_pending

    return upstream_pending(trade_date)


def _run_auxiliary_remediation(payload: dict) -> dict:
    from app.services.data_gap_remediation_service import (
        AUXILIARY_REMEDIATION_TABLES,
        remediate_data_health_gaps,
    )
    from app.services.auxiliary.production import AUXILIARY_DATASET_INVENTORY

    target_tables = payload.get("auxiliary_remediation_tables")
    if target_tables is None:
        target_tables = list(AUXILIARY_REMEDIATION_TABLES)
    db = SessionLocal()
    try:
        result = remediate_data_health_gaps(
            db,
            target_tables=list(target_tables),
            capital_flow_code_limit=int(payload.get("auxiliary_capital_flow_code_limit") or payload.get("flow_top_n") or 300),
            post_diagnosis=bool(payload.get("auxiliary_post_diagnosis", True)),
        )

        # 独立辅助任务也必须拥有明确交易日；此前缺失该字段导致整个批量分支静默跳过。
        trade_date = str(payload.get("trade_date") or result.get("trade_date") or _latest_allowed_bar_date())
        from app.services.auxiliary.application import run_auxiliary_application

        datasets = tuple(
            payload.get("auxiliary_batch_datasets")
            or [entry.key for entry in AUXILIARY_DATASET_INVENTORY]
        )
        if not payload.get("auxiliary_batch_datasets"):
            datasets, skipped_gaps = _skip_slow_known_gaps(datasets, trade_date)
            if skipped_gaps:
                result["skipped_known_gaps"] = skipped_gaps
        auxiliary = run_auxiliary_application(
            db,
            instruments=(),
            trade_date=trade_date,
            refresh=True,
            datasets=datasets,
        )
        result["trade_date"] = trade_date
        result["batch_sync"] = {
            item.dataset_key: {
                "status": _batch_sync_item_status(
                    item.dataset_key,
                    item.errors,
                    fallback_covered=_aux_snapshot_fallback_covered(db, item.dataset_key, item.errors, trade_date),
                    upstream_pending=_aux_upstream_pending(item.dataset_key, trade_date),
                ),
                "count": item.coverage.record_count,
                "errors": [error.code.value for error in item.errors],
                # 此前只留错误码（fetch_failed / persist_failed），根因无从查起；补上阶段、异常类型与上游原文。
                **({"error_details": [_aux_error_detail(error) for error in item.errors]} if item.errors else {}),
                **({"known_gap": _KNOWN_AUX_SOURCE_GAPS[item.dataset_key]}
                   if item.errors and item.dataset_key in _KNOWN_AUX_SOURCE_GAPS else {}),
            }
            for item in auxiliary.orchestrated.results
        }
        known = sorted(k for k, v in result["batch_sync"].items() if v["status"] == "known_gap")
        if known:
            result["known_source_gaps"] = known
            logger.warning("[WARN:AUX_KNOWN_GAP] 已知数据源长期缺口（不计失败）：%s", ", ".join(known))
        degraded = sorted(k for k, v in result["batch_sync"].items() if v["status"] == "degraded")
        if degraded:
            result["degraded_datasets"] = degraded
            logger.warning("[WARN:AUX_DEGRADED] 快照指针缺失但 MySQL 兜底行数达标（不计失败）：%s",
                           ", ".join(degraded))
        pending = sorted(k for k, v in result["batch_sync"].items() if v["status"] == "pending_upstream")
        if pending:
            result["pending_upstream_datasets"] = pending
            logger.warning("[WARN:AUX_PENDING_UPSTREAM] 上游当日未发全、已在待补清单等下一周期重试（不计失败）：%s",
                           ", ".join(pending))
        # S4 application boundary 明确把事务所有权交给调用方；调度入口必须提交，
        # 否则 Session close 会把已经拉取和 upsert 的批量数据全部回滚。
        db.commit()
        # 先提交再等限流窗口，避免事务悬挂；重试成功的数据集会覆盖 batch_sync 里的失败条目
        _retry_rate_limited_aux_datasets(db, auxiliary, result, trade_date, payload)
        db.commit()
        if any(item["status"] == "failed" for item in result["batch_sync"].values()):
            result["status"] = "partial_failed"

        # 回填最近窗口缺口日：run_auxiliary_application 只按参考日单日拉取，
        # 若前几个交易日的数据在当日盘后未拉到（管线失败 / Tushare 当日延迟），
        # 这些缺口会长期滞留——只补参考日永远填不满。这里对窗口内早于参考日
        # 的交易日逐日回填「按 trade_date 批量」的数据集，让历史缺口自愈。
        window_days = int(payload.get("auxiliary_backfill_window_days") or 5)
        window_backfill = _backfill_auxiliary_window_gaps(
            db,
            reference_trade_date=trade_date,
            window_days=window_days,
        )
        if window_backfill.get("backfilled_dates"):
            result["window_backfill"] = window_backfill

        # stk_limit（涨跌停价）不在 S4 AUXILIARY_DATASET_INVENTORY，此前只靠
        # 未调度的 daily_data_cron（已删除）补，长期 stale。它按 trade_date 批量
        # (pro.stk_limit(trade_date=))，与辅助窗口回填同节奏，这里一并补缺口日。
        if not bool(payload.get("skip_stk_limit_backfill")):
            stk_limit_backfill = _backfill_stk_limit_window(
                db,
                reference_trade_date=trade_date,
                window_days=window_days,
            )
            if stk_limit_backfill.get("backfilled_dates"):
                result["stk_limit_backfill"] = stk_limit_backfill

        return result
    finally:
        db.close()


def _aux_error_detail(error) -> dict[str, Any]:
    return {
        "code": error.code.value,
        "stage": getattr(error.stage, "value", str(error.stage)),
        "exception_type": error.exception_type,
        "message": str(error.message)[:400],
    }


_AUX_RETRYABLE_MARKERS = ("rate_limit", "circuit", "timeout", "timed out", "temporarily")


def _aux_error_is_rate_limited(error) -> bool:
    text_ = str(error.message).lower()
    return any(m in text_ for m in _AUX_RETRYABLE_MARKERS)


def _retry_rate_limited_aux_datasets(db, auxiliary, result: dict, trade_date: str, payload: dict) -> None:
    """辅助数据集因 promax 限流窗口（5 分钟/30 分钟/1 小时）/熔断失败时，等窗口滚动后只重试这些数据集一次。

    quota_exhausted（quantdata 日额度）不是等一等能好的，不重试。重试成功的数据集覆盖原结果并记 retried=True。
    """
    import time as _time

    failed = {
        item.dataset_key: item for item in auxiliary.orchestrated.results
        if result["batch_sync"].get(item.dataset_key, {}).get("status") == "failed"
        and item.errors and all(_aux_error_is_rate_limited(e) for e in item.errors)
    }
    wait = float(payload.get("auxiliary_retry_wait_seconds", 330))
    if not failed or wait < 0 or payload.get("skip_auxiliary_retry"):
        return
    logger.warning("辅助数据集限流失败 %s，%.0fs 后重试一次", sorted(failed), wait)
    _time.sleep(wait)
    from app.services.auxiliary.application import run_auxiliary_application

    try:
        retry = run_auxiliary_application(db, instruments=(), trade_date=trade_date, refresh=True,
                                          datasets=tuple(failed))
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("辅助数据集重试失败: %s", exc, exc_info=True)
        for key in failed:
            result["batch_sync"][key]["retry_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        return
    for item in retry.orchestrated.results:
        entry = {
            "status": _batch_sync_item_status(
                item.dataset_key,
                item.errors,
                fallback_covered=_aux_snapshot_fallback_covered(
                    db, item.dataset_key, item.errors, trade_date),
                upstream_pending=_aux_upstream_pending(item.dataset_key, trade_date),
            ),
            "count": item.coverage.record_count,
            "errors": [e.code.value for e in item.errors],
            "retried": True,
        }
        if item.errors:
            entry["error_details"] = [_aux_error_detail(e) for e in item.errors]
        result["batch_sync"][item.dataset_key] = entry


def _backfill_auxiliary_window_gaps(
    db,
    *,
    reference_trade_date: str,
    window_days: int,
) -> dict[str, Any]:
    """对最近 window_days 个交易日中早于参考日的缺口日逐日回填辅助数据集。

    只回填「按 trade_date 批量」的数据集（见 _AUXILIARY_TRADE_DATE_BATCH_DATASETS），
    避免对事件型/季频数据集做无意义的逐日拉取。每个缺口日一次
    run_auxiliary_application 调用，内部按数据集并行拉取全市场批量，upsert 去重，
    已有数据不会被重复写入。
    """
    from app.services.auxiliary.application import run_auxiliary_application
    from app.models.tables import DailyKbar
    from sqlalchemy import func, select

    backfilled: list[dict[str, Any]] = []
    if not reference_trade_date or window_days <= 0:
        return {"backfilled_dates": backfilled}

    # 取最近 window_days+1 个交易日（含参考日），用于逐日回填窗口内的缺口。
    ref_compact = reference_trade_date.replace("-", "")
    trade_days = _recent_trade_day_compacts(db, ref_compact, window_days + 1)
    # 去掉参考日本身（已在上一步跑过），按时间正序回填，保证时序。
    # 去掉参考日本身（已在上一步跑过），按时间正序回填，保证时序。
    gap_dates = [d for d in trade_days if d != ref_compact]
    gap_dates.reverse()
    if not gap_dates:
        return {"backfilled_dates": backfilled}

    for compact in gap_dates:
        iso = f"{compact[:4]}-{compact[4:6]}-{compact[6:8]}"
        try:
            aux = run_auxiliary_application(
                db,
                instruments=(),
                trade_date=iso,
                refresh=True,
                datasets=_AUXILIARY_TRADE_DATE_BATCH_DATASETS,
            )
            db.commit()
            backfilled.append({
                "trade_date": iso,
                "status": "success" if not any(item.errors for item in aux.orchestrated.results) else "partial",
                "datasets": {
                    item.dataset_key: {
                        "status": "failed" if item.errors else "success",
                        "count": item.coverage.record_count,
                    }
                    for item in aux.orchestrated.results
                },
            })
        except Exception as exc:  # noqa: BLE001 - logged or recorded, non-blocking by design
            logger.warning("辅助数据窗口回填 %s 失败: %s", iso, str(exc)[:120])
            try:
                db.rollback()
            except Exception as exc:  # noqa: BLE001 - intentionally non-blocking
                logger.debug("_backfill_auxiliary_window_gaps: ignored non-fatal error: %s", exc)
            backfilled.append({"trade_date": iso, "status": "failed", "error": str(exc)[:120]})
    return {"backfilled_dates": backfilled}


def _backfill_stk_limit_window(
    db,
    *,
    reference_trade_date: str,
    window_days: int,
) -> dict[str, Any]:
    """对最近 window_days 个交易日回填 stk_limit（涨跌停价）。

    stk_limit 不在 S4 辅助数据集清单，此前无盘后补数路径。按 trade_date 批量
    (pro.stk_limit(trade_date=)) 一次拉全市场，逐日 upsert。已有数据不会被
    重复写入（on_duplicate_key_update）。
    """
    from sqlalchemy.dialects.mysql import insert as mysql_insert
    from app.models.tables import StkLimit
    from app.services.tushare_client import get_pro

    backfilled: list[dict[str, Any]] = []
    if not reference_trade_date or window_days <= 0:
        return {"backfilled_dates": backfilled}

    ref_compact = reference_trade_date.replace("-", "")
    trade_days = _recent_trade_day_compacts(db, ref_compact, window_days + 1)
    # 含参考日；按正序回填，参考日也要补（此前管线从不补 stk_limit）。
    gap_dates = list(reversed([d for d in trade_days]))
    if not gap_dates:
        return {"backfilled_dates": backfilled}

    pro = get_pro()
    for compact in gap_dates:
        iso = f"{compact[:4]}-{compact[4:6]}-{compact[6:8]}"
        try:
            df = pro.stk_limit(trade_date=compact)
        except Exception as exc:  # noqa: BLE001 - logged or recorded, non-blocking by design
            logger.warning("stk_limit(%s) 拉取失败: %s", iso, str(exc)[:120])
            backfilled.append({"trade_date": iso, "status": "failed", "error": str(exc)[:120]})
            continue
        if df is None or df.empty:
            backfilled.append({"trade_date": iso, "status": "empty", "count": 0})
            continue
        rows = []
        for _, r in df.iterrows():
            code = str(r.get("ts_code", "")).split(".")[0]
            if len(code) != 6:
                continue
            rows.append({
                "code": code,
                "trade_date": iso,
                "up_limit": _safe_float(r.get("up_limit")),
                "down_limit": _safe_float(r.get("down_limit")),
            })
        if not rows:
            backfilled.append({"trade_date": iso, "status": "empty", "count": 0})
            continue
        stmt = mysql_insert(StkLimit).values(rows)
        stmt = stmt.on_duplicate_key_update(
            up_limit=stmt.inserted.up_limit,
            down_limit=stmt.inserted.down_limit,
        )
        db.execute(stmt)
        db.commit()
        backfilled.append({"trade_date": iso, "status": "success", "count": len(rows)})
    return {"backfilled_dates": backfilled}


def _recent_trade_day_compacts(db, ref_compact: str, limit: int) -> list[str]:
    """最近 limit 个交易日（含 ref_compact），紧凑 YYYYMMDD 格式，倒序。

    库里的 trade_date 已经是 YYYY-MM-DD 字符串，字典序与日期序一致。原先用
    ``REPLACE(trade_date,'-','')`` 包住列再比较，WHERE/GROUP BY/ORDER BY 全是表达式，
    ``(trade_date, ma5)`` 索引完全用不上——实测全表扫 613 万行 13.7 秒，改成直接
    字符串区间比较后 268ms。
    """
    from app.models.tables import DailyKbar
    from sqlalchemy import select

    ref_dashed = f"{ref_compact[:4]}-{ref_compact[4:6]}-{ref_compact[6:8]}"
    rows = db.scalars(
        select(DailyKbar.trade_date)
        .where(DailyKbar.trade_date.is_not(None), DailyKbar.trade_date <= ref_dashed)
        .group_by(DailyKbar.trade_date)
        .order_by(DailyKbar.trade_date.desc())
        .limit(max(1, limit))
    ).all()
    return [str(r).replace("-", "") for r in rows if r]


def _run_backfill_script(payload: dict) -> dict:
    """执行日K线回填脚本。"""
    import subprocess
    import sys
    from pathlib import Path

    from app.core.config import get_settings

    scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
    script = scripts_dir / "backfill_daily_bars.py"
    if not script.exists():
        raise RuntimeError(f"回填脚本不存在: {script}")

    args = [sys.executable, str(script)]
    if payload.get("days"):
        args.extend(["--days", str(payload["days"])])
    if payload.get("min_bars"):
        args.extend(["--min-bars", str(payload["min_bars"])])
    if payload.get("limit"):
        args.extend(["--limit", str(payload["limit"])])
    if payload.get("offset"):
        args.extend(["--offset", str(payload["offset"])])
    if payload.get("commit_interval"):
        args.extend(["--commit-interval", str(payload["commit_interval"])])
    if payload.get("rate_limit") is not None:
        args.extend(["--rate-limit", str(payload["rate_limit"])])
    if payload.get("force"):
        args.append("--force")
    if payload.get("reset_progress"):
        args.append("--reset-progress")

    timeout = get_settings().script_timeout_seconds or None
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"日K回填脚本失败: {result.stderr[:500]}")
    logger.info("backfill_daily_bars.py 完成:\n%s", result.stdout[-500:])
    return _parse_backfill_stdout(result.stdout)


def _run_auxiliary_script(payload: dict) -> dict:
    """执行辅助数据回填脚本。"""
    import subprocess
    import sys
    from pathlib import Path

    from app.core.config import get_settings

    scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
    script = scripts_dir / "backfill_auxiliary_data.py"
    if not script.exists():
        raise RuntimeError(f"回填脚本不存在: {script}")

    args = [sys.executable, str(script)]
    if payload.get("skip_concepts"):
        args.append("--skip-concepts")
    if payload.get("skip_dragon_tiger"):
        args.append("--skip-dragon-tiger")
    if payload.get("skip_capital_flows"):
        args.append("--skip-capital-flows")
    if payload.get("skip_news"):
        args.append("--skip-news")
    if payload.get("skip_tushare_aux"):
        args.append("--skip-tushare-aux")
    if payload.get("flow_top_n"):
        args.extend(["--flow-top-n", str(payload["flow_top_n"])])
    if payload.get("tushare_aux_top_n"):
        args.extend(["--tushare-aux-top-n", str(payload["tushare_aux_top_n"])])
    if payload.get("trade_date"):
        args.extend(["--trade-date", str(payload["trade_date"])])

    timeout = get_settings().script_timeout_seconds or None
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"辅助数据回填脚本失败: {result.stderr[:500]}")
    logger.info("backfill_auxiliary_data.py 完成:\n%s", result.stdout[-500:])
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return {
        "stdout_tail": "\n".join(lines[-10:]),
        "summary_text": lines[-1] if lines else "辅助数据回填完成",
    }


def _diagnose_postclose_readiness(db, trade_date: str, *, fresh_session: bool = False) -> dict[str, Any]:
    """盘后/补跑共用的数据就绪闸门。

    ``fresh_session=True`` 用于「同一次任务内刚补完数就要复查」的场景（21:00 晚间补数 → 补跑出票）。
    MySQL 默认 REPEATABLE-READ，连接池复用的长事务会把一致性快照钉在事务开始时刻；``force_refresh``
    只跳过进程内缓存，跳不过事务快照，于是同任务 21:02:54 刚写入的 index_daily，21:04 复查时仍被读成
    「最新 11-20」→ 补跑判 gate_blocked → 拖到 22:43 靠自愈 daemon 才出票（2026-11-23 实测）。
    这里先结束当前事务再开独立物理连接重读，与 ``_wait_for_recommendation_run`` 同一个原因。
    """
    from app.services.data_health_service import (
        diagnose_all,
        recommendation_readiness_from_diagnosis,
    )

    if fresh_session:
        from sqlalchemy.orm import Session as _Session

        from app.db.session import engine as _engine

        try:
            db.commit()  # 让本任务已写入的补数结果对其他连接可见
        except Exception:  # noqa: BLE001 - 提交失败不阻断，仍按新连接重读
            db.rollback()
        with _engine.connect() as conn:
            fresh = _Session(bind=conn)
            try:
                diagnosis = diagnose_all(fresh, force_refresh=True)
            finally:
                fresh.close()
    else:
        diagnosis = diagnose_all(db, force_refresh=True)
    readiness = recommendation_readiness_from_diagnosis(
        diagnosis,
        expected_trade_date=trade_date,
    )
    return {
        **readiness,
        "score": diagnosis.get("score"),
        "issues": diagnosis.get("issues") or [],
    }


async def _wait_for_recommendation_run(
    db,
    run_id: str,
    *,
    timeout_seconds: int = 3600,
    poll_seconds: float = 2.0,
) -> dict[str, Any]:
    """等待独立 worker 的最终状态，让调度任务不再把“已入队”误报为完成。

    轮询必须绕开连接池、每次用物理全新连接读取。生产 MySQL 是 REPEATABLE-READ 且
    SessionLocal 走连接池（pool_size=20）：盘后同步阶段的长事务会把某个池连接的
    一致性快照钉在同步开始时刻，归还池后快照不随 commit 推进；``SessionLocal()``
    大概率复用到这同一个连接，于是 ``poll_db.get()`` 一直读到旧的 queued/running，
    把早已完成并 commit 的 worker 误报为超时（实测推荐 2 分钟跑完却空转 3600s）。
    ``engine.connect()`` 每次建立物理新连接，事务快照从当前时刻开始，必然读到最新状态。
    """
    from app.db.session import engine as _engine

    deadline = time.monotonic() + max(1, timeout_seconds)
    terminal = {"completed", "failed", "interrupted", "cancelled"}
    stmt = (
        select(
            RecommendationRun.run_id,
            RecommendationRun.status,
            RecommendationRun.recommended_count,
            RecommendationRun.error_message,
            RecommendationRun.finished_at,
        )
        .where(RecommendationRun.run_id == run_id)
    )
    while time.monotonic() < deadline:
        with _engine.connect() as conn:
            row = conn.execute(stmt).first()
        if row is None:
            raise RuntimeError(f"推荐 Run 不存在: {run_id}")
        status = row.status
        if status in terminal:
            return {
                "run_id": row.run_id,
                "status": status,
                "recommended_count": int(row.recommended_count or 0),
                "error": row.error_message,
                "finished_at": row.finished_at.isoformat() if row.finished_at else None,
            }
        await asyncio.sleep(max(0.1, poll_seconds))
    raise TimeoutError(f"推荐 Run {run_id} 在 {timeout_seconds} 秒内未结束")


def _refresh_recoverable_postclose_aux(
    db,
    *,
    trade_date: str,
    tables: list[str],
) -> dict[str, Any]:
    """逐表短事务刷新；先检查 provider 错误，成功后才提交。

    刷新本身抛错代表数据库、程序或 provider 故障，必须保留原异常与 traceback，
    不能伪装成“数据尚未发布”。只有刷新正常返回但闸门仍只缺当天时才允许退避。
    """
    from app.services.data_gap_remediation_service import (
        _backfill_index_daily_dates,
        _index_ts_codes,
        _refresh_auxiliary_dataset,
    )
    from app.services.data_health_service import clear_data_health_cache

    results: dict[str, Any] = {}
    try:
        for table in tables:
            if table == "index_daily":
                # index_daily 不是 S4 辅助数据集（orchestrator 无此 descriptor，
                # 走 _refresh_auxiliary_dataset 会 KeyError 并让整个盘后正式推荐失败，
                # 2026-10-15 17:35 实测）。与健康补数同一实现：按指数代码拉当日日线 INSERT IGNORE。
                backfill = _backfill_index_daily_dates(db, [trade_date], _index_ts_codes(db))
                results[table] = {
                    "status": "completed",
                    "record_count": int(backfill.get("row_count") or 0),
                    "audit": backfill,
                }
                continue
            count, audit = _refresh_auxiliary_dataset(
                db,
                dataset=table,
                trade_date=trade_date,
            )
            results[table] = {"status": "completed", "record_count": count, "audit": audit}
    finally:
        clear_data_health_cache()
    return results


async def _run_postclose_pipeline(db, payload: dict) -> dict[str, Any]:
    """单一盘后流水线：全量同步 → 健康闸门 → outcome → 正式推荐。

    当且仅当结构化闸门表明 ``index_daily``/``limit_up_board`` 只缺当前交易日时，
    先以短事务立即刷新一次；仍未就绪则抛出可重试异常，由 Prefect 在新 Session 中
    有界退避。任何行情、诊断、历史覆盖或混合缺口均立即硬失败。
    """
    # 纯观测：流水线各阶段耗时（秒），写入 result_json.pipeline_timings_seconds，
    # 用于盘后流水线准点 profile（同步之外的闸门/补刷/outcome/缓存/推荐）。不改任何逻辑。
    _pt_start = time.perf_counter()
    _pt_last = _pt_start
    pipeline_timings: dict[str, float] = {}

    def _plap(name: str) -> None:
        nonlocal _pt_last
        now = time.perf_counter()
        pipeline_timings[name] = round(pipeline_timings.get(name, 0.0) + now - _pt_last, 2)
        _metrics.observe("postclose_stage_duration", now - _pt_last, stage=name)
        pipeline_timings["total"] = round(now - _pt_start, 2)
        _pt_last = now

    trade_date = _latest_allowed_bar_date()
    sync_payload = dict(payload)
    sync_payload.update({"sync_scope": "all", "trade_date": trade_date})
    sync_result = _run_data_sync(db, sync_payload)
    _plap("sync")

    # 交易日历每日盘后刷新一次（经网关 tushare→akshare→baostock）；失败只告警，沿用本地表。
    try:
        from app.services.trade_calendar import refresh_trade_calendar

        sync_result_calendar = refresh_trade_calendar()
    except Exception as exc:  # noqa: BLE001
        sync_result_calendar = {"status": "failed", "error": str(exc)[:300]}
    logger.info("盘后交易日历刷新: %s", sync_result_calendar)
    _plap("trade_calendar")

    # 补齐 Tushare stk_factor 缺失的 RSI/MACD（通达信口径，只填 NULL/0）；失败只告警。
    indicator_fill: dict[str, Any] = {}
    try:
        from app.services.tdx_indicator_fill import fill_recent_indicator_gaps

        indicator_fill = fill_recent_indicator_gaps(db, trade_date)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        indicator_fill = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        logger.warning("tdx indicator gap fill failed: %s", exc)
    _plap("indicator_fill")

    # ma5/10/20/60/250 本地计算：未复权收盘均值，窗口不足写 NULL（不写 0）；失败只告警。
    try:
        from app.services.ma250_fill import fill_moving_averages

        _since = (_dt_mod.date.fromisoformat(str(trade_date)[:10]) - _dt_mod.timedelta(days=15)).isoformat()
        indicator_fill["moving_averages"] = fill_moving_averages(db, since=_since)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("moving-average fill failed: %s", exc)

    # L-093/L-109/L-121 risk vetoes read daily_kbars.ivol20/ivol_dn20; nothing computed them
    # after 2026-09-11, so the vetoes silently stopped. Incremental fill + coverage alert.
    try:
        from app.services.ivol_fill import fill_ivol_incremental

        indicator_fill["ivol"] = fill_ivol_incremental(db, str(trade_date)[:10])
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        indicator_fill["ivol"] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        logger.warning("ivol fill failed: %s", exc)

    # bias_10/max_dd60/atr/ema/obv 等本地可算指标：此前日更无人写（只 09-08 补过一次），只补 NULL，失败只告警。
    try:
        from app.services.local_indicator_fill import fill_local_indicators

        _li_since = (_dt_mod.date.fromisoformat(str(trade_date)[:10]) - _dt_mod.timedelta(days=15)).isoformat()
        indicator_fill["local_indicators"] = fill_local_indicators(db, since=_li_since, end=str(trade_date)[:10])
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        indicator_fill["local_indicators"] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        logger.warning("local indicator fill failed: %s", exc)

    # KDJ/BOLL/CCI/vol_ratio_5/20：quantdata 额度耗尽 / promax 回退只给部分列时整列 NULL（10-20~10-23 事故）。
    # 本地精确复算（已用源数据逐行核对），只填 NULL；失败只告警。窗口取近 15 天以覆盖补数/重跑。
    try:
        from app.services.kdj_boll_cci_fill import fill_kdj_boll_cci

        _kb_since = (_dt_mod.date.fromisoformat(str(trade_date)[:10]) - _dt_mod.timedelta(days=15)).isoformat()
        indicator_fill["kdj_boll_cci"] = fill_kdj_boll_cci(db, since=_kb_since, end=str(trade_date)[:10])
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        indicator_fill["kdj_boll_cci"] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        logger.warning("kdj/boll/cci fill failed: %s", exc)

    # daily_basic（市值/PE/换手）此前从未接入日更，2026-10-09 后停更；补当日 + 停更告警。
    try:
        from app.services.daily_basic_ingest import ingest_daily_basic_with_alert

        indicator_fill["daily_basic"] = ingest_daily_basic_with_alert(db, str(trade_date)[:10])
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        indicator_fill["daily_basic"] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        logger.warning("daily_basic ingest failed: %s", exc)

    # 机构调研 institutional_surveys / 两融汇总 margin_data 回到日更（2026-10-19）；失败只记录不阻断。
    try:
        from app.services.survey_margin_ingest import daily_survey_margin_update

        indicator_fill["survey_margin"] = daily_survey_margin_update(db, str(trade_date)[:10])
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        indicator_fill["survey_margin"] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        logger.warning("survey/margin_data daily update failed: %s", exc)

    # [中长线] 中线策略选股（周五信号日落盘，独立于短线出票）；失败只告警。
    # 结果写入 result_json.midterm_picks（之前只打 INFO，worker 日志不收，完全不可观测）。
    midterm_picks: dict[str, Any] = {}
    try:
        from app.services.midterm_service import generate_picks as _mid_generate_picks

        midterm_picks = {"trade_date": str(trade_date)[:10], "result": _mid_generate_picks(db, trade_date, apply_daily_cap=True, data_gate=True)}
        logger.warning("midterm picks (T=%s): %s", trade_date, midterm_picks["result"])
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        midterm_picks = {"trade_date": str(trade_date)[:10], "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
        logger.warning("midterm picks failed: %s", exc)
    _plap("midterm_picks")

    readiness = _diagnose_postclose_readiness(db, trade_date)
    _plap("readiness")
    aux_refresh: dict[str, Any] = {}
    if not readiness.get("can_run_local_recommendation"):
        classification = _classify_postclose_blockers(readiness, trade_date=trade_date)
        recoverable_tables = classification["recoverable_tables"]
        retry_window_open = _latest_allowed_bar_date() == trade_date
        if recoverable_tables and not classification["hard_blockers"] and retry_window_open:
            aux_refresh = _refresh_recoverable_postclose_aux(
                db,
                trade_date=trade_date,
                tables=recoverable_tables,
            )
            _plap("aux_refresh")
            readiness = _diagnose_postclose_readiness(db, trade_date)
            _plap("readiness_recheck")
            if not readiness.get("can_run_local_recommendation"):
                classification = _classify_postclose_blockers(readiness, trade_date=trade_date)
                recoverable_tables = classification["recoverable_tables"]
                retry_window_open = _latest_allowed_bar_date() == trade_date

        if not readiness.get("can_run_local_recommendation"):
            blockers = "；".join(readiness.get("blockers") or ["未知数据健康问题"])
            retryable = bool(
                recoverable_tables
                and not classification["hard_blockers"]
                and retry_window_open
            )
            result = {
                "status": "failed",
                "retryable": retryable,
                "retry_reason": "postclose_aux_upstream_lag" if retryable else None,
                "trade_date": trade_date,
                "sync": sync_result,
                "readiness": readiness,
                "blocker_classification": classification,
                "aux_refresh": aux_refresh,
                "indicator_fill": indicator_fill,
                "midterm_picks": midterm_picks,
                "pipeline_timings_seconds": pipeline_timings,
                "summary_text": (
                    f"盘后辅助数据尚未就绪，等待有界重试：{blockers}"
                    if retryable
                    else f"盘后同步完成，但健康闸门存在硬阻断：{blockers}"
                ),
            }
            if retryable:
                raise RetryablePostcloseReadinessError(result)
            return result

    outcome = _run_outcome_label(
        db,
        {"horizon_days": int(payload.get("horizon_days") or 5)},
    )
    _plap("outcome")

    # 日K Parquet 缓存增量刷新（按交易日指纹，只重拉新增/变化日）；失败只告警，读取端会回退 SQL。
    kbar_cache_refresh: dict[str, Any] | None = None
    try:
        from app.services.market_pool import kbar_cache

        if kbar_cache.enabled():
            kbar_cache_refresh = kbar_cache.refresh_kbar_cache(db)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        kbar_cache_refresh = {"error": str(exc)[:200]}
        try:
            from app.core.alerts import emit_alert
            emit_alert("kbar_cache_refresh_failed", "postclose", f"日K缓存刷新失败: {str(exc)[:200]}")
        except Exception:  # noqa: BLE001, S110
            pass
    _plap("kbar_cache_refresh")

    # 策略页单策略指标：盘后后台重算（独立子进程，不阻塞推荐；读最新研究面板，失败只记日志）。
    try:
        import os as _os
        import subprocess
        import sys as _sys

        if _os.environ.get("PYTEST_CURRENT_TEST"):
            raise RuntimeError("skip in tests")
        from pathlib import Path as _Path

        _b = _Path(__file__).resolve().parents[2]
        _log = open(_b / "data" / "strategy_metrics_refresh.log", "ab")
        subprocess.Popen(
            [_sys.executable, str(_b / "scripts" / "compute_standalone_metrics.py")],
            cwd=str(_b), stdout=_log, stderr=_log, start_new_session=True,
        )
    except Exception:  # noqa: BLE001
        logger.info("standalone metrics refresh not spawned", exc_info=True)

    # 推荐阶段失败（入队失败 / 等待超时 / Run 异常）不抛错——此前 raise 会丢掉
    # 已完成的 sync/auxiliary/readiness/outcome 中间结果，failed run 的 result_json
    # 只剩一句 error，无法诊断数据同步是否成功。这里捕获并把中间结果一并返回。
    try:
        # readiness 已确认最新已收盘数据完整；即使旧调度记录或手工调用
        # 携带了 local_pool_preferred/auto，也必须在正式推荐阶段强制纯本地。
        # 同步阶段已覆盖辅助数据；这里同时禁止 workbench 再次刷新辅助源。
        # 2026-10-14 起不再跑「全策略组合」：每个有效策略各自一个 formal run（单策略独立运行）。
        recommendation_payload = {
            **payload,
            "data_source": DATA_SOURCE_LOCAL_POOL,
            "skip_aux_refresh": True,
        }
        recommendation = await _run_standalone_recommendations(db, recommendation_payload)
        run_id = str(recommendation.get("related_run_id") or "")
        final_run = recommendation["final_run"]
        if final_run.get("status") == "skipped":
            _plap("recommendation")
            return {"status": "skipped", "trade_date": trade_date, "sync": sync_result,
                    "readiness": readiness, "aux_refresh": aux_refresh, "indicator_fill": indicator_fill,
                    "midterm_picks": midterm_picks, "outcome": outcome, "recommendation": recommendation,
                    "pipeline_timings_seconds": pipeline_timings,
                    "summary_text": recommendation["summary_text"]}
        if not run_id:
            # 全部策略都被数据就绪闸门拦下时也没有 Run ID：把原因带出来，别只写「未返回 Run ID」
            why = str((recommendation.get("final_run") or {}).get("error") or "")
            raise RuntimeError("盘后单策略正式推荐未返回任何 Run ID" + (f"：{why}" if why else ""))
        _plap("recommendation")
    except Exception as exc:
        _plap("recommendation")
        logger.exception("盘后推荐阶段失败，保留已完成的数据同步结果: %s", exc)
        return {
            "status": "failed",
            "trade_date": trade_date,
            "sync": sync_result,
            "readiness": readiness,
            "aux_refresh": aux_refresh,
            "indicator_fill": indicator_fill,
            "midterm_picks": midterm_picks,
            "outcome": outcome,
            "pipeline_timings_seconds": pipeline_timings,
            "recommendation": recommendation if "recommendation" in locals() else None,
            "related_run_id": run_id if "run_id" in locals() else "",
            "error": str(exc),
            "summary_text": f"盘后同步已完成，但推荐阶段失败：{str(exc)[:120]}",
        }

    final_status = str(final_run.get("status") or "failed")
    if final_status != "completed":
        return {
            "status": "failed",
            "trade_date": trade_date,
            "sync": sync_result,
            "readiness": readiness,
            "aux_refresh": aux_refresh,
            "indicator_fill": indicator_fill,
            "midterm_picks": midterm_picks,
            "outcome": outcome,
            "pipeline_timings_seconds": pipeline_timings,
            "recommendation": recommendation,
            "final_run": final_run,
            "related_run_id": run_id,
            "summary_text": f"盘后推荐 Run {run_id} 最终状态为 {final_status}",
        }

    recommended_count = int(final_run.get("recommended_count") or 0)
    return {
        "status": "completed",
        "trade_date": trade_date,
        "sync": sync_result,
        "readiness": readiness,
        "aux_refresh": aux_refresh,
        "indicator_fill": indicator_fill,
        "midterm_picks": midterm_picks,
        "outcome": outcome,
        "pipeline_timings_seconds": pipeline_timings,
        "recommendation": recommendation,
        "final_run": final_run,
        "related_run_id": run_id,
        "recommended_count": recommended_count,
        "strategy_runs": recommendation.get("strategy_runs") or [],
        "summary_text": (
            f"盘后数据已同步并通过健康检查，单策略正式推荐 "
            f"{recommendation.get('completed_count', 0)}/{recommendation.get('strategy_count', 0)} 个策略完成，"
            f"共 {recommended_count} 条"
        ),
    }


async def _run_recommendation(db, payload: dict) -> dict:
    """执行推荐流水线（异步入队到独立子进程，后端重启不影响执行）。

    T12 稳定性修复：原先在此处用 asyncio.run(run_workbench(...)) 在后端进程内
    同步执行，后端一旦重启/热重载会直接杀死正在跑的 formal run
    （error=「服务重启或进程退出」），导致 A 项（每日可见推荐）断档。

    现改为与 API 手动触发一致的 enqueue_workbench_run 路径：创建 RecommendationRun
    后由 _spawn_run_subprocess(start_new_session=True) 派发到独立子进程执行。子进程与
    uvicorn 进程解耦，后端重启后子进程仍继续更新心跳，recover_interrupted_runs 按心跳
    超时判定不会误杀存活任务。本函数立即返回入队结果（recommended_count=0），实际推荐
    数量由子进程完成后写入 recommendation_runs，安全网据此检查断档。
    """
    from app.services.workbench_service import enqueue_workbench_run

    run_payload: dict[str, Any] = {
        "run_name": payload.get("run_name", f"定时推荐 {datetime.now(timezone.utc).replace(tzinfo=None).strftime('%Y%m%d')}"),
    }
    # Preserve every explicitly scheduled RunRequest input.  Defaults remain owned
    # by the canonical parser, but a scheduler must never silently discard an
    # explicitly selected review, date, scope, or matrix policy.
    for key in (
        "data_source",
        "risk_template",
        "score_line",
        "output_count",
        "selected_skill_ids",
        "skills",
        "single_skill_id",
        "skip_aux_refresh",
        "disable_agent_review",
        "trade_date_override",
        "market_scope",
        "market_scope_value",
        "agent_review_limit",
        "agent_review_concurrency",
        "hide_recent_repeats",
        "dedup_same_day",
        "matrix_batch_id",
        "matrix_batch_name",
        "matrix_run",
    ):
        if key in payload:
            run_payload[key] = payload.get(key)

    # Scheduler emits the same immutable request shape as API callers.
    from app.services.runs.contracts import parse_run_request, validate_run_request_no_credentials

    validate_run_request_no_credentials(payload)
    if "selected_skill_ids" in run_payload:
        run_payload["skills"] = [
            {"skill_id": str(skill_id), "weight": 1.0, "sort_order": index}
            for index, skill_id in enumerate(run_payload.pop("selected_skill_ids") or [])
            if str(skill_id).strip()
        ]
    # Validate the durable shape, but keep only explicitly scheduled fields in
    # ``run_payload`` so Pydantic defaults never overwrite an explicit value.
    # ``RunRequest`` owns the formal default; an explicitly supplied value must
    # survive unchanged so invalid values are rejected rather than silently
    # rewritten and experiment/backtest modes cross every dispatch boundary.
    validation_payload = dict(run_payload)
    if "run_mode" in payload:
        validation_payload["run_mode"] = payload["run_mode"]
    parse_run_request(validation_payload)
    if "run_mode" in payload:
        run_payload["run_mode"] = payload["run_mode"]

    # 预设层已退役：单策略 run 必须显式带 single_skill_id（或 skills），否则视为无可运行策略。
    if not run_payload.get("single_skill_id") and not run_payload.get("skills"):
        raise ValueError("没有可运行的 Skill（缺少 single_skill_id）")

    result = enqueue_workbench_run(db, run_payload)
    run = result.get("run") or {}
    related_run_id = str(run.get("run_id") or "")
    logger.info("定时推荐已入队独立子进程: run_id=%s", related_run_id)
    return {
        "related_run_id": related_run_id,
        "recommended_count": 0,
        "queued": True,
        "summary_text": (
            f"已入队 Run {related_run_id}，由独立子进程异步执行"
            if related_run_id
            else "已触发推荐（独立子进程）"
        ),
    }


async def _run_standalone_recommendation_task(db, payload: dict) -> dict:
    """recommendation_run 定时任务（不带盘后全量同步）：跑全部单策略独立推荐。

    预设组合已退役，这里与盘后流水线推荐阶段同口径，复用 _run_standalone_recommendations，
    并把 final_run 状态提升为顶层 status，供调度任务状态判定。
    """
    recommendation = await _run_standalone_recommendations(db, payload)
    final_run = recommendation.get("final_run") or {}
    return {
        **recommendation,
        "status": str(final_run.get("status") or "failed"),
        "error": final_run.get("error"),
    }


STANDALONE_ENQUEUE_STAGGER_SECONDS = 5


def _standalone_run_payloads(db, payload: dict) -> list[dict[str, Any]]:
    """为每个有效策略生成一份单策略 formal run 请求（不含组合 skills 列表）。"""
    from app.services.standalone_strategies import standalone_run_settings, standalone_strategy_ids
    from app.services.workbench_service import sync_skills

    skills = sync_skills(db)
    name_by_sid = {s.skill_id: s.name for s in skills}
    only = {str(x) for x in (payload.get("standalone_skill_ids") or []) if str(x).strip()}
    base = {
        k: v
        for k, v in payload.items()
        if k not in {"selected_skill_ids", "skills", "single_skill_id", "score_line", "output_count", "run_name", "preset_id"}
    }
    # 2026-10-19 用户删除 preset_formal_opening：单策略 run 不再挂组合预设。原预设贡献的
    # 口径显式写死（与 10-14..10-16 live run 的 params_json 一致）。
    base.setdefault("hide_recent_repeats", False)
    base.setdefault("dedup_same_day", True)
    label = str(payload.get("trade_date_override") or datetime.now().strftime("%Y%m%d"))
    out: list[dict[str, Any]] = []
    for sid in standalone_strategy_ids(skills):
        if only and sid not in only:
            continue
        score_line, output_count = standalone_run_settings(sid)
        out.append({
            **base,
            "single_skill_id": sid,
            "score_line": score_line,
            "output_count": output_count,
            "run_mode": "formal",
            # 正式出票不等 LLM：管线内关闭审查，出票后再异步挂风险备注（L-171）
            "disable_agent_review": True,
            "run_name": f"单策略 {name_by_sid.get(sid, sid)} {label}",
        })
    return out


def _completed_standalone_runs(db, payload: dict, *, now: datetime | None = None) -> dict[str, dict[str, Any]]:
    """实盘窗口内复用按时完成的实盘批次；过期补跑复用已完成的 formal 批次。"""
    from sqlalchemy import func

    from app.models.market import DailyKbar
    from app.services.evidence.live_window import is_before_entry_open
    from app.services.midterm_live_seal import calendar_next_open
    from app.services.official_sample_scope import LIVE_FORWARD_SCOPE
    from app.services.standalone_strategies import run_skill_ids

    now = now or datetime.now(timezone.utc)
    cutoff = now.astimezone(timezone.utc).replace(tzinfo=None) if now.tzinfo is not None else now
    try:
        target = payload.get("trade_date_override") or db.scalar(select(func.max(DailyKbar.trade_date)))
        if not target:
            return {}
        target = _standalone_gate_date({"trade_date_override": target})
        signal = _dt_mod.date.fromisoformat(target)
        entry = calendar_next_open(target)
        live_window = is_before_entry_open(signal, cutoff, entry)
        run = RecommendationRun
        statement = select(run.run_id, run.selected_skills_json, run.recommended_count, run.actual_generated_at,
                           run.finished_at).where(run.trade_date == target, run.run_mode == "formal", run.status == "completed")
        if live_window:
            statement = statement.where(run.evaluation_scope == LIVE_FORWARD_SCOPE, run.reconstruction_batch_id.is_(None),
                                        run.evidence_class.is_distinct_from("historical_reconstruction"))
        rows = db.execute(statement.order_by(run.finished_at.desc(), run.run_id.desc())).all()
    except Exception:  # noqa: BLE001 - 幂等检查失败时按原逻辑全跑
        logger.exception("单策略幂等检查失败，按全量运行")
        return {}
    out: dict[str, dict[str, Any]] = {}
    for run_id, sel, cnt, generated_at, finished_at in rows:
        if live_window:
            stamp = generated_at or finished_at
            if stamp is None or max(stamp, finished_at or stamp) > cutoff or not is_before_entry_open(signal, stamp, entry):
                continue
        ids = run_skill_ids(sel)
        if len(ids) == 1:
            out.setdefault(ids[0], {"run_id": run_id, "recommended_count": int(cnt or 0)})
    return out

def _standalone_gate_date(payload: dict) -> str:
    """单策略 formal run 的出票交易日：补跑带 trade_date_override，盘后流水线与它同口径用 latest_allowed_bar_date。"""
    raw = str(payload.get("trade_date_override") or "").strip() or _latest_allowed_bar_date()
    if len(raw) == 8 and raw.isdigit():
        raw = f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
    return raw[:10]


def _gate_standalone_payloads(db, payload: dict, items: list[dict[str, Any]],
                              strategy_runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """数据就绪闸门（短线）：返回仍要入队的 payload；被拦的追加 status=data_not_ready 到 strategy_runs。

    检查本身出错时全部放行并告警（全局健康闸门已保证日K/报价/指数/涨停板），不能因为检查代码出错让短线全停。"""
    if not items:
        return items
    from app.services import strategy_data_readiness as sdr
    from app.services.live_strategy_circuit import PAUSED_STATUS, evaluate_circuit

    trade_date = _standalone_gate_date(payload)
    ids = {item["single_skill_id"] for item in items} & sdr.SHORT_DEPS.keys()
    if ids:
        paused = evaluate_circuit(ids, _latest_allowed_bar_date(), signal_date=trade_date)
        strategy_runs.extend({"skill_id": sid, "status": PAUSED_STATUS, "trade_date": trade_date}
                             for sid in sorted(paused))
        items = [item for item in items if item["single_skill_id"] not in paused]
        if not items:
            return items
    try:
        gate = sdr.ReadinessGate(db, trade_date)
        verdicts = {item["single_skill_id"]: gate.check(item["single_skill_id"], "short") for item in items}
    except Exception as exc:  # noqa: BLE001
        sdr.alert_gate_failure(f"short:{trade_date}", exc)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 - 恢复动作，抛出会盖掉原始错误
            logger.warning("短线就绪闸门异常后回滚失败 (%s)", trade_date, exc_info=True)
        return items
    sdr.record(trade_date, gate.results)
    kept: list[dict[str, Any]] = []
    for item in items:
        sid = item["single_skill_id"]
        v = verdicts[sid]
        if v["ready"]:
            kept.append(item)
            continue
        logger.warning("短线 %s %s 依赖数据未就绪，今天不出票：%s", trade_date, sid, v["reason"])
        strategy_runs.append({
            "skill_id": sid, "status": sdr.STATUS, "trade_date": trade_date,
            "error": f"数据未就绪，未出票：{v['reason']}", "data_not_ready": sdr.blocked_raw(v)[sdr.STATUS],
        })
    return kept


async def _attach_risk_notes_concurrently(strategy_runs: list[dict[str, Any]]) -> None:
    """对本次所有已完成的 run 并发挂 LLM 风险备注，结果回写进 strategy_runs。

    只处理 ``status == completed`` 且有 run_id 的项；单只票约 100s，并发把整体压到
    一次调用的量级。备注失败只记日志与状态，绝不影响出票结果。
    """
    from app.services.async_llm_risk_notes import LLM_RISK_NOTES_ENABLED, attach_llm_risk_notes

    targets = [r for r in strategy_runs if r.get("status") == "completed" and r.get("run_id")]
    if not targets:
        return
    if not LLM_RISK_NOTES_ENABLED:
        for row in targets:
            row["llm_risk_notes"] = "disabled"
        return
    results = await asyncio.gather(
        *(attach_llm_risk_notes(str(row["run_id"])) for row in targets),
        return_exceptions=True,
    )
    for row, result in zip(targets, results):
        if isinstance(result, BaseException):
            logger.exception("LLM 风险备注异常 run=%s", row.get("run_id"), exc_info=result)
            row["llm_risk_notes"] = "failed"
            row["llm_risk_notes_updated"] = 0
            continue
        row["llm_risk_notes"] = str(result.get("status") or "unknown")
        row["llm_risk_notes_updated"] = int(result.get("updated") or 0)


async def _run_standalone_recommendations(db, payload: dict) -> dict[str, Any]:
    """每个策略各跑一个 formal run（自己的分数线/出票上限/推荐/T+1 结算），分批并发。

    返回 strategy_runs 明细；final_run 汇总状态：至少一个策略 completed 即 completed
    （单个策略失败不拖垮其它策略，失败明细保留在 strategy_runs）。
    """
    payloads = _standalone_run_payloads(db, payload)
    if not payloads:
        raise ValueError(_NO_RUNNABLE_SKILL_MSG)
    timeout = int(payload.get("recommendation_wait_timeout_seconds") or 3600)
    strategy_runs: list[dict[str, Any]] = []
    # 幂等核对遵循目标交易日的实盘窗口。只派发未完成的策略。
    if not payload.get("force_rerun"):
        done = _completed_standalone_runs(db, payload)
        kept = []
        for item in payloads:
            prev = done.get(item["single_skill_id"])
            if prev:
                strategy_runs.append({**prev, "skill_id": item["single_skill_id"], "status": "completed", "skipped": "already_completed"})
            else:
                kept.append(item)
        payloads_to_run = kept
    else:
        payloads_to_run = payloads
    # 出票前按策略检查依赖数据：不是最新的策略今天不入队、不出票，记 data_not_ready（不建 run，
    # 所以安全网 _missing_standalone_strategies 会在数据补上后补跑它；已出票的策略照常幂等跳过）。
    payloads_to_run = _gate_standalone_payloads(db, payload, payloads_to_run, strategy_runs)
    for start in range(0, len(payloads_to_run), STANDALONE_BATCH_SIZE):
        batch = payloads_to_run[start:start + STANDALONE_BATCH_SIZE]
        queued: list[tuple[str, str]] = []
        for index, item in enumerate(batch):
            sid = item["single_skill_id"]
            try:
                res = await _run_recommendation(db, item)
                queued.append((sid, str(res.get("related_run_id") or "")))
            except Exception as exc:  # noqa: BLE001 - one strategy must not block others
                logger.exception("单策略正式推荐入队失败: %s", sid)
                db.rollback()
                strategy_runs.append({"skill_id": sid, "status": "failed", "error": str(exc)[:300]})
            if index < len(batch) - 1:
                await asyncio.sleep(STANDALONE_ENQUEUE_STAGGER_SECONDS)
        for sid, run_id in queued:
            if not run_id:
                strategy_runs.append({"skill_id": sid, "status": "failed", "error": "未返回 Run ID"})
                continue
            try:
                final = await _wait_for_recommendation_run(db, run_id, timeout_seconds=timeout)
            except Exception as exc:  # noqa: BLE001
                strategy_runs.append({"skill_id": sid, "run_id": run_id, "status": "failed", "error": str(exc)[:300]})
                continue
            status = str(final.get("status") or "failed")
            strategy_runs.append({
                "skill_id": sid,
                "run_id": run_id,
                "status": status,
                "recommended_count": int(final.get("recommended_count") or 0),
                "error": final.get("error"),
            })
    # 出票全部落库后再并发挂 LLM 风险备注：只写 agent_summary_json / risk_tags_json，
    # 不改分不删票。单只票约 100s，串行会显著拉长流水线，这里并发跑且失败只记日志。
    await _attach_risk_notes_concurrently(strategy_runs)
    from app.services.live_strategy_circuit import PAUSED_STATUS

    failed = [r for r in strategy_runs if r.get("status") not in {"completed", PAUSED_STATUS}]
    if failed:
        try:
            from app.core.alerts import emit_alert
            emit_alert(
                "standalone_run_failed",
                ",".join(sorted(str(r.get("skill_id")) for r in failed)),
                "单策略正式推荐失败: " + "；".join(f"{r.get('skill_id')}: {str(r.get('error'))[:120]}" for r in failed),
            )
        except Exception:  # noqa: BLE001
            logger.exception("单策略失败告警写入失败")
    completed = [r for r in strategy_runs if r.get("status") == "completed"]
    total_recs = sum(int(r.get("recommended_count") or 0) for r in completed)
    first_run_id = next((r["run_id"] for r in completed if r.get("run_id")), None) or next(
        (r["run_id"] for r in strategy_runs if r.get("run_id")), ""
    )
    final_run = {
        "status": "completed" if completed else "failed" if failed else "skipped",
        "recommended_count": total_recs,
        "error": None if completed or not failed else (
            "；".join(
                (f"{r['skill_id']}: {r['error']}" if len(strategy_runs) > 1 else str(r["error"]))
                for r in strategy_runs if r.get("error")
            ) or "全部单策略 Run 失败"
        ),
    }
    return {
        "related_run_id": first_run_id,
        "related_run_ids": [r["run_id"] for r in strategy_runs if r.get("run_id")],
        "strategy_runs": strategy_runs,
        "strategy_count": len(payloads),
        "completed_count": len(completed),
        "recommended_count": total_recs,
        "final_run": final_run,
        "summary_text": ("实盘熔断暂停本次全部单策略出票" if not completed and not failed else
                         f"单策略正式推荐 {len(completed)}/{len(payloads)} 个策略完成，共 {total_recs} 条"),
    }


# ═══════════════════════════════════════════════════════════════
#  Formal Run 安全网：检测断档并自动补跑
# ═══════════════════════════════════════════════════════════════

def check_formal_recommendation_gap(db) -> dict:
    """检查最近 5 个已收盘交易日是否都有 completed formal。

    旧实现只分组读取 ``recommendation_runs`` 的最新一个 ``trade_date``，因此后一天
    一旦有成功运行，夹在中间的历史缺口就永久不可见；SQL 还未限定 ``run_mode``，
    experiment/backtest 也可能误阻止 formal 补跑。现在以 ``daily_kbars`` 的真实交易日
    为基准逐日核对，并返回最早缺口供历史只读行情重放。completed 的保护性 0 推荐也
    视为 pipeline 完成，质量原因由 filter audit 门禁负责，不通过反复重跑刷推荐数量。
    """
    from sqlalchemy import text as _text
    latest_allowed = _latest_allowed_bar_date()
    trade_dates = [str(r[0]) for r in db.execute(_text("""
        SELECT DISTINCT trade_date
        FROM daily_kbars
        WHERE trade_date <= :latest_allowed
        ORDER BY trade_date DESC
        LIMIT 5
    """), {"latest_allowed": latest_allowed}).fetchall()]
    if not trade_dates:
        return {"needs_retry": True, "trade_date": None, "ok_count": 0, "total_count": 0,
                "missing_dates": [], "reason": "最近无已收盘交易日数据"}

    run_rows = db.execute(_text("""
        SELECT trade_date,
               SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS completed_count,
               SUM(CASE WHEN status='completed' AND COALESCE(recommended_count,0)>0 THEN 1 ELSE 0 END) AS productive_count,
               SUM(CASE WHEN status IN ('queued','running') THEN 1 ELSE 0 END) AS inflight_count,
               COUNT(*) AS total_count
        FROM recommendation_runs
        WHERE run_mode='formal'
          AND trade_date IN (
              SELECT d.trade_date FROM (
                  SELECT DISTINCT trade_date FROM daily_kbars
                  WHERE trade_date <= :latest_allowed
                  ORDER BY trade_date DESC LIMIT 5
              ) d
          )
        GROUP BY trade_date
    """), {"latest_allowed": latest_allowed}).fetchall()
    by_date = {
        str(r[0]): {
            "completed_count": int(r[1] or 0),
            "productive_count": int(r[2] or 0),
            "inflight_count": int(r[3] or 0),
            "total_count": int(r[4] or 0),
        }
        for r in run_rows
    }
    missing_dates = [d for d in trade_dates if by_date.get(d, {}).get("completed_count", 0) == 0]
    if not missing_dates:
        latest = trade_dates[0]
        stats = by_date.get(latest, {})
        # 只看「有没有任何 completed」会漏掉部分策略缺批次的日子（2026-10-26：短线 4 个策略批次缺失、其余已出）。
        # 对最新交易日再按策略核对（历史日不核对：之后新增的策略不应回头补历史批次）；补跑按策略幂等，已完成的不重跑。
        missing_sids = _missing_standalone_strategies(db, latest)
        if missing_sids and not int(stats.get("inflight_count", 0)):
            return {
                "needs_retry": True,
                "trade_date": latest,
                "ok_count": int(stats.get("completed_count", 0)),
                "productive_count": int(stats.get("productive_count", 0)),
                "total_count": int(stats.get("total_count", 0)),
                "missing_dates": [],
                "missing_strategies": missing_sids,
                "reason": f"{latest} 缺 {len(missing_sids)} 个策略的 completed formal 批次：{','.join(missing_sids)}；仅补这些策略",
            }
        return {
            "needs_retry": False,
            "trade_date": latest,
            "ok_count": int(stats.get("completed_count", 0)),
            "productive_count": int(stats.get("productive_count", 0)),
            "total_count": int(stats.get("total_count", 0)),
            "missing_dates": [],
            "reason": "最近 5 个交易日均有 completed formal",
        }

    # Oldest first: one invocation repairs one session, so repeated startup/cron
    # passes converge without leaving an older hole behind newer successful days.
    target = missing_dates[-1]
    target_stats = by_date.get(target, {})
    inflight = int(target_stats.get("inflight_count", 0))
    total = int(target_stats.get("total_count", 0))
    if inflight:
        return {
            "needs_retry": False,
            "trade_date": target,
            "ok_count": 0,
            "productive_count": 0,
            "total_count": total,
            "missing_dates": missing_dates,
            "reason": f"{target} formal 补跑已在途（{inflight} 个），跳过重复派发",
        }
    return {
        "needs_retry": True,
        "trade_date": target,
        "ok_count": 0,
        "productive_count": 0,
        "total_count": total,
        "missing_dates": missing_dates,
        "reason": f"最近 5 个交易日缺 formal：{','.join(missing_dates)}；先补 {target}",
    }


def _missing_standalone_strategies(db, trade_date: str) -> list[str]:
    """trade_date 当天缺 completed formal 单策略批次的有效策略（排序）。取不到信息（假库/异常）时返回空 = 不触发。"""
    try:
        from app.services.standalone_strategies import standalone_strategy_ids
        from app.services.live_strategy_circuit import paused_on
        from app.services.strategy_data_readiness import SHORT_DEPS
        from app.services.workbench_service import sync_skills

        expected = set(standalone_strategy_ids(sync_skills(db)))
        if not expected:
            return []
        expected -= paused_on(db, expected & SHORT_DEPS.keys(), trade_date)
        done = _completed_standalone_runs(db, {"trade_date_override": trade_date})
        return sorted(expected - set(done))
    except Exception:  # noqa: BLE001 - 核对失败不影响原有安全网判断
        logger.debug("_missing_standalone_strategies 核对失败", exc_info=True)
        return []


def _safety_net_midlong_repair(db) -> dict:
    """盘前补跑最新已收盘交易日里 data_error（或从未记录）的中长线策略。

    只补最新一个交易日：信号日 D 收盘选股、D+1 开盘买，08:30 补出的批次仍赶得上当天开盘；更早的日期买点已过，不回头补。
    generate_picks 幂等（同日覆盖同一文件，非信号日只记 not_signal_day），实盘路径开每日新推荐上限。
    非致命：任何异常只记日志并返回 error。
    """
    out: dict = {"date": None, "retried": [], "still_error": []}
    try:
        import json as _json

        from app.services import midterm_service as ms

        latest = _latest_allowed_bar_date()
        out["date"] = latest
        status_file = ms._status_dir() / f"{latest}.json"
        stored = _json.loads(status_file.read_text()) if status_file.exists() else {}
        # data_not_ready（出票前数据闸门拦下）同样补跑：数据补上后这次会正常出票，仍没补上就继续记 data_not_ready。
        bad = MIDLONG_RETRY_STATUSES
        todo = [sid for sid in ms.STRATEGIES if (stored.get(sid) or {}).get("status") in bad]
        if not todo:
            return out
        out["retried"] = todo
        res = ms.generate_picks(db, latest, strategy_ids=todo, apply_daily_cap=True, data_gate=True)
        out["still_error"] = [sid for sid in todo if ms.classify_daily_status(res.get(sid)) in bad[1:]]
        out["picks"] = {sid: res.get(sid) for sid in todo if isinstance(res.get(sid), int)}
        if out["still_error"]:
            from app.core.alerts import emit_alert

            emit_alert(
                "midlong_repair_data_error",
                latest,
                f"盘前安全网补跑 {latest} 中长线后仍数据异常/数据未就绪：{','.join(out['still_error'])}",
            )
    except Exception as exc:  # noqa: BLE001 - 补跑失败不阻断 formal 安全网主流程
        logger.warning("安全网中长线补跑失败（非阻塞）: %s", exc, exc_info=True)
        out["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    return out


async def _safety_net_run(db, payload: dict) -> dict:
    """安全网任务：检查 formal 推荐断档，若需要则自动补跑。

    另：若盘后流水线（post_sync_formal_recommendation）上次 failed 或超过 1 交易日
    未跑，自动触发 label_pending_outcomes 结算 pending 推荐——盘后流水线含 outcome
    结算步骤，failed/漏跑时 outcome 不结算 → 前瞻样本无法积累（D 项阻塞）。
    safety_net 每日 08:30 跑，确保至少每天补一次 outcome 结算。
    """
    # 补 outcome 结算：盘后流水线 failed/漏跑时，pending 推荐不会被自动结算。
    outcome_result = None
    try:
        postclose_task = db.get(ScheduledTask, "post_sync_formal_recommendation")
        if postclose_task:
            needs_outcome = (
                str(postclose_task.last_status or "") == "failed"
                or postclose_task.last_run_at is None
            )
            if not needs_outcome and postclose_task.last_run_at:
                from app.core.time import utcnow_naive
                # last_run_at 由 finish_task_run 写成 UTC-naive；这里必须用同一时钟，
                # 否则在 CST 机器上会虚增 8 小时，把「17 小时未跑」误判成 >25h。
                try:
                    last = postclose_task.last_run_at
                    if hasattr(last, "timestamp"):
                        age_hours = (utcnow_naive() - last.replace(tzinfo=None)).total_seconds() / 3600
                    else:
                        age_hours = 999
                    needs_outcome = age_hours > 25
                except Exception as _ble_exc:  # noqa: BLE001 - best-effort fallback, now debug-logged
                    logger.debug("_safety_net_run: best-effort fallback after %r", _ble_exc)
                    needs_outcome = False
            if needs_outcome:
                from app.services.outcome_service import label_pending_outcomes
                outcome_result = label_pending_outcomes(db, horizon_days=5)
                logger.info("安全网补 outcome 结算: %s", outcome_result)
    except Exception as exc:  # noqa: BLE001 - logged or recorded, non-blocking by design
        logger.warning("安全网补 outcome 结算失败（非阻塞）: %s", exc)

    midlong = _safety_net_midlong_repair(db)
    check = check_formal_recommendation_gap(db)
    if not check["needs_retry"]:
        logger.info("安全网跳过: %s", check["reason"])
        return {"skipped": True, **check, "outcome": outcome_result, "midlong_repair": midlong,
                "summary_text": f"安全网跳过: {check['reason']}" + (f"；中长线补跑 {len(midlong['retried'])} 个" if midlong.get("retried") else "")}
    if not check.get("trade_date"):
        return {
            "status": "failed",
            "skipped": False,
            **check,
            "outcome": outcome_result,
            "error": "无已收盘交易日，无法派发 formal 补跑",
            "summary_text": "formal 安全网失败：无已收盘交易日数据",
        }

    logger.info("安全网触发补跑: %s", check["reason"])
    # 复用 post_sync_formal_recommendation 的 payload，确保参数一致
    task = db.get(ScheduledTask, "post_sync_formal_recommendation")
    if task and task.payload_json:
        run_payload = json.loads(task.payload_json)
    else:
        run_payload = {
            "run_name": "安全网补跑推荐",
            "data_source": DEFAULT_RECOMMENDATION_DATA_SOURCE,
            "risk_template": "balanced",
            "score_line": 72,
            "output_count": 6,
            "skip_aux_refresh": True,
        }
    run_payload["run_name"] = f"安全网补跑 {datetime.now(timezone.utc).replace(tzinfo=None).strftime('%m%d_%H%M')}"
    # Historical recovery must read the target session's persisted quotes/bars,
    # never today's pool.  MarketDataStage treats trade_date_override as read-only
    # and disables upstream refresh for that snapshot.
    run_payload["trade_date_override"] = check["trade_date"]
    run_payload["data_source"] = DATA_SOURCE_LOCAL_POOL
    run_payload["skip_aux_refresh"] = True
    run_payload["run_mode"] = "formal"
    if check.get("missing_strategies"):
        run_payload["standalone_skill_ids"] = check["missing_strategies"]

    try:
        result = await _run_standalone_recommendations(db, run_payload)
    except Exception as exc:  # noqa: BLE001 - logged or recorded, non-blocking by design
        result = {"error": str(exc)}
    run_id = str(result.get("related_run_id") or "")
    if (result.get("final_run") or {}).get("status") == "skipped":
        return {**result, "status": "skipped", "skipped": True, "outcome": outcome_result,
                "midlong_repair": midlong}
    if not run_id:
        return {
            "status": "failed",
            "skipped": False,
            **check,
            **result,
            "error": "formal 安全网未返回关联 Run ID" + (
                f"：{(result.get('final_run') or {}).get('error')}" if (result.get("final_run") or {}).get("error") else ""),
            "summary_text": "formal 安全网补跑派发失败：未返回关联 Run ID",
        }
    try:
        final_run = result["final_run"]
    except Exception as exc:  # noqa: BLE001 - logged or recorded, non-blocking by design
        return {
            "status": "failed",
            "skipped": False,
            **check,
            **result,
            "related_run_id": run_id,
            "error": str(exc),
            "summary_text": f"formal 安全网补跑 {check['trade_date']} 未收敛：{str(exc)[:120]}",
        }
    if str(final_run.get("status")) != "completed":
        error = str(final_run.get("error") or f"Run 最终状态 {final_run.get('status')}")
        return {
            "status": "failed",
            "skipped": False,
            **check,
            **result,
            "related_run_id": run_id,
            "final_run": final_run,
            "error": error,
            "summary_text": f"formal 安全网补跑 {check['trade_date']} 失败：{error[:120]}",
        }
    return {
        "status": "completed",
        "skipped": False,
        **check,
        **result,
        "related_run_id": run_id,
        "final_run": final_run,
        "recommended_count": int(final_run.get("recommended_count") or 0),
        "midlong_repair": midlong,
        "summary_text": f"formal 安全网已补齐 {check['trade_date']}，Run {run_id} completed",
    }


# ═══════════════════════════════════════════════════════════════
#  低曝光策略补跑：对近30天样本不足的 enabled 策略单独跑 single_skill_id，
#  产出 experiment run，仅供 metrics_by_strategy 统计，不进记录中心/驾驶舱。
#  目的：打破「低曝光策略没样本 → 永远不被选 → 永远没样本」的死循环。
# ═══════════════════════════════════════════════════════════════


def ensure_formal_recommendation_safely() -> dict:
    """线程安全的包装：在后台线程中调用安全网检查并补跑。

    用于 startup 和外部调用。返回检查结果。
    """
    db = SessionLocal()
    try:
        check = check_formal_recommendation_gap(db)
        if not check["needs_retry"]:
            logger.info("启动安全网跳过: %s", check["reason"])
            return check

        logger.info("启动安全网触发补跑: %s", check["reason"])
        result = asyncio.run(_safety_net_run(db, {}))
        logger.info("启动安全网完成: skipped=%s", result.get("skipped", False))
        return result
    except Exception:
        logger.exception("启动安全网执行失败")
        return {"error": "safety_net_failed"}
    finally:
        db.close()

