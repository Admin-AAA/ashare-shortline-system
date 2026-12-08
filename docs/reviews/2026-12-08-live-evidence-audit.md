# 实盘证据可归因性与统计功效审计（2026-12-08）

## 结论先说

**4 个现役短线策略的实盘证据不足以判定正负——不是「有病」，是「没数据」。**

可归因的 live_forward 实盘记录总共 **37 笔 / 18 个信号日**。按信号日聚类的超额收益
−1.277%，95% CI [−3.63%, +0.97%]，**无法判定**。要判定 ±1.0%/笔需要 102 个信号日，
现有 18 个；按当前约 7 个信号日/月的速度，还要 14 个月。

上线判断应从「带病上线」改为「证据不足，无法判定」。

## 此前口径错在哪

「近 4 个月 87 笔、每笔 −1.47%、95% CI [−3.34%, −0.41%] 显著为负」这个说法混了 origin。

`recommendations` 近 4 个月（2026-09-01 起）192 条，按 run 的 `evaluation_scope` 拆：

| scope | 条数 | 说明 |
|---|---|---|
| `historical_replay` | 118 | 回放，不是实盘 |
| `live_forward` | 74 | 实盘 |

74 条 live_forward 里，4 个现役策略且能归因到单策略、已执行、基准可算的只有 37 笔。
`missed` 9 笔、非现役策略（`chen-xiaoqun-skill` 10 笔、`chao-gu-yang-jia-skill` 4 笔，已退役）、
多策略 run 16 笔、outcome 缺失 6 笔都不进统计。

**另外「连续 4 个月为负」是绝对收益，不是超额。** 治理标准（L-253、熔断）用的是超额收益，
基准为 EWALL.A 同持有期同成本。绝对收益为负在熊市里不构成策略失效证据；超额为负才是。
实测超额确实每月为负，但样本量不够判定。

## 熔断为什么没触发——它是对的，但没人能看出来

`negative_streak` 的六个不触发原因全部塌成 `[]`：

1. 不足 3 个已结束自然月
2. 含人工恢复前的月份
3. 某月没有可归因成交
4. 某月有未结算或基准缺日的笔
5. 某月超额不为负
6. 三个月不连续

CLI 只输出 `latest_three_negative: false`。运营看到 `false`，无法区分「超额为正所以不暂停」
和「没有实盘数据所以不暂停」——只有前者说明策略没问题。

实测（`scripts/live_strategy_circuit.py show --as-of 2026-12-08`）：

| 策略 | status | 有成交月 | 原因 |
|---|---|---|---|
| oversold-capital-reversal | insufficient_data | 2/3 | 2026-09 没有可归因的实盘成交 |
| rsi6-capitulation | insufficient_data | 1/3 | 2026-09、2026-10 没有可归因成交 |
| sector-relative-strength-leader | insufficient_data | 2/3 | 2026-09 没有可归因的实盘成交 |
| volume-platform-breakout | insufficient_data | **0/3** | 2026-09/10/11 全部没有可归因成交 |

熔断「未触发」是**正确行为**（只有 2 个月可归因数据，规则要 3 个月），但此前不可见。

## 实盘证据为什么这么少：2026-09 是多策略 run

live_forward run 按月：

| 月份 | run 数 | 单策略 | 多策略 |
|---|---|---|---|
| 2026-09 | 18 | 2 | **16** |
| 2026-10 | 59 | 55 | 4 |
| 2026-11 | 92 | **92** | 0 |
| 2026-12 | 24 | **24** | 0 |

`monthly_live_excess` 要求 `len(run_skill_ids(selected_skills_json)) == 1`，
多策略 run 的成交整批不进统计。2026-09 有 15 笔 / 3 个 run 因此流失
（`skill_breakdown_json` 恰有一个 strategy_id 的 11 笔、多策略共推 4 笔）。

2026-10 起出票链路已切成单策略 run，11 月起 100%。**归因缺口正在自愈，但没有任何机制防止它退回。**

## 改动

### `app/services/live_strategy_circuit.py`

新增 `streak_status(months, *, after="")` → `StreakStatus`，把六种不触发原因显式化。
判定条件与 `negative_streak` 逐条对齐，`status == STREAK_NEGATIVE` 当且仅当
`negative_streak` 返回非空（`test_streak_status_agrees_with_negative_streak` 守住这条，
覆盖 7 种月份组合 × 3 种 `after`）。

