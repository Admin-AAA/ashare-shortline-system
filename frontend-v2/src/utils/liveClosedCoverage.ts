/** 诊断页「实盘 vs 回放」里，实盘已平仓这一行实际覆盖了哪一段。数字来自后端 live_closed_coverage，这里只组中文。 */

export type LiveClosedStrategyCount = {
  strategy_id: string;
  strategy_name: string;
  hold_days?: number | null;
  n: number;
};

export type LiveClosedCoverage = {
  n: number;
  basis?: string | null;
  first_signal: string | null;
  last_signal: string | null;
  open_count: number;
  strategies: LiveClosedStrategyCount[];
};

/** 单一策略占已平仓笔数达到该比例、但又不是全部时，写成「几乎都是」。 */
const DOMINANT_SHARE = 0.8;

export const LIVE_REPLAY_WINDOW_CAVEAT = "各来源只统计自己的已平仓，信号日范围不必相同，不能直接对比。";

function shortBase(name: string): string {
  const cut = name.indexOf("（");
  const base = (cut > 0 ? name.slice(0, cut) : name).trim();
  return base || name || "未命名策略";
}

function mixLabels(strategies: LiveClosedStrategyCount[]): Map<string, string> {
  const bases = strategies.map((s) => shortBase(s.strategy_name));
  const dup = new Set(bases.filter((b, i) => bases.indexOf(b) !== i));
  const labels = new Map<string, string>();
  strategies.forEach((s, i) => {
    const base = bases[i];
    if (!dup.has(base)) {
      labels.set(s.strategy_id, base);
      return;
    }
    const withHold = s.hold_days != null ? `${base}·持${s.hold_days}日` : s.strategy_name || base;
    labels.set(s.strategy_id, withHold);
  });
  return labels;
}

/** 已平仓实盘的策略构成短句。单一策略写「全部是」；一家占八成及以上写「几乎都是」；否则列笔数最多的前三个。 */
export function liveStrategyMixText(strategies: LiveClosedStrategyCount[], n: number): string {
  const ranked = strategies.filter((s) => s.n > 0).sort((a, b) => b.n - a.n || a.strategy_id.localeCompare(b.strategy_id));
  if (!n || ranked.length === 0) return "";
  const labels = mixLabels(ranked);
  const head = ranked[0];
  const headLabel = labels.get(head.strategy_id) ?? shortBase(head.strategy_name);
  if (head.n >= n) return `全部是${headLabel}`;
  if (head.n / n >= DOMINANT_SHARE) return `几乎都是${headLabel}（${head.n}/${n}）`;
  const shown = ranked.slice(0, 3);
  const rest = n - shown.reduce((sum, s) => sum + s.n, 0);
  const parts = shown.map((s) => `${labels.get(s.strategy_id) ?? shortBase(s.strategy_name)} ${s.n}`);
  if (rest > 0) parts.push(`其余 ${rest}`);
  return parts.join("、");
}

function signalSpan(first: string | null, last: string | null): string {
  if (first && last) return first === last ? `信号日 ${first}` : `信号日 ${first} 至 ${last}`;
  if (first || last) return `信号日 ${first || last}`;
  return "信号日未知";
}

/** 实盘已平仓 n>0 时的一行说明。n=0 返回空串，调用方不展示。 */
export function liveClosedCoverageCopy(c: LiveClosedCoverage | null | undefined): string {
  if (!c || c.n <= 0) return "";
  const mix = liveStrategyMixText(c.strategies ?? [], c.n);
  const mixClause = mix ? `策略构成：${mix}。` : "";
  return `实盘已平仓 ${c.n} 笔，${signalSpan(c.first_signal, c.last_signal)}；实盘持有中 ${c.open_count} 笔，未计入已平仓。${mixClause}`;
}
