import assert from "node:assert/strict";
import test from "node:test";

import { LIVE_REPLAY_WINDOW_CAVEAT, liveClosedCoverageCopy, liveStrategyMixText } from "../src/utils/liveClosedCoverage.ts";

const plan = {
  strategy_id: "mid-repurchase-plan",
  strategy_name: "回购预案事件（金额≥市值0.5%，持20日）",
  hold_days: 20,
};
const under5 = {
  strategy_id: "mid-repurchase-underreact",
  strategy_name: "回购预案弱反应（金额≥市值0.5%，持5日）",
  hold_days: 5,
};
const under20 = {
  strategy_id: "mid-repurchase-plan-underreact",
  strategy_name: "回购预案弱反应（金额≥市值0.5%，持20日）",
  hold_days: 20,
};
const reduce = {
  strategy_id: "mid-reduce-dip",
  strategy_name: "大比例减持公告×公告前已跌（持20日）",
  hold_days: 20,
};

test("实盘已平仓覆盖写明信号日起止、未计入的持有中，以及占多数的策略", () => {
  const copy = liveClosedCoverageCopy({
    n: 35,
    basis: "signal_date",
    first_signal: "2026-10-16",
    last_signal: "2026-11-12",
    open_count: 8,
    strategies: [
      { ...plan, n: 28 },
      { ...under20, n: 5 },
      { ...reduce, n: 2 },
    ],
  });
  assert.equal(
    copy,
    "实盘已平仓 35 笔，信号日 2026-10-16 至 2026-11-12；实盘持有中 8 笔，未计入已平仓。策略构成：几乎都是回购预案事件（28/35）。",
  );
  assert.match(LIVE_REPLAY_WINDOW_CAVEAT, /不能直接对比/);
  assert.match(LIVE_REPLAY_WINDOW_CAVEAT, /信号日范围不必相同/);
});

test("没有一家占八成时列出笔数最多的策略，同名按持有期区分", () => {
  const mix = liveStrategyMixText(
    [
      { ...under5, n: 10 },
      { ...under20, n: 8 },
      { ...plan, n: 7 },
      { ...reduce, n: 6 },
    ],
    31,
  );
  assert.equal(mix, "回购预案弱反应·持5日 10、回购预案弱反应·持20日 8、回购预案事件 7、其余 6");
});

test("全部来自一个策略时写全部是，持有中为 0 也要写明未计入", () => {
  const copy = liveClosedCoverageCopy({
    n: 4,
    first_signal: "2026-11-03",
    last_signal: "2026-11-03",
    open_count: 0,
    strategies: [{ ...plan, n: 4 }],
  });
  assert.equal(copy, "实盘已平仓 4 笔，信号日 2026-11-03；实盘持有中 0 笔，未计入已平仓。策略构成：全部是回购预案事件。");
});

test("没有已平仓实盘时不生成说明", () => {
  assert.equal(liveClosedCoverageCopy({ n: 0, first_signal: null, last_signal: null, open_count: 3, strategies: [] }), "");
  assert.equal(liveClosedCoverageCopy(null), "");
});
