import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import {
  formatReturnPct, inlineLivePieces, MIN_SAMPLE, portraitCellLines, realizedCountText, realizedStripCopy, soldStats,
  type RealizedWindow,
} from "../utils/realizedStrip";
import { qualityChipTip, researchWindowCopy, warnChipCopy, type ResearchWindow } from "../utils/qualityLabels";
import type { ReturnSourceQuality } from "./ReturnSourceBlock";
import "../styles/quality.css";

/** 后端 quality 块（短线 GET /api/strategies、中长线 GET /api/horizons/{h}/strategies 的 metrics.quality）。 */
export type QualityWindow = ResearchWindow & { pf?: number; mdd?: number; win?: number; label?: string; robust?: boolean };
export type StrategyQuality = {
  label?: string; label_rule?: string; label_basis?: string;
  R12?: QualityWindow; N3?: QualityWindow;
  adoption?: { label?: string; R12?: QualityWindow; source?: string };
};

/** 前瞻当前收益 / 回放已平仓（短线 /api/metrics/by-strategy；中长线画像 mark 或已平仓 n） */
export type RealizedStats = {
  n?: number | null; avg?: number | null; median?: number | null;
  floating?: number | null; pending?: number | null;
};

export { MIN_SAMPLE };

const fmt = formatReturnPct;
const cls = (v?: number | null) => (v == null || v === 0 ? "" : v > 0 ? "qs__up" : "qs__down");

/** 标签文字直接取后端 quality.label（如「稳健型：多数交易都赚一点」）；这里只按前缀决定颜色，不做任何判定。 */
export function QualityChip({ quality }: { quality?: StrategyQuality | null }) {
  const label = quality?.label;
  if (!label) return <span className="qchip qchip--none">—</span>;
  const short = label.split("：")[0];
  const kind = label.startsWith("彩票") ? "lottery" : label.startsWith("稳健") ? "steady" : "none";
  return <span className={`qchip qchip--${kind}`} title={qualityChipTip(quality)}>{short}</span>;
}


function Pair({ label, tip, avg, median, extra, n, floating, guard }: {
  label: string; tip: string; avg?: number | null; median?: number | null; extra?: React.ReactNode;
  n?: number | null; floating?: number | null;
  /** 前瞻/实盘/回放格：n=0 写暂无；0<n<30 仍显示收益，只加「样本较少」 */
  guard?: boolean;
}) {
  const cell = portraitCellLines({ n, avg, median, floating, guard });
  return (
    <div className="qs__g" title={tip}>
      <span className="qs__l">{label}</span>
      <span className="qs__v">
        <b className={cell.primaryClass}>{cell.primary}</b>
        {cell.median != null && <i>中 <span className={cell.medianClass}>{cell.median}</span></i>}
      </span>
      <span className="qs__s">
        {extra}
        {cell.count != null && <em>{cell.count}</em>}
        {cell.hint != null && <em className="qs__few">{cell.hint}</em>}
      </span>
    </div>
  );
}

/** 策略画像条：标签 + 滚动研究或上线快照的近12个月 / 2024-01至今 / 当前收益（前瞻）或回放已平仓。
 * 标签文字取后端 quality.label，前端不自己重算。近12个月有滚动结果时后端已写成滚动窗口。
 * realizedKind：前瞻 = 实盘已入场的当前收益（含持有中浮动）；回放 = 历史回放已平仓。
 * realizedWindow：中长线画像用后端 portrait_realized_12m 的起止；短线有 mark 窗口时由调用方写进文案。 */
