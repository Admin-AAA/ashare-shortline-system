# R12 滚动指标补「截止日盯市」口径（2026-12-08）

## 问题

`rolling_r12.midlong_window_stats` 的 `verdict` 只判「卖出日 ≤ cutoff」的已平仓笔。
截止日仍持仓的笔被排除在正负判定之外，只计入 `open`。

这是删失偏差：下跌期里拖到截止日还没卖出的往往正是亏损票，排除它们会让每笔收益系统性偏高。
代码注释里已经识别了这些笔（`sold_after_cutoff`），但明确写了「只展示、不判正负」。

已有证据（`app/api/midterm.py` 的 `MID_REJECTED`）：`§1069 营收与扣非净利连续4期双增长`——
只算截止日前卖出的 182 笔是 **+3.97%/笔**，把截止日后才卖出的 64 笔（平均 −21.6%）算进去变成 **−2.20%/笔**。
该策略最终因近 12 个月转负下线。

L-253 的上线/去留门槛第 3 条「近 12 个月出手超额 ≥0」用的正是这个 R12 口径。

## 改动

### `app/services/midterm_service.py`：新增 `mark_to_cutoff(db, code, signal_date, cutoff)`

按 cutoff 当日收盘盯市，扣 `MIDTERM_ROUND_TRIP_COST`（与已平仓同一成本，当前 0.27%）。

复权链与 `_realize_rows` 同源：同样跳过入场日自身的 `pct_chg`、同样用 `open/close` 比折算入场价。
未入场（cutoff 前无日K）返回 `pending`、开盘涨停买不进返回 `skipped`，都不给收益——与已平仓口径一致，不摊 0%。

刻意不用 `_realize_rows` 的 `holding` 分支：那里的 `mark_date` 是库内最新一根日K，
会晚于 cutoff，等于把截止日之后的价格信息带进「近 12 个月」窗口。
SQL 条件带 `trade_date <= cutoff` 截断。

### `app/services/rolling_r12.py`

`midlong_window_stats` 新增三个字段，原 `n` / `avg` / `verdict` / `open` / `sold_after_cutoff` 语义完全不变：

| 字段 | 含义 |
|---|---|
| `mtm` | 截止日仍持仓的笔按 cutoff 盯市：`{n, unpriced, avg, win_rate}` |
| `with_held` | 已平仓 + 盯市的合并口径，含自己的 `verdict` |
| `verdict_divergent` | 两个口径一个正一个负时为 true |

盯市覆盖两类笔：`status=holding/pending`，以及 `status=closed` 但 `exit_date > cutoff`
（`_load_batch` 按库内最新日K结算，重算时已过 cutoff 好几天，这类笔在 cutoff 时点同样未平仓）。

盯市查询抛异常只把该笔记为 `unpriced`，不影响已平仓口径。

新增告警 `rolling_r12_censoring_divergent`：`verdict_divergent=true` 时发，
消息里带已平仓与含持仓两个口径的笔数和每笔。

`_card_row`（策略卡投影）与 `method_text`（口径说明）同步补上新字段。

## 验收

### 算法正确性：5 笔逐一手工核对

| 代码 | 入场 | 盯市日 | 原始涨幅 | 扣 0.27% | `mark_to_cutoff` |
|---|---|---|---|---|---|
| 688195 | 2026-11-20 @85.00 | 2026-12-01 @126.06 | +48.31% | +48.04% | **48.04%** |
| 002197 | 2026-11-20 @5.54 | 2026-12-01 @9.39 | +69.49% | +69.22% | **69.22%** |
| 300322 | 2026-11-18 @14.00 | 2026-12-01 @13.75 | −1.79% | −2.06% | **−2.06%** |
| 603978 | 2026-11-27 @16.12 | 2026-12-01 @18.45 | +14.45% | +14.18% | **14.18%** |
| 300098 | 2026-11-23 @3.41 | 2026-12-01 @3.85 | +12.90% | +12.63% | **12.63%** |

截断生效的旁证：`_load_batch` 给出的 `原ret` 按库内最新日K（2026-12-07）计算，
300322 是 −8.00%，而截止日 2026-12-01 时点只有 −2.06%。

### 真实数据重算（cutoff 2026-12-01，staging `rolling_r12/2026-12/picks` 868 个批次）

盯市覆盖 **163 笔已定价、9 笔未定价**（未入场或开盘涨停买不进）。

**结论分歧策略：无。** 含持仓口径下 18 个中长线策略的 verdict 全部不变。

持仓较多的策略（已平仓 → 含持仓）：

| 策略 | 已平仓 | 每笔 | 持仓 | 盯市 n | 盯市每笔 | 含持仓 n | 含持仓每笔 |
|---|---|---|---|---|---|---|---|
| mid-repurchase-plan | 229 | +3.72% | 77 | 72 | +2.61% | 301 | +3.45% |
| mid-repurchase-plan-underreact | 79 | +4.82% | 30 | 26 | +2.25% | 105 | +4.18% |
| mid-repurchase-incentive-dip | 130 | +2.17% | 27 | 27 | +15.37% | 157 | +4.44% |
| long-dividend-lowvol | 32 | +1.06% | 16 | 16 | +3.19% | 48 | +1.77% |
| mid-unlock-dip | 66 | +2.22% | 12 | 12 | +2.47% | 78 | +2.26% |
| mid-incentive-option | 120 | +3.88% | 5 | 5 | +28.40% | 125 | +4.86% |
| mid-dividend-increase | 234 | +3.79% | 4 | 4 | −5.34% | 238 | +3.63% |

**结论：在 2026-12-01 这个截止日，删失偏差不改变任何 verdict——截止日仍持仓的笔平均是赚钱的。**
R12 现有判定在这个截面是稳健的。偏差在原理上成立（§1069 已实测到 +3.97% → −2.20%），
但它只在持仓集中亏损时咬人；本次改动把 163 笔从「被静默丢弃」变成「有读数」，
下次回撤时 `verdict_divergent` 会自动告警。

### 测试

- 新增 `tests/test_rolling_r12_mark_to_cutoff.py` 9 项：盯市算法、cutoff 截断、未入场/开盘涨停不摊 0%、
  分歧标记触发与不触发、截止日后卖出的笔也盯市、盯市失败不破坏已平仓口径。
- 全量回归：**4418 通过、14 跳过、0 失败**。
- `ruff check --config ruff.toml app`：All checks passed。
- `scripts/check_architecture.py`：五项全过。

## 未改动

- 原 `verdict` 语义不变（仍只判已平仓），避免波及 L-253 现有判定与其他消费方
  （`app/api/strategies.py`、`app/services/honest_alerts.py`、`app/services/goal_metrics.py`）。
- 成本口径不动：仍从 `DEFAULT_EXECUTION_POLICY` 投影的 0.27%。
- 入场条件、选股池、排序键、分数线一律未动。
- 未新增或恢复任何策略。

## 复现

```bash
cd backend
PYTHONPATH=$PWD .venv/bin/python ../output/launch-readiness-20261205/verify_r12_mtm.py
```

明细写入 `backend/output/r12_mtm_verification.json`（output/ 已 gitignore）。
