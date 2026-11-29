"""The single S4 application/composition boundary for auxiliary data.

Callers supply an existing SQLAlchemy ``Session``.  This boundary obtains that
Session's connection, optionally acquires one Tushare client for a refresh, composes
the frozen registry, and leaves commit/rollback ownership with the caller.  It is the
only S4 production module allowed to call ``get_pro``.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
from types import MappingProxyType
from typing import Any
import uuid

from sqlalchemy import inspect
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.engine.trading_calendar import latest_allowed_bar_date
from app.services.auxiliary.composition import (
    AuxiliaryProductionComposition,
    INSTITUTIONAL_SURVEY_AUDIT_CONTRACT,
    TushareRawProviderPort,
    build_auxiliary_production_composition,
    default_tushare_code,
)
from app.services.auxiliary.contracts import AuxiliaryInstrument, AuxiliaryOrchestratorResult
from app.services.auxiliary.event_snapshot import (
    EventSnapshotAuditCaptureResult,
    EventSnapshotAuditCaptureService,
    EventSnapshotPilot,
    EventSnapshotRequest,
    TushareSinglePageEventProviderClient,
)
from app.services.auxiliary.snapshot_repository import SQLAlchemyImmutablePartitionSnapshotRepository
from app.services.auxiliary.production import (
    AUXILIARY_DATASET_INVENTORY,
    AUXILIARY_UNIQUE_MIGRATION_PLANS,
    AuxiliaryDatasetInventoryEntry,
    AuxiliaryInventoryError,
    AuxiliarySchemaReadiness,
    StandardAuxiliaryDatasetAdapters,
)
from app.services.auxiliary.state_adapters import TushareStateProvider, build_standard_state_adapters


class _PointerOnlyRawProvider:
    """Fails closed if a refresh-disabled call ever attempts provider I/O."""

    def fetch_raw(self, api_name: str, *, params=None, fields: str = "") -> Any:
        del params, fields
        raise RuntimeError(f"provider I/O is forbidden while refresh is disabled: {api_name}")


class S4SchemaReadiness:
    """Check S4 state unique-key evidence at the composition boundary.

    Production readiness is based on the deployed schema capability. Alembic is the
    only migration ledger, so this boundary never reads a framework-specific ledger.
    """

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def assert_ready(self, entry: AuxiliaryDatasetInventoryEntry) -> None:
        if not entry.is_state_dataset:
            return
        plan = AUXILIARY_UNIQUE_MIGRATION_PLANS[entry.key]
        if self._connection.dialect.name != "mysql":
            self._assert_metadata_shape(entry)
            return
        inspector = inspect(self._connection)
        shapes = {
            (str(item.get("name") or ""), tuple(item.get("column_names") or ()), bool(item.get("unique")))
            for item in inspector.get_indexes(entry.table_name)
        }
        shapes.update(
            (str(item.get("name") or ""), tuple(item.get("column_names") or ()), True)
            for item in inspector.get_unique_constraints(entry.table_name)
        )
        expected = (plan.declaration.index, entry.natural_key, True)
        if expected not in shapes:
            raise AuxiliaryInventoryError(f"S4 state unique shape is not deployed for {entry.key}")

    @staticmethod
    def _assert_metadata_shape(entry: AuxiliaryDatasetInventoryEntry) -> None:
        expected = entry.natural_key
        for constraint in entry.model.__table__.constraints:
            columns = tuple(column.name for column in constraint.columns)
            if columns == expected:
                return
        for index in entry.model.__table__.indexes:
            columns = tuple(column.name for column in index.columns)
            if tuple(column.name for column in index.columns) == expected and index.unique:
                return
        raise AuxiliaryInventoryError(f"state model metadata lacks unique natural key: {entry.key}")


@dataclass(frozen=True, slots=True)
class InstitutionalSurveyAuditRequest:
    """Explicit caller input for non-publishable institutional-survey evidence."""

    instruments: tuple[AuxiliaryInstrument, ...]
    requested_at: datetime

    def __post_init__(self) -> None:
        if not self.instruments:
            raise AuxiliaryInventoryError("institutional survey audit requires at least one instrument")
        if self.requested_at.tzinfo is None or self.requested_at.utcoffset() is None:
            raise AuxiliaryInventoryError("institutional survey audit requested_at must include a timezone")


@dataclass(frozen=True, slots=True)
class InstitutionalSurveyAuditCapture:
    """Typed audit result with immutable captures only; it intentionally has no view."""

    request: InstitutionalSurveyAuditRequest
    captures: tuple[EventSnapshotAuditCaptureResult, ...]


@dataclass(frozen=True, slots=True)
class AuxiliaryApplicationResult:
    """Immutable application result with typed audit plus feature-compatible views."""

    composition: AuxiliaryProductionComposition
    orchestrated: AuxiliaryOrchestratorResult
    feature_views: Mapping[str, Any]

    @property
    def audit_payload(self) -> Mapping[str, Any]:
        return MappingProxyType({
            item.dataset_key: {
                "view_key": item.view_key,
                "record_count": item.coverage.record_count,
                "coverage_sufficient": item.coverage.sufficient,
                "refresh_required": item.refresh.required,
                "refresh_reason": item.refresh.reason.value,
                "errors": tuple(error.code.value for error in item.errors),
                "audit": tuple(
                    {
                        "stage": event.stage.value,
                        "outcome": event.outcome.value,
                        "details": dict(event.details),
                    }
                    for event in item.audit
                ),
            }
            for item in self.orchestrated.results
        })


_EVENT_FEATURE_KEYS = MappingProxyType({
    "news_announcement": "news",
    "block_trade": "block_trades",
    "share_float": "share_floats_upcoming",
    "holder_trade": "holder_trades",
})


def _feature_views(result: AuxiliaryOrchestratorResult, *, as_of_trade_date: date) -> Mapping[str, Any]:
    """Project declared descriptor views without a legacy refresh/load dispatcher."""
    views: dict[str, Any] = {
        "as_of_trade_date": as_of_trade_date.isoformat(),
        "limit_up": {}, "broken_limit_up": {}, "concept_sectors": {},
        "capital_flows": {}, "dragon_tigers": {}, "news": {}, "auctions": {},
        "pledges": {}, "broker_recs": {}, "share_floats_upcoming": {},
        "margin_details": {}, "block_trades": {}, "hsgt_top10": {},
        "hsgt_flow": None, "finas": {}, "holder_numbers": {},
        "daily_basics": {},
        "holder_trades": {}, "coverage": {},
    }
    coverage: dict[str, Any] = {}
    for item in result.results:
        coverage[item.dataset_key] = {
            "record_count": item.coverage.record_count,
            "covered_instruments": item.coverage.covered_instruments,
            "missing_instruments": item.coverage.missing_instruments,
            "sufficient": item.coverage.sufficient,
            "errors": tuple(error.code.value for error in item.errors),
        }
        if item.view is None:
            continue
        if item.dataset_key in _EVENT_FEATURE_KEYS:
            views[_EVENT_FEATURE_KEYS[item.dataset_key]] = item.view
        elif isinstance(item.view, Mapping):
            # State loaders declare their own public view keys.  This is a merge of
            # typed loader outputs, not a dataset-name switch or compatibility path.
            view_coverage = item.view.get("_coverage")
            if isinstance(view_coverage, Mapping):
                coverage[item.dataset_key].update(view_coverage)
            views.update({key: value for key, value in item.view.items() if key != "_coverage"})
    views["coverage"] = coverage
    return MappingProxyType(views)


def _instruments(values: Sequence[AuxiliaryInstrument | str]) -> tuple[AuxiliaryInstrument, ...]:
    result: list[AuxiliaryInstrument] = []
    seen: set[str] = set()
    for value in values:
        instrument = value if isinstance(value, AuxiliaryInstrument) else AuxiliaryInstrument(str(value))
        if instrument.code not in seen:
            result.append(instrument)
            seen.add(instrument.code)
    return tuple(result)


def _date(value: date | str) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def resolve_auxiliary_trade_date(
    requested_trade_date: date | str,
    *,
    latest_closed_trade_date: date | str | None = None,
) -> date:
    """Clamp daily auxiliary data to the latest fully closed trading day."""
    requested = _date(requested_trade_date)
    latest_closed = _date(latest_closed_trade_date or latest_allowed_bar_date())
    return min(requested, latest_closed)


def run_auxiliary_application(
    db: Session,
    *,
    instruments: Sequence[AuxiliaryInstrument | str],
    trade_date: date | str,
    refresh: bool,
    as_of_date: date | str | None = None,
    datasets: Sequence[str] | None = None,
    raw_provider: TushareRawProviderPort | None = None,
    state_adapters: Mapping[str, StandardAuxiliaryDatasetAdapters] | None = None,
    schema_readiness: AuxiliarySchemaReadiness | None = None,
) -> AuxiliaryApplicationResult:
    """Run S4 inventory through one frozen composition on the caller's transaction.

    No commit, rollback, Session construction, or event-table projection occurs here.
    For ``refresh=False`` no provider client is acquired and the injected sentinel
    guarantees pointer/current-state loads cannot accidentally make outbound calls.
    """
    connection = db.connection()
    effective_date = resolve_auxiliary_trade_date(trade_date)
    requested = tuple(datasets) if datasets is not None else tuple(
        entry.key for entry in AUXILIARY_DATASET_INVENTORY
    )
    if "institutional_survey" in requested:
        raise AuxiliaryInventoryError(
            "institutional_survey is audit-only; use capture_institutional_survey_audit explicitly"
        )
    provider: Any
    if not refresh:
        # A supplied provider must not weaken the pointer/current-state-only path.
        # The sentinel is passed through composition so any future custom handler
        # fails closed before it can make outbound provider I/O.
        provider = _PointerOnlyRawProvider()
    elif raw_provider is not None:
        provider = raw_provider
    else:
        # Deliberately the sole get_pro call in the S4 production path.
        from app.services.tushare_client import get_pro
        provider = get_pro()

    adapters = state_adapters
    if adapters is None:
        state_provider = TushareStateProvider(provider, db) if refresh else None
        adapters = build_standard_state_adapters(
            connection=connection,
            session=db,
            provider=state_provider,
            as_of_date=_date(as_of_date) if as_of_date is not None else None,
        )
    composition = build_auxiliary_production_composition(
        connection=connection,
        raw_provider=provider,
        state_adapters=adapters,
        schema_readiness=schema_readiness or S4SchemaReadiness(connection),
    )
    orchestrated = composition.orchestrator.prepare(
        datasets=requested,
        instruments=_instruments(instruments),
        trade_date=effective_date,
        refresh=refresh,
    )
    feature_views = _feature_views(orchestrated, as_of_trade_date=effective_date)
    if "share_float" in requested and not feature_views.get("share_floats_upcoming"):
        # Tushare share_float 快照为空/publish_blocked 时，回退读本地东财解禁日历（只读、PIT）。
        try:
            from app.services.datasource.eastmoney import upcoming_floats_from_calendar

            fallback = upcoming_floats_from_calendar(
                db,
                [i.code for i in _instruments(instruments)],
                effective_date.isoformat(),
                as_of=str(as_of_date)[:10] if as_of_date is not None else effective_date.isoformat(),
            )
        except Exception:
            fallback = {}
        if fallback:
            merged = dict(feature_views)
            merged["share_floats_upcoming"] = fallback
            feature_views = MappingProxyType(merged)
    return AuxiliaryApplicationResult(
        composition=composition,
        orchestrated=orchestrated,
        feature_views=feature_views,
    )


def capture_institutional_survey_audit(
    db: Session,
    *,
    request: InstitutionalSurveyAuditRequest,
    raw_provider: TushareRawProviderPort,
) -> InstitutionalSurveyAuditCapture:
    """Persist raw `stk_surv` audit evidence without a production registry or pointer.

    The caller owns the Session transaction. Provider injection is mandatory: this
    boundary never acquires the standard production Tushare client and cannot return
    a feature view, read an active pointer, or fall back to legacy survey rows.
    """
    if not db.in_transaction():
        raise AuxiliaryInventoryError(
            "institutional survey audit requires an active caller-owned transaction"
        )
    connection = db.connection()
    repository = SQLAlchemyImmutablePartitionSnapshotRepository(connection)
    service = EventSnapshotAuditCaptureService(
        EventSnapshotPilot(
            INSTITUTIONAL_SURVEY_AUDIT_CONTRACT,
            TushareSinglePageEventProviderClient(
                raw_provider,
                INSTITUTIONAL_SURVEY_AUDIT_CONTRACT,
            ),
        ),
        repository,
    )
    captures: list[EventSnapshotAuditCaptureResult] = []
    for instrument in request.instruments:
        partition = EventSnapshotRequest.from_mapping(
            {"ts_code": default_tushare_code(instrument)}
        )
        captures.append(
            service.capture(
                batch_id=f"audit-institutional-survey-{uuid.uuid4().hex}",
                request=partition,
                requested_as_of=request.requested_at,
                fetched_at=datetime.now(timezone.utc),
            )
        )
    return InstitutionalSurveyAuditCapture(request=request, captures=tuple(captures))


def _load_survey_feature_map(
    db: Session,
    codes: Sequence[str],
    *,
    trade_date: date | str,
    lookback_days: int = 30,
) -> dict[str, dict[str, Any]]:
    """从 institutional_surveys 表做时点可见聚合（surv_date ≤ trade_date）。

    institutional_survey 在 S4 里是 audit-only，不会进 feature_views；研究技能
    daily-stock-analysis 等技能仍用 survey_count / survey_fund_visitors。
    这里只读本地表、按公告日裁剪，不走 audit 事件快照，也不引入前视。
    """
    if not codes:
        return {}
    try:
        from datetime import timedelta

        from sqlalchemy import select, func
        from app.models.tables import InstitutionalSurvey
    except Exception:
        return {}
    as_of = _date(trade_date)
    start = (as_of - timedelta(days=max(1, int(lookback_days)))).isoformat()
    end = as_of.isoformat()
    code_list = [str(c) for c in codes if c]
    if not code_list:
        return {}
    # 上游 Tushare stk_surv 是「一行一机构」口径（同一 code+surv_date 有 N 行 = N 家机构），
    # 所以接待机构数 = 该股在窗口内的总行数，调研场次 = distinct surv_date 数。
    # 2026-11-26 修正：原实现用 sum(fund_visitors)，但该列是接待人员姓名文本，求和恒 0。
    rows = db.execute(
        select(
            InstitutionalSurvey.code,
            func.count(InstitutionalSurvey.id),
            func.count(func.distinct(InstitutionalSurvey.surv_date)),
            func.max(InstitutionalSurvey.surv_date),
        )
        .where(
            InstitutionalSurvey.code.in_(code_list),
            InstitutionalSurvey.surv_date >= start,
            InstitutionalSurvey.surv_date <= end,
        )
        .group_by(InstitutionalSurvey.code)
    ).all()
    out: dict[str, dict[str, Any]] = {}
    for code, org_rows, sessions, latest in rows:
        out[str(code)] = {
            "survey_count": int(sessions or 0),
            "survey_fund_visitors": int(org_rows or 0),
            "survey_latest_date": str(latest or ""),
        }
    return out


def load_auxiliary_feature_views(
    db: Session,
    codes: Sequence[str],
    *,
    trade_date: date | str,
) -> Mapping[str, Any]:
    """Current-state/active-pointer read used by feature and prefilter consumers."""
    # 机构调研策略已删除（L-170），调研保持 S4 audit-only，不再注入 feature views。
    # as_of_date 取信号日：股东人数、质押这类按期末披露的视图要按信号日截断，回放才看不到之后才披露的期末数据。
    return run_auxiliary_application(
        db,
        instruments=tuple(codes),
        trade_date=trade_date,
        refresh=False,
        as_of_date=trade_date,
    ).feature_views


def inject_auxiliary_prefilter_flags(
    stocks: Sequence[dict[str, Any]],
    views: Mapping[str, Any],
) -> int:
    """Inject already-loaded state facts before prefiltering without provider I/O.

    除涨停/龙虎榜外，同步注入北向 TOP10、主力净流入、机构调研聚合——这些字段在
    feature_builder 阶段才写入，但研究技能的 prefilter 也依赖它们；缺省时
    strict_missing 会让技能永远无法 skill_pass（只能走 fill，再被兄弟 hard_veto 清零）。
    """
    limit_up = views.get("limit_up") if isinstance(views.get("limit_up"), Mapping) else {}
    dragon_tiger = views.get("dragon_tigers") if isinstance(views.get("dragon_tigers"), Mapping) else {}
    hsgt_top10 = views.get("hsgt_top10") if isinstance(views.get("hsgt_top10"), Mapping) else {}
    capital_flows = views.get("capital_flows") if isinstance(views.get("capital_flows"), Mapping) else {}
    surveys = views.get("surveys") if isinstance(views.get("surveys"), Mapping) else {}
    limit_up_hits = 0
    dragon_tiger_hits = 0
    hsgt_hits = 0
    survey_hits = 0
    for stock in stocks:
        code = str(stock.get("code") or "")
        if row := limit_up.get(code):
            limit_up_hits += 1
            stock["is_limit_up"] = True
            stock["limit_up_consecutive_days"] = int(row.get("limit_times") or 1)
            stock["limit_up_open_times"] = int(row.get("open_times") or 0)
            fd_amount = row.get("fd_amount_yi")
            limit_amount = row.get("limit_amount_yi")
            stock["limit_up_fd_amount_yi"] = float(fd_amount) if fd_amount is not None else None
            stock["limit_up_limit_amount_yi"] = float(limit_amount) if limit_amount is not None else None
            stock["limit_up_turnover_ratio"] = float(row.get("turnover_ratio") or 0.0)
            stock.setdefault("limit_up_days20", 1)
        else:
            stock.setdefault("is_limit_up", False)
            stock.setdefault("limit_up_consecutive_days", 0)
            stock.setdefault("limit_up_open_times", 0)
        stock.setdefault("twenty_cm_risk_gate", "not_applicable")
        if row := dragon_tiger.get(code):
            dragon_tiger_hits += 1
            net_amount_yi = float(row.get("net_amount_yi") or 0.0)
            amount_yi = float(stock.get("amount_yi") or 0.0)
            stock["dragon_tiger_is_on_list"] = True
            stock["dragon_tiger_net_amount_yi"] = net_amount_yi
            # 2026-09-13 修复（深审 A3-2）：不再把总净买额冒充 dragon_tiger_institution_net_buy_yi
            # （该代理使 inst_buy_ratio 恒为 ±1，机构身份规则被净买方向误触发）。
            # 真实机构净买需 top_inst 席位明细接入后在此赋值；接入前保持缺失。
            # R2 修复：显式清理旧字段（若调用方已携带污染输入）
            stock.pop("dragon_tiger_institution_net_buy_yi", None)
            stock["dragon_tiger_net_buy_ratio"] = round(min(1.0, max(-1.0, net_amount_yi / amount_yi)), 4) if amount_yi else 0.0
        else:
            stock.setdefault("dragon_tiger_is_on_list", False)
        if row := hsgt_top10.get(code):
            hsgt_hits += 1
            stock["hsgt_rank"] = int(row.get("rank") or 0)
        else:
            stock.setdefault("hsgt_rank", 0)
        if row := capital_flows.get(code):
            if stock.get("main_net_inflow_yi") is None:
                stock["main_net_inflow_yi"] = float(row.get("main_net_inflow_yi") or 0)
        # vol5_20 别名：部分技能 yaml 写 volume_ratio_vs_20d，该字段要等 feature_builder
        if "volume_ratio_vs_20d" not in stock and stock.get("vol5_20") is not None:
            stock["volume_ratio_vs_20d"] = stock.get("vol5_20")
        if row := surveys.get(code):
            survey_hits += 1
            stock["survey_count"] = int(row.get("survey_count") or 0)
            stock["survey_fund_visitors"] = int(row.get("survey_fund_visitors") or 0)
            stock["survey_latest_date"] = str(row.get("survey_latest_date") or "")
        else:
            stock.setdefault("survey_count", 0)
            stock.setdefault("survey_fund_visitors", 0)
    return limit_up_hits + dragon_tiger_hits + hsgt_hits + survey_hits


__all__ = [
    "AuxiliaryApplicationResult",
    "InstitutionalSurveyAuditCapture",
    "InstitutionalSurveyAuditRequest",
    "S4SchemaReadiness",
    "capture_institutional_survey_audit",
    "inject_auxiliary_prefilter_flags",
    "load_auxiliary_feature_views",
    "resolve_auxiliary_trade_date",
    "run_auxiliary_application",
]