**`negative_streak` 与暂停逻辑一字未改**，只新增读数。

新增 `breakdown_strategy_ids(raw)`：解析 `Recommendation.skill_breakdown_json`
（该列存 JSON 字符串而非 list），解析失败一律当空——宁可报「无归因」也不猜。

新增 `attribution_gap(db, first, last)`：按月统计因多策略 run 进不了统计的 live_forward 成交，
拆成 `unambiguous` / `ambiguous` / `no_breakdown`。

`evaluate_circuit` 新增 `live_attribution_gap` 告警：窗口为上月月初到当日，
多策略 run 存在时发，带笔数与 run 数。实测 2026-11-01~2026-12-08 窗口为空（生产已干净），
2026-09 窗口能正确报出 15 笔 / 3 个 run。

### `scripts/live_strategy_circuit.py`

`show` 输出新增 `attribution_gap` 与每个策略的 `streak`（status + reason + 汇总），
保留原 `latest_three_negative` 布尔字段不动。

## 验收

### 实盘证据表（cutoff 2026-12-08）

| 策略 | 信号日 | 笔数 | 绝对净均 | 超额均 | 超额 95% CI | 判定 |
|---|---|---|---|---|---|---|
| oversold-capital-reversal | 13 | 19 | −2.857% | −1.261% | [−4.38%, +1.82%] | 无法判定 |
| rsi6-capitulation | 1 | 5 | −0.292% | −2.022% | CI 退化 | 无法判定 |
| sector-relative-strength-leader | 8 | 12 | +0.553% | +0.420% | [−3.09%, +3.15%] | 无法判定 |
| volume-platform-breakout | 1 | 1 | +2.300% | +8.050% | CI 退化 | 无法判定 |
| **四策略合并** | **18** | **37** | **−1.776%** | **−1.277%** | **[−3.63%, +0.97%]** | **无法判定** |

判定所需信号日（按观测到的聚类后日均 std 外推，双侧 95%）：

| 策略 | 判 ±1.0%/笔 | 判 ±0.5%/笔 | 现有 |
|---|---|---|---|
| oversold-capital-reversal | 139 | 555 | 13 |
| sector-relative-strength-leader | 94 | 374 | 8 |
| 四策略合并 | 102 | 409 | 18 |

逐月超额（可归因）：2026-10 合并 −1.41%，2026-11 合并 −2.51%。**每个有数据的月份超额都为负**，
这是需要持续盯的信号；但 18 个信号日无法把它和噪声区分开。

### 测试

- `tests/test_live_strategy_circuit.py` 由 4 项增至 8 项，新增 4 项：
  `streak_status` 与 `negative_streak` 等价性（7 组合 × 3 after）、
  三种 status 的区分、`breakdown_strategy_ids` 容错、`attribution_gap` 只计多策略 run。
- 全量回归：**4425 通过、14 跳过、0 失败**。
- `ruff check app` 与 `scripts/check_architecture.py` 全过。

## 未改动

- `negative_streak`、`record_pause`、`evaluate_circuit` 的暂停行为完全不变。
- 成本口径不动：仍 0.27% 往返，源 `DEFAULT_EXECUTION_POLICY`。
- 入场条件、选股池、排序键、分数线一律未动；未新增或恢复任何策略。
- 归因缺口只报数不改判定：把多策略共推的成交归给每个 constituent 策略会改变统计口径，
  属于需要单独决策的事。

## 复现

```bash
cd backend
PYTHONPATH=$PWD .venv/bin/python ../output/launch-readiness-20261205/live_evidence_audit.py --as-of 2026-12-08
PYTHONPATH=$PWD .venv/bin/python scripts/live_strategy_circuit.py show --as-of 2026-12-08
```

审计脚本支持 `--json` 输出机器可读结果。脚本在 `output/`（已 gitignore）。

## 附带发现（未修，超出本目标范围）

`ruff check scripts` 有 19 个 `F821 Undefined name SIM`，分布在
`scripts/research_*_exit.py`（提交 `10e9800d`）。抽查 `research_time_stop.py`：
`SIM: dict = {}` 在 `main()` 的 `for w` 循环内第 120 行定义，第 171 行使用，同一迭代内先定义后用，
ruff 报的是误报。这些文件不在 `app` 门禁范围内，也不在 pre-commit 的 ruff 扫描里。
