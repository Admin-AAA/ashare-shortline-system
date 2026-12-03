/** 画像条第三格文案。窗口起止由后端给出，这里不推算天数。 */
export type RealizedWindow = { start?: string | null; end?: string | null; basis?: string | null };

/** 少样本仍展示收益。满这个笔数才不提示；不足只加「样本较少」，不用「样本不足」替换数字。 */
export const MIN_SAMPLE = 30;

export function realizedCountText(n: number, floating?: number | null): string {
  if (floating != null && floating > 0) return `${n} 笔（含 ${floating} 笔浮动）`;
  return `${n} 笔`;
}

export function formatReturnPct(v?: number | null): string {
  if (v == null || Number.isNaN(Number(v))) return "—";
  const n = Number(v);
  return `${n > 0 ? "+" : ""}${n.toFixed(2)}%`;
}

export function returnToneClass(v?: number | null): "" | "qs__up" | "qs__down" {
  if (v == null || Number.isNaN(Number(v)) || Number(v) === 0) return "";
  return Number(v) > 0 ? "qs__up" : "qs__down";
}

export type PortraitCell = {
  /** n=0 且这一格受样本闸门约束时为「暂无」，否则是格式化后的均值 */
  primary: string;
  primaryClass: "" | "qs__up" | "qs__down";
  /** 不含「中 」前缀。n=0 时不画中位数 */
  median: string | null;
  medianClass: "" | "qs__up" | "qs__down";
  count: string | null;
  /** 0 < n < MIN_SAMPLE 时的辅文案，不替代主数字 */
  hint: string | null;
  /** 拼进悬停，已含前导空格。满样本和 n=0 为空 */
  note: string;
};

/**
 * 画像条一格在页面上的字。
 * guard 只加在原先会因笔数不够改写成「样本不足」的格子（前瞻当前收益、实盘当前收益、回放已平仓）。
 * 研究格不传 guard，照旧显示均值和中位数。
 */
export function portraitCellLines(input: {
  n?: number | null;
  avg?: number | null;
  median?: number | null;
  floating?: number | null;
  guard?: boolean;
}): PortraitCell {
  const n = input.n ?? null;
  const countN = n ?? 0;
  const empty = !!input.guard && countN <= 0;
  const few = !!input.guard && countN > 0 && countN < MIN_SAMPLE;
  const avgText = formatReturnPct(input.avg);
  const medText = formatReturnPct(input.median);
  return {
    primary: empty ? "暂无" : avgText,
    primaryClass: empty ? "" : returnToneClass(input.avg),
    median: empty ? null : medText,
    medianClass: empty ? "" : returnToneClass(input.median),
    count: n == null ? null : realizedCountText(n, input.floating),
    hint: few ? "样本较少" : null,
    note: few ? ` n=${countN} < ${MIN_SAMPLE}，样本较少，仅供参考。平均 ${avgText}，中位数 ${medText}。` : "",
  };
}

/** 把画像格拼成页面上能读到的一行，供测试核对 n=4 时不是「样本不足」。 */
export function portraitCellText(input: {
  n?: number | null;
  avg?: number | null;
  median?: number | null;
  floating?: number | null;
  guard?: boolean;
}): string {
  const cell = portraitCellLines(input);
  return [cell.primary, cell.median != null ? `中 ${cell.median}` : null, cell.count, cell.hint].filter(Boolean).join(" ");
}

export type InlinePiece = {
  text: string;
  className: string;
  role: "primary" | "median" | "count" | "hint";
};

/**
 * 折叠行「实盘」后面的字。
 * 满样本仍只显示均值；0 < n < 30 时把均值、中位数、笔数都写出来，并标「样本较少」。
 * n=0 写「暂无」。
 */
export function inlineLivePieces(input: {
  n?: number | null;
  avg?: number | null;
  median?: number | null;
  floating?: number | null;
}): InlinePiece[] {
  const n = input.n ?? 0;
  const cell = portraitCellLines({ ...input, n, guard: true });
  if (n <= 0) return [{ text: "暂无", className: "", role: "primary" }];
  if (n >= MIN_SAMPLE) return [{ text: cell.primary, className: cell.primaryClass, role: "primary" }];
  const pieces: InlinePiece[] = [{ text: cell.primary, className: cell.primaryClass, role: "primary" }];
  if (cell.median != null) pieces.push({ text: cell.median, className: cell.medianClass, role: "median" });
  if (cell.count) pieces.push({ text: cell.count, className: "", role: "count" });
  if (cell.hint) pieces.push({ text: cell.hint, className: "qinline__few", role: "hint" });
  return pieces;
}

