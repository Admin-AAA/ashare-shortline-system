import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { inlineLiveText, portraitCellLines, portraitCellText, realizedCountText, realizedStripCopy, soldStats } from "../src/utils/realizedStrip.ts";

test("回放已平仓文案写明后端给出的近12个月信号日窗口", () => {
  const copy = realizedStripCopy("回放", { start: "2025-10-21", end: "2026-10-21", basis: "signal_date" });
  assert.equal(copy.label, "回放已平仓·近12个月");
  assert.match(copy.tip, /信号日 2025-10-21 至 2026-10-21/);
  assert.match(copy.tip, /数字不必相同/);
  assert.doesNotMatch(copy.tip, /365/);
});

test("前瞻格写当前收益，含持有中浮动，待买入另写笔数", () => {
  const copy = realizedStripCopy("前瞻", { start: "2025-12-03", end: "2026-12-03" }, "", 3);
  assert.equal(copy.label, "前瞻当前收益·近12个月");
  assert.match(copy.tip, /含持有中浮动/);
  assert.match(copy.tip, /信号日 2025-12-03 至 2026-12-03/);
  assert.match(copy.tip, /待买入 3 笔/);
  assert.doesNotMatch(copy.tip, /已结算/);
  assert.doesNotMatch(copy.label, /已结算/);
});

test("短线前瞻不带窗口时仍叫当前收益，不叫已结算", () => {
  const copy = realizedStripCopy("前瞻", null, " n=2 < 30：平均 +1.00%，中位数 +1.00%，样本太少仅供参考");
  assert.equal(copy.label, "前瞻当前收益");
  assert.match(copy.tip, /^前瞻当前收益（仅实盘，含持有中浮动）。/);
  assert.doesNotMatch(copy.tip, /近12个月/);
  assert.match(copy.tip, /样本太少/);
  assert.doesNotMatch(`${copy.label}${copy.tip}`, /已结算/);
});

test("n=4 时画像格和折叠行都写出均值与中位数，不用样本不足替代", () => {
  const cell = portraitCellText({ n: 4, avg: 1.25, median: -0.5, guard: true });
  assert.equal(cell, "+1.25% 中 -0.50% 4 笔 样本较少");
  assert.match(cell, /\+1\.25%/);
  assert.match(cell, /中 -0\.50%/);
  assert.match(cell, /4 笔/);
  assert.doesNotMatch(cell, /样本不足/);

  const floated = portraitCellText({ n: 4, avg: -6.28, median: -7.57, floating: 1, guard: true });
  assert.equal(floated, "-6.28% 中 -7.57% 4 笔（含 1 笔浮动） 样本较少");
  assert.doesNotMatch(floated, /样本不足/);

  const inline = inlineLiveText({ n: 4, avg: 1.25, median: -0.5 });
  assert.equal(inline, "+1.25% 中 -0.50% 4 笔 样本较少");
  assert.doesNotMatch(inline, /样本不足/);

  const none = portraitCellText({ n: 0, avg: null, median: null, guard: true });
  assert.equal(none, "暂无 0 笔");
  assert.equal(inlineLiveText({ n: 0, avg: null, median: null }), "暂无");
  assert.doesNotMatch(`${none} ${inlineLiveText({ n: 0 })}`, /样本不足/);

  const full = portraitCellText({ n: 30, avg: 2, median: 1, guard: true });
  assert.equal(full, "+2.00% 中 +1.00% 30 笔");
  assert.equal(inlineLiveText({ n: 30, avg: 2, median: 1 }), "+2.00%");
  assert.equal(portraitCellText({ n: 4, avg: 1.25, median: 0.5 }), "+1.25% 中 +0.50% 4 笔");

  const note = portraitCellLines({ n: 4, avg: 1.25, median: -0.5, guard: true }).note;
  const copy = realizedStripCopy("前瞻", { start: "2025-12-03", end: "2026-12-03" }, note);
  assert.equal(copy.label, "前瞻当前收益·近12个月");
  assert.match(copy.tip, /含持有中浮动/);
  assert.match(copy.tip, /\+1\.25%/);
  assert.match(copy.tip, /-0\.50%/);
  assert.match(note, /样本较少/);
  assert.doesNotMatch(`${copy.label} ${copy.tip} ${cell}`, /样本不足|已结算/);
});

test("画像组件把格子和折叠行交给同一套文案，不再写样本不足", () => {
  const src = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../src/components/StrategyQuality.tsx"), "utf8");
  assert.match(src, /portraitCellLines\(/);
  assert.match(src, /cell\.primary/);
  assert.match(src, /inlineLivePieces\(/);
  assert.doesNotMatch(src, /"样本不足"/);
});

test("笔数可以标出浮动，没有浮动时只写总笔数", () => {
  assert.equal(realizedCountText(43, 12), "43 笔（含 12 笔浮动）");
  assert.equal(realizedCountText(31, 0), "31 笔");
});

test("短线已卖出统计优先用后端 sold_*（只算已成交并卖出）", () => {
  const s = soldStats({ sold_count: 2, sold_avg_net_return: 0.2, sold_median_net_return: 0.2, triggered_count: 2, avg_return: 9 });
  assert.deepEqual(s, { n: 2, avg: 0.2, median: 0.2 });
});

test("live_forward 的 mark 覆盖 sold，待买入不进 n，回放行没有 mark 时仍只算已卖出", () => {
  const live = soldStats({
    mark_n: 4, mark_avg_net_return: 1.25, mark_median_net_return: 0.5,
    mark_floating_n: 2, mark_pending_n: 3,
    mark_window_start: "2025-12-03", mark_window_end: "2026-12-03",
    sold_count: 99, sold_avg_net_return: 9, sold_median_net_return: 9,
  });
  assert.equal(live?.n, 4);
  assert.equal(live?.avg, 1.25);
  assert.equal(live?.median, 0.5);
  assert.equal(live?.floating, 2);
  assert.equal(live?.pending, 3);
  assert.equal(live?.window?.start, "2025-12-03");
  assert.notEqual(live?.n, 99);
});

test("旧后端没有 sold_* 时退回已成交平均，不用按推荐数摊薄的 average_net_return", () => {
  assert.deepEqual(soldStats({ triggered_count: 5, avg_return: 1.5 }), { n: 5, avg: 1.5, median: null });
  assert.deepEqual(soldStats({ triggered_count: 0, avg_return: 0 }), { n: 0, avg: null, median: null });
  assert.equal(soldStats(null), null);
});
