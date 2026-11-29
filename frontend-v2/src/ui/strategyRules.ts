/** 短线策略元数据 + 当日暂停规则（领域负责人口径）。
 * 后端目前没有直接返回「今日暂停」字段，这里按规则基于 /api/home/bootstrap 的 market_snapshot 推算，
 * UI 上标注「按规则推算」。名单以现役 4 条为准（standalone_strategies.py）；
 * 页面上的策略下拉与标签优先用接口返回的真实名单，这里只是兜底显示名与市场级停出提示。*/
export type StrategyMeta = { id: string; short: string; status: "运行中" | "观察" };
export const SHORT_STRATEGIES: StrategyMeta[] = [
  { id: "oversold-capital-reversal", short: "超跌反转", status: "运行中" },
  { id: "rsi6-capitulation", short: "恐慌出清", status: "运行中" },
  { id: "sector-relative-strength-leader", short: "板块龙头", status: "运行中" },
  { id: "volume-platform-breakout", short: "放量突破", status: "运行中" },
];
export const strategyMeta = (id?: string | null) => SHORT_STRATEGIES.find((s) => s.id === id);
export const strategyShortName = (id?: string | null, fallback?: string | null) =>
  strategyMeta(id)?.short ?? fallback ?? id ?? "—";

export type MarketState = { regime: string; upRatio: number | null; limitUp: number; limitDown: number };

/** 按规则推算今日暂停：只列策略 yaml 里写明的市场级硬停出条件（个股级否决不在此处）。
 * sector-relative-strength-leader：涨停−跌停<40 停出（赚钱效应不足）。
 * volume-platform-breakout：市场情绪冰点停出。
 * 其余两条没有市场级停出条件，返回 null。 */
export function pauseReason(id: string, m: MarketState | null): string | null {
  if (!m) return null;
  if (id === "sector-relative-strength-leader" && m.limitUp - m.limitDown < 40) return "涨停−跌停<40";
  if (id === "volume-platform-breakout" && m.regime.includes("冰点")) return "情绪冰点";
  return null;
}