export function QualityStrip({ quality, realized, realizedKind = "前瞻", realizedWindow, realizedCopy, replay, style }: {
  quality?: StrategyQuality | null; realized?: RealizedStats | null; realizedKind?: "前瞻" | "回放"; realizedWindow?: RealizedWindow | null;
  /** 覆盖第三格文案（短线用「实盘当前收益」或旧后端的「实盘已卖出」）；不传沿用 realizedStripCopy */
  realizedCopy?: { label: string; tip: string };
  /** 短线专用：回放已卖出单独一格，与实盘分开，不混算 */
  replay?: { stats: RealizedStats | null; label: string; tip: string };
  style?: React.CSSProperties;
}) {
  const a = quality?.R12, b = quality?.N3;
  if (!quality && !realized && !replay?.stats) return <div className="qs" style={style}><QualityChip quality={null} /><span className="qs__none">暂无回测画像</span></div>;
  const rn = realized?.n ?? 0;
  const liveCell = portraitCellLines({ n: rn, avg: realized?.avg, median: realized?.median, floating: realized?.floating, guard: true });
  const lowNote = liveCell.note;
  const pendingN = realized?.pending ?? 0;
  const pendingNote = pendingN > 0 ? `另有待买入 ${pendingN} 笔，尚未入场，不计入收益。` : "";
  const base = realizedStripCopy(realizedKind, realizedWindow, lowNote, pendingN);
  const copy = realizedCopy ? { label: realizedCopy.label, tip: realizedCopy.tip + pendingNote + lowNote } : base;
  const pn = replay?.stats?.n ?? 0;
  const replayCell = portraitCellLines({ n: pn, avg: replay?.stats?.avg, median: replay?.stats?.median, guard: true });
  const replayNote = replayCell.note;
  const steady = !!quality?.label?.startsWith("稳健");
  // 黄芯片仍要满 MIN_SAMPLE 才出现：4 笔的负中位数已经写在格子里，不再另打「稳健不一致」。
  const warn = steady && rn >= MIN_SAMPLE && (realized?.median ?? 0) < 0;
  const warnChip = warnChipCopy(realizedKind, copy);
  const research = researchWindowCopy(quality);
  const replayWarn = steady && !!replay && pn >= MIN_SAMPLE && (replay.stats?.median ?? 0) < 0;
  return (
    <div className="qs" style={style}>
      <div className="qs__chipcol"><QualityChip quality={quality} /></div>
      <Pair label={research.label} tip={research.tip} avg={a?.avg} median={a?.median} n={a?.n} />
      <Pair label="上线快照·2024起" tip={`上线研究快照：2024-01 至今（约2.8年），不随月度滚动更新。回测研究口径（多数扣 0.3%/笔），每笔平均 / 中位数 / 笔数`} avg={b?.avg} median={b?.median} n={b?.n}
        extra={<i title="两头各去 5% 后的平均">去极值 <span className={cls(b?.trim_both5)}>{fmt(b?.trim_both5)}</span></i>} />
      <Pair label={copy.label} tip={copy.tip} avg={realized?.avg} median={realized?.median} n={realized?.n ?? 0} floating={realized?.floating} guard />
      {replay && <Pair label={replay.label} tip={replay.tip + replayNote} avg={replay.stats?.avg} median={replay.stats?.median} n={pn} guard />}
      {warn && <span className="qchip qchip--lottery qs__warn" title={warnChip.title}>{warnChip.label}中位数 {fmt(realized?.median)}</span>}
      {replayWarn && <span className="qchip qchip--lottery qs__warn" title={`标签按研究口径判定，但「${replay!.label}」的中位数为负，请留意两者不一致。`}>回放中位数 {fmt(replay!.stats?.median)}</span>}
    </div>
  );
}

export const SHORT_LIVE_COPY = {
  label: "实盘已卖出",
  tip: "真实盘后出票（不含回放），已成交并卖出的笔，扣 0.27% 成本，每笔平均 / 中位数 / 笔数。没买进、还没卖出的不算。",
};

/** 短线前瞻格：近 12 个月已入场的当前收益。窗口由 by-strategy 的 mark_window_* 给出。 */
export function shortLiveCopy(window?: RealizedWindow | null): { label: string; tip: string } {
  const span = window?.start ? `信号日 ${window.start} 至 ${window.end || "今天"}。` : "按信号日近12个月。";
  return {
    label: "实盘当前收益·近12个月",
    tip:
      `真实盘后出票（不含回放）的当前收益，${span}` +
      "已卖出用结算净收益（现行生产成本，不另改费率），持有中用入场价到最新收盘的浮动盈亏，一起算均值和中位数。" +
      "待买入还没仓位，不计入。回放在旁边单独一格。",
  };
}
export const SHORT_REPLAY_COPY = {
  label: "回放已卖出·近12个月",
  tip: "用现行策略在历史上回放重建的推荐，近 12 个月（按信号日）已成交并卖出的笔，扣 0.27% 成本。是研究证据，不是实盘，和左边实盘分开算。",
};

