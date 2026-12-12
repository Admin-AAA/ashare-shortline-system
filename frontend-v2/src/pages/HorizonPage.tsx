import { ReturnSourceBlock, HS300_HINT } from "../components/ReturnSourceBlock";
import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight, CalendarClock, Layers, Archive } from "lucide-react";
import { api, type HorizonBatch, type HorizonMetrics, type HorizonPick, type HorizonStrategy, type HorizonStrategiesResponse, type HorizonPicksResponse, type HorizonMetricsResponse, type HorizonTradesResponse } from "../api/client";
import { EmptyState, ErrorPage, PageSkeleton } from "../components/StateViews";
import { useApi } from "../app/useApi";
import "../styles/horizon.css";
import { QualityChip, QualityStrip, type RealizedStats } from "../components/StrategyQuality";
import { hs300R12Display, phaseSegmentLabel, recentSectionTitle } from "../utils/qualityLabels";
import { RunPanel, PickDrawer, PickStatusLine } from "./HorizonExtras";
import { EquityCurve } from "../components/EquityCurve";
import { classifyHorizon } from "../utils/equityCurve";
import { RankBadge, RankSortBar } from "../components/RankSortBar";
import { DEFAULT_SORT, horizonMetrics, sortStrategies, type SortState } from "../utils/strategyRank";
import { DataReadinessBanner, DataReadinessNote } from "../components/DataReadinessNote";
import { StrategyPicksPanel } from "../components/StrategyPicksPanel";
import { formatExcursionPct, reviewExcursion, reviewPathStatus } from "../utils/reviewExcursion";

type Target = { sid: string; date: string; code: string };
const SCHEDULE_OVERRIDE: Record<string, string> = { "mid-block-trade-premium": "每晚约 21:00 大宗数据发布后选股" };

type H = "mid" | "long";
type View = "today" | "review" | "strategies";

/** 中线 / 长线：按一级入口分三种视图（今日=待买与持有，复盘=按批次收益，策略=画像与淘汰清单）。
 * 只用 /api/horizons/{h}/strategies 与 /picks 的真实字段；涨红跌绿只用于收益。 */
export function HorizonPage({ horizon, view = "strategies" }: { horizon: H; view?: View }) {
  const strategies = useApi<HorizonStrategiesResponse>(() => api.horizonStrategies(horizon), [horizon]);
  const picks = useApi<HorizonPicksResponse | null>(() => api.horizonPicks(horizon, undefined, 60), [horizon]);
  const hz = horizon === "mid" ? "中线" : "长线";
  const rz = useHorizonRealized(horizon);
  const [runOpen, setRunOpen] = useState(false);
  const [target, setTarget] = useState<Target | null>(null);
  const [rev, setRev] = useState(0);
  // 策略页排序：默认综合分降序（后端已按此返回）；沉底（样本不足/缺指标/数据过期）永远在最后
  const [sort, setSort] = useState<SortState>(DEFAULT_SORT);
  const rankedList = useMemo(
    () => sortStrategies(strategies.data?.strategies ?? [], (s) => s, horizonMetrics, sort),
    [strategies.data, sort],
  );

  if (strategies.loading) return <PageSkeleton title={`${hz}加载中`} />;
  if (strategies.error) return <ErrorPage title={`${hz}策略加载失败`} message={strategies.error} onRetry={strategies.refetch} />;
  const list = strategies.data?.strategies ?? [];
  const rejected = strategies.data?.rejected ?? [];
  const batches = picks.data?.batches ?? [];

  const picksBlock = (render: (b: HorizonBatch[]) => React.ReactNode) =>
    picks.loading ? <PageSkeleton title="加载选股" /> :
    picks.error ? <ErrorPage title="选股加载失败" message={picks.error} onRetry={picks.refetch} /> : render(batches);

  return (
    <div className="hz">
      <Hero horizon={horizon} view={view} list={list} batches={batches} onRun={() => setRunOpen(true)} />
      {runOpen && <RunPanel horizon={horizon} list={list} onClose={() => setRunOpen(false)} onDone={() => { picks.refetch(); setRev((n) => n + 1); }} />}
      {target && <PickDrawer horizon={horizon} target={target} onClose={() => setTarget(null)} onOpen={setTarget} />}
      {view === "strategies" && (
        <>
          {list.length === 0
            ? <section className="panel hz-pad"><EmptyState icon={<Layers size={32} />} title={`暂无通过回测的${hz}策略`} reason="候选思路在最近12个月或历史分段回测中不达标，未上线；淘汰原因见下方。" /></section>
            : (<>
                <section className="panel hz-pad"><RankSortBar sort={sort} onChange={setSort} /></section>
                <div className="hz-grid">{rankedList.map((s) => <StrategyCard key={s.id} s={s} rz={rz} horizon={horizon} />)}</div>
              </>)}
          <Rejected items={rejected} />
        </>
      )}
      {view === "today" && picksBlock((b) => <TodayView horizon={horizon} batches={b} list={list} onPick={setTarget} />)}
      {view === "review" && <ReviewView key={horizon + rev} horizon={horizon} list={list} rz={rz} onPick={setTarget} />}
    </div>
  );
}

