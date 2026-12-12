/** 复盘行上的最高浮盈 / 最高浮亏。只展示后端已经算好的路径极值，不在浏览器里重算。
 *
 * 短线用 outcome.max_return / min_return（相对入场成交价，与该行 executed_return 同一窗口）。
 * 中长线用结算附带的同名字段：已平仓扣了与 ret 相同的往返成本，持有中不扣。
 * 待买入、取消、没买进一律不显示，即使旁边带着静态窗口数字。缺一边行情就空着这一边。
 */

export type ReviewPathKind = "closed" | "holding" | "none";

const HIDDEN_TRADE = new Set([
  "pending",
  "skipped",
  "cancel",
  "expired",
  "untriggered",
  "wait",
  "bought",
  "watching",
  "waiting",
]);

export function reviewPathStatus(input: {
  entryTriggered?: boolean | null;
  outcomeLabel?: string | null;
  exitDate?: string | null;
  /** 中长线 pick.status，或短线复盘行的 statusOf key。 */
  tradeStatus?: string | null;
} | null | undefined): ReviewPathKind {
  if (!input) return "none";
  const label = String(input.outcomeLabel || "").trim().toLowerCase();
  const trade = String(input.tradeStatus || "").trim().toLowerCase();
  if (label === "missed" || label === "invalid" || HIDDEN_TRADE.has(trade)) return "none";
  if (trade === "closed" || trade === "holding") return trade;
  if (!input.entryTriggered) return "none";
  if (label === "success" || label === "failed" || input.exitDate) return "closed";
  if (label === "provisional" || label === "pending" || label === "") return "holding";
  return "none";
}

function finite(value: number | null | undefined): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** 已卖出 / 持有中才返回数字；其余状态和缺行情都是 null，调用方画「—」。 */
export function reviewExcursion(
  status: ReviewPathKind | string,
  maxReturn: number | null | undefined,
  minReturn: number | null | undefined,
): { favorable: number | null; adverse: number | null } {
  if (status !== "closed" && status !== "holding") {
    return { favorable: null, adverse: null };
  }
  return { favorable: finite(maxReturn), adverse: finite(minReturn) };
}

/** 浮盈带正号，浮亏带负号；0 不加号。null 表示没有可展示的数。 */
export function formatExcursionPct(value: number | null | undefined, digits = 2): string | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return `${value > 0 ? "+" : ""}${value.toFixed(digits)}%`;
}

/** 批次级极值：批内逐笔最高浮盈取最大值，最高浮亏取最小值。
 *
 * 入参是 reviewExcursion 的逐笔结果，浏览器只做聚合，不重算路径价格。中长线批次由后端给出同口径的
 * batch.max_return / min_return；短线复盘接口按 run 平铺、没有批次对象，这里按 run 聚合。
 * 批内一笔都没有可展示的数时返回 null。 */
export function batchExcursion(
  rows: { favorable: number | null; adverse: number | null }[],
): { favorable: number | null; adverse: number | null } {
  const highs = rows.map((r) => r.favorable).filter((v): v is number => v !== null);
  const lows = rows.map((r) => r.adverse).filter((v): v is number => v !== null);
  return {
    favorable: highs.length ? Math.max(...highs) : null,
    adverse: lows.length ? Math.min(...lows) : null,
  };
}
