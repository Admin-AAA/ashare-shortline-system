import { bjDateKey, formatBj } from "../utils/time.ts";
import type { RunSummary } from "../types";

export type PoolRunKind = "completed" | "empty" | "active" | "failed" | "unknown";

export type PoolRunDescription = {
  kind: PoolRunKind;
  label: string;
  countLabel: string;
};

type RunStateInput = Pick<RunSummary, "status" | "recommended_count">;
type RunDateInput = Pick<RunSummary, "started_at" | "trade_date">;

export function describePoolRun(run: RunStateInput): PoolRunDescription {
  if (run.status === "running") {
    return { kind: "active", label: "运行中", countLabel: "生成中" };
  }
  if (run.status === "queued") {
    return { kind: "active", label: "等待运行", countLabel: "等待中" };
  }
  if (run.status === "completed" && run.recommended_count === 0) {
    return { kind: "empty", label: "正常完成·无推荐", countLabel: "0 只" };
  }
  if (run.status === "completed") {
    return {
      kind: "completed",
      label: "已完成",
      countLabel: `${run.recommended_count} 只推荐`,
    };
  }
  if (["failed", "interrupted", "cancelled"].includes(run.status)) {
    const labels: Record<string, string> = {
      failed: "运行失败",
      interrupted: "运行中断",
      cancelled: "已取消",
    };
    return { kind: "failed", label: labels[run.status], countLabel: "—" };
  }
  return { kind: "unknown", label: run.status, countLabel: "—" };
}

export function summarizePoolRuns(runs: RunStateInput[]) {
  const summary = { total: runs.length, completed: 0, empty: 0, active: 0, failed: 0 };
  for (const run of runs) {
    const kind = describePoolRun(run).kind;
    if (kind === "completed") summary.completed += 1;
    if (kind === "empty") summary.empty += 1;
    if (kind === "active") summary.active += 1;
    if (kind === "failed") summary.failed += 1;
  }
  return summary;
}


export function poolRunDate(run: RunDateInput) {
  return bjDateKey(run.started_at) ?? run.trade_date;
}

export function formatPoolRunTime(iso?: string | null, tradeDate?: string) {
  const actualDate = bjDateKey(iso);
  if (!actualDate) return "--:--";
  return tradeDate && actualDate !== tradeDate ? formatBj(iso, "short") : formatBj(iso, "time");
}

/** 开盘前默认看哪一天：按信号日（trade_date）判断，而不是 run 的执行日——
 * 回放/补跑的执行日常晚于信号日，按执行日会把「周日跑的核对回放」误当成今天要买的批次。
 * 规则：今天（信号日=今天）已有 run → 今天；今天还没有，但最近一个信号日选出的票还没过买入截止
 * （信号日的下一交易日 09:25 开盘前）→ 默认打开那个信号日；否则今天。
 * 用 09:25 而非后端实盘截止 09:15：09:15 是集合竞价开始，真实开盘成交在 09:25，
 * 09:15–09:25 这段用户正在挂单，页面不该翻到空白的今天。
 * 只做默认日选择，不改变任何推荐数据。nowBj 为北京时区「YYYY-MM-DDTHH:mm」。 */
export function defaultPoolDate(
  today: string,
  nowBj: string,
  runs: { trade_date: string }[],
): string {
  const dates = new Set(runs.map((r) => r.trade_date));
  if (dates.has(today)) return today;
  const prev = [...dates].filter((d) => d < today).sort().reverse()[0];
  if (!prev) return today;
  // 截止时间 = 信号日之后的下一交易日 09:25（北京时间，跳过周末）。nowBj 同一时区字符串，可字典序比较。
  const deadline = `${nextWeekday(prev)}T09:25`;
  return nowBj < deadline ? prev : today;
}

/** 下一个工作日（未接节假日日历，节假日不处理）。 */
function nextWeekday(d: string): string {
  const t = new Date(`${d}T00:00:00Z`);
  do {
    t.setUTCDate(t.getUTCDate() + 1);
  } while (t.getUTCDay() === 0 || t.getUTCDay() === 6);
  return t.toISOString().slice(0, 10);
}
