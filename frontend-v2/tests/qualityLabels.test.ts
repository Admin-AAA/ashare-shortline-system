import assert from "node:assert/strict";
import test from "node:test";

import {
  hs300R12Display,
  phaseSegmentLabel,
  qualityChipTip,
  r12RowTitle,
  recentSectionTitle,
  researchWindowCopy,
  warnChipCopy,
} from "../src/utils/qualityLabels.ts";

test("滚动研究与上线快照的近12个月标题不同，并带上上线当时的数字", () => {
  const rolling = researchWindowCopy({
    R12: {
      source: "rolling", series: "rolling_research", window: "2025-12-01~2026-12-01",
      avg: -3.25, median: -2.4, n: 71, trim_both5: -1.5,
    },
    adoption: { label: "稳健型：多数交易都赚一点", R12: { n: 34, avg: 3.47, median: 1.44 } },
  });
  assert.equal(rolling.label, "滚动研究·近12个月");
  assert.match(rolling.tip, /2025-12-01~2026-12-01/);
  assert.match(rolling.tip, /上线当时/);
  assert.match(rolling.tip, /\+3\.47%/);
  assert.equal(rolling.label.includes("近12个月") && rolling.label !== "近12个月", true);

  const snap = researchWindowCopy({ R12: { avg: 3.96, median: 2.12, n: 228 } });
  assert.equal(snap.label, "上线快照·近12个月");
  assert.notEqual(snap.label, rolling.label);
});

test("短线滚动的说明指出它不是旁边的实盘或回放格", () => {
  const copy = researchWindowCopy({
    R12: { source: "rolling", series: "rolling_short", window: "2025-12-01~2026-12-01", n: 40, avg: 1 },
  });
  assert.match(copy.tip, /实盘当前收益/);
  assert.match(copy.tip, /不是同一批笔/);
});

test("当前收益的黄芯片不叫回放，也不叫已结算；回放格才叫回放", () => {
  const live = warnChipCopy("前瞻");
  assert.equal(live.label, "前瞻当前");
  assert.match(live.title, /含持有中浮动/);
  assert.doesNotMatch(`${live.label}${live.title}`, /回放/);
  assert.doesNotMatch(`${live.label}${live.title}`, /已结算/);

  const sold = warnChipCopy("前瞻", { label: "实盘当前收益·近12个月" });
  assert.equal(sold.label, "实盘当前");
  assert.match(sold.title, /实盘当前收益·近12个月/);
  assert.match(sold.title, /浮动/);
  assert.doesNotMatch(`${sold.label}${sold.title}`, /回放/);

  const replay = warnChipCopy("回放");
  assert.equal(replay.label, "回放");
  assert.match(replay.title, /回放已平仓/);
});

test("标签悬停保留上线当时的稳健型，当前行写滚动窗口", () => {
  const tip = qualityChipTip({
    label: "彩票型：靠少数暴涨，多数时候原地踏步",
    label_basis: "rolling_r12",
    R12: { source: "rolling", n: 71, avg: -3.25, median: -2.4, trim_both5: -1.5, label: "彩票型：靠少数暴涨，多数时候原地踏步" },
    N3: { n: 99, avg: 4.07, median: 3.13, trim_both5: 3.77, label: "稳健型：多数交易都赚一点" },
    adoption: { label: "稳健型：多数交易都赚一点", R12: { n: 34, avg: 3.47, median: 1.44 } },
  });
  assert.match(tip, /滚动研究近12个月/);
  assert.match(tip, /上线当时标签：稳健型/);
  assert.match(tip, /n=34/);
  assert.match(tip, /不是前瞻结果/);
});

test("历史分段的 R12 不再标成近12个月，沪深300滚动对照改标上线快照", () => {
  assert.equal(phaseSegmentLabel("R12 2025-10~2026-10"), "上线分段 2025-10~2026-10");
  assert.equal(phaseSegmentLabel("W1 2024"), "W1 2024");
  assert.equal(r12RowTitle({ source: "rolling" }), "滚动研究·近12个月");
  assert.equal(r12RowTitle({}), "上线快照·近12个月");
  assert.equal(recentSectionTitle({ rolling_cutoff: "2026-12-01" }), "滚动研究 · 近12个月");
  assert.equal(recentSectionTitle({ rolling_cutoff: "2026-12-01", snapshot_fallback: true }), "上线快照 · 近12个月");
  assert.deepEqual(
    hs300R12Display({ R12: { source: "rolling" }, adoption: { R12: { excess_hs300: 2.49 } } }),
    { label: "比沪深300多赚·上线快照近12个月", value: 2.49 },
  );
  assert.deepEqual(
    hs300R12Display({ R12: { excess_hs300: 4.64 } }),
    { label: "比沪深300多赚·上线快照近12个月", value: 4.64 },
  );
});
