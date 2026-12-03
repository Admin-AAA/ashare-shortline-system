import assert from "node:assert/strict";
import test from "node:test";

import { formatExcursionPct, reviewExcursion, reviewPathStatus } from "../src/utils/reviewExcursion.ts";

test("已卖出展示后端给出的最高浮盈和最高浮亏", () => {
  assert.equal(reviewPathStatus({ entryTriggered: true, outcomeLabel: "success", exitDate: "2026-11-20" }), "closed");
  const shown = reviewExcursion("closed", 8.2, -5.1);
  assert.deepEqual(shown, { favorable: 8.2, adverse: -5.1 });
  assert.equal(formatExcursionPct(shown.favorable), "+8.20%");
  assert.equal(formatExcursionPct(shown.adverse), "-5.10%");
});

test("持有中展示到最新行情的路径极值，不另造数字", () => {
  assert.equal(reviewPathStatus({ entryTriggered: true, outcomeLabel: "provisional" }), "holding");
  assert.equal(reviewPathStatus({ tradeStatus: "holding" }), "holding");
  const shown = reviewExcursion("holding", 3.25, -1.5);
  assert.equal(formatExcursionPct(shown.favorable), "+3.25%");
  assert.equal(formatExcursionPct(shown.adverse), "-1.50%");
});

test("待买入、取消、没买进不显示，即使附带了静态窗口数字", () => {
  for (const tradeStatus of ["pending", "skipped", "cancel", "expired", "untriggered", "wait", "bought"]) {
    assert.equal(reviewPathStatus({ tradeStatus, entryTriggered: false }), "none", tradeStatus);
  }
  assert.equal(reviewPathStatus({ entryTriggered: false, outcomeLabel: "missed" }), "none");
  assert.equal(reviewPathStatus({ entryTriggered: true, outcomeLabel: "missed", exitDate: "2026-11-20" }), "none");
  const hidden = reviewExcursion("none", 12.5, -8);
  assert.deepEqual(hidden, { favorable: null, adverse: null });
  assert.equal(formatExcursionPct(hidden.favorable), null);
});

test("缺最高价或最低价时该侧留空，不用另一侧或 0 填上", () => {
  assert.deepEqual(reviewExcursion("closed", null, -4.2), { favorable: null, adverse: -4.2 });
  assert.deepEqual(reviewExcursion("holding", undefined, undefined), { favorable: null, adverse: null });
  assert.deepEqual(reviewExcursion("closed", Number.NaN, 0), { favorable: null, adverse: 0 });
  assert.equal(formatExcursionPct(0), "0.00%");
});