/** 短线：质量画像 + 实盘当前收益 / 回放已卖出，取自 /api/strategies 与 /api/metrics/by-strategy（只读 GET，react-query 共享缓存）。
 * 实盘请求不带结算滞后期，近 12 个月由响应里的 mark_* 自己截；回放仍取近 365 天已卖出。两者分开，不混用。 */
export function useShortQuality() {
  const qs = useQuery({ queryKey: ["strategy-quality"], queryFn: () => api.strategies(), staleTime: 300_000 });
  const live = useQuery({ queryKey: ["by-strategy-sold", "live_forward"], queryFn: () => api.metricsByStrategy(undefined, "live_forward"), staleTime: 120_000 });
  const rep = useQuery({ queryKey: ["by-strategy-sold", "historical_replay", 365], queryFn: () => api.metricsByStrategy(365, "historical_replay"), staleTime: 300_000 });
  return (id: string): {
    quality?: StrategyQuality | null; fullQuality?: ReturnSourceQuality | null;
    realized: RealizedStats | null; replay: RealizedStats | null; liveCopy: { label: string; tip: string };
  } => {
    const q = (qs.data?.find((x) => x.skill_id === id) as { quality?: ReturnSourceQuality | null } | undefined)?.quality ?? null;
    const liveRow = live.data?.find((x) => x.strategy_id === id);
    const realized = soldStats(liveRow);
    const usesMark = (live.data ?? []).some((row) => row.mark_n != null);
    return {
      quality: q as StrategyQuality | null,
      fullQuality: q,
      realized,
      replay: soldStats(rep.data?.find((x) => x.strategy_id === id)),
      liveCopy: usesMark ? shortLiveCopy(realized?.window) : SHORT_LIVE_COPY,
    };
  };
}
export function ShortStrip({ id, style }: { id: string; style?: React.CSSProperties }) {
  const get = useShortQuality();
  const { quality, realized, replay, liveCopy } = get(id);
  return <QualityStrip quality={quality} realized={realized} realizedKind="前瞻" realizedCopy={liveCopy}
    replay={{ stats: replay, ...SHORT_REPLAY_COPY }} style={style} />;
}

/** 推荐卡片折叠行用的一行字：稳健/彩票 + 近12个月回测每笔 + 实盘当前收益。
 * 实盘不足 30 笔也写出均值和中位数，不改成「样本不足」。 */
export function ShortReturnInline({ id }: { id: string }) {
  const get = useShortQuality();
  const { quality, realized, liveCopy } = get(id);
  const r12 = quality?.R12;
  const research = researchWindowCopy(quality);
  const rn = realized?.n ?? 0;
  const pieces = inlineLivePieces({ n: rn, avg: realized?.avg, median: realized?.median, floating: realized?.floating });
  const count = realizedCountText(rn, realized?.floating);
  const pendingNote = (realized?.pending ?? 0) > 0 ? `，另有待买入 ${realized?.pending} 笔不计入` : "";
  const fewNote = portraitCellLines({ n: rn, avg: realized?.avg, median: realized?.median, guard: true }).note;
  return (
    <span className="qinline" title={`${research.tip}\n${liveCopy.label}：每笔 ${fmt(realized?.avg)}，中位数 ${fmt(realized?.median)}，${count}${pendingNote}（不含回放）${fewNote}`}>
      <QualityChip quality={quality} />
      <span className="qinline__k">{research.inline}</span><b className={cls(r12?.avg)}>{fmt(r12?.avg)}</b>
      <span className="qinline__k">实盘</span>
      {pieces.map((piece) => {
        if (piece.role === "primary") return <b key={piece.role} className={piece.className}>{piece.text}</b>;
        if (piece.role === "median") return <i key={piece.role}>中 <span className={piece.className}>{piece.text}</span></i>;
        if (piece.role === "hint") return <em key={piece.role} className="qinline__few">{piece.text}</em>;
        return <em key={piece.role}>{piece.text}</em>;
      })}
    </span>
  );
}