/** 折叠行实盘一段在页面上连起来的字。中位数带「中 」。 */
export function inlineLiveText(input: {
  n?: number | null;
  avg?: number | null;
  median?: number | null;
  floating?: number | null;
}): string {
  return inlineLivePieces(input).map((p) => (p.role === "median" ? `中 ${p.text}` : p.text)).join(" ");
}

export function realizedStripCopy(
  kind: "前瞻" | "回放",
  window?: RealizedWindow | null,
  lowNote = "",
  pending = 0,
): { label: string; tip: string } {
  const span = window?.start ? `信号日 ${window.start} 至 ${window.end || "今天"}` : "按信号日";
  const pendingNote = pending > 0 ? `另有待买入 ${pending} 笔，尚未入场，不计入收益。` : "";
  if (kind === "回放") {
    return {
      label: "回放已平仓·近12个月",
      tip:
        `回放已平仓，只统计近12个月（${span}）。` +
        "来自已落盘的历史回放批次，不是实盘前瞻（该窗口内实盘已入场 0 笔）。" +
        "与左边「滚动研究·近12个月」或「上线快照·近12个月」同为约一年、按信号日截取，但样本来自回放重建，数字不必相同。" +
        lowNote,
    };
  }
  const windowNote = window?.start ? `，近12个月（${span}）` : "";
  return {
    label: window?.start ? "前瞻当前收益·近12个月" : "前瞻当前收益",
    tip:
      `前瞻当前收益（仅实盘，含持有中浮动）${windowNote}。` +
      "已卖出用结算收益，持有中用入场价到最新收盘或盘中价的浮动盈亏，一起算均值和中位数。" +
      "待买入还没仓位，不计入。回放不在这一格。" +
      pendingNote +
      lowNote,
  };
}

/** /api/metrics/by-strategy 一行里本函数用到的字段（短线）。 */
export type SoldStatsSource = {
  sold_count?: number;
  sold_avg_net_return?: number | null;
  sold_median_net_return?: number | null;
  /** live_forward 近 12 个月已入场当前收益；回放响应没有这些字段 */
  mark_n?: number;
  mark_avg_net_return?: number | null;
  mark_median_net_return?: number | null;
  mark_floating_n?: number;
  mark_pending_n?: number;
  mark_window_start?: string | null;
  mark_window_end?: string | null;
  mark_window_basis?: string | null;
  triggered_count?: number;
  avg_return?: number;
};

export type CurrentReturnStats = {
  n: number | null;
  avg: number | null;
  median: number | null;
  floating?: number;
  pending?: number;
  window?: RealizedWindow | null;
};

/** by-strategy 一行 → 画像前瞻格。
 * live_forward 新后端给 mark_*：近 12 个月已入场的当前收益（已卖出结算 + 持有中浮动），待买入不在 n 里。
 * 没有 mark_* 时（回放，或旧后端）退回 sold_*：只算已成交并卖出。再没有则退回已成交平均，中位数缺失。
 * 不用 average_net_return / trade_count：那是按推荐数平均，未成交记 0 收益，会把数字摊薄。 */
export function soldStats(r?: SoldStatsSource | null): CurrentReturnStats | null {
  if (!r) return null;
  if (r.mark_n != null) {
    return {
      n: r.mark_n,
      avg: r.mark_avg_net_return ?? null,
      median: r.mark_median_net_return ?? null,
      floating: r.mark_floating_n ?? 0,
      pending: r.mark_pending_n ?? 0,
      window: r.mark_window_start
        ? { start: r.mark_window_start, end: r.mark_window_end ?? null, basis: r.mark_window_basis ?? "trade_date" }
        : null,
    };
  }
  if (r.sold_count != null) return { n: r.sold_count, avg: r.sold_avg_net_return ?? null, median: r.sold_median_net_return ?? null };
  return { n: r.triggered_count ?? null, avg: r.triggered_count ? (r.avg_return ?? null) : null, median: null };
}
