/** 策略画像上几条「近 12 个月」的名字。数字来自后端，这里只决定格子和芯片叫什么。 */

export type ResearchWindow = {
  n?: number | null;
  avg?: number | null;
  median?: number | null;
  trim_both5?: number | null;
  label?: string;
  source?: string;
  series?: string;
  window?: string;
  stale?: boolean;
  excess_hs300?: number | null;
  beat_hs300?: number | null;
};

export type AdoptionSnapshot = {
  label?: string;
  R12?: ResearchWindow;
  source?: string;
};

const fmt = (v?: number | null) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);

export const FALLBACK_LABEL_RULE = "近12个月与 2024-01 至今两段都满足「两头各去5%后均值>0 且 中位数>0」为稳健型，否则为彩票型。";

/** 画像条第一格：滚动研究与上线快照不能都只叫「近12个月」。 */
export function researchWindowCopy(quality?: {
  R12?: ResearchWindow | null;
  adoption?: AdoptionSnapshot | null;
} | null): { label: string; inline: string; tip: string } {
  const r12 = quality?.R12;
  const adopt = quality?.adoption?.R12;
  const adoptLine = adopt
    ? `\n上线当时：均值 ${fmt(adopt.avg)}，中位数 ${fmt(adopt.median)}，${adopt.n ?? "—"} 笔${quality?.adoption?.label ? `，标签 ${quality.adoption.label.split("：")[0]}` : ""}。`
    : "";
  if (r12?.source === "rolling") {
    const span = r12.window ? `窗口 ${r12.window}` : "每月重算的窗口";
    const what = r12.series === "rolling_short"
      ? "短线滚动：回放覆盖终点及以前用历史重建，之后用实盘已成交，合成这一格。与旁边「实盘当前收益」「回放已卖出」不是同一批笔。"
      : "中长线滚动：用现行生产选股在研究里重放，只算窗口内已卖出的笔。不是实盘前瞻，也不是上线时冻结的回测。";
    const stale = r12.stale ? "\n这份滚动结果已超过 45 天未更新。" : "";
    return {
      label: "滚动研究·近12个月",
      inline: "滚动近12月",
      tip: `${what}\n${span}。每笔平均 / 中位数 / 笔数。两头各去5%后的均值 ${fmt(r12.trim_both5)}。${adoptLine}${stale}`,
    };
  }
  return {
    label: "上线快照·近12个月",
    inline: "上线快照",
    tip: `上线时冻结的研究回测近12个月，还没有被月度滚动结果覆盖。不是实盘已结算。每笔平均 / 中位数 / 笔数。两头各去5%后的均值 ${fmt(r12?.trim_both5)}。`,
  };
}

/** 收益来源块里近 12 个月那一行的标题。 */
export function r12RowTitle(r12?: { source?: string } | null): string {
  return r12?.source === "rolling" ? "滚动研究·近12个月" : "上线快照·近12个月";
}

/** 历史分段里的 R12 段是上线窗口，不能再标成「近12个月」。 */
export function phaseSegmentLabel(key: string): string {
  if (key.startsWith("R12")) {
    const rest = key.replace(/^R12\s*/, "");
    return rest ? `上线分段 ${rest}` : "上线分段";
  }
  return key;
}

/** 策略卡「最近 12 个月」指标区标题，跟画像条用同一套名字。 */
export function recentSectionTitle(row?: { rolling_cutoff?: string | null; snapshot_fallback?: boolean } | null): string {
  if (row?.rolling_cutoff && !row.snapshot_fallback) return "滚动研究 · 近12个月";
  return "上线快照 · 近12个月";
}

/** 沪深300对照没有按滚动窗口重算。滚动格里改标成上线快照，避免和当前近 12 个月并排。 */
export function hs300R12Display(quality?: {
  R12?: ResearchWindow | null;
  adoption?: AdoptionSnapshot | null;
} | null): { label: string; value: number } | null {
  const r12 = quality?.R12;
  if (r12?.source === "rolling") {
    const v = quality?.adoption?.R12?.excess_hs300;
    return v == null ? null : { label: "比沪深300多赚·上线快照近12个月", value: v };
  }
  const v = r12?.excess_hs300;
  return v == null ? null : { label: "比沪深300多赚·上线快照近12个月", value: v };
}

/** 稳健/彩票芯片的悬停。当前标签跟页面数字走；上线当时的标签写在后面。 */
export function qualityChipTip(quality?: {
  label?: string;
  label_rule?: string;
  label_basis?: string;
  R12?: ResearchWindow | null;
  N3?: ResearchWindow | null;
  adoption?: AdoptionSnapshot | null;
} | null): string {
  const label = quality?.label ?? "";
  const one = (w?: ResearchWindow | null) => (w
    ? `${w.label?.split("：")[0] ?? "—"}（n=${w.n ?? "—"}，均值 ${fmt(w.avg)}，中位数 ${fmt(w.median)}，去极值均值 ${fmt(w.trim_both5)}）`
    : "—");
  const r12Name = quality?.R12?.source === "rolling" ? "滚动研究近12个月" : "上线快照近12个月";
  const basis = quality?.label_basis === "rolling_r12"
    ? "当前标签用滚动研究近12个月，加上线快照的 2024-01 至今。不是前瞻结果。"
    : "标签来自上线回测快照，不是前瞻结果。";
  const adopt = quality?.adoption?.label
    ? `\n上线当时标签：${quality.adoption.label.split("：")[0]}（近12个月 n=${quality.adoption.R12?.n ?? "—"}，均值 ${fmt(quality.adoption.R12?.avg)}，中位数 ${fmt(quality.adoption.R12?.median)}）`
    : "";
  return `${label}\n${r12Name}：${one(quality?.R12)}\n上线快照·2024-01至今：${one(quality?.N3)}\n规则：${quality?.label_rule ?? FALLBACK_LABEL_RULE}\n${basis}${adopt}`;
}

/**
 * 稳健标签与第三格中位数相反时的黄芯片。
 * 中位数跟这一格的当前收益走（含持有中浮动）。芯片不能写成回放，也不能再叫已结算。
 */
export function warnChipCopy(
  realizedKind: "前瞻" | "回放",
  realizedCopy?: { label: string } | null,
): { label: string; title: string } {
  if (realizedKind === "回放") {
    const name = realizedCopy?.label || "回放已平仓";
    return {
      label: "回放",
      title: realizedCopy?.label
        ? `标签按研究口径判定，但「${name}」的中位数为负，请留意两者不一致。`
        : "标签按研究口径判定，但近12个月回放已平仓的中位数为负，请留意两者不一致。与左边研究格的数字不必相同。",
    };
  }
  const name = realizedCopy?.label || "前瞻当前收益";
  const short = name.startsWith("实盘当前") ? "实盘当前" : name.startsWith("实盘") ? "实盘" : "前瞻当前";
  return {
    label: short,
    title: `标签按研究口径判定，但「${name}」的中位数为负。这一格是已入场推荐的当前收益，含持有中浮动。`,
  };
}