/** 各策略前瞻当前收益（/api/horizons/{h}/metrics 的 portrait_realized_12m.by_strategy_live.mark）。
 * 已入场合计为 0 时这一格改标「回放已平仓」。窗口由后端按信号日给出，前端不自己算起止日。 */
type Realized = {
  liveN: number | null;
  of: (id: string) => RealizedStats | null;
  kind: "前瞻" | "回放";
  window: { start: string | null; end: string | null; basis: string | null } | null;
};
function useHorizonRealized(horizon: H): Realized {
  const mt = useApi<HorizonMetricsResponse>(() => api.horizonMetrics(horizon, "all"), [horizon]);
  const block = mt.data?.portrait_realized_12m;
  const liveSeries = block?.by_strategy_live ?? [];
  const hasMark = liveSeries.some((x) => x.mark != null);
  const entered = liveSeries.reduce((n, x) => n + (x.mark?.n ?? 0), 0);
  const closedLive = block?.by_origin?.live?.n ?? 0;
  const liveN = block ? (hasMark ? entered : closedLive) : null;
  const showLive = liveN != null && liveN > 0;
  const series = showLive ? liveSeries : block?.by_strategy;
  const by = new Map((series ?? []).map((x) => [x.strategy_id, x]));
  return {
    liveN,
    kind: liveN === 0 ? "回放" : "前瞻",
    window: block ? { start: block.window_start, end: block.window_end, basis: block.window_basis } : null,
    of: (id) => {
      const x = by.get(id);
      if (!x) return null;
      if (showLive && x.mark) {
        return {
          n: x.mark.n, avg: x.mark.avg_ret, median: x.mark.median_ret,
          floating: x.mark.floating_n, pending: x.mark.pending_n,
        };
      }
      return { n: x.n, avg: x.avg_ret, median: x.median_ret };
    },
  };
}

