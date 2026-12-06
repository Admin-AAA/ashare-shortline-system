# 短线实盘连续负超额熔断

## 运行规则

`live_strategy_circuit.py` 按信号日归入最近六个已结束的自然月。统计正式结算，要求来源为 `live_forward`，证据标识可复现，且推荐在入场日开盘前生成。按策略、信号日和股票去重。排除 `missed`。收益沿用生产成交滑点和往返税费，超额基准沿用同一信号日和持有期的 `EWALL.A`。

每月记录出手笔数、独立信号日数、超额之和、平均超额，以及按信号日整日重采样的 95% CI。至少三个信号日才计算区间。最近三个自然月须连续为负才触发熔断。一个月无有效样本、尚有未决交易或缺可比基准时，不满足触发条件。

`0038_live_strategy_pauses` 增加暂停记录表，保存触发月、三个月的统计依据和生效日期。盘后正式出票和安全网共用同一检查，暂停的策略显示 `paused_live_circuit`。告警为 `[ALERT:live_consecutive_negative]`。健康报告单列暂停策略，出票成功率与完整策略日的验收继续使用原分母。

## 操作命令

在 `backend` 目录查看月度统计和暂停状态：

```sh
.venv/bin/python -m scripts.live_strategy_circuit show
```

人工复核后可恢复日频出票，并记录原因：

```sh
.venv/bin/python -m scripts.live_strategy_circuit resume <strategy_id> --reason '<复核原因>'
```

恢复后从操作时已结束的月份之后重新计算连续负超额。过去的暂停区间与统计依据仍可查。

## 现场核验

参考交易日为 2026-12-04。最近三个已结束自然月的平均超额如下，单位为百分点/笔。

| 策略 | 9 月 | 10 月 | 11 月 |
| --- | ---: | ---: | ---: |
| `oversold-capital-reversal` | 无有效样本 | −1.99，12 笔 | −0.11，6 笔 |
| `rsi6-capitulation` | 无有效样本 | 无有效样本 | −2.02，5 笔 |
| `sector-relative-strength-leader` | 无有效样本 | +3.77，4 笔 | −1.62，8 笔 |
| `volume-platform-breakout` | 无有效样本 | 无有效样本 | 无有效样本 |

当前四条策略均未触发，暂停表无活动记录。CLI 的完整月度与聚类区间见 `output/launch-readiness-20261205/live-circuit-live.json`。

MySQL 定向回归 88 项通过。全量回归 4,524 项通过、25 项跳过。测试覆盖连续三个月落库、两个月不触发、人工恢复、重复检查、断月及未结算、排除 `replay`、`late` 和 `missed`。晚间补跑只处理未暂停的策略。暂停策略仍计入出票成功率的分母。