/* ---------- 公共 ---------- */
const pct = (v?: number | null, d = 2) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(d)}%`);
const pnl = (v?: number | null) => (v == null ? "" : v > 0 ? "hz-up" : v < 0 ? "hz-down" : "");
const STATUS: Record<string, [string, string]> = {
  pending: ["待买入", "amber"], holding: ["持有中", "blue"], closed: ["已平仓", "gray"], skipped: ["开盘涨停·已取消", "gray"],
};
/** 信号日的下一个工作日（未接交易日历，节假日不处理） */
function nextWeekday(d: string): string {
  const t = new Date(`${d}T00:00:00Z`);
  do { t.setUTCDate(t.getUTCDate() + 1); } while (t.getUTCDay() === 0 || t.getUTCDay() === 6);
  return t.toISOString().slice(0, 10);
}
const todayBj = () => new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10);
/** 待买入且预计买入日=今天、尚无 entry_date → 「今日开盘买入，收盘后确认」 */
const buyingToday = (signalDate: string, p: HorizonPick) =>
  p.status === "pending" && !p.entry_date && signalDate < todayBj() && nextWeekday(signalDate) === todayBj();
const DAILY: Record<string, [string, string]> = {
  ok: ["今日已出票", "blue"], no_signal: ["今日无信号", "gray"], data_error: ["数据异常", "amber"], data_not_ready: ["缺数据·未出票", "amber"], slots_full: ["仓位已满", "gray"], not_signal_day: ["非选股日", "gray"],
};
/** 兼容 daily_status 为对象 {status,reason} 或字符串 + daily_status_reason；缺失返回 null（隐藏） */
function DailyChip({ s }: { s: HorizonStrategy }) {
  const raw = s.daily_status;
  if (!raw) return null;
  const st = typeof raw === "string" ? raw : raw.status;
  const reason = (typeof raw === "object" ? raw.reason : null) ?? s.daily_status_reason ?? null;
  const [label, tone] = DAILY[st] ?? [st, "gray"];
  // 缺数据的具体原因由 DataReadinessNote / DataReadinessBanner 显示，这里只给状态，避免同一句话出现两遍
  if (st === "data_not_ready") return <span className="hz-daily"><span className={`hz-pill hz-pill--${tone}`}>{label}</span></span>;
  return <span className="hz-daily"><span className={`hz-pill hz-pill--${tone}`}>{label}</span>{reason ? <span className="hz-muted">{reason}</span> : null}</span>;
}
const Status = ({ s }: { s: string }) => { const [l, c] = STATUS[s] ?? [s, "gray"]; return <span className={`hz-pill hz-pill--${c}`}>{l}</span>; };
const SCHEDULE: Record<string, string> = { weekly: "每周五盘后", daily: "每日盘后", month_end: "月末盘后", monthly: "每月" };
const fmtDate = (d?: string) => (!d ? "—" : /^\d{8}$/.test(d) ? `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6)}` : d);

function Hero({ horizon, view, list, batches, onRun }: { horizon: H; view: View; list: HorizonStrategy[]; batches: HorizonBatch[]; onRun: () => void }) {
  const hz = horizon === "mid" ? "中线" : "长线";
  const sub = { today: "今日待买 · 持有中", review: "按批次复盘", strategies: "策略画像" }[view];
  // 顶部 KPI 只统计真实选股（live_forward）；回放（origin=replay）是历史补算，不是真实持仓，单独列出、不计入。
  const real = batches.filter((b) => b.origin !== "replay");
  const replay = batches.filter((b) => b.origin === "replay");
  const pending = real.filter((b) => b.status === "pending").reduce((n, b) => n + b.picks.filter((p) => p.status === "pending").length, 0);
  const holding = real.reduce((n, b) => n + b.picks.filter((p) => p.status === "holding").length, 0);
  const replayHolding = replay.reduce((n, b) => n + b.picks.filter((p) => p.status === "holding").length, 0);
  const closed = real.filter((b) => b.status === "closed").length;
  const holdRange = list.length ? [...new Set(list.map((s) => s.hold_days))].sort((a, b) => a - b).join(" / ") : null;
  return (
    <section className="panel hz-hero">
      <div>
        <div className="panel__kicker">{hz} · {sub}</div>
        <h2 className="hz-hero__title">{hz}策略{horizon === "mid" ? "（持有 20 个交易日，约 4 周）" : "（持有 60 个交易日，约 3 个月）"}</h2>
        <div className="hz-muted">规则打分、固定持有期出场；回测含 0.27%/笔成本（税费 0.07% + 双边滑点 0.2%，与短线执行政策同源），开盘涨停取消买入、停牌顺延买入、跌停封死顺延卖出。</div>
        <button className="hz-btn" style={{ marginTop: 10 }} onClick={onRun}>手动出票 / 补跑</button>
      </div>
      <div className="hz-hero__kpis">
        <Kpi label="现役策略" value={String(list.length)} />
        <Kpi label="持有期（交易日）" value={holdRange ?? "—"} />
        <Kpi label="待买入（真实）" value={`${pending} 只`} tone="amber" />
        <Kpi label="持有中（真实）" value={`${holding} 只`} tone="blue" />
        <Kpi label="已平仓批次（近期）" value={String(closed)} />
        <Kpi label="回放持有中（不计入左侧）" value={`${replayHolding} 只`} />
      </div>
    </section>
  );
}
const Kpi = ({ label, value, tone, cls, title }: { label: string; value: string; tone?: string; cls?: string; title?: string }) => (
  <div className={`hz-kpi${tone ? ` hz-kpi--${tone}` : ""}`} title={title}><div className="hz-kpi__l">{label}</div><div className={`hz-kpi__v ${cls ?? ""}`}>{value}</div></div>
);

/* ---------- 策略卡 ---------- */
function StrategyCard({ s, rz, horizon }: { s: HorizonStrategy; rz: Realized; horizon: H }) {
  const [open, setOpen] = useState(false);
  const m = s.metrics.recent_12m ?? {};
  const ex = m as HorizonMetrics & { excess?: number; bench?: number };
  const allPh = s.metrics.phases ?? {};
  const phases = Object.entries(allPh).filter(([k]) => !k.startsWith("N3")).map(([k, v]) => [phaseSegmentLabel(k), v] as [string, HorizonMetrics])
    .reverse(); // 倒序：最近一段在最上，2019 在最下（接口按时间正序返回）
  const n3 = Object.entries(allPh).find(([k]) => k.startsWith("N3"))?.[1];
  const maxAbs = Math.max(1, ...phases.map(([, p]) => Math.abs(p.avg ?? 0)));
  void 0;
  const positive = phases.filter(([, p]) => (p.avg ?? 0) > 0).length;
  const hsR12 = hs300R12Display(s.metrics.quality);
  const hsN3 = s.metrics.quality?.N3?.excess_hs300;
  return (
    <article className="panel hz-card">
      <header className="hz-card__head">
        <h3>{s.name}</h3>
        <DailyChip s={s} />
        <RankBadge r={s} />
        <DataReadinessNote id={s.id} />
        {s.rank_components?.note ? <div className="hz-muted" title="收益/回撤排序与展示用折算后的 tot_20 / mdd_20">{s.rank_components.note}</div> : null}
        <div className="hz-tags">
          <span className="hz-tag"><CalendarClock size={12} /> {SCHEDULE_OVERRIDE[s.id] ?? `${SCHEDULE[s.schedule] ?? s.schedule}选股`}</span>
          {s.top_n ? <span className="hz-tag">每次 Top {s.top_n}</span> : <span className="hz-tag">信号全买</span>}
          <span className="hz-tag">持有 {s.hold_days} 交易日</span>
        </div>
      </header>
      <QualityStrip quality={s.metrics.quality} realized={rz.of(s.id)} realizedKind={rz.kind} realizedWindow={rz.window} />
      <p className="hz-summary">{s.summary}</p>
      <div className="hz-card__sec">{recentSectionTitle(s)}{s.metrics.window ? <span className="hz-muted"> · {s.metrics.window}</span> : null}</div>
      <div className="hz-metrics">
        <Kpi label="笔数" value={m.n != null ? String(Math.round(m.n)) : "—"} />
        <Kpi label="胜率" value={m.win != null ? `${m.win.toFixed(1)}%` : "—"} />
        <Kpi label="平均/笔" value={pct(m.avg)} cls={pnl(m.avg)} />
        <Kpi label="PF" value={m.pf != null ? m.pf.toFixed(2) : "—"} />
        <Kpi label="组合收益" value={pct(m.tot, 1)} cls={pnl(m.tot)} />
        <Kpi label="最大回撤" value={m.mdd != null ? `${m.mdd.toFixed(1)}%` : "—"} />
        {ex.excess != null && <Kpi label="每笔超额（对比全市场等权）" value={pct(ex.excess)} cls={pnl(ex.excess)} title="每笔收益减同一持有期全市场等权指数（EWALL.A）涨幅，按笔平均；基准与策略结算同扣成本。看的是选股是否跑赢「随便买一篮子」。" />}
        {hsR12 && <Kpi label={hsR12.label} value={pct(hsR12.value)} cls={pnl(hsR12.value)} title={HS300_HINT + (hsR12.label.includes("上线快照") ? " 滚动窗口没有重算这项，数字是上线快照。" : "")} />}
        {hsN3 != null && <Kpi label="比沪深300多赚·上线快照近3年" value={pct(hsN3)} cls={pnl(hsN3)} title={HS300_HINT} />}
      </div>
      {(hsR12 || hsN3 != null) && <div className="hz-muted" style={{ fontSize: "var(--text-xs)", marginTop: 4 }}>
        「每笔超额」对比的是全市场等权指数（EWALL.A，扣成本），是达标判定用的口径；「比沪深300多赚」是指数对照，没扣小盘风格，小盘股行情好时会偏大，只展示、不参与判定。</div>}
      <ReturnSourceBlock quality={s.metrics.quality} />
      {phases.length > 0 && (
        <>
          <div className="hz-card__sec">历史分段 · 平均收益/笔 <span className="hz-muted">（{phases.length} 个独立阶段，{positive}/{phases.length} 段为正）</span></div>
          <div className="hz-bars">
            {phases.map(([k, p]) => {
              const v = p.avg ?? 0;
              const w = (Math.abs(v) / maxAbs) * 50;
              return (
                <div key={k} className="hz-bar" title={`${k.startsWith("上线分段") ? "上线研究分段，不是每月滚动窗口\n" : ""}${k}\n笔数 ${p.n ?? "—"} · 胜率 ${p.win ?? "—"}% · PF ${p.pf ?? "—"}\n组合 ${pct(p.tot, 1)} · 回撤 ${p.mdd ?? "—"}%`}>
                  <span className="hz-bar__k">{k.replace(/^[A-Z]\d+\s*/, "").replace("2023-04~2023-12", "2023-04~12")}</span>
                  <span className="hz-bar__track"><span className={`hz-bar__fill ${v >= 0 ? "pos" : "neg"}`} style={v >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} /></span>
                  <span className={`hz-bar__v ${pnl(v)}`}>{pct(p.avg)}</span>
                  <span className="hz-bar__n">PF {p.pf ?? "—"}</span>
                </div>
              );
            })}
          </div>
          <div className="hz-bar hz-bar--sum" title="与上面各阶段重叠，单独作为汇总，不计入阶段数">
            <span className="hz-bar__k">2024-01 至今（约2.8年）</span>
            {n3 ? (<><span className="hz-muted">{n3.n ?? "—"} 笔 · 胜率 {n3.win ?? "—"}% · 组合 {pct(n3.tot, 1)} · 回撤 {n3.mdd ?? "—"}%</span>
              <span className={`hz-bar__v ${pnl(n3.avg)}`}>{pct(n3.avg)}</span><span className="hz-bar__n">PF {n3.pf ?? "—"}</span></>)
              : <span className="hz-muted">无</span>}
          </div>
        </>
      )}
      {s.metrics.note && (
        <button className="hz-link" onClick={() => setOpen(!open)}>{open ? <ChevronDown size={14} /> : <ChevronRight size={14} />} 回测口径说明</button>
      )}
      {open && <p className="hz-note">{s.metrics.note}</p>}
      <StrategyPicksPanel horizon={horizon} strategyId={s.id} strategyName={s.name} />
    </article>
  );
}

function Rejected({ items }: { items: { name: string; reason: string }[] }) {
  const [all, setAll] = useState(false);
  if (!items.length) return null;
  const shown = all ? items : items.slice(0, 6);
  return (
    <section className="panel hz-pad">
      <div className="hz-sechead"><Archive size={16} /> <b>回测未通过、已淘汰的思路</b><span className="hz-muted">共 {items.length} 个 · 不出票</span></div>
      <div className="hz-rej">
        {shown.map((r) => (<div key={r.name} className="hz-rej__item"><div className="hz-rej__name">{r.name}</div><div className="hz-rej__why">{r.reason}</div></div>))}
      </div>
      {items.length > 6 && <button className="hz-link" onClick={() => setAll(!all)}>{all ? "收起" : `展开全部 ${items.length} 个`}</button>}
    </section>
  );
}

/* ---------- 今日 ---------- */
function TodayView({ horizon, batches, list, onPick }: { horizon: H; batches: HorizonBatch[]; list: HorizonStrategy[]; onPick: (t: Target) => void }) {
  const active = batches.filter((b) => b.status === "pending" || b.status === "holding");
  const withPicks = new Set(batches.map((b) => b.strategy_id));
  const noPicks = list.filter((s) => !withPicks.has(s.id));
  const latest = active.map((b) => b.signal_date).sort().slice(-1)[0];
  const anyDaily = list.some((x) => x.daily_status);
  return (
    <>
      <DataReadinessBanner horizon={horizon} />
      {anyDaily && (
        <section className="panel hz-pad">
          <div className="hz-sechead"><b>各策略今日状态</b></div>
          <div className="hz-rej">{list.map((x) => (<div key={x.id} className="hz-rej__item hz-rej__item--wait"><div className="hz-rej__name">{x.name}</div><DailyChip s={x} />{!x.daily_status && <span className="hz-muted">今日状态待 21:30 盘后更新</span>}</div>))}</div>
        </section>)}
      {active.length ? <div className="hz-muted hz-hint">最近信号日 {latest} · 待买入的在下一交易日开盘买入；开盘涨停则取消买入，停牌顺延买入。</div>
        : <section className="panel hz-pad"><EmptyState title="当前没有待买入或持有中的批次" reason="到期平仓的批次在「复盘」里看。" /></section>}
      {active.map((b) => <BatchCard key={b.signal_date + b.strategy_id} b={b} defaultOpen list={list} onPick={onPick} />)}
      {noPicks.length > 0 && (
        <section className="panel hz-pad">
          <div className="hz-sechead"><b>还没有出票的策略</b><span className="hz-muted">{noPicks.length} 个</span></div>
          <div className="hz-rej">{noPicks.map((s) => (
            <div key={s.id} className="hz-rej__item hz-rej__item--wait"><div className="hz-rej__name">{s.name}</div><DailyChip s={s} />
              <div className="hz-rej__why">{s.next_batch_note ?? `${SCHEDULE_OVERRIDE[s.id] ?? SCHEDULE[s.schedule] ?? s.schedule}出票，暂无批次`}</div></div>))}</div>
        </section>)}
    </>
  );
}

/* ---------- 复盘（服务端分页） ---------- */
const PAGE_SIZE = 20;
function ReviewView({ horizon, list, rz, onPick }: { horizon: H; list: HorizonStrategy[]; rz: Realized; onPick: (t: Target) => void }) {
  const [sid, setSid] = useState<string>("all");
  const [page, setPage] = useState(1);
  const [st, setSt] = useState<string>("all");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<"date" | "ret_desc" | "ret_asc">("date");
  // 列表走服务端分页（每页 20 批），首屏不用等全量结算；收益曲线要全部已结算笔，
  // 改读 /trades（后端 30s 缓存，诊断页的 /metrics 也读它）。旧实现为曲线一次拉 9 页
  // 200 批，9 个请求在后端批量结算锁上串行，p95 5.9s。
  const sq = sid === "all" ? undefined : sid;
  const res = useApi<HorizonPicksResponse>(() => api.horizonPicksPage(horizon, page, PAGE_SIZE, sq), [horizon, sid, page]);
  const curveQ = useApi<HorizonTradesResponse>(() => api.horizonTrades(horizon, sq), [horizon, sid]);
  const curvePicks = useMemo(() => curveQ.data?.trades ?? [], [curveQ.data]);
  const kw = q.trim();
  const batches = res.data?.batches ?? [];
  const shown = batches
    .filter((b) => st === "all" || b.status === st || b.picks.some((p) => p.status === st))
    .filter((b) => !kw || b.picks.some((p) => p.code.includes(kw) || p.name.includes(kw)))
    .sort((a, b) => sort === "date" ? b.signal_date.localeCompare(a.signal_date)
      : ((sort === "ret_desc" ? -1 : 1) * ((a.avg_ret ?? -1e9) - (b.avg_ret ?? -1e9))));
  const closed = shown.filter((b) => b.status === "closed" && b.avg_ret != null);
  const closedPicks = shown.flatMap((b) => b.picks).filter((p) => p.ret != null && p.status === "closed");
  const cancelled = shown.flatMap((b) => b.picks).filter(isCancelled).length;
  const avgBatch = closed.length ? closed.reduce((a, b) => a + (b.avg_ret ?? 0), 0) / closed.length : null;
  const avgPick = closedPicks.length ? closedPicks.reduce((a, p) => a + (p.ret ?? 0), 0) / closedPicks.length : null;
  const winPick = closedPicks.length ? (closedPicks.filter((p) => (p.ret ?? 0) > 0).length / closedPicks.length) * 100 : null;
  const total = res.data?.total ?? 0, pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const filtered = st !== "all" || !!kw;
  return (
    <>
      <section className="panel hz-pad">
        <div className="hz-sechead">
          <b>前瞻批次复盘</b>
          <span className="hz-muted">共 {total} 个批次 / {res.data?.total_picks ?? 0} 只个股{sid === "all" ? "" : "（当前策略）"} · 第 {page}/{pages} 页，每页 {PAGE_SIZE} 批</span>
          <div className="hz-filters">
            <input className="hz-select" placeholder="代码 / 名称（本页）" value={q} onChange={(e) => setQ(e.target.value)} />
            <select className="hz-select" value={sid} onChange={(e) => { setSid(e.target.value); setPage(1); }}>
              <option value="all">全部策略</option>
              {list.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <select className="hz-select" value={st} onChange={(e) => setSt(e.target.value)}>
              <option value="all">全部状态</option>
              {Object.entries(STATUS).map(([k, [l]]) => <option key={k} value={k}>{l}</option>)}
            </select>
            <select className="hz-select" value={sort} onChange={(e) => setSort(e.target.value as typeof sort)}>
              <option value="date">按信号日（新→旧）</option><option value="ret_desc">按批次收益（高→低）</option><option value="ret_asc">按批次收益（低→高）</option>
            </select>
          </div>
        </div>
        {sid !== "all" && <QualityStrip quality={list.find((x) => x.id === sid)?.metrics.quality} realized={rz.of(sid)} realizedKind={rz.kind} realizedWindow={rz.window} style={{ marginTop: 0 }} />}
        <div className="qs__hint">{rz.liveN === 0 ? `近12个月实盘已入场 0 笔。画像条这一格改为「回放已平仓」，只统计近12个月已平仓回放（按信号日${rz.window?.start ? `，自 ${rz.window.start}` : ""}）；下方批次列表仍是全部已落盘批次。` : ""}每个批次展开后可看该策略的彩票型/稳健型标签与每笔收益。</div>
        <div className="hz-muted" style={{ marginBottom: 8 }}>以下统计仅针对本页{filtered ? "筛选后" : ""}的 {shown.length} 个批次；已平仓收益含 0.27% 成本。</div>
        <div className="hz-metrics">
          <Kpi label="已平仓批次" value={String(closed.length)} />
          <Kpi label="批次等权平均" value={pct(avgBatch)} cls={pnl(avgBatch)} />
          <Kpi label={`每笔平均（${closedPicks.length} 笔已平仓）`} value={pct(avgPick)} cls={pnl(avgPick)} />
          <Kpi label="个股胜率" value={winPick == null ? "—" : `${winPick.toFixed(1)}%`} />
          <Kpi label="开盘涨停取消买入" value={`${cancelled} 只`} tone={cancelled ? "amber" : undefined} />
        </div>
      </section>
      {curveQ.data && (
        <EquityCurve items={curvePicks} classify={classifyHorizon} />
      )}
      {res.loading ? <PageSkeleton title="加载批次" /> : res.error ? <ErrorPage title="批次加载失败" message={res.error} onRetry={res.refetch} /> : <>
        {shown.length === 0 && <section className="panel hz-pad"><EmptyState title="没有符合条件的批次" reason="换个策略/状态、清空搜索或翻页。" /></section>}
        {shown.map((b, i) => <BatchCard key={b.signal_date + b.strategy_id} b={b} defaultOpen={i === 0 || !!kw} list={list} highlight={kw} rz={rz} onPick={onPick} />)}
      </>}
      <div className="hz-pager">
        <button className="hz-btn hz-btn--ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>上一页</button>
        <span className="hz-num">{page} / {pages}</span>
        <button className="hz-btn hz-btn--ghost" disabled={!res.data?.has_more} onClick={() => setPage(page + 1)}>下一页</button>
      </div>
    </>
  );
}

const isCancelled = (p: HorizonPick) => p.cancel_code === "limit_up_open" || p.status === "skipped";

/* ---------- 批次 ---------- */
const better = (b?: string | null) => (b === "lower" ? "越低越优先" : b === "higher" ? "越高越优先" : "");
function BatchCard({ b, defaultOpen, list, highlight, rz, onPick }: { b: HorizonBatch; defaultOpen?: boolean; list: HorizonStrategy[]; highlight?: string; rz?: Realized; onPick: (t: Target) => void }) {
  const [open, setOpen] = useState(!!defaultOpen);
  const hold = list.find((s) => s.id === b.strategy_id)?.hold_days;
  const cancelN = b.picks.filter(isCancelled).length;
  const first = b.picks.find((p) => p.rule_score_label);
  const hasHolding = b.picks.some((p) => p.status === "holding");
  // 盘中确认：入场日当天日K还没入库，后端用实时快照给出开盘价与浮盈，收益口径是「实时价」不是收盘价
  const intraday = b.picks.some((p) => p.intraday);
  const markDate = b.picks.find((p) => p.status === "holding" && p.mark_date)?.mark_date;
  // 表头只留短标签，口径说明放 title 悬浮提示，避免列头过长
  const retHead = b.status === "closed" ? "收益（含成本）" : hasHolding ? "浮动收益" : "收益";
  const retTitle = b.status === "closed" || !hasHolding ? undefined : intraday ? "盘中实时价，未扣 0.27% 成本" : `按 ${markDate ?? "最新"} 收盘，未扣 0.27% 成本`;
  // 同一批次只有一个策略，规则分单位一致；按批内排名排序，不跨策略比较
  const picks = [...b.picks].sort((x, y) => (x.selection_rank ?? 999) - (y.selection_rank ?? 999));
  return (
    <section className="panel hz-batch">
      <button className="hz-batch__head" onClick={() => setOpen(!open)} aria-expanded={open}>
        {open ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        <span className="hz-num">{b.signal_date}</span>
        <span className="hz-batch__name">{b.strategy_name}</span>
        <QualityChip quality={list.find((s) => s.id === b.strategy_id)?.metrics.quality} />
        {b.origin === "replay" && <span className="hz-pill hz-pill--amber">回放</span>}
        {b.origin !== "replay" && b.generated_at && b.entry_deadline && new Date(b.generated_at) > new Date(b.entry_deadline) && (
          <span className="hz-pill hz-pill--gray" title={`生成于 ${b.generated_at}，晚于次日开盘前截止 ${b.entry_deadline}，不计入实盘统计`}>开盘后补跑</span>
        )}
        {b.status === "pending" && b.picks.some((p) => buyingToday(b.signal_date, p)) ? <span className="hz-pill hz-pill--amber">今日开盘买入，收盘后确认</span> : intraday && b.status === "holding" ? <span className="hz-pill hz-pill--blue" title="今日开盘已买入，日K约 17:05 入库后转为正式结算">持有中 · 盘中</span> : <Status s={b.status} />}
        <span className="hz-muted">{b.picks.length} 只{cancelN ? `（${cancelN} 只开盘涨停取消）` : ""}{hold ? ` · 持 ${hold} 日` : ""}</span>
        <span className={`hz-batch__ret hz-num ${pnl(b.avg_ret)}`}>{b.avg_ret == null ? "—" : `${b.status === "closed" ? "平均" : "浮动平均"} ${pct(b.avg_ret)}`}</span>
        <span className="hz-batch__ex hz-num" title="批内已平仓与持有中逐笔最高浮盈里的最大值。口径与下方逐笔「最高浮盈」列相同：已平仓扣往返成本，持有中不扣；待买入、开盘涨停取消不参与。">最高浮盈 <b className={pnl(b.max_return)}>{formatExcursionPct(b.max_return) ?? "—"}</b></span>
        <span className="hz-batch__ex hz-num" title="批内已平仓与持有中逐笔最高浮亏里的最小值。口径与下方逐笔「最高浮亏」列相同。">最高浮亏 <b className={pnl(b.min_return)}>{formatExcursionPct(b.min_return) ?? "—"}</b></span>
      </button>
      {open && (<>
        {rz && <div style={{ padding: "0 14px" }}><QualityStrip quality={list.find((x) => x.id === b.strategy_id)?.metrics.quality} realized={rz.of(b.strategy_id)} realizedKind={rz.kind} realizedWindow={rz.window} /></div>}
        <div className="hz-tablewrap">
          <table className="hz-table">
            <thead><tr><th className="r">排名</th><th>代码</th><th>名称</th><th className="r" title={first?.rule_score_note || undefined}>{first ? <>{`${first.rule_score_label}（${better(first.rule_score_better)}）`}{first.rule_score_note ? <span className="hz-score-note">{first.rule_score_note}</span> : null}</> : "规则分"}</th><th>状态</th><th>买入</th><th>卖出 / 估值</th><th className="r">天数</th><th className="r" title={retTitle}>{retHead}</th><th className="r" title="已平仓：入场到卖出前一日的最高价，再比卖出开盘价，不含卖出日盘中高低。持有中计到最新一根日K。已平仓与本行收益同扣往返成本，持有中不扣。待买入、开盘涨停取消不显示。">最高浮盈</th><th className="r" title="同一窗口内的最低价。已平仓不含卖出日盘中最低价。缺最低价时留空。">最高浮亏</th><th>入选原因</th></tr></thead>
            <tbody>
              {picks.map((p) => {
                const path = reviewPathStatus({ tradeStatus: isCancelled(p) ? "skipped" : p.status });
                const excursion = reviewExcursion(path, p.max_return, p.min_return);
                return (
                <tr key={p.code} className={`hz-row${isCancelled(p) ? " hz-row--cancel" : ""}${highlight && (p.code.includes(highlight) || p.name.includes(highlight)) ? " hz-hl" : ""}`}
                  onClick={() => onPick({ sid: b.strategy_id, date: b.signal_date, code: p.code })} title="点击查看个股详情">
                  <td className="r hz-num">{p.selection_rank ?? "—"}</td>
                  <td className="hz-num">{p.code}</td><td>{p.name}</td>
                  <td className="r hz-num">{p.rule_score ?? "—"}</td>
                  <td>{buyingToday(b.signal_date, p) ? <span className="hz-pill hz-pill--amber">今日开盘买入，收盘后确认</span> : p.intraday && !isCancelled(p) ? <span className="hz-pill hz-pill--blue" title="今日开盘已买入，日K约 17:05 入库后转为正式结算">持有中 · 盘中</span> : <Status s={isCancelled(p) ? "skipped" : p.status} />}{isCancelled(p) || (p.exit_delayed_days ?? 0) > 0 ? <PickStatusLine p={p} /> : null}</td>
                  <td className="hz-num">{p.entry_date ? `${p.entry_date} @${p.entry_price ?? "—"}` : "—"}</td>
                  <td className="hz-num">{p.exit_date ? `${p.exit_date} @${p.exit_price ?? "—"}` : p.mark_date ? `${p.mark_date} @${p.mark_price ?? "—"}（${p.intraday ? "实时" : "估"}）` : "—"}</td>
                  <td className="r hz-num">{p.days ?? "—"}</td>
                  <td className={`r hz-num ${pnl(p.ret)}`}>{pct(p.ret)}</td>
                  <td className={`r hz-num ${pnl(excursion.favorable)}`}>{pct(excursion.favorable)}</td>
                  <td className={`r hz-num ${pnl(excursion.adverse)}`}>{pct(excursion.adverse)}</td>
                  <td className="hz-muted hz-reason">{p.selection_reason ?? "—"}</td>
                </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </>)}
    </section>
  );
}
