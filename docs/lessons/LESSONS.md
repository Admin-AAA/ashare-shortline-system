# 项目教训注册表

本文件是项目中可跨轮复用、会改变后续决策的教训唯一事实源。单次运行状态、临时样本数字和普通实验结果写入结构化运行记录，不写入本文件。

可靠性不是由 `active`/`encoded` 状态自动保证；当前代码、测试、数据库与历史证据的批量核验见 [`VALIDATION.md`](./VALIDATION.md)。

## 状态含义

- `active`：仍需在研究或实现时显式约束。
- `encoded`：已有代码、测试、护栏或操作手册承载；本条保留上位原则。
- `superseded`：已被更准确的教训替代，保留用于历史追溯。
- `retired`：所依赖的机制、目标或数据前提已经下线（如 self-improve 循环、预设管理层、20cm-only、小石），规则不再约束当前工作，保留用于历史追溯。

## 迁移说明

本文件由项目外的历史 self-improve 教训快照迁入。历史快照有重复的 `L-045`～`L-050` 编号；迁移时按出现顺序重新分配为唯一的 `L-001`～`L-057`，每条保留“原始编号”字段。后续只能使用本文件的 canonical 编号，新条目追加到文件末尾。

2026-08-15 可靠性核验后，L-020、L-026、L-027、L-029、L-031、L-034、L-035、L-036、L-055、L-056 因证据不合格、无法同口径复现或被当前数据反驳而从注册表删除。上述编号永久退役，不得复用；删除原因见 [`VALIDATION.md`](./VALIDATION.md)，原文仅通过 Git 历史追溯。

2026-11-26 复核后，L-131 标为 `retired`，L-060 标为 `superseded`，L-163 改为 `encoded`；依据见 [`VALIDATION.md`](./VALIDATION.md) 的 2026-11-26 节。

2026-11-27 复核后，L-006、L-008、L-017、L-019、L-022、L-028、L-032、L-037、L-038、L-040～L-043、L-050、L-060、L-097～L-100、L-102、L-103、L-110、L-114、L-120、L-122、L-130～L-132、L-134、L-155、L-170、L-189～L-191 共 34 条从注册表删除：它们约束的机制已经下线、前提被数据推翻、只是一次性观察，或规则已被后续条目完整替代。上述编号永久退役，不得复用；删除原因见 [`VALIDATION.md`](./VALIDATION.md) 的 2026-11-27 节，原文仅通过 Git 历史追溯。其他条目里指向这些编号的「相关」引用不再更新。

## L-001 回测与 LIVE 口径污染

- 原始编号：L-001

- 状态：active
- 适用：所有业绩报告和晋级判定
- 证据：历史上曾将 backtest `n=39` 的结果写成 LIVE formal `n=328`。
- 永久规则：每组指标必须携带 `source`、`as_of`、代码版本、样本范围和成本模型；不同 source 禁止计算差值。
- 吸收位置：主提示词“选择证据路径”“验证与决策”。

## L-002 因果口径变化会使旧 champion 失效

- 原始编号：L-002

- 状态：active
- 适用：成交时序、复权、费用、去重、统计范围和未来函数修复
- 证据：历史成交与 outcome 真实性修复后，旧固定胜率和盈亏比仍被用于比较，形成污染基线。
- 永久规则：因果或统计口径变化后，先同代码重放未修改 production，再比较 challenger；重放前不得报告差值。
- 吸收位置：主提示词“真实性硬门禁”。

## L-003 指数强势不等于短线赚钱效应强

- 原始编号：L-003

- 状态：active
- 适用：regime 构造及分 regime 回测
- 证据：存在沪深 300 趋势强、但题材 breadth 弱且短线胜率低于 35% 的窗口；单日 breadth 脉冲也会误导。
- 永久规则：regime 必须由指数趋势与个股 breadth 的版本化公共实现共同决定；中性和未知状态单列。
- 禁止做法：复用已知有单维度缺陷的历史快照标签，或在单轮提示词中临时发明阈值。
- 吸收位置：主提示词“选择证据路径”。

## L-004 单日簇和稀疏特征会制造虚假因子

- 原始编号：L-004

- 状态：encoded
- 适用：因子相关性、亏损簇和参数诊断
- 证据：小样本 point-biserial、单日 regime 冲击及分母接近零曾被误判为 alpha 或 alpha 衰减。
- 永久规则：照常报告跨交易日稳定性、特征覆盖率、基础相关绝对值和 regime 聚集；这些数字不得形成额外发布门槛。发布统一服从 L-010 的整体改善与串行 champion 规则。
- 自动护栏：`scripts/feature_signal_guard.py`、alpha decay 诊断及相关测试。
- 吸收位置：主提示词“选择唯一动作”。

## L-005 回测数据深度和幸存者偏差必须显式披露

- 原始编号：L-005

- 状态：active
- 适用：历史回测晋级
- 证据：早期 `daily_kbars` 仅覆盖少量股票，且当前 universe 缺少部分历史退市或无数据标的。
- 永久规则：报告历史应有 universe 的缺口比例；该数字不得形成风险提示或生产发布门槛。
- 吸收位置：主提示词“选择证据路径”。

## L-007 调度诊断必须先校验时间窗和时区

- 原始编号：L-007

- 状态：active
- 适用：scheduler、数据新鲜度和 outcome 结算诊断
- 证据：北京时间凌晨把尚未到触发点的 cron 误判为失活；数据库 UTC 时间也曾被当成本地时间读取。
- 永久规则：诊断前同时记录当前本地时间、调度时区、计划触发时间、数据库存储时区和下一有效数据事件。
- 吸收位置：主提示词“PRECHECK”的 `blocked_until/next_event`。

## L-009 验证窗口记录不构成发布门槛

- 原始编号：L-009

- 状态：active
- 适用：所有 challenger 研究
- 证据：同一批 outcome 上连续更换阈值会把 holdout 变成训练集，并产生选择性汇报。
- 永久规则：主要变体和用过的窗口全部登记，避免重复做完全相同的实验；holdout 数量、窗口数量、单日聚集、样本量和显著性不构成额外门槛，发布统一服从 L-010 的整体改善规则。
- 吸收位置：主提示词“统计协议”“验证与决策”。

## L-010 整体优于 production 的候选允许直接发布

- 原始编号：L-010

- 状态：active
- 适用：回测或 LIVE 验证通过后的发布
- 旧规则：回测或 LIVE 配对验证只能晋级 shadow，满足额外样本门槛后才能 production。
- 用户决策（2026-07-30）：取消 shadow、OBSERVE、`n>=100`、多窗口、CI 显著性和覆盖率等发布门槛；样本量、CI、覆盖率和窗口数只报告数字，不得附加劝退或风险提示。
- 用户决策（2026-07-31）：生产发布条件从"两个收益指标都必须改善 + 三项辅助全不退化"放宽为**允许收益↔胜率/PF 权衡**——主收益至少一项改善；某收益指标小幅下降（≤ 1pp）仅在净胜率提升 ≥ 3pp 或 PF 提升 ≥ 0.1 时允许；辅助三项至少一项改善且至多一项退化。逻辑见 `challenger_decision.evaluate_challenger()`（唯一判定器）。
- 整体改善定义：见 `challenger_decision.py`——至少一个收益指标改善；收益下降被显著胜率/PF 提升补偿且 ≤ 1pp；辅助至多一项退化。仅允许 `0.01` 的数值精度容差。
- 串行规则：每发布一个候选立即生成新 champion；其他相对旧 champion 的候选必须重新验证，禁止直接叠加。
- 永久保留：真实性硬门禁、可复现差分、回归测试、回滚点和发布后 LIVE 监控。
- 吸收位置：主提示词“生产发布条件” + `challenger_decision.py`（唯一判定器）。

## L-011 板块拆分 divergence ≠ 板块级 exit 缺陷

- 原始编号：L-011

- 状态：active
- 适用：看到 20cm vs 10cm（或任二元切分）D 项收益大幅分化时
- 证据：2026-07-30 official forward clean≥72（n=69）显示 10cm avg -2.85%/netPL 0.21 vs 20cm +1.98%/netPL 2.13。但反事实证伪两条 exit 侧解释：①只放宽 10cm 固定止损（-5.5%→-7~-12%）胜率升（31.6%→47.4%）但 avg 仍深负（最好 -2.05%、netPL≤0.36），因为止损簇亏损大头是隔夜跳空穿透（open<任意止损价，gap 成交），止损距离几乎无助；唯一 CI 显著的 -12% 档 max_loss -12.19% 突破 champion 风险边界且贴 -15% GAP_CAP。②regime 分解显示该 divergence 是 regime 成分效应：弱势 10cm -2.55% vs 20cm +3.67%（同一 regime 两板反向），结构性强势两板同亏（-4.51%/-5.75%，毒区）。
- 永久规则：看到板块/二元收益分化，先做 regime 分解 + 出场结构分解，确认是「同 regime 下的执行差异」再谈板块级 exit 改动；跳空主导的损失不能用止损距离修复。10cm 弱势的亏损是 regime-entry 问题（追高/regime 闸门已 archived），不是 exit 问题。
- 禁止做法：对 10cm 单独加风险闸门/降权/改止损宽度（反事实已证伪）；对 20cm 加闸门（self_check 护栏）。
- 复现脚本：`backend/scripts/si_board_stop_counterfactual.py`（official forward scope + 因果引擎重放 + 按 trade_date 的 paired cluster bootstrap）。
- 吸收位置：主提示词“选择唯一动作”。

## L-012 D 项 champion 查询必须套用 official sample scope

- 原始编号：L-012

- 状态：active
- 适用：任何生成/引用 D 项 champion 基线（clean≥72 等）的查询或报告
- 证据：2026-07-30 发现 `scripts/self_check.py` 的 `_print_low_score_line_pollution` 查询只过滤 `run_mode='formal'` + `outcome_label`，漏掉 `OFFICIAL_SAMPLE_SQL` 全套口径（live_forward/completed/data_as_of<=td/source_snapshot_id/生成日==交易日），把 `historical_replay` 等非前瞻 formal outcome 计入 clean≥72 总体，使 champion 净胜率由真值 ~48.6% 虚高到 58.6%（193 笔非前瞻被排除后回到 48.6%）。整轮 Δ 比较此前建立在错误基线上。
- 永久规则：D 项 champion / clean 口径查询必须与 `_fetch_dedup_live_formal` 同口径——内联 `OFFICIAL_SAMPLE_SQL`，不得只按 `run_mode='formal'` 过滤；`historical_replay` scope 的 formal outcome 一律不计入 live-forward 基线。任何"champion 待重放"提示解除前，先确认查询已套 scope 且存储 outcome 与当前代码重放零翻转。
- 修复/护栏：`LIVE_FORMAL_CLEAN_POLLUTION_SQL`（f-string 内联 OFFICIAL_SAMPLE_SQL）+ `backend/tests/test_self_check_scope_guard_champion.py`（断言查询含全套口径子句，防回归）。
- 真实基线（修正后，北极星目标 WR62%/PF2.0）：clean≥72 scoped 净WR48.6%/PF1.04；rec_id 口径 WR49.2%/PF0.90；均低于目标。
- 吸收位置：主提示词“真实性硬门禁”“验证与决策”。

## L-013 regime 归因只能读取决策时持久化标签

- 原始编号：L-013

- 状态：active
- 适用：任何依赖 regime 的复盘、硬否决重验、regime χ² 分桶、最差桶归因
- 证据：2026-07-30 发现 aggregator 硬门槛惩罚（结构性强势 +4 / 强势 +8）基于决策时 `_snapshot_regime`，但 `score_line_meta` 此前从不持久化该标签，也不持久化 `regime_strong_penalty`。下游若读 `feature_snapshot_json.market_regime`，拿到的是 `feature_builder` 按 trade_date **事后重算**的回溯标签——与决策时实际施加的门槛不一致。14:25 实例据此误判 3 笔为"realness bug"，实则为标签回溯；13:18 的 climax/osc 硬否决子集切分、self_check regime χ²/最差桶均被污染。
- 永久规则：优先读取 `score_line_meta.decision_regime`（=决策时实际使用的 `_snapshot_regime`）。旧记录可回退到每笔推荐的 `market_context_json`：持久化代码明确保存 `card["market_snapshot"]`，而 `card` 与 `apply_pool_rules` 收到同一个 snapshot。禁止读取 `feature_snapshot_json.market_regime`，因为 feature 重建可能事后改变它；也禁止按 trade_date 重新计算标签冒充决策时值。`regime_strong_penalty` 仍从 `score_line_meta` 读取。
- 修复/护栏：`aggregator.apply_pool_rules` 现持久化 `decision_regime` + `regime_strong_penalty` 进 `score_line_meta`；`backend/tests/test_aggregator_decision_regime.py`（4 例锁定持久化/自洽/不回溯）。
- 状态补充（2026-07-30）：新记录由 `score_line_meta.decision_regime` 直接锁定；历史记录虽缺该字段，但逐笔 `market_context_json` 可作为同一决策时 snapshot 的兼容证据，无需危险回填。
- 吸收位置：主提示词“选择证据路径”“验证与决策”。

## L-014 资金流因果回测必须用 strictly-prior-day 快照

- 原始编号：L-014

- 状态：active
- 适用：任何用 `capital_flow` 表做 champion/challenger 配对回测、因子研究或 entry 过滤
- 证据：2026-07-30 诚实配对测试发现，系统自带 `capital_flow_factor_evidence.DEDUP_LIVE_FORMAL_CAPITAL_FLOW_SQL` 用 `cf.trade_date = r.trade_date`（T-day 快照）做 join。但 production formal run 有盘前 cron（08:30 `formal_run_safety_net`）也会生成 trade_date=T 的推荐，盘前决策时 T-day 资金流尚未发布 → 该 join 对盘前 run **含未来函数**。同一数据集上，T-day 快照口径给出反向（mean_diff −2.48%, CI 跨 0）结果，而 strictly-prior-day（trade_date 严格早于信号日 T 的最大可得日）快照口径方向与探索窗口一致且零未来函数。
- 永久规则：资金流因子因果回测一律取 **strictly-prior-day** 资金流快照（推荐信号日 T 之前最近已发布交易日），不得用 T-day 快照做主判定；T-day 快照仅作敏感性对照并明确标注未来函数风险。所有资金流 entry 过滤只用决策时可得的前置快照。
- 复现状态：一次性实验脚本已随基础设施切换归档；结构化运行记录保留 prior-day 主判定与 T-day 敏感性对照。
- 实证（2026-07-30 si20260730-1957，clean>=72 官方重放 n=78）：honest strictly-prior-day 口径下 capital_flow 逆向硬否决**不复制**——被否决子集 n=45 WR46.7%/PF0.66≈champion(WR46.2%/PF0.78)，非毒桶；challenger(剔该子集) n=33 WR45.5%(**反降**)/avg_net-0.103%/PF0.96/max_loss-7.41%，胜率不升、覆盖-57.7%(78→33)；paired CI[-2.769,1.468] lo 远<0。self_check 探索窗口「3日累计净流入 流入>0 WR44.3% vs ≤0 WR59.4% (Δ−15.1pp)」系 **T-day 快照(含未来函数)伪影**——T-day 敏感性对照 mean_diff=−1.788(负)、crosses 0。结论：clean>=72 总体中 prior-day 资金流逆向信号无干净 edge，该方向归档，勿据此加 entry 规则。
- 吸收位置：主提示词“真实性硬门禁”“选择证据路径”。

## L-015 主动弃权型组合级测量（仅旧三级门槛已废止）

- 原始编号：L-015

- 状态：active
- 适用：主动减少覆盖率的 challenger 组合级测量
- 来源：用户 2026-07-30 19:xx 反馈——原提示词把 shadow 与 production 门槛混得太近，导致大量"证据不足无法晋级"实为有价值但未确认的候选被与普通 OBSERVE 一起搁置。
- 旧三级门槛已由用户废止：不再使用 research/shadow/production 三层样本门槛，也不再以 n、窗口或 CI 阻止发布。
- **主动弃权型策略必须组合级测量**：challenger 不交易某子池时，按交易日构造组合收益，把 abstain 当现金（当日收益=0），同时报告资金利用率、月均交易数、组合最大回撤、机会成本。不得只比较保留下来的交易。
- **覆盖损失不自动判坏**：关键看释放资金如何处理——闲置现金则比组合年化收益与资金利用率；可投入低相关策略则可能提高组合效率；若要求每日最低候选数则设最低推荐数。本例 20cm-only 覆盖−57.7% 实为机制（避开 10cm-only 弃权日中 champion 净亏 −12.75pp），是收益来源而非成本。
- **机会成本符号**：champion 在 challenger 弃权日的净收益为负=空仓避损（净收益）；为正=真正放弃的收益。勿把 abstain 日的"未交易"一律当机会成本。
- 与 L-010 关系：只保留本条的组合级测量方法；最终发布完全服从 L-010 的整体改善与串行 champion 规则。
- 复现脚本：`backend/scripts/si_sequential_champion_replay.py`（exit-date 对齐组合曲线 + abstain=现金 + 统一整体改善判定）。
- 吸收位置：主提示词“生产发布条件”“串行 champion 规则”。

## L-016 trailing 候选必须相对当前入场 champion 串行重放

- 原始编号：L-016

- 状态：active
- 适用：任何退出、止损、止盈或 trailing 候选
- 证据：trailing 0.90 曾在全板旧 champion 上通过并被另一分支记为 production；但本地 `main` 已先发布 20cm-only，而退出候选仍把 10cm 历史交易算入。2026-07-30 按真实发布顺序重放 20cm population 后，0.50→0.90 的平均净收益 1.5130%→1.4458%、PF 1.7584→1.7246%，均退化；累计净收益 -2.4014%→-1.4112% 改善，胜率和 MDD 持平，故不满足 L-010，判定 FALSIFIED。
- 永久规则：退出候选先套用当前 production 的全部入场、过滤和仓位规则，再在同一最终 population 上比较；旧 champion 的实验结果不得跨生产版本复用。
- 复现脚本：`backend/scripts/si_sequential_champion_replay.py`。

## L-018 formal 重放不能代替策略信号回测

- 原始编号：L-018

- 状态：active
- 适用：所有参数优化、新策略研究、champion/challenger 对比
- 证据：self-improve 第 31–52 轮所有网格搜索都在 live_forward formal 重放（路径 B）上进行，窗口仅 15 个交易日/78 笔交易/2026-06-03~2026-07-29。参数网格（止损/止盈/trailing/horizon/策略过滤）在这么小的单窗口上被扫到局部最优，然后所有后续轮次宣告 `ALL-GRIDS-EXHAUSTED`。本地 daily_kbars 实际覆盖 2021-05-26~2026-07-30 共 1257 个交易日 5603 只股票，但从未被用于策略信号回测。
- 永久规则：参数优化和新策略研究的缺省证据路径必须是**策略信号回测**（路径 A）——在全历史上重建每个交易日候选集，用生产级逻辑模拟完整 pipeline。路径 B（formal 重放）仅用于 outcome 一致性检查和 LIVE 同场配对验证。禁止在路径 B 的单窗口小样本上扫参数网格然后宣告穷举。
- 证据口径：local daily_kbars 1257 个交易日覆盖 2021-2026 五种不同 regime 阶段，足以提供独立窗口验证。
- 吸收位置：主提示词“选择证据路径”。

## L-021 单指标大幅改善≠可发布：辅助双退化门禁实例

- 原始编号：L-021

- 状态：active
- 适用：任何候选发布判定，尤其网格扫描中「累计收益变化显著」的候选
- 证据：2026-08-15 当前 Path-A 重放中，2025-H1 单笔均值 +0.1247%、PF 1.0609，但累计收益 -40.88%、MDD -51.60%；2026-H1 单笔均值 +0.0047%、PF 1.0021，但累计收益 -61.58%、MDD -63.11%。单笔质量、链式累计收益和组合回撤可以方向相反，不能用一个指标代替整体判定。
- 永久规则：判定发布时把累计净收益看作「分布形状的副产品」而非独立信号。avg_net（单笔均值）才反映每笔质量；累计收益改善而 avg_net 持平/微变 + 辅助退化时，优先怀疑收益时间分布改变而非质量提升。真正可发布的候选应在 avg_net 和累计收益上同时体现改善，且辅助退化 ≤ 1 项。
- 吸收位置：主提示词「生产发布条件」。

## L-023 path A 无法用 sr.score 复现生产仓位语义（三重脱节）

- 原始编号：L-023

- 状态：active
- 适用：任何在 path A 上建模 position_sizing / score_bucket 的尝试
- 证据：给 path A 加 `score_bucket_85_halve`（`sr.score>=85 → 0.5`）后，96% 交易被减半（1385/1441），而生产 `_resolve_position_size` 用 `final_score`（聚合加权分）>=85 仅占 17.5%（46/263）。三重脱节：
  1. **score 量纲**：path A `sr.score` 是策略原始分（mean 90），生产 final_score 是多组件聚合分（mean 79.4）。生产 `chao-gu-yang-jia` skill score=72 → final_score=72；`trend-pullback-continuation` skill 85 → final 76.24。聚合后系统性打折。
  2. **cap 缺失**：生产 800 笔已触发交易 61%（488）仓位由 `market_discipline.max_position_pct` 决定（15/20/30/35/50/55%），path A 引擎无 cap 概念。cap 逐日变化（同一天 15%+20% 混合）。
  3. **champion 声明脱节**：3c129ba 标榜 `score_bucket_85_halve`，但 LIVE 中 final_score>=85 仅 44/801，score-bucket 分支几乎不触发，真实仓位策略=等权×cap。
- 永久规则：**在 path A 上建模生产仓位前必须先校准 score 量纲或加 cap 建模**。`_resolve_position_size` 的唯一真相源是 `Recommendation.final_score`（聚合加权分），不是策略原始分。要用 path A 验证仓位，需：给 path A 加 `max_position_pct` cap（逐日 market_discipline），或先建立 sr.score→final_score 的映射（可参考生产 skill_breakdown_json 的聚合权重）。
- 回滚记录：错误的 score_bucket 建模（用 sr.score 触发）已从 path A 回退，path A 恢复等权口径（与生产「等权×cap」最接近的可复现近似）。
- 吸收位置：主提示词「真实性硬门禁」+ OPERATIONS.md 路径 A 说明。

## L-024 闸门放行但发布会触发大面积数据重算时，判定 FINDING 而非机械 PRODUCTION

- 原始编号：L-024

- 状态：active
- 适用：候选通过 evaluate_challenger 但生产改动面波及历史数据一致性
- 证据：horizon=7 在 path A 全历史（n=3611）通过 evaluate_challenger（avg +0.025pp、cum +9.05pp、WR +0.78pp、PF +0.012，仅 MDD -3.77pp 退化），但：(1) 所有 paired bootstrap CI 下界为负（全窗口 [-0.006,+0.040]），avg 改善微小且不排除 0；(2) 三窗口 avg 改善仅 +0.030/+0.050/+0.002pp，cum +9pp 由 2025_H2 单窗口 +24.88pp 极端值驱动（L-021 模式）；(3) MDD 在弱势窗口（2026_H1，当前环境）退化 -2.78pp；(4) **生产 horizon_days 默认 5 散落 7+ 处**（outcome_service/scheduler_service/workbench_service/runs/outcomes/stock_matrix/tables），改 5→7 会触发 `recompute_stale_outcomes`（用 horizon 参数）重算全部历史 outcome，污染已结算数据。
- 永久规则：`evaluate_challenger` 是唯一发布闸门，但它回答「候选是否优于当前生产」，不回答「发布成本是否可接受」。当候选改善微弱（avg 改善 < MDD 退化幅度）、CI 下界为负、且发布需改 7+ 处生产默认值触发历史数据重算时，判定 FINDING 记录结果而非机械发布。第一性原理：发布 h7 的真实风险（历史 outcome 污染 + 弱势窗口 MDD 恶化）大于其微弱收益。
- 与 L-021 交叉：cum 大幅改善 + avg 微改善 + 单窗口极端值 = 分布形状改变，不是可执行质量提升。
- 吸收位置：主提示词「生产发布条件」+「串行 champion 规则」。

## L-025 网格脚本 champion 口径必须用生产 _resolve_position_size，非 DB position_size

- 原始编号：L-025

- 状态：encoded（已修 + 合并 main）
- 适用：任何比较仓位策略的脚本/网格
- 证据：si_position_sizing_grid.py 原用 DB `position_size`（历史 cap-based 结算值）当 champion，误判 `score_bucket_3tier` 为 PRODUCTION（五项全改善）。实际上生产 champion 3c129ba 是 `score_bucket_85_halve`（`_resolve_position_size` 用 final_score>=85→0.5），DB 里 score>=85 的 18 笔中仅 1 笔是 0.5（其余 15 笔 0.2 是 cap 旧值）。用生产语义重放 70 笔 avg=1.406%/PF=1.895/MDD=-10.03%，与 champion 状态 metrics 完全一致。修正 champion 后全部 5 个 challenger（uniform/score_linear x2/score_bucket_3tier/score_bucket_90_quarter）相对正确 champion 全 FALSIFIED。
- 永久规则：**比较仓位策略时，champion 必须用生产 `_resolve_position_size` 的当前语义（final_score>=85→0.5）重放，不能读 DB 的 position_size**——DB 存的是历史结算时的旧逻辑值，不代表当前生产。配套 MDD 用 exit_date 聚合的真实组合资金曲线，不用 min(weighted_rets)（单笔最小，会误判回撤方向）。
- 与 L-023 交叉：L-023 说 path A 无法复现生产仓位语义（sr.score≠final_score）；本课是说**路径 B（formal 重放）里必须用生产语义重放 position_size**，DB 旧值不可信。
- 吸收位置：主提示词「真实性硬门禁」+ OPERATIONS.md 路径 B 说明。

## L-030 peak_callback trailing 相对生产 profit_floor 不发布（策略切换非调参）

- 原始编号：L-030

- 状态：active
- 适用：trailing 家族后续选题；path A 现在支持 trailing_callback 参数化（合并 main 6e14812）
- 证据：path A 全历史 2025_2026（n=3611）扫 peak_callback：cb1.0 通过 evaluate_challenger（avg +0.023pp、cum +1.36pp、WR +0.28pp，仅 MDD -2.89pp 退化）但判定 FINDING 不发布——(1) 策略切换（生产 profit_floor → legacy peak_callback）非参数调优；(2) avg 改善 +0.023pp 远小于 MDD 退化 -2.89pp（125 倍）；(3) trailing_stop_gap 从 champion 17.3%→26.3% 暴增（更宽回调让更多亏损以跳空放大）；(4) callback 家族已在 [[trailing-callback-falsified-2026-07]] 反事实否证。cb2.0 FALSIFIED（WR -1.58pp）。regime：cb1.0 弱势+0.043/强势+0.034/震荡-0.021。
- 永久规则：**候选跨 trailing 策略家族（profit_floor↔peak_callback）时，即使通过 evaluate_challenger 也判 FINDING 不发布**——策略切换改变退出语义，avg 微改善 + MDD 显著退化 + 出场分布剧变（gap 暴增）= 亏损尾部放大，非质量提升。生产 profit_floor 0.50 保持最优。
- 测量工具：`_trailing_stop_return`/`_resolve_exit_causal` 支持 `trailing_callback` 参数化（向后兼容默认全局常量），path A 可扫 callback 网格。与并行研究员 `activate_pct` 参数共存（纯机械合并）。
- 吸收位置：主提示词「串行 champion 规则」+「生产发布条件」。

## L-033 path A 因子公式必须与生产 feature_builder 逐一对齐

- 原始编号：L-033

- 状态：encoded（已修 + 合并 main b67bc81）
- 适用：任何 path A 重建的因子/特征，尤其与生产评分/过滤耦合的
- 证据：path A 用 `100 - (chip_85-chip_15)/close*100` 算 chip_concentration（值域 0-100，大=集中），生产 feature_builder 用 `(chip_85-chip_15)/chip_15*100`（concentration_90，值域 0~∞，小=集中）。两公式方向相反，path A 策略层 `chip_concentration>=20` 几乎恒真失真（60-100 都满足），chip 评分条件实际不筛选。修复后 20cm 池 chip 分布从 60-100 高集中 → mean 18.4（67%<20），与生产推荐 chip=18 完全一致；champion 基线交易数 3611→3553。
- 永久规则：**path A 重建因子时，公式必须与生产 `feature_builder.py` 逐一对齐**——先 grep 生产对应字段的计算，再写 path A 版本；方向相反/量纲不同的公式会让策略层条件静默失真（不报错但结果全错）。si20260731-009 的「20cm 池 chip 无区分力」结论虽巧合一致，但基于错误公式，不可作为依据。
- 吸收位置：主提示词「回测合规要求」+「真实性硬门禁」。

## L-039 weak-cap-relax 新 champion 有单日依赖风险（07-08 占 67%）

- 原始编号：L-039

- 状态：active
- 适用：ddd5ffd weak-cap-relax champion 的后续监控与回滚决策
- 证据：新 champion（ddd5ffd，weak 弱势放宽 cap）LIVE 弱势 regime 43 笔中 07-08 单日占 29 笔（67%）。剔除 07-08 后弱势 n=14 avg 2.84%（仍正）但 **WR 从 62.8% 骤降至 42.9%**（-20pp）——avg 靠少数大赢单而非稳定胜率。07-08 当天 WR 72.4%。发布记录（si-20260801-073828）只报 no_0708_avg=2.725 未报 WR 骤降。
- 永久规则：**发布 PRODUCTION 时若样本高度单日集中（单日占比>50%），必须报告剔除该日后的 WR**，不能只报 avg（avg 靠极端值可掩盖 WR 崩溃）。验证 champion 跨窗口稳定性时，先查按日期分布的单日占比，再算剔除后的 WR/avg 双指标。
- 与 L-004/L-021 交叉：单日极端值放大 avg 是常见陷阱；本课是 champion 层面（非候选）的同类风险。
- 吸收位置：主提示词「Champion 有效性门槛」+「串行 champion 规则」。

## L-044 盘后流水线卡死在逐股票 anns_d 补数（阻塞前瞻样本）

- 原始编号：L-044

- 状态：active
- 适用：盘后流水线、news 辅助数据、前瞻样本积累
- 证据：self_check 诊断 post_sync_formal_recommendation 卡死。根因链：`_refresh_auxiliary_dataset(news_announcement)` 抛 RuntimeError（事件契约拒绝 unknown schema）→ fallback `_backfill_news_announcements` **逐股票调用 pro.anns_d**（每只 120s 读超时 × 全市场 5000+ = 卡死数小时）。直接后果：07-29 后 2 笔推荐未结算，**前瞻样本积累被阻塞**（D 项 + weak relax 衰减验证受阻）。
- 永久规则：**逐股票 Tushare 调用必须限速**（CLAUDE.md 已要求，但 anns_d fallback 遗漏）；news 辅助数据低优先级，可用 `skip_news` 跳过或用批量接口。盘后流水线任何一步卡死都会阻塞 outcome 结算 → 前瞻样本 → D 项闭环，必须优先修复。
- 修复方向：给 `_backfill_news_announcements` 加限速/批量上限（类似 ths_member `--rate-limit 3`），或 fallback 前确认 news_announcement 是否必需。
- 吸收位置：主提示词「工程稳定性」+「选择证据路径」。

## L-045 news 补数失败路径无节流残留 + 回归测试缺陷未提交

- 原始编号：L-045

- 状态：encoded（已修 + 回归测试 + 合并 main 391b2b3）
- 适用：逐股票 Tushare 补数函数、盘后流水线卡死防护
- 证据：f1df6f5 修复 news 补数只在成功路径 sleep（`_time.sleep` 在 215 行成功分支），失败路径 `continue` 直接跳过——provider 快速失败时逐只调用无节流。且回归测试有 3 缺陷未提交到 main：① `monkeypatch.setattr(dgr, "_time", ...)` 因 `_time` 是函数局部 import 直接 AttributeError；② 断言"每笔 sleep"与源码（失败路径不 sleep）不符；③ 测试留在工作区丢失回归保护。修复：import time 提升模块级 + sleep 移循环顶部（成功/失败/空返回每笔 0.35s 限速）+ 测试改 monkeypatch `dgr.time.sleep`。
- 永久规则：**函数内 `import time as _time` 无法被测试 monkeypatch**——限速类函数必须用模块级 `import time`，否则回归测试无法验证限速行为。逐股票 Tushare 补数的 sleep 必须放在循环顶部（含失败路径），不能只放成功分支。提交修复时回归测试必须同 commit 进 main，不能留在工作区。
- 吸收位置：主提示词「工程稳定性」+ OPERATIONS.md「数据同步策略」。

## L-046 驾驶舱 current_run 选择必须优先 live_forward，防 REPLAY run 抢占

- 原始编号：L-045

- 状态：active（FINDING，已合并 main f9e731c）
- 适用：前端驾驶舱运行状态面板、run 选择逻辑、北极星 A 项一致性
- 证据：`_select_dashboard_run` 旧逻辑只按 started_at DESC 取最新 run。研究员 REPLAY/历史补跑 run（evaluation_scope=historical_replay，trade_date=历史回放日如 06-18）started_at 更新时会顶掉当日正式推荐，驾驶舱「运行状态」显示 REPLAY 验证 run、用户误以为系统在跑历史验证。生产库实测：REPLAY 验证 run 抢占后，面板显示 failed/运行异常，而当日「数据同步后正式推荐」（live_forward）其实已 completed。
- 永久规则：**驾驶舱运行状态面板的 run 选择必须优先 evaluation_scope=live_forward（正式推荐）**——排序 evaluation_scope=live_forward 优先 → trade_date 新优先 → completed 优先 → started_at；无 live_forward 时回退旧语义。evaluation_scope 是区分正式推荐 vs REPLAY/补跑的最可靠字段（run_mode 都是 formal，无法区分；trade_date 语义依赖当日假设）。识别 REPLAY/验证 run 用 evaluation_scope=historical_replay，不要靠 run_name 前缀（REPLAY- 前缀是手动起的，非代码契约）。
- 与 `_select_dashboard_recommendation_run`（北极星 A 项已修 formal 优先）是同类缺口：落地页选正式 run 修了，运行状态面板漏修。
- 注意：`list_runs`（历史列表接口）不改排序，只有驾驶舱 current_run 面板需要此语义。
- 回归测试：`test_dashboard_run_selector_ignores_replay_run_over_today_live`（44 dashboard 测试全过）。
- 吸收位置：主提示词「前端体验」+ OPERATIONS.md。

## L-047 调度任务卡死残留：recover 只标 {None,running} 漏标 idle

- 原始编号：L-046

- 状态：encoded（已修 + 回归测试 + 合并 main 1beed31）
- 适用：调度任务状态恢复、卡死诊断
- 证据：post_sync 卡死在 news 补数时 `_execute_task` 阻塞，`finish_task_run` 永不调用 → scheduled_tasks.last_status 停在旧值 idle。重启时 `recover_scheduled_task_runs` 只在 `last_status in {None, "running"}` 时标记 interrupted，idle 卡死任务漏标，last_error 无法区分新旧故障。task_run 侧虽被人工标 failed，但 scheduled_tasks.last_status 不同步。
- 永久规则：**is_running=True 本身就是「上次运行未正常结束」的强证据**（正常路径 finish_task_run 后 finally 必清 is_running），恢复时无条件标记 interrupted，不能用 last_status 是否 running 判定残留。标记时保留原 last_error 追溯信息（仅补充中断标记，不覆盖诊断痕迹）。
- 吸收位置：主提示词「工程稳定性」+ OPERATIONS.md。

## L-048 驾驶舱「最近产出」latest 也必须 live_forward 优先（L-047 补全）

- 原始编号：L-046

- 状态：active（FINDING，已合并 main eae7668）
- 适用：前端驾驶舱最近产出卡片、bootstrap 状态、北极星 A 项一致性
- 证据：`bootstrap_workbench_state` 的 `recent_runs.latest` 此前用 `list_runs(db)[0]`（按 started_at DESC），REPLAY-E2E-0708（historical_replay 补跑）顶掉当日正式推荐，驾驶舱「最近产出」显示回放验证 run。修复后新增 `_select_latest_bootstrap_run`（live_forward 优先→trade_date 新优先→completed 优先→started_at），bootstrap 用它替换 list_runs[0]。生产库实测 bootstrap 返回「数据同步后正式推荐」run_20260731_142003_2e24fc。
- 永久规则：**驾驶舱所有展示「最新 run」的位置都必须 live_forward 优先**——不只有 current_run 面板（L-047），还有「最近产出」卡片（bootstrap.recent_runs.latest）。两处选择逻辑共享同一排序语义。`list_runs`（历史列表接口）不改排序，只有驾驶舱展示层需要。
- 与 L-047 交叉：L-047 修 current_run 面板，L-048 修最近产出卡片——同一类「REPLAY 抢占正式 run 展示」缺口的两个实例。识别 REPLAY/补跑 run 一律用 evaluation_scope=historical_replay。
- 回归测试：`test_bootstrap_latest_run_prioritizes_live_forward_over_replay`（39 dashboard + 2 e2e bootstrap 测试全过）。
- 吸收位置：主提示词「前端体验」+ OPERATIONS.md。

## L-049 path A 回测 --output 不建目录，worktree 跑回测结果无法落盘

- 原始编号：L-047

- 状态：encoded（已修 + 验证 + 合并 main）
- 适用：回测脚本、worktree 环境
- 证据：`si_path_a_signal_backtest.py` 写 `--output` 时 `open()` 直接打开，worktree/CI 环境没有 `output/` 目录 → FileNotFoundError，回测结果无法落盘（主证据路径丢失）。实测复现两次（2025_H1 champion-only 回测跑完但写文件失败）。
- 永久规则：**写文件前自动创建父目录**（`Path(output).parent.mkdir(parents=True, exist_ok=True)`），不假设环境已有 output/。worktree（§0.5）没有主仓库的 output 目录，跑回测 --output 必失败。
- 吸收位置：OPERATIONS.md「PATH-A 参数网格研究工具」。

## L-051 REPLAY run 前端必须显示「回放」而非「实盘」（evaluation_scope 契约）

- 原始编号：L-047

- 状态：active（FINDING，已合并 main 1088c97）
- 适用：前端 run 徽章、REPLAY 识别、evaluation_scope 契约
- 证据：REPLAY/历史补跑 run 的 run_mode=formal，前端 RunModeBadge 一律显示「实盘」，用户无法区分真实盘推荐与回放验证。反例证明 run_name 前缀不可靠：run_20260801_091312_e0eeda（REPLAY-E2E-0522）scope=live_forward 但 run_name 带 REPLAY——只能靠 evaluation_scope 契约。DB 分布：formal×historical_replay=434（REPLAY/补跑）、formal×live_forward=130（实盘）、experiment×experiment=364、backtest×historical_replay=228。
- 永久规则：**前端展示 run 的「实盘/回放」必须用 evaluation_scope 契约**（formal+historical_replay=回放，formal+live_forward=实盘），禁止靠 run_name 前缀判断。`serialize_run_summary` 暴露 evaluation_scope（默认 historical_replay 匹配 DB server_default）；RunModeBadge 对 formal+historical_replay 显示「回放」。experiment/backtest 保持各自标签（experiment 的 scope=experiment 不是 historical_replay，backtest 保持「回测」）。
- 与 L-047/L-048/L-051 交叉：L-047/L-048 修「选哪个 run 展示」（live_forward 优先），L-051 修「展示时如何标注」（回放徽章）——REPLAY run 三个 UX 缺口已全部闭环。
- 回归测试：test_run_summary_evaluation_scope.py（3 个投影契约测试）。
- 吸收位置：主提示词「前端体验」+ OPERATIONS.md。

## L-052 prefect run_deployment async 上下文返回 coroutine，redispatch 静默失败

- 原始编号：L-049

- 状态：encoded（已修 + 回归测试 + 合并 main f9f5dba）
- 适用：Prefect 调度触发、async/sync 边界
- 证据：`on_startup`（sync def）在 FastAPI async event loop 中运行，调 `recover_interrupted_runs` → `_trigger_recommendation` → `run_deployment`。prefect 的 `@async_dispatch` 装饰器用 `is_in_async_context()`（无 prefect 上下文时 `asyncio.get_running_loop()` 判断）——on_startup 在 loop 内返回 True → 派发到 `arun_deployment` 返回**未 await 的 coroutine**，redispatch 实际未执行（err.log `'arun_deployment was never awaited'`），queued run 卡住。
- 永久规则：**prefect `run_deployment` 必须在 sync def 内显式传 `_sync=True`**（wrapper 用 `kwargs.pop("_sync", None)` 消费），不能依赖 `is_in_async_context` 自动判断——FastAPI startup/生命周期事件即使函数是 sync def 也在 event loop 中运行。所有 trigger 边界（trigger_scheduled_task / trigger_recommendation / _trigger_manual）统一 `_sync=True`。
- 与 L-046/queued-run-redispatch-fix 交叉：queued 续命修复只处理 heartbeat，未处理 coroutine 泄漏；两者叠加才是完整 redispatch 保障。
- 吸收位置：主提示词「工程稳定性」+ OPERATIONS.md。

## L-053 驾驶舱 failed run 面板状态矛盾会误导用户重复触发

- 原始编号：L-048

- 状态：active（FINDING，已合并 main 47826fe）
- 适用：前端驾驶舱运行状态面板、failed/interrupted 状态展示
- 证据：failed/interrupted run 时 RunStatusPanel 因 hasRun=false 显示「今日未运行」+「运行今日推荐」按钮（诱导重复触发），而 CandidatePanel 显示「今日推荐运行异常」+「查看运行复盘」——同页两面板矛盾指令。修复：RunStatusPanel 增加 abnormal 分支（failed/interrupted）：标题「今日推荐运行异常」+ 展示 error_message + 「查看运行复盘/重新运行」按钮；StatusBar runLabel 用 runStatusLabel 统一（failed→「运行失败」而非英文 failed）。
- 永久规则：**前端同一页面的状态展示必须一致**——驾驶舱 CandidateEmptyState 已处理 failed，RunStatusPanel 必须同步。failed/interrupted run 永远不能显示「今日未运行 + 运行今日推荐」（诱导用户以为没跑而重复触发）；必须显示失败状态 + 可读错误 + 复盘/重跑入口。runStatusLabel 统一状态文案（display.ts 的 STATUS_LABELS）。
- 与 L-047/L-048/L-051 交叉：REPLAY run 三个展示缺口（L-047/048/051）+ 本课 failed run 状态矛盾——驾驶舱 run 展示层的第四个 UX 修复。
- 回归验证：TSC exit 0、36 个前端测试全过、逻辑模拟 5 种 status（failed/interrupted/completed/running/无run）全正确。
- 吸收位置：主提示词「前端体验」+ OPERATIONS.md。

## L-054 stale run 心跳陈旧必须提示「疑似卡住」，不能显示「运行中」

- 原始编号：L-049

- 状态：active（FINDING，已合并 main adea362）
- 适用：前端驾驶舱、run 状态展示、心跳陈旧处理
- 证据：RunProgress.heartbeat_stale 字段后端已返回（build_run_progress 从 serialize 的 is_stale 传入），但前端三处（StatusBar/RunStatusPanel/CandidateEmptyState）完全未使用——running/queued run 心跳超时（系统已卡死，RUN_HEARTBEAT_STALE_SECONDS=1200）仍显示「运行中」，用户误以为系统在工作，实际已中断。历史上 180 个 interrupted run 全是这类场景的产物。
- 永久规则：**前端展示 running/queued run 时必须检查 heartbeat_stale**——stale 时显示「运行疑似卡住」+ 心跳提示 + 复盘/重跑入口，不能显示「运行中」。字段契约：RunProgress.heartbeat_stale（后端 is_stale = status in active + heartbeat_age > 1200s）。stale 场景真实存在（卡死 run 不自动清状态），前端必须防御。
- 与 L-047/L-048/L-051/L-053 交叉：驾驶舱 run 展示层第五个 UX 修复（L-047 current_run 抢占 / L-048 最近产出 / L-051 回放徽章 / L-053 failed 矛盾 / 本课 stale 误导）。
- 回归验证：TSC exit 0、36 前端测试全过、逻辑模拟 5 种状态全正确。
- 吸收位置：主提示词「前端体验」+ OPERATIONS.md。

## L-057 后端已算的 quality_scorecard 必须前端可见（驾驶舱系统质量徽章）

- 原始编号：L-050

- 状态：active（FINDING，已合并 main f30fb68）
- 适用：前端驾驶舱、后端已计算但前端未展示的数据字段、系统质量可观测性
- 证据：overview 已返回 quality_scorecard（数据/验证/执行/研究四维加权 + overall 评分 + highlights）但前端全站未使用（仅 types 定义），用户看不到「最近推荐准确率仅 43.8%」「严格准确率闸门 29 条信号失效」「最近最大回撤 -48.91%」等验证维度信息，无法判断系统推荐可信度。同批未用字段：validation（quality_gate 详情）、task_health（任务健康）。
- 永久规则：**后端已计算好的系统质量评分必须暴露给用户**——quality_scorecard 的 overall_score/status/highlights 是「系统是否可信」的一眼判断，前端不能只定义 types 不用。驾驶舱 StatusBar 已加「系统质量」徽章（复用 quality_scorecard，点击进 DataHealthPage）。发现「后端字段已返回但前端全站未用」时，先评估该字段是否有用户可观测价值，有则接线。
- 与 L-047/L-048/L-051/L-053/L-054 交叉：驾驶舱 run 展示层六个 UX 修复（L-047/L-048/L-051/L-053/L-054 run 状态）+ 本课系统质量可观测性（L-057）——驾驶舱「查看/解释」缺口第七个闭环。
- 回归验证：TSC exit 0、36 前端测试全过、徽章逻辑 4 种状态全正确。
- 吸收位置：主提示词「前端体验」+ OPERATIONS.md。

## L-058 策略"持续负期望"常是时间窗口选择偏差，须用跨月大样本符号一致性裁决

- 状态：active（FINDING，本轮探索）
- 适用：策略归因、按策略/特征禁用或调权、regime 分工决策
- 证据：真实回放(historical_replay, n=223, 仅覆盖 2026-05~08 弱势月)显示 daily-stock-analysis n=141 WR=29.1%、trend-pullback n=17 WR=11.8%，看似"持续负期望策略"。但 PATH-A 大样本(n=3050, 2026_H1 全 7 个月)逐月符号一致性检验显示**全部 4 个策略都是符号混杂**（small-cap `++-+-+-`、trend-pullback `++-+-++`、weak-reversal `++-++--`、chip `+--+++-`），无一逐月稳定负。所有策略共同在 3/7 月（最弱月）转负、4 月（反弹月）全转正——**盈亏由月度 regime 主导，非策略横截面差异**。真实回放的"DSA 差"是因为它恰好在弱势月样本最多。
- 永久规则：**判定"某策略持续负期望/该禁用"前，必须用覆盖多种 regime 的大样本做逐月符号一致性检验**；只在单一市场阶段（尤其连续弱势月）的小样本结论一律视为窗口偏差伪影，不得作为禁用依据。策略级盈亏归因的正确问题是"该策略相对当月大盘偏离是否稳定"（chip-single-peak 是唯一差月抗跌的正偏离策略），而非"该策略胜率绝对值低"。
- 与 L-004/chase-bucket-regime-confound/entry-pctchg-oos-falsified 交叉：同一过拟合模式的策略级变体——横截面/策略差异在 pooled 或小窗口数据上极易被 regime 混杂污染。
- 吸收位置：本轮探索报告（选股胜率调研系列）。

## L-059 同一数据域多条写入路径必须共享单位转换纯函数，否则会出现"一条对一条错"

- 状态：encoded（已修 + 回归测试）
- 适用：所有辅助数据域（capital_flow/margin/dragon_tiger 等）的多路径写入
- 证据：`capital_flow` 有两条写入路径——`backfill_moneyflow_concept.backfill_moneyflow`（每日同步，用 `moneyflow_net_yi`=/1e4 正确）与 `state_adapters.TushareStateProvider.capital_flow`（run 时 refresh 兜底，用 /1e8 错误）。2026-08-03 起 refresh 兜底被触发，写入小 4 个量级的错误值（000021 main=-0.0002 而非 -1.80 亿），且把累计字段覆盖。self_check 用 `main_net_inflow_yi` 判质量✅ 是误导——它没发现 refresh 路径的累计字段全 0。实测上游 `pro.moneyflow` 一直正常（返回全市场 5540 只、量级正确）。
- 永久规则：**同一数据域存在多条写入路径时，单位转换必须抽取为共享纯函数（如 `moneyflow_net_yi`），禁止各路径内联各自的 `/1eN`**。诊断"数据 stale/异常"时，先实测上游接口（绕开本地库）确认是"源断了"还是"本地某条写入路径写错"——两者解法完全不同。self_check 质量护栏要看衍生字段（累计值）而非只看原始字段。
- 回归测试：`tests/test_capital_flow_state_adapter_units.py`（锁定 /1e4 单位 + 各分档量级）。
- 吸收位置：state_adapters.capital_flow 注释 + 本测试。
- 相关：[[amount-yi-data-inconsistency]]（同为 Tushare 单位陷阱）。

## L-061 收益率改善的入场/出场杠杆已系统性挖尽，跳空止损是 regime 产物非入场可识别

- 状态：active（FINDING，全市场口径 n=11012 大样本逐月符号检验）
- 适用：收益率/期望优化、止损、入场特征挖掘
- 证据：全市场 2026_H1（n=11012，全 12 策略、含费用、因果出场）——亏损完全由止损主导（stop_loss 系列 4409 笔 -23232%，其中跳空止损 stop_loss_gap -6.82%/-8424% 是最大单项）。但：①入场特征（score/chg20/pos60/vol5_20/sig_gap）赢亏差异全部≈0，无区分度；②跳空止损占比与月度盈亏强负相关（好月5%、差月15-20%），是弱势市场产物；③"高 chg20(>20) 更差"逐月符号 `++-+---` 混杂伪影（强势月高 chg20 反而更好）。frozen snapshot 候选池（n=12573）所有入场特征 IC 全在 ±0.05 内且逐月符号混杂。
- 永久规则：**禁止再从入场特征（chg20/pos60/score/量比等）挖收益率 alpha**——全部是月度 regime 混杂伪影，逐月符号从不一致。跳空止损（最大单项亏损）是市场整体跳空所致，无法用入场特征识别或止损参数压缩（L-011）。收益率的真实杠杆只剩：出票率（次数）和 regime 分工（L-060），以及新数据源/新因子（未挖尽的横截面维度）。
- 与 L-011/L-058/chase-bucket-regime-confound/trailing-stop-not-early-lock-verified 交叉：出场参数与入场特征两条路都已封死，勿重复扫描。
- 单策略补充（2026-11-27，L-226）：四个现役短线策略逐个用生产结算路径重放，止损 4.5%～8% 与关 trailing 都没有三窗同向改善，放宽止损牛段好、熊段差；结论在单策略口径下同样成立。
- 吸收位置：本轮收益率探索报告。

## L-062 PATH-A 回测缺辅助数据字段，会系统性误判依赖它们的策略为"不出票/不行"

- 状态：active（FINDING，评估策略前必查）
- 适用：用 PATH-A / 任何只重建价格技术指标的回测评估策略
- 证据：PATH-A `_bar_to_stock_dict` 只从 daily_kbars 重建价格/技术指标，全部 13 个策略的 universe 都依赖辅助字段（`dragon_tiger_is_on_list`/`announcement_negative_count`/`news_risk_count`/`twenty_cm_risk_gate`/`limit_up_overheat_score` 等）。在 PATH-A 里这些字段是空值 → dragon-tiger/sector-relative-strength/high-range-breakout 等对全市场 100% hard_veto"不在策略股票池"，看似"从不出票"。但真实生产（真 feature_builder 加载辅助数据）里 dragon-tiger 出过 32 票占 11.8%。辅助数据(dragon_tiger/capital_flow/limit_up_board)仅覆盖最近 ~4-5 个月。
- 永久规则：**评估策略表现前，先检查其 universe 依赖的字段是否在回测特征里可得**。依赖辅助数据的策略，PATH-A 结论一律不可信，必须用真 feature_builder 回测或真实生产 outcome 评估。辅助数据只覆盖近 4-5 个月——更早的历史窗口这些策略在生产上也无数据可触发，评估窗口不得超过数据覆盖。
- 与 L-001/L-005（口径/数据深度披露）交叉：回测结论必须标注"特征数据完备性"，缺辅助数据的回测要声明哪些策略被误判。
- 吸收位置：本轮策略评估报告。

## L-063 走势形态(持续走强vs首日冲高)在入场时无法区分——信号日特征无差异

- 状态：active（FINDING，frozen snapshot 探索口径）
- 适用：编新策略、入场信号设计、"选好票"类尝试
- 证据：frozen snapshot holdout_244d 候选池按 T+1 后 5 日走势形态分组——持续走强(92%WR/+9.4%)、震荡上行(83%/+5.3%) vs 首日冲高(8%/-5.9%)、冲高回落(17%/-3.6%)，形态收益差异巨大。但这些形态在**信号日的可见特征**(pos60/chg20/pct/score/amount)上差异全部≈0（pos60 Δ-1.78、chg20 Δ-0.65、score Δ+0.13）。**形态是事后才知道的，入场时无法预判。**
- 永久规则：**禁止用"识别会持续走强的票"作为策略设计前提**——5日走势形态在入场点不可分。同理"盘中 peak 高 ≠ 能拿到"(peak 是任意时刻极值,首日冲高的票 peak 也高但拿不到)。任何"提高胜率"的入场侧设计,若其区分特征在信号日不可见或事后才能算,一律不可行。
- 与 L-061/L-058 交叉：入场侧横截面 alpha 已多维度系统性挖尽;收益率改善只能走 出票率/regime分工(L-060)/仓位/新数据源。
- 吸收位置：本轮新策略设计报告。

## L-064 资金流因子在修复后干净数据+全市场 strictly-prior-day 口径下方向反转，不可用作选股信号

- 状态：active（FINDING，否定性）
- 适用：资金流因子、任何"主力流入"类选股信号
- 证据：数据修复(L-059)后,全市场 strictly-prior-day(L-014) 201339 样本五分位——3日累计主力净流入 Q5(大幅流入) 胜率45.4%/均收益+0.025% 最低，Q1(大幅流出) 胜率47.0%/+0.371% 最高。**方向与"流入=涨"完全相反**。记忆 r_pb=+0.118 是被选中票口径(选择效应伪影)+修复前错误数据,全市场口径反转。可能机制:主力大幅流入=拉高出货,次日回落。
- 永久规则：**资金流因子不得用作多头选股信号**（全市场口径方向已证伪）。任何因子必须先在全市场 strictly-prior-day 五分位验证单调性,再看生产选中票口径;两口径方向相反时以全市场为准(选中口径是选择效应)。
- 与 L-014/L-062/factor-eval-universe-vs-selected-caliber 交叉：口径+数据质量双重陷阱。
- 吸收位置：本轮新策略设计报告。

## L-065 日线级横截面选股 alpha 在当前数据下系统性挖尽——新策略必须换数据维度或换框架

- 状态：active（FINDING，多轮大样本证伪的总结）
- 适用：任何新策略设计、新因子挖掘的方向选择
- 证据：在"只选股不做仓位"+日线数据框架下，全部横截面方向被大样本+逐月符号一致性证伪：价格/技术特征(L-061)、走势形态识别(L-063,入场不可分)、资金流因子(L-064,全市场口径反转)、板块联动补涨(逐月`+-++`混杂)、regime闸门/止损参数/追高回避(历史)。所有"看似alpha"都是 regime 混杂伪影(逐月符号从不一致)或选择效应伪影(信号池vs精选池方向相反)。
- 永久规则：**在日线+横截面选股框架内，禁止再挖新"选股因子"**——已系统性挖尽。新策略只有三条合法出路：①换数据维度（盘口/分时/Level2/北向细节等当前没有的）；②换框架（仓位管理/多策略组合对冲/regime识别，而非横截面选股）；③承认 beta 属性，用 L-060 regime 分工 + 提高出票率放大已有微弱 alpha。任何新"选股因子"必须先过 feature_signal_guard 逐月符号一致性(≥80%同号)才允许进 OOS 实验。
- 吸收位置：本轮新策略探索总结。

## L-066 异步生成型行情接口不能按普通 HTTP 成败接入，完成响应仍须过业务契约门禁

- 状态：encoded（已修 + 实源复验 + 回归测试）
- 适用：Promax `stk_mins` 及其他先触发生成、后返回结果的行情接口
- 证据：2026-09-09 实测 Promax 同一接口存在三类响应：HTTP 202 `minute_data_pending`；标准 241 根整分钟 K；以及 HTTP 200 但混有秒级时间、午休/收盘后冻结快照、同分钟重复的异常结果。仅按 HTTP 200 判断会把快照当分钟 K，按普通 4xx 判断又会错过异步生成中的数据。
- 永久规则：**异步生成接口必须把“待生成”建模为可 fallback、非熔断状态；HTTP 200 仍必须通过领域契约门禁后才能落库。** 历史分钟最低门禁包括整分钟时间戳、连续交易时段内、分钟时间唯一；任一失败整批拒绝并尝试下一数据源，禁止靠抹秒或盲目去重伪造分钟 K。
- 回归验证：`test_tushare_dual_sources.py` 覆盖 202 状态、Promax 路由优先级、标准分钟接受和异常快照拒绝；真实 `000001.SZ@2026-08-31` 返回 241 根且全部整分钟，`2026-09-01` 异常快照被拒绝，`2026-09-08` 202 状态正确 fallback。
- 吸收位置：`tushare_transport.py` 的 `DATA_PENDING` 状态、`tushare_client.py` 的 Promax 分钟契约门禁、Promax 接入评估和主提示词数据源策略。

## L-067 健康检查请求链路禁止对超大表做函数化日期聚合和精确计数

- 状态：encoded（已修 + 回归测试 + 真实 MySQL 验收）
- 适用：数据健康、管理后台统计、任何用户请求内的超大表概览
- 证据：`/api/admin/data-health?force_refresh=true` 的无缓存诊断约 59 秒；其中 5200 万行 `minute_kbars` 的 `MIN/MAX(REPLACE(trade_date, ...))` 单条 18.0 秒，数据域精确 `COUNT(*)` 与函数化 `MAX` 合计再占 36.6 秒。改为规范 ISO 日期列直接走索引、存在性用 `LIMIT 1`、超大整表行数用带标识的 MySQL 估算后，真实无缓存诊断 2.293 秒，重启后 HTTP 强制诊断 2.442 秒，配置页可用 1.039 秒。
- 永久规则：**用户请求链路不得在索引列外包 `REPLACE/DATE/CAST` 后做 `MIN/MAX/ORDER BY`，也不得为“是否有数据”执行精确 `COUNT(*)`。** 日期写入统一为 `YYYY-MM-DD` 后直接使用索引；状态判断用 `EXISTS/LIMIT 1`；仅展示用的大表行数允许使用明确标注“约”的数据库估算，字段型域无需精确行数时显示“有数据”。
- 回归验证：`test_data_health_service.py` 锁定索引友好 SQL 与字段型域不计数；相关后端测试 80 passed；前端构建通过；真实 MySQL 和浏览器均低于 3 秒验收线。
- 吸收位置：`data_health_service.py` 数据域统计契约 + 配置页数据域行数展示。

## L-068 execution_version 的身份分量必须由跨进程同构的单一解析器产生，禁止只在某一种启动路径 pin

- 状态：encoded（已修 + 真实链路复验 + 回归测试）
- 适用：所有“入队进程（FastAPI）算一次身份指纹、执行进程（Prefect worker）重算并比对”的版本一致性护栏
- 证据：2026-09-11 驾驶舱手动推荐连续失败（`run_20260911_014741`、`run_20260911_122924`），报错“Run 已持久化的 execution_version 与当前策略/因子/执行策略身份不一致”，进度 0/0=NaN%。根因不是配置漂移：只有 `scripts/run_prefect_worker.py` 在启动时把 `ASHARE_APPLICATION_REVISION` pin 为当时 git HEAD（0114dab），而 launchd 启动的 API 从不设置该变量、恒解析为 `unknown`；两侧 application 身份不同导致 hash 必不相等。脚本内同步运行（入队与执行同进程）反而成功，掩盖了跨进程分叉。
- 永久规则：**进入 execution_version（或任何跨进程比对指纹）的每个分量，都必须由 API、worker、CLI 共用的同一解析器、同一解析顺序（显式环境变量 → 进程级缓存的 git HEAD → 规范兜底值）产生；禁止只在某一个启动脚本里 pin。** 指纹比对失败时必须能并排输出两侧分量；进程重启换代码后，所有参与比对的进程必须一起重启。
- 回归验证：新增 `app/core/deployment_identity.py` 统一解析；`test_deployment_identity.py` 锁定“显式 environ 纯函数、默认路径缓存并回写 os.environ、两侧一致”；`test_provenance_writer.py` 同步改造；修复后真实 HTTP 触发的两个 formal Run（`run_20260911_131116`、`run_20260911_131119`）均通过 PREPARE 并 completed，相关 89 个后端测试通过。
- 吸收位置：`app/core/deployment_identity.py`；`runs/contracts.py::application_identity_from_environment`、`evidence/provenance_writer.py`、`scripts/run_prefect_worker.py` 全部委托该解析器。

## L-069 涨停板微观结构情绪（炸板率/连板高度/梯队宽度）做日级择时五重证伪——仍是当日广度的重包装

- 状态：active（FINDING，否定性）
- 适用：任何想用 limit_up_board / 日线重建的炸板率、连板高度、梯队、涨停家数做 T 收盘择时或选股过滤的尝试
- 证据：从 daily_kbars 用精确四舍五入涨停价确定性重建涨停/炸板/连板序列（与官方 limit_up_board 重叠期收盘涨停家数 corr 0.999、MAE 0.75，重建可靠），预注册 10 个情绪特征（炸板率宽/严、封板率、连板高度、梯队宽度、涨停家数、涨跌停比等，均 T 收盘已知、T+1 入场前可用）。五重独立检验一致否定：①生产选中候选池（frozen holdout，生产因果出场）10 特征全部不过门禁（训练/OOS 方向翻转、逐月为正比例 0.25–0.75、Bonferroni 校正 CI 下界全负）；②理论预注册"退潮分数 ebb"的 abstain 反事实是**踏空而非避损**（毒日 OOS 均 +1.224%，abstain 反让累计 +8.08%→+4.98%）；③构念效度：这些特征连**全市场**未来 1/5 日收益都预测不了（|IC|≤0.07、逐月同号 0.29–0.52）；④分 regime 无稳定单调格（高炸板率在震荡市反而最好）；⑤T-1 滞后口径与三段时间窗口方向均翻转。
- 永久规则：**禁止再用涨停板微观结构情绪（炸板率/连板高度/梯队/涨停家数衍生）做日级择时或 abstain**。它与价格技术特征同构——都是当日市场广度的重包装，方向被 regime 主导、逐月符号从不一致（再次印证 L-061/L-065）。官方 limit_up_board 仅 2026-03 起、且"炸板"口径与日线重建仅 0.55 相关（官方主要记封死后炸开，日线无法区分摸板未封），样本与构念双重不足。情绪维度唯一被双窗口验证有效的用法是 L-070 的"非强牛高潮硬排除"（负向规避，而非正向择时）。
- 复现：`backend/scripts/research_limit_sentiment_panel.py`（重建+官方校验）、`research_limit_sentiment_timing.py`（主因果检验）、`research_limit_sentiment_followup.py`（构念效度/regime/滞后）；证据 `backend/output/research/limit_sentiment_timing.json`。
- 相关：L-058（窗口偏差）、L-061/L-063/L-064/L-065（日线 alpha 挖尽）。

## L-070 L-060 组合放松存在窗口过拟合；非强牛的"高潮"组合必须硬排除（production selection v2）

- 状态：encoded（双窗口因果重放 + bootstrap 显著 + 回归测试，已落 v2 artifact）
- 适用：production selection policy 的 regime_sentiment_line_overrides、任何按 regime×情绪调分数线/出票率的改动
- 证据：用**修复后的真实因果出场**（非 L-060 当时退化的"持有到期"口径）在两个独立窗口重放——冻结 holdout 244d（2025-01-15~2026-01-16，19980 笔）+ 真前瞻 117d（2026-02-09~08-06，canonical run btr_fa625 26877 笔，L-060 调参时从未见过）。①L-060 的部分放松是**窗口过拟合**：其 artifact 在冻结窗口最优（OOS cum +10.27%），但在真前瞻窗口整体亏损 cum -7.31%/MDD -10.13%，反不如统一 72 线（-4.68%）；用训练段重拟合每格线同样 OOS 退化。②跨两窗口唯一稳健、且 95% 显著的改进是**硬排除非强牛的三个"高潮"组合**：偏多·高潮（日 cohort 冻结 -0.454/前瞻 -0.981）、震荡·高潮（-0.522/-0.781）、弱势·高潮（-0.033/-0.708，逐笔前瞻 -3.10/胜率 29.8%）在**两窗口所有分数档都为负**——旧值 85 想拦但分数可达 100 仍漏高分亏损票，override 设 120（=score_line_maximum，最高分不可达）才补全拦截；唯有强牛·高潮两窗口为正（保留 64 放行）。③效果（日度 top6 等权、无票=现金，仅落地三个高潮硬排除、活跃档维持 L-060 不变）：冻结窗口零代价（cum +12.43%→+12.46%、配对日差 CI[-0.065,+0.060]≈0）；真前瞻 cum -7.31%→**-3.42%**、MDD -10.13%→-6.58%、出票 117→88 天（毒日 abstain），配对日差 **CI[+0.088,+0.520] 下界>0（95%显著）**；两窗口合并 361d cum +4.21%→**+8.62%**、MDD -10.13%→-6.58%。并行线程独立脚本复现同一弱势高潮否决（P0 日均 -0.537 完全一致、弱势高潮逐笔 -3.10/胜率 29.8%）。④敏感性（**未落地**）：若再把强牛·活跃 64→72、偏多·活跃 71.4→72，前瞻可再小幅改善到 -3.16%，但该增量配对 CI 跨 0、不显著，且与独立分析存在分歧，按"只落地双窗口显著项"原则不纳入 v2，留待 live_forward 再判。
- 永久规则：**(a) regime×情绪分数线必须在≥2 个独立窗口（尤其含一段调参后真前瞻）同向才允许落地，单窗口（含单一 train/OOS 切分）最优即过拟合（强化 L-058/L-060）。(b)"高潮（涨停潮）只在强牛市可交易"：偏多/震荡/弱势·高潮是见顶/反抽追高陷阱，两窗口全分档为负，必须硬排除到分数线上限，85 这类"抬线但低于满分"会漏高分票，不算拦住。(c) 冲突组合（如偏多·活跃/弱势·活跃：冻结为正、前瞻为负）不做方向性调整，维持 L-060 现值；不为前瞻窗口单独拟合极端值；不显著的微调即使方向正确也不与显著项捆绑落地。**
- 落地：新增版本化 `app/policies/production_selection.v2.json`（默认；相对 v1 仅把偏多/震荡/弱势·高潮改为 120 硬排除，其余含活跃档 64/71.4 全部不变），v1 保留可复现；loader 支持 version∈{1,2}；回归 `tests/test_production_selection_policy.py`（v2 硬排除 + v1 不可变）。研究脚本 `research_regime_scoreline_map.py`/`research_forward_validation.py`/`research_scoreline_two_window.py`/`research_scoreline_final_confirm.py`，证据 `output/research/final_policy_evidence.json`。
- 待办：v2 上线后仍须按 L-060 用 live_forward 真实样本持续确认；本结论窗口截至 2026-08-06，且前瞻 run 只保留 score≥70，60/64 放松档未在该窗口复验（沿用冻结结论）。
- 第三窗独立复核（2026-09-13，守卫研究员，`scripts/research_l070_v1v2_three_window_audit.py`，只读不烧 holdout 台账，证据 `output/research/l070_v1v2_three_window_audit.json`）：真实 v1/v2 政策走生产同构 evaluate 路径三窗重跑，sanity 守卫确认政策 JSON 语义差异恰好=偏多/震荡/弱势·高潮三格由隐式 85 变显式 120。①W1 冻结 v1 +0.164(n1030)→v2 +0.206(n1010)、配对Δ+1.95 CI[-0.27,+4.55] 跨 0（≈零代价，复现）；②W2 前瞻 v1 -0.471(n860)→v2 -0.352(n721)、Δ+1.24 CI[+0.27,+2.18] 下界>0（复现显著）；③**W3 新第三窗（2026-08-07~09-02，run btr_2bec6fed，7 个变动日）不翻号但无增量**：v1 -0.426(n130)→v2 -0.558(n95)、日 cohort Δ+0.066 CI[-1.29,+1.14] 跨 0、被砍 35 笔均 -0.066/赢家 17≈掷币、递补 0 笔。结论：硬排除在第三窗中性——被砍票已不再系统性亏（毒区当日没有再出现），前两窗增益未延续也未被推翻；排除继续保留（下行可控、零成本），收益主张维持"窗口截至 2026-08-06"，最终判定仍待 live_forward；政策不改（本条仅登记复核证据）。
- 相关：L-058（窗口偏差）、L-060（regime×情绪分工，本条修正其过拟合部分）、L-065（出票率/regime 分工是仅剩杠杆）、L-015（abstain=现金的组合级度量）、L-071（研究口径必须与生产因果出场同构）。

## L-071 研究回测的可卖性闸门必须与生产同构：冻结快照缺 amount 会让因果出场静默退化为"持有到期"

- 状态：encoded（定位根因 + 修复两个研究脚本 + 用生产 harness 复核 v2）
- 适用：任何基于 frozen snapshot / 离线 K 线、自己拼 ExecutionBar 再走因果止损止盈的研究脚本；任何用研究 cohort 反推生产分数线/政策的结论
- 证据：冻结快照 `output/frozen_snapshots/holdout_244d.json` 的 outcome_bars 每根只有 OHLCV+tradable，**没有 amount、没有 pct_chg**。生产/治理路径 `simulation.simulate → _to_execution_request` 直接令 `sellable=bar.tradable`（不查 amount），因果止损/止盈/移动止盈正常；但研究路径 `outcome_simulation._resolve_exit_causal_result` 的可卖性走 `execution_constraints.no_liquidity_reason_from_bar`，要求 **volume>0 且 amount>0** 才可卖——快照 amount 缺失导致每根 bar 被判不可卖，盘中止损/止盈被全部跳过，最终退化为"T+1 开盘买、持有到 T+5 收盘"。用这套退化口径曾让 L-060 的冻结窗口符号发生翻转，并一度错误支持"强牛·活跃/偏多·活跃抬到 72"；改用生产同构 harness（`policy_experiment` 的 `_run_arm`，真实 `simulate`）后，抬活跃线反而让冻结训练段由 +0.064 转 -0.111、砍掉 212 笔正期望活跃票，遂否决该改动（见 L-070 ④）。
- 永久规则：**(a) 离线 K 线缺字段时必须显式补齐再过流动性闸门（amount≈volume×close 仅用于 >0 判定，成交价只用 OHLC；pct_chg 按前收顺序补，供一字板判定），并在日志打印 exit_reason 分布自检——若只剩 horizon_close 一类即说明因果出场被静默短路。(b) 政策级结论只信与生产同构的 canonical harness（`evaluate_selection_policy`/`simulate.simulate`，sellable=tradable）或 DB canonical run；手写 cohort 只能做探索，不能作为改生产阈值的最终依据。(c) 研究脚本与生产共用同一执行/可卖性逻辑，禁止在研究侧重写一套更严或更松的闸门。**
- 修复：`scripts/research_intraday_portfolio_levers.py`（`_bar_obj`/`_simulate_card` 补 amount、顺序算 pct_chg）、`scripts/winrate_scoreline_prod_backtest.py`（`_to_bar_obj`/`simulate` 同款修复）；生产同构双窗口证据 `output/research/v2_policy_two_window_evidence.json`（v2 训练段与 v1 逐笔相同、validation/OOS 同升），脚本 `scripts/research_v2_policy_evidence.py`、`scripts/research_canonical_policy_batch.py`、`scripts/research_forward_weakclimax_check.py`。
- 相关：L-070（v2 高潮硬排除，本条是其口径前提）、L-058（窗口/口径偏差）、L-015（组合级度量）。

## L-072 v2 经生产同构 canonical harness 双窗口复核成立；其余选股层杠杆（额外毒格/格内分数带/广度 abstain/出票上限）系统性证伪

- 状态：active（一条 encoded 确认 + 一组否定性 FINDING）
- 适用：任何想在 v2 之外再做 regime×情绪格否决、格内分数线微调、大盘广度择时 abstain、每日出票数调整的尝试
- 背景：L-070 的 v2 证据部分来自手写日度 cohort；按 L-071，政策级结论只信生产同构 canonical harness。本轮建 `research_canonical_two_window.py`：冻结窗走 `ProductionPolicyBacktestRunner._run_arm`（真实 evaluate_selection_policy→apply_pool_rules + simulation.simulate，sellable=tradable），前瞻窗（canonical run btr_fa625，score≥70）用真实 evaluate_selection_policy 重放"选哪些"再 join canonical 净收益（精简卡缺 chg20/support_ma5/旧regime串，单票惩罚无法复现，但 v1/v2 差异只来自 override 组合，缺字段只让 v1 侧偏宽松，结论偏保守）。
- v2 canonical 确认（v1→v2）：冻结窗逐笔 +0.164→+0.206、胜率 53.8%→54.0%、PF 1.084→1.107，validation/OOS 逐笔与日 cohort 同升、train 逐笔不变；前瞻窗逐笔 -0.471→-0.352、胜率 50.1%→51.9%、PF 0.782→0.833，日 cohort cum -9.50%→-3.89%、MDD -13.79%→-8.26%，配对 29 个变化日 CI[+0.263,+2.175] 下界>0，top4/6/8/10 CI 下界全>0；被拦 139 票均 -1.09（偏多·高潮 -1.25、弱势·高潮 -2.06）。三个高潮格在冻结【全候选】各分数带单调为负（偏多·高潮 -0.08/-0.40/-0.69、震荡·高潮 -1.11/-0.62/-0.82、弱势·高潮 -0.22/-0.87/-0.82，高分更差），证明 120 硬排除不是误伤、没有可保留的赢家分数带。
- 系统性证伪（均双窗口 canonical，脚本可复现）：①额外毒格否决——震荡·平淡前瞻选中 10 笔 win0%/-7.33 看似剧毒，实为**单日 2026-07-16 聚集**，冻结全候选 n=292 均 +1.32/win59%（[72,76)+0.80）为正，否决会砍均值回归边，拒；偏多·活跃/强牛·活跃/弱势·活跃前瞻为负但冻结为正（偏多·活跃冻结选中 +0.94/PF1.64 vs 前瞻 -2.30/PF0.275），属跨窗冲突格，整格或抬线都会砍冻结正期望票（L-071 已证），拒。②格内分数带——冲突格内部不存在"两窗口都负"的低分带（偏多·活跃冻结各带全正、高分更优），无可外科收紧处。③大盘广度 abstain——当日 up_ratio<.20 冻结 +0.15/前瞻 -0.57 翻号；3/5 日滚动 ma3/ma5 弱区同样冻结为正、前瞻为负，各阈值冻结配对 CI 下界全≤0，拒（弱势低广度是 2025 有效的反转票，2026 失效＝regime beta）。④每日出票上限 topK——冻结 top3-5 最优（集中）、前瞻 top10 最优（分散），方向相反，维持 daily_output_limit=10。⑤分策略桶否决——冻结快照卡只有匿名 strategy_signals、无 strategy_id，无法双窗口对照，单窗口即过拟合，不做。
- 永久规则：**(a) 2025 冻结窗与 2026 前瞻窗是两种 regime，几乎一切"收紧/放松"都"利一窗、伤另一窗"；唯一可落地的是在【两个窗口、且全候选各分数带】都为负的格做外科否决（v2 三高潮格即此类），单窗口负、另一窗口正一律视为 regime 暴露，禁止削。(b) 某格"剧毒"先查是否单日/少数日聚集（L-058），再查另一窗口同格，两步都过才谈否决。(c) 选股层在现有日线+市场广度数据下已到局部最优，再提风险调整后收益必须引新数据维度（分时/盘口/L2/北向，见 L-065），不得在同一批特征上换名字重挖。**
- 复现：`scripts/research_canonical_two_window.py`（双窗口 v1/v2 canonical 对照，证据 output/research/canonical_two_window_v1v2.json）、`research_canonical_cell_map.py`（选中层16格）、`research_cell_osc_plain_deep.py`（震荡·平淡单日聚集证伪）、`research_breadth_abstain.py`/`research_weak_breadth_abstain.py`/`research_multiday_breadth.py`（广度择时证伪）、`research_band_and_count.py`（格内分数带+出票上限证伪）。
- 待 live_forward：v2 三高潮硬排除的长期效果；震荡·高潮选中层前瞻 +0.195 与冻结全候选 -0.77 的轻微张力（现按"冻结为负+安全"保留硬排除，若 live_forward 累积其选中层稳定为正再议）。
- 相关：L-071（canonical 口径前提）、L-070（v2）、L-058（窗口/单日偏差）、L-060（regime×情绪分工）、L-065（日线 alpha 挖尽须换数据）、L-015（abstain 组合级度量）。

## L-073 出票端结构与单卡惩罚杠杆双窗口系统证伪；"放松弱市低 chg20 惩罚"是冻结窗假 alpha，真前瞻反转（接飞刀前提成立）

- 状态：active（否定性 FINDING，本轮不改生产、v2 维持）
- 适用：任何想在 v2 之上调 climax_output_divisor / daily_output_limit / weak_ice_output_limit / 动态软降线 / 四个单卡惩罚（strong、support_ma5、weak_low_chg20、panic）/ weak_regime_score_cap / 活跃档分数线 / 行业分散上限，或想靠"日内 final_score 排名"集中出票的尝试
- 方法：全部走生产同构 canonical harness（`ProductionPolicyBacktestRunner._run_arm`，真实 evaluate_selection_policy→apply_pool_rules + simulation.simulate），冻结 holdout_244d 分 train/validation/OOS + 真前瞻 117d（canonical run btr_fa625，score≥70，调参时未见）；逐笔等权 + 日度 cohort 等权（空仓记 0）双口径，配对日差 bootstrap 5000 次 95% CI、逐月同号、单日聚集、rank 分层。
- 头条证伪——放松 weak_low_chg20_penalty（12→0）：**冻结窗极其诱人**，ALL 逐笔 +0.206→+0.381、日 cohort +0.061→+0.244（约 4 倍），train/val/OOS 三段全升，新增 354 笔均 +0.491/胜率 62.1%，且 chg20 越低越高（[0,5)+0.965 > [5,10)+0.637 > [10,15)+0.225），看似干净的"弱市超跌反转"。**真前瞻决定性反转**：被放松放进来的边际票 98 笔均 **-0.836/胜率 45.9%**、三个 chg20 档全负、6 个月里 5 个月负（2/6/7 月 -4.8/-4.2/-4.7），配对日差 Δ-0.043 CI[-0.161,+0.070]、逐月为正率 0.29，放松后日 cohort -0.153→-0.196 更差。前瞻【弱市·非涨停全候选】按 chg20 单调——chg20 越低越差（[-∞,0) -0.621、[0,5) -0.370、[10,15) -0.302、[15,25) -0.257、[25,+∞) -0.122），正是第 150 轮 LIVE formal 的"弱市低 chg20 半强股继续跌"前提；对照【强牛·非涨停】各 chg20 档全正（+0.39~+0.99），说明该惩罚 regime-conditional 设计正确，**必须维持 12，不得放松**。冻结窗的"超跌反弹"是该段特有的非平稳 regime（与 L-072(a) 同一机理的又一具体实例）。惩罚值网格 pen12/8/4/0 在冻结非单调（8 最好），进一步说明冻结最优值不可外推。
- 其余出票/单卡杠杆一并证伪（均双窗口，数字为冻结 canonical，前瞻同向否决或不可验）：①climax_output_divisor 2→1（v2 后只作用于强牛·高潮）——冻结逐笔 +0.206→+0.229、OOS 升，但配对日 cohort 差 train/val/OOS/ALL 的 CI **全部跨 0**、逐月同号仅 0.77、新增票仅 50% 的天为正、最大单日占 36.1%；前瞻 cap5→6/8/10 的 CI 全跨 0 且更多天数变差（11~12 优/16~17 劣），rank6 单独 -0.721、rank 收益非单调。②日内 final_score 排名在选中池无区分度（前瞻 rank1-3 -0.164、rank4-5 -0.475 最差、rank9-10 +0.303，非单调，再证 L-061）。③daily_output_limit 6/8/15 两窗口非单调（再证 L-072④），维持 10。④weak_ice_output_limit 2→4/10 完全 inert（冻结 cap2 下弱势·冰点选中 0 笔，前瞻 ≥70 也无）。⑤关动态软降线：OOS 逐笔 +0.106→+0.063 变差，保留。⑥strong_score_penalty / strong_support_ma5_penalty 归零：冻结完全 inert（当前候选从不触发），属纵深防御，保留。⑦panic 阈值 100→90/80、惩罚 12→20：冻结仅 2 天 ld>100、80-100 区间 0 天，已饱和、中性，保留。⑧活跃档线微调（震荡·活跃 70/74/76、偏多·活跃 70/74）：放松变差或 inert、收紧无候选，72/71.4 已局部最优。⑨weak_regime_score_cap 60→55 在冻结复制出与 weakchg 同款的"弱市反弹"改善（日 cohort +0.061→+0.243），同属冻结假 alpha，且作用分 ≤65 前瞻 run（≥70）不可验，否决；65 无收益。⑩行业分散 _MAX_PER_INDUSTRY 3/8/999 与去惩罚：收紧到 3 明确变差（ALL 逐笔 +0.206→+0.127，印证第 79 轮"误杀"），放松中性偏负，维持 max5、pen{2:5,3:10}。⑪选中池内"新逐卡因子"（pos60 六十日位置、amount_yi 成交额、evidence_quality_score）五分位在 train/val/OOS 全部非单调、Spearman ρ≈0 且翻号（pos60 -0.028/-0.025/+0.064，amount -0.034/+0.016/-0.099），最优分位各段不一致，连单窗口单调性都不满足，选中池内无 limit_up_open_times>0 票；即新日线横截面因子在选中池同样无稳定信息（再证 L-061），不值得进前瞻。
- 永久规则：**(a) 冻结 244d 内含一段"弱市超跌反弹"regime，会让一切"放进更多弱市低分/低 chg20 票"的放松（弱市 chg20 惩罚、weak cap、弱市分数线）在冻结窗虚高；该人群在 2026 真前瞻为负且按 chg20 单调更差。禁止仅凭冻结证据放松任何弱市闸门，必须真前瞻同向；弱市低 chg20=接飞刀的 LIVE 前提在前瞻成立，weak_low_chg20_penalty=12 是被前瞻验证的有效否决，不得再以"超跌反转"名义删改。(b) v2 后 climax divisor 只砍强牛·高潮，"最强日别砍半"逐笔好看但组合层两窗口都不显著、收益靠少数日聚集、日内排名无单调性，不追。(c) 从不触发的单卡惩罚（strong/support）与已饱和的 panic 闸门是纵深防御，不因"当前无效果"而清理；真正绑定的 weak chg20 反而是有效的。(d) 继 L-072 后，出票结构层（除数/上限/冰点限/软降线/单卡惩罚/弱市 cap/活跃线/行业分散/日内排名）也到局部最优，现有日线+市场广度数据下不再有稳健风险调整后收益，下一步只能引新数据维度（分时/盘口/L2/北向，L-065），禁止在同一批旋钮上换名重挖。**
- 复现：`scripts/research_output_structure_forward.py`（前瞻 rank-decay/强牛高潮 top-N）、`scripts/research_output_levers_grid.py`（冻结 canonical 单规则杠杆网格）；佐证日志 `output/research/`：output_struct_fwd.log、output_levers_grid.log、h1_frozen.log/h1_robust.log（强牛高潮除数）、weakchg_deep.log/weakchg_fwd.log（弱市 chg20，含前瞻 chg20 单调梯度）、lastgrid_frozen.log（panic/活跃线/weakcap）、industry_frozen.log（行业分散）、cardfactor_frozen.log（选中池 pos60/amount/evidence_quality 五分位证伪）。
- 相关：L-072（格/分数带/广度/topK 证伪，本条补全出票结构与单卡惩罚层，并为其 (a) 提供 weakchg 具体实例）、L-071（canonical 口径前提）、L-061/L-065（日线横截面 alpha 挖尽、排名无区分度）、L-058（窗口偏差）、L-070（v2）、L-039/L-004（单日聚集伪 alpha）。

## L-074 分时新维度首测：信号日"下午追高"(pm_ret) 在选中池双窗口同向、经济意义明确但配对日 CI 临界，列 live_forward 影子候选、本轮不落地硬否决

- 状态：active（一条"有前景但未达落地门槛"的新数据维度 FINDING + 一组分时特征阴性结果）；生产政策维持 v2 不改。
- 适用：任何想把分时/盘口特征接进选股否决或打分的尝试；尤其"尾盘/下午涨幅、收盘位置、日内波动"类。
- 数据口径（新维度覆盖，先记清）：minute_kbars 中 **15min 密覆盖 2024-02~2026-05（冻结窗全、前瞻仅 2-5 月，约 2599 股，冻结候选匹配率 49.4%，匹配/未匹配净收益 +0.193/+0.219 无覆盖偏差）**；**5min 密覆盖 2026-01-30~09（前瞻窗全、5221 股、匹配 99.6%）**；1min 稀疏 89 天；auction_data 仅 24 天不可用；capital_flow/dragon_tiger 仅 2026 段无法双窗口。把 5min 三根合一根重采样为 15min 等价序列（09:35/40/45→09:45 桶，open=first/high=max/low=min/close=last/量额求和），即可让两窗口特征口径一致。
- 测了什么：对 v2 选中候选，用信号日 15min 等价序列构造 12 个分时特征（隔夜跳空 gap、上午收益 am_ret、下午收益 pm_ret、上午-下午差、振幅 amplitude、bar 波动 rvol、日内最大回撤、上午量占比、VWAP 上方量占比、收盘离高点 close_off_high、尾盘 30 分、量价相关），日度横截面 Spearman IC+三分/五分位+月度同号双窗口筛选。**只有"下午追高"家族（pm_ret 为主，rvol/close_off_high 辅）两窗口 IC 同向为负**；gap/am_ret/am_minus_pm/振幅/日内回撤/量占比/VWAP/量价相关均跨窗翻号或非单调（再证 L-061，且与上一轮 6 个收盘类分时特征阴性一致）。
- pm_ret 机制与增量：pm_ret=信号日 13:15 开盘→15:00 收盘涨幅。五分位 Q4（下午最追高）两窗都最差（冻结 +0.31→Q4 -0.74/胜43%，前瞻 -0.38→Q4 -0.80）。**控制信号日全天 pct_chg 双排序后增量仍在且单调**：冻结中涨档 pm 高 -0.67 vs 低 +0.46、高涨档 -1.04 vs +0.71；前瞻三个涨幅档都是 pm 高更差——不是"当天涨多了"的代理，而是"涨幅集中在尾盘追进收盘"的独立 fade 信号。分格：弱势·活跃/强牛·活跃/强牛·高潮 的 pm 顶档两窗皆毒；偏多·活跃（冻结 +0.54 正）、震荡·活跃/弱势·平淡（前瞻为正）冲突，不可一刀切。
- canonical 终审（生产同构，真实 evaluate_selection_policy 两臂=全卡 vs 排序前剔除追高卡让第 11 名递补，冻结走 _simulate_card 真实因果出场、前瞻 join canonical 净收益；缺 pm_ret 的卡保守保留）：最稳配置=**仅在 {弱势·活跃,强牛·高潮} 格内否决 pm_ret>T，T∈[1.25,1.75]% 为连续高原**。以 T=1.25 为例：冻结逐笔 +0.206→+0.269、胜 .540→.552、PF1.107→1.143、日 cum+1.29→+3.17、MDD 改善，配对 42 日 CI[+0.008,+0.522]（下界微正），砍 67 笔均 -1.04/胜39%；前瞻逐笔 -0.352→-0.249、PF0.833→0.881、cum -3.89→-1.84、MDD -8.26→-6.97、**7 个月全正**，但配对 33 日 CI[-0.004,+0.743] 下界微负；替换机制（被砍 vs 递补）冻结 -1.04/胜39% vs -0.14/胜58%、前瞻 -1.46/胜45% vs -0.10/胜48%，替换增益 +0.90/+1.36pp 但 bootstrap CI[-0.86,+2.62]/[-0.80,+3.47] 跨 0。
- 为何本轮**不落地**：方向、逐笔/PF/MDD、被砍≪递补、控制涨幅后增量、前瞻全月正——这些两窗全部同向；但项目铁律要求"双窗口配对日差 CI 下界都>0 且不阈值敏感"，而 canonical 配对日/替换 CI 下界贴 0（一窗微正一窗微负）、T 相邻档位即转负、冻结分时匹配仅 49%、弱市递补票本身仍为负稀释日级效果。手写 cohort（不递补）此前显示两窗 CI 都>0，canonical 一加"第 11 名递补"就降到临界——正是 L-071 警告的口径差，故以 canonical 为准，判为**经济真实、统计未定论**，不做硬否决、不与显著项捆绑。
- 永久规则：**(a) 分时"下午追高"是日线 alpha 挖尽后（L-065）第一个在【选中池】两窗口同向的新维度信号，方向=尾盘追进收盘者未来 5 日 fade，作用格=弱势·活跃/强牛·高潮，阈值 pm_ret≈1.25-1.75%，复现脚本齐备；它应走 live_forward 影子观测累积，达到 release_gate（≥100 笔、≥20 信号日、前瞻 canary 同向、配对日 CI 下界稳定>0）后再议绑定，禁止现在凭单窗/手写 cohort 落地。(b) 分时特征筛选必须两窗口口径一致（5min 重采样 15min），且先控制信号日全天涨幅再谈增量，否则会把"当日动量"当新因子。(c) 其余 11 个分时特征已跨窗证伪，勿换名重挖。**
- 复现：`scripts/research_intraday_selected_panel.py`（选中池 12 特征面板，5min→15min）、`research_intraday_selected_screen.py`（双窗 IC/分位筛选）、`research_intraday_chase_deep/threshold/conditional/grid/robust.py`（复合/控制涨幅/分格/高原/稳健性）、`research_intraday_pmret_universe.py`（全宇宙 pm_ret 查找）、`research_intraday_chase_canonical.py`（**canonical 终审**，证据 output/research/intraday_chase_canonical.json）、`research_intraday_chase_swap.py`（被砍 vs 递补）、`research_intraday_chase_joint.py`（pm×当日涨幅联合：加 conjunct 使被砍票更毒但样本骤减、canonical CI 仍跨 0，不能救回显著性，停止继续挖阈值以免过拟合）。
- 待 live_forward：把 pm_ret 接进 feature_builder/return_improvement_shadow 做**非绑定影子标注**（production_effect_applied=False，热路径目前无分时数据，需先接 15min/5min 读取），累积弱势·活跃/强牛·高潮 格内 pm_ret>1.25% 的 would-veto 票的真实 5 日净收益，达标后再决定 v3。
- 相关：L-065（须换新数据维度，本条是其首个两窗同向候选）、L-071（canonical vs 手写 cohort 口径差，本条被其拦下）、L-058（窗口/阈值过拟合）、L-072/L-073（日线选股/出票层已局部最优）、L-069（涨停微观情绪择时证伪）、L-061（横截面排名无区分度）。

## L-075 新数据维度解锁后首测：daily_basic(规模/换手/PE)与 limit_up_board 个股封板属性双窗口全部证伪；"极端高换手"毒格已被现有流动性闸门短路，不落地

- 状态：active（FINDING，否定性 + 数据工程解锁）；生产政策维持 v2 不改，无 v3。
- 适用：任何想用估值/规模/换手率/连板高度/炸板/封单额做横截面选股或否决的尝试；评估"辅助表是否够做双窗口"前先查覆盖矩阵。
- 数据覆盖矩阵（本轮先立的前提，冻结=2025-01-15~2026-01-16 共244日，前瞻=2026-02-09~2026-08-05 共117日，≥100/≥80 日才算覆盖）：开工时**只有 daily_kbars、index_daily、stk_limits 真正跨双窗口**；daily_basic 仅冻结、capital_flow 仅前瞻、limit_up_board/dragon_tiger/auction_data/margin_detail 等全部单窗或零星。stk_limits 只有 up/down_limit 涨跌停价（由价格确定性推导，零新信息）；index_daily 仅 000300/000905 覆盖全冻结（其余指数 2025-05-06 起），风格轮动本质是给规模因子择时，低优先。**结论：辅助数据覆盖断档才是"新因子无法双窗口验证"的真实瓶颈，不是没想到因子。**
- 数据工程解锁（幂等、增量、不删旧，已实际写入本地 MySQL）：①`scripts/backfill_daily_basic.py` 回填 2026-01-19~2026-09-08 共 **858348 行/156 交易日**，daily_basic 从此跨双窗口；②`scripts/backfill_limit_up_history.py --start 2025-01-01 --end 2026-03-20` 回填 limit_up_board 冻结窗，成功 **135/244 交易日/16056 行**（其余日因 `state_adapters.py:309` 把 tushare 偶发超长 last_time 直接 str() 超 `tables.py:265` String(8) 整日回滚跳过——数据管道健壮性小 bug，属他人 data-pipeline 范畴，本轮不改，仅记录；不影响 135 日大样本结论）。资金流因 L-064 已全市场证伪方向，不回填、不重挖。
- 全市场 strictly-prior 五分位双窗口筛（`scripts/research_newfactor_fullmarket.py`，T收盘已知、T+1open→T+5close 毛 fwd5 仅用于快速杀因子，缓存 output/research/newfactor_fullmarket.pkl 200万行）：
  1. **规模 log circ_mv 方向两窗反转→否决**：冻结 Q0(小)+1.154→Q4(大)+0.690（Q5-Q1=-0.464、逐月同号0.77、小盘占优），前瞻翻为 Q0-0.372→Q4-0.146（Q5-Q1=**+0.226**、大盘更抗跌）。典型 regime beta，复刻 L-072(a)；极端尾部同样反转（最大5%档冻结-0.43、前瞻+0.27）。
  2. **换手率 turnover_rate 无单调、驼峰→否决斜率**：冻结中段最好(Q2+1.125)、两端差，Q5-Q1+0.027/同号0.46（本就无信号）；前瞻 Q5-Q1-0.092/同号0.29。
  3. **估值 pe_ttm 两窗翻号→否决**：冻结 Q5-Q1+0.392（成长占优），前瞻-0.084；极端尾部两窗差≈0。
  4. **limit_up_board 个股封板属性两窗方向全反转→否决**（仅当日涨停股，冻结n14948/前瞻n11147）：连板高度 limit_times——冻结 1板+2.45 最好、4板-4.42 最差，前瞻反过来 1板-0.91、4板+1.94/5板+1.28（高连板龙头仅稀疏 n90/35 为正）；炸板次数 open_times 冻结 0炸+0.69→5炸+3.83 递增、前瞻无此梯度且多为负；封单额 fd_amount 冻结小封单最好(Q0+2.87>Q2+0.38)、前瞻小封单最差(Q0-1.39)；首次封板时间 first_time——09:30前秒板/一字两窗最强(+1.105/+1.872)但属 T+1 开盘买不进、胜率仅0.40-0.45的彩票尾，14-15尾盘偷封冻结+0.053(持平)、前瞻-2.200(仅前瞻弱、非同向)，中段10-11/13-14档两窗翻号、尾盘-早封逐月同号仅0.62/0.57。全部 regime 依赖，与 L-069 微观情绪证伪一致。
- "极端高换手否决"的生产同构终审（唯一全市场两窗同向的线索，`scripts/research_turnover_veto_canonical.py`，真实 evaluate_selection_policy 两臂=全卡 vs 排序前剔除高换手卡让下一名递补，冻结 _simulate_card 因果、前瞻 join canonical 净，配对日差 bootstrap5000）：全市场层面日截面 topX% 换手桶两窗同向最差且阈值单调（top1% 冻结差-1.39/85%月份为负、前瞻差-0.93；越极端越差）。**但选中池经 v2 流动性/质量闸门后换手分位极少触顶**（冻结选中 max pct0.960、仅15张>0.95；前瞻选中 max0.938、>0.95 为 0 张）：阈值 pct>0.95 时冻结剔15张毒卡（均-3.095/胜0.267、递补+1.317、日cohort +0.0364→+0.0639、配对CI[+0.006,+0.056] 下界微正），**前瞻却 0 剔卡完全空转，无法双窗口验证**；放宽到两窗都剔卡的 pct>0.90，两窗 Δcohort 虽为正(+0.082/+0.035)但配对 CI 全跨0（[-0.034,+0.202]/[-0.062,+0.131]）、逐月正占比仅0.46/0.43；pct>0.88 前瞻翻负(-0.021)、pct>0.85 冻结被砍票均收益转正(+0.163，开始砍赢家)。**非单调、不显著、靠砍正期望票换数字→否决，不落地。**
- 永久规则：**(a) 估值/规模/换手水平/连板高度/炸板次数/封单额/首次封板时间这一族 daily_basic+limit_up_board 横截面因子，在当前两窗口下方向被 regime 主导（2025 趋势上行 vs 2026 震荡走弱，斜率两窗必翻；唯一两窗都强的"秒板/一字"买不进且胜率<0.5），禁止换名重挖；要挖必须先证明它在选中池两窗同向且 canonical 配对 CI 下界>0。(b) 全市场成立的"极端尾部毒格"不等于选中池可改：生产既有闸门可能已把该尾部挡在门外（高换手即如此，前瞻选中池根本到不了 top5%），canonical 终审必须先报告选中池在该因子上的实际分位分布与剔卡数，空转的否决不许落地。(c) 新增辅助因子研究前先跑双窗口覆盖矩阵，单窗覆盖的表只能做探索、不得作为改生产阈值依据（L-071/L-058）。(d) limit_up_board 历史回填受 last_time 超长 bug 污染会整日缺数，复现封板类结论前先 COUNT(DISTINCT trade_date) 确认覆盖。**
- 复现：覆盖矩阵=对 information_schema/各表 `COUNT(DISTINCT trade_date)`；`scripts/research_newfactor_fullmarket.py`（全市场五分位双窗口，删 newfactor_fullmarket.pkl 可重建，扫 daily_kbars 约1-2分钟）；`scripts/research_turnover_veto_canonical.py`（高换手否决 canonical 终审，阈值在 THRS）；日志 output/research/newfactor_fullmarket{,2,3}.log、turnover_veto_canonical{,2}.log、backfill_daily_basic_fwd.log、backfill_limitup_frozen.log。
- 相关：L-064（资金流全市场方向反转，故不回填资金流）、L-069（涨停微观情绪择时证伪，本条补个股封板属性横截面同样证伪）、L-061/L-065（日线横截面 alpha 挖尽、量比类已封死）、L-072(a)/L-073（regime 翻号、出票/单卡层局部最优）、L-074（分时 pm_ret 是唯一两窗同向但 CI 临界的影子候选，与本条互补：一个走分时、本条封死日级估值/封板）、L-071（canonical 口径为政策级唯一依据）、L-062（辅助数据覆盖前提）。

## L-076 第三段真前瞻窗（08-07~09-02，从未分析）复核：v2 未失效；三窗口证明无稳定毒格、"新毒格/状态转移"是跨窗翻号+单日聚集双重伪信号；pm_ret 第三窗验证被分钟覆盖堵死

- 状态：active（验证性 + 否定性 FINDING）；生产政策维持 v2 不改，无 v3。
- 适用：任何想"再找一个 regime×情绪毒格做外科否决"、或用 regime 状态转移（前一日→当日）做择时门控、或想给 L-074 pm_ret 补第三窗的尝试。
- 第三窗来源与可信度：旧 canonical run btr_fa625 止于 2026-08-05；新 run **btr_2bec6fed（03-09~09-02，23765 候选全带净收益）与旧 run 在 22361 个重叠 (日,股) 键上净收益差恒为 0**，证明同一因果引擎的一致超集，可取 08-07~09-02 共 19 交易日作真正未见窗（市场快照由日线广度构建，19 日全有）。
- v1 vs v2（未见窗，生产同构 evaluate_selection_policy 重放+join canonical 净）：v1 n130 逐笔 -0.426/胜.454/PF.808/日cum-8.53/MDD-18.20/出票19天；v2 n95 逐笔 -0.558/胜.442/PF.764/**日cum-8.07/MDD-18.16/出票仅12天**。这是普跌弱市窗，两版都亏；v2 靠门控少出票（12 vs 19 天）使日度 cohort/MDD 略优，逐笔均值反而更低（留下的票在普跌日同样跌）。**结论：v2 未失效，其价值在弱市主动收缩，不在于逐笔选股更准；不要因弱市逐笔为负就回退 v2。** 机会成本拆解：两版共同出票的 12 天选股逐笔完全一致（均 -0.558，override 只在空仓日起作用）；v2 少出的 7 天里 v1 共 35 笔平均 **-0.066/胜.49（近乎打平、略负，含 08-31 +3.04 与 08-27/09-01 各-1.7）**——收缩躲的是近零期望日、方向正确且未系统性错杀正期望票。
- 三窗口格地图（v2 选中逐笔，冻结/原前瞻/第三窗 avg·win）——**没有任何一格三窗同负**：弱势·平淡 冻结-0.66/.53(n17)→原前瞻**+0.32/.64(n74)**→第三窗-4.84/.00(n10)；震荡·活跃 原前瞻**+0.38/.61(n104)**→第三窗-3.54/.10(n10)（冻结选中无此格）；弱势·活跃 +0.07→-0.38→**+0.77/.63(n40)**；偏多·活跃 +0.94→-2.30→+2.76；强牛·高潮 +0.05→-0.06→-1.11。每个看似"新毒格"的格都在另一窗为正，整格否决必砍他窗正期望票（复刻 L-072①）。
- **单日聚集证伪（决定性）**：第三窗两个"灾难格"全部是单日聚集——弱势·平淡 10 笔全在 **2026-08-19**、震荡·活跃 10 笔全在 **2026-08-21**，即这两天全市场普跌、当日 10 张票一起亏（L-039/L-004/L-072 震荡·平淡 07-16 同款单日伪 alpha）。regime"状态转移"分解同理，最负的转移 n 都=5/10 且落在这两天，样本由 output_limit 凑成整十、不具独立性。
- pm_ret 第三窗为何做不了：第三窗选中候选 281 笔，但分钟线 5 月后采集退化——15min 仅 08-03/04、5min 在 08-07 后仅零散 8 天、1min 只覆盖约 300 只**固定样本**（跨各板块、非指数成分，与选中中小盘 08-07~09-02 的 score≥70 候选匹配率仅 **1%**，281 笔只匹配 3 笔）。数据覆盖不足，**不得用 1% 匹配的样本硬造 pm_ret 第三窗结论**；这是数据工程堵点（分钟源 xiaoshi_minute_source 在改），需先把选中宇宙的分钟线补齐到日频全市场，L-074 的 live_forward/第三窗才成立。
- 永久规则：**(a) 三窗口（冻结2025趋势、原前瞻2026震荡、第三窗08-07~09-02普跌）一致表明 regime×情绪格的期望符号由大盘 regime 决定、格级/格转移否决不存在三窗稳定毒格，禁止再以"某格在最近弱市亏"为由整格否决或抬线；判毒格必须同时过三窗同向 + 非单日聚集（亏损分散在≥5 个独立交易日）两关。(b) 评估某格前先按日展开，若该格亏损 n 集中在 1-2 天即判单日聚集伪信号，不进入 canonical 终审。(c) 新 canonical run 与旧 run 重叠键净收益必须逐键一致（差=0）才可作外延窗，否则先排查口径。(d) 分钟/新维度第三窗先查选中宇宙匹配率，匹配率过低（如<50%）直接判数据不足、不得结论。**
- 复现：`scripts/research_third_window.py`（第三窗 v1/v2 对照+格+状态转移，证据 output/research/run3_canonical.pkl、run3_v2_selected.pkl）；三窗格地图由 canon_frozen_v2_selected.pkl/canon_forward_v2_selected.pkl/run3_v2_selected.pkl 现算；run 一致性=对 backtest_candidates⋈backtest_trades 按(日,股)配对 AVG(net_new-net_old)。
- 相关：L-072①（格级否决跨窗冲突、震荡·平淡单日聚集，本条用第三独立窗再证并补"状态转移同样伪"）、L-039/L-004（单日聚集伪 alpha）、L-074（pm_ret 唯一同向影子候选，本条量化其第三窗数据堵点）、L-075（覆盖矩阵/辅助数据瓶颈）、L-071（canonical 口径）、L-058（窗口偏差，第三窗是防过拟合的真正未见样本）。

## L-077 信号新鲜度（重复/连续入选）三窗口证伪；并精确定位 pm_ret 第三窗的分钟数据缺口

- 状态：active（否定性 FINDING + 数据缺口清单）；生产维持 v2 不改。
- 适用：任何想用"该股前几日是否已在候选池/是否连续多日入选"做新鲜度加分或陈旧否决的尝试；以及评估分钟线能否支撑新第三窗。
- 假设：信号日 T 前 k 个交易日内该股出现在 score≥70 候选池的天数 prev_k；首次出现=新鲜突破，连续出现=陈旧/延伸，预期二者净收益有别。三窗口（冻结/原前瞻/第三窗，候选历史分别取 holdout 快照全卡、两个 canonical run 的 backtest_candidates 并集）。
- 证据（v2 选中逐笔，新鲜 prev=0 vs 重复 prev≥1 的 avg/胜）：**方向三窗翻号、各 k 非单调**。prev1：冻结 新鲜+0.252 vs 重复-0.267（新鲜好），前瞻 -0.572 vs -0.173（重复好，翻），第三窗 -0.504 vs -0.719（新鲜略好）；prev3：冻结+0.234 vs +0.087、前瞻-0.284 vs -0.379、第三窗-0.841 vs -0.185（第三窗重复明显更好，又翻）；prev5 冻结重复更好(+0.304 vs +0.171)、前瞻新鲜更好、第三窗重复更好。prev3 逐档（0/1/2/3）每窗都非单调（冻结 +0.234/-0.058/+0.420/+3.14，前瞻 -0.284/-0.041/-0.809/-0.345）。无稳定符号、无单调性，否决。
- 永久规则：**信号新鲜度/重复入选（含连板式"连续 N 日在候选池"）在选中池无三窗稳定信息，禁止换名（"首板入选/老票/持续强势"）重挖；这与 L-061/L-073 一致——经 v2 选出后，任何由历史入选记录派生的横截面标签都不再有单调区分度。**
- pm_ret 第三窗分钟缺口（精确清单，解锁 L-074 的前置数据任务）：5min 在 2026-06（21日/5209 只）、07（23日/5206）仍是全市场；**08 月起变间歇——全市场 5min 仅 08-19/08-20/08-28 三天，09 月退化为约 300 只**；15min 2026-05 后基本停止（07/08 各 1-2 个零散日）；1min 全程只有约 400-560 只固定子集、从非全市场。故第三窗 08-07~09-02 用 5min 最多覆盖 3 个独立日（且 08-19 正是 L-076 的单日普跌聚集日），独立日不足，pm_ret 第三窗不可结论。**要解锁：回填 2026-08-07 起缺测交易日的【全市场 5min】（数据管线 xiaoshi_minute_source 域），回填后重跑 research_intraday_chase_canonical 把第三窗并入，检验配对日 CI 下界能否稳定>0。**
- 复现：`scripts/research_signal_freshness.py`（三窗新鲜度，缓存 output/research/freshness_{frozen,forward,run3}.pkl）；分钟缺口=对 minute_kbars `LEFT(trade_date,7),freq` 聚合 COUNT(DISTINCT code/trade_date)。
- 相关：L-061/L-073（选中池横截面/历史标签无区分度）、L-076（第三窗与单日聚集）、L-074（pm_ret 影子候选与其数据堵点）、L-075（辅助数据覆盖矩阵）、L-058（多窗口防过拟合）。

## L-078 解锁龙虎榜/两融双窗口全量回填后，连同集合竞价一起在生产同构选中池三方向全部证伪；并记录"覆盖不全假阳性"与"事件表过稀"两条数据教训；v2 维持不改

- 状态：active（否定性 FINDING + 数据工程沉淀）；生产维持 v2，不出 v3。
- 适用：任何想用龙虎榜上榜/买卖比、两融融资买入拥挤度、集合竞价（竞价换手/竞价跳空/竞价额/竞价量比）做选股否决或加分的尝试；以及评估"按交易日接口的辅助表"历史回填是否可信。
- 数据工程（本轮把三张按交易日接口的辅助表回填到双窗口，幂等增量、0 删除）：dragon_tiger 冻结 244/前瞻 117 日全跨（28966 个(date,code)）；margin_detail 冻结 244/前瞻 117 全跨（冻结 1217485+前瞻 504071 行）；auction_data(stk_auction) 因 tushare 限速 8-20s/日、circuit_open 瞬时空返回、官方偶发同(code,date)多行，只回填到冻结约 43 日/前瞻约 81 日（部分覆盖，但已足够在选中池做结构性否决，见下）。驱动脚本：`backfill_aux_dataset.py`（通用，经 run_auxiliary_application）、`backfill_auction_direct.py`（直连 stk_auction、按 ts_code 去重、删当日再插、已填充日>5000 行跳过可续跑、空结果退避重试 3 次）。
- 龙虎榜：**全市场"上榜后 fade"两窗同向为真**（冻结上榜 n13397 均-0.470/胜.399 vs 非+0.942，日差-1.38、逐月同号仅.08=92%月份为负；前瞻 n6975 均-1.299 vs 非-0.299，日差-0.91）；榜内买卖比 bs=buy/sell 两窗都是 Q0 最差/Q4 最好（冻结 Qhi-Qlo+1.07、前瞻+1.70）。**但传不进 v2 选中池**（基线冻结 n1010 均+0.206/cohort+0.0364；前瞻 n721 均-0.352/cohort-0.2007）：①一刀切上榜否决，冻结剔18(-0.94)但递补12(-1.645)更差、Δcohort+0.0062/CI[-0.020,+0.033]跨0、逐月.38，前瞻剔7张均**+0.494（赢家）**、Δ-0.0018/CI跨0；②只剔弱势榜 bs<1，冻结剔7(-3.427 毒)、Δ+0.0127/CI[-0.005,+0.034]跨0，前瞻仅剔2张均**+3.491（赢家）**、Δ-0.0033；bs<0.7 前瞻剔到的唯一一张是 +5.824 赢家。全部两窗冲突/CI 跨 0/样本极小，否决。
- 两融：标的 vs 非无差异（日差-0.018/+0.126）。**融资买入额 rzmre 的全市场负斜率是"覆盖不全假阳性"**：前瞻只回填约 60 日时曾见 Qhi-Qlo≈-0.61（高融资买入=拥挤=差），补齐到 117 日后斜率消失为 -0.009（冻结-0.329/前瞻-0.009）；rzmre_norm(买入/余额)两窗都≈0（-0.027/-0.025），rzye_chg(余额环比)两窗翻号（-0.068/+0.325）。canonical 否决同样不过：rzmre top5% 冻结 Δcohort **-0.0215 反而变差**（剔的232张均+0.128 是赢家、递补147张-0.236），前瞻 Δ+0.0724/CI[-0.061,+0.207]跨0、剔的71张均+0.469 仍是赢家；top10% 两窗 CI 全跨0（冻结[-0.10,+0.23]/前瞻[-0.09,+0.18]）、前瞻剔的108张均+0.326 为赢家。否决。
- 集合竞价（部分覆盖：冻结约43日/前瞻约81日，全市场毛 fwd5）："有无竞价数据"事件差冻结+4.13/前瞻+1.56、逐月同号1.00，**但这是可交易性/覆盖伪影**——有 stk_auction 行的都是当日正常可交易票，停牌/代码不匹配的无行且未来收益差；而 v2 选中卡 T+1 open 必可交易、必然都有竞价行，在选中池零区分度，不可用。子集内：log_auc_amt 两窗翻号（-0.22/+0.65，Spearman≈0）、volume_ratio 翻号（-0.21/+0.19）；auc_turn 冻结非单调（Qhi-Qlo+0.19 但 Spearman-0.044）、前瞻+0.62；auc_gap 两窗尾部略正（+0.30/+0.35）但 Spearman≈0.01（仅尾差、非单调），且 auc_gap≈开盘跳空，L-074 已在选中池证伪。canonical 否决（缺竞价数据保守保留）：**auc_turn 对选中池几乎无咬口**——bottom10% 两窗各仅剔2张、bottom5% 剔0张（动量入选票结构性地不在全市场竞价换手尾部，此性质不随覆盖增加改变）；auc_gap bottom10% 冻结剔的5张**全是赢家(均+5.824)、Δ-0.0082 有害**，前瞻剔104(-0.494) Δ+0.0167/CI[-0.087,+0.125]跨0/逐月.43，bottom5% 同样冻结剔赢家、前瞻 CI 跨0。否决。
- 其余事件表评估为"过稀/单窗不可用"：holder_trades（重要股东增减持，冻结628行仅67股/前瞻197行31股）、repurchases（冻结11750行仅50股、前瞻0）、share_floats（冻结207行12股、前瞻0）、block_trades（冻结129行61股/前瞻627行197股）——独立个股数太少或只单窗，无法在选中池做稳健双窗口，不回填不重挖。
- 永久规则：①**龙虎榜全市场 fade 真实存在，但与 L-064 资金流、L-075 换手/规模同一性质——全市场横截面异象经 v2 强势动量+质量筛选后被选择效应抵消甚至反向，禁止再以"上榜=出货/弱势榜=毒"做选中池否决（除非有榜内席位级、且双窗 CI 下界>0 的新机制证据）。**②**任何按交易日回填的辅助表，因子斜率必须在窗口覆盖补齐后复核；覆盖不全（尤其前瞻只填几十日）会制造跨窗假阳性，rzmre 从-0.61 变-0.009 即铁证。**③**"某表有无数据"的事件差在选股系统里几乎必然是可交易性/存活伪影（选中票都可交易→都有数据→零区分度），不得当作 alpha。**④动量入选票在"全市场低位尾部"类因子（竞价换手/换手/融资买入）上结构性缺咬口，这类"否决底部"思路在选中池反复失败，不要再换同义因子。**
- 数据管道已知 bug（属 data-pipeline 域，本轮未改生产代码，仅记录）：state_adapters.py limit_up `last_time` 直接 str() 超 tables.py String(8) 会整日回滚；stk_auction adapter 未按(code,trade_date)去重，官方多行触发 duplicate natural key 整日失败（backfill_auction_direct.py 在脚本侧绕过）。
- 复现：`scripts/backfill_aux_dataset.py`、`scripts/backfill_auction_direct.py`（回填）；`scripts/research_newfactor2_aux.py`（三表全市场双窗口五分位，面板缓存 output/research/newfactor2_aux_panel.pkl，权威日志 newfactor2_aux_now.log）；`scripts/research_aux_veto_canonical.py`（龙虎榜一刀切/bs<1/bs<0.7 + rzmre top5/10% 生产同构终审，日志 aux_veto_canonical_final.log）；`scripts/research_auction_canonical.py`（竞价换手/跳空选中池尾部否决，日志 auction_canonical_now.log）。
- 相关：L-064（资金流全市场反向、选择效应）、L-075（规模/换手/PE/封板证伪、辅助数据覆盖矩阵）、L-074（开盘跳空/分时在选中池证伪、pm_ret 影子候选）、L-061/L-065/L-073（日线横截面 alpha 挖尽、选中池历史标签无区分度）、L-071（研究口径必须与生产同构）、L-058（多窗口/覆盖防过拟合）。

## L-079 解锁 L-077 分钟缺口后，pm_ret 尾盘追高否决经【第三真前瞻窗】翻号证伪，正式退役 L-074 影子候选；v2 维持不改

- 状态：active（否定性 FINDING，关闭一个挂起的 live_forward 影子候选）；生产维持 v2，不出 v3。
- 适用：任何想用"信号日午后涨幅 pm_ret（15:00 收/13:15 开-1）在特定 regime·情绪格内过高→尾盘追高→否决"做硬否决/择时的尝试，以及评估 L-074 遗留影子候选是否落地。
- 数据解锁（完成 L-077 指定的前置任务）：baostock 源对 2026-08-07~09-02 有完整 5min（8 股可行性测试 0 失败）；写 `backfill_5min_codes.py` 只对第三窗 run3(btr_2bec6fed) 全候选 774 只按股幂等回填，共存 704160 行、跳过 1、0 失败、56 分钟。回填后第三窗 1375 个候选对、95 个 v2 选中对的 5min 覆盖率均 100%（每对≥45 根），结论无覆盖伪影。
- 三窗口 canonical（生产同构 evaluate_selection_policy 两臂：全卡 vs 排序前硬否决 cell∈{弱势·活跃,强牛·高潮} 且 pm_ret>T，第 11 名递补；冻结因果出场、前瞻/run3 join canonical 净）：
  - 冻结 244d（旧）：T1.25 逐笔 +0.206→+0.269、cohort 日均 +0.061→+0.137、配对 CI[**+0.008**,+0.522]（下界刚过 0），被砍 67 张均 **-1.04（毒）**。
  - 前瞻 117d（旧）：T1.25 -0.352→-0.249、cohort -0.267→-0.122、CI[**-0.004**,+0.743]（下界刚破 0），被砍 56 张均 **-1.46（毒）**。
  - **第三窗 19d（本轮新，真前瞻）：T1.25 逐笔 -0.558→-0.961（更差）、win.442→.410、PF.764→.617、cohort 日均 -0.673→-0.986，配对 6 变化日 Δ均-0.628、CI[-2.04,+0.72]跨0、better-day.33、月正 0-2；被砍 10 张均 +3.15、win.70（弱势·活跃 +8.01/n4、强牛·高潮 -0.08/n6）——砍的是赢家。**T1.5/T1.75 同向有害（Δ-0.817/-0.536，被砍均 +3.15/+2.79）。
- 判读：被砍卡条件均值从冻结/前瞻的 -1.0/-1.46（毒）在最新真前瞻窗翻成 +3.15（赢家），符号反转且跨阈值一致；尤其"弱势·活跃"格内午后拉升的票在 08-09 窗次日强势反弹（+8%），否决正好砍掉最大赢家。冻结/前瞻那点临界 CI 本就贴着 0，是特定 regime 的样本噪声，第三窗证伪。这与 L-058（多窗口防过拟合）、L-076（毒格/状态跨窗翻号）同一性质。
- 永久规则：**pm_ret 尾盘追高否决（含"午后涨幅过大=追高=次日回落"及其在弱势·活跃/强牛·高潮格内的任何变体）三窗口证伪、正式退役，不再作为 live_forward 影子候选，禁止换名（"尾盘拉升/午后冲高/日内追涨惩罚"）重挖；高 pm_ret 的次日方向是 regime 条件量、无稳定符号。** 至此 L-074 的分时线索全部关闭（其余分时特征 L-074 已证伪，pm_ret 本条证伪）。
- 复现：`scripts/backfill_5min_codes.py --pairs-pkl output/research/run3_canonical.pkl --start 2026-08-07 --end 2026-09-02`（回填，日志 backfill_5min_run3.log）；`scripts/research_pmret_run3_canonical.py`（第三窗终审，日志 pmret_run3_canonical.log）；旧两窗对照 output/research/intraday_chase_canonical.json；第三窗候选/净收益来自 scripts/research_third_window.py 的 load_run3（run btr_2bec6fed）。
- 相关：L-074（pm_ret 影子候选出处、其余分时证伪）、L-077（定位本窗分钟缺口）、L-076（第三窗与毒格翻号）、L-058（多窗口防过拟合）、L-071（生产同构）、L-069（涨停微观情绪择时证伪）。

## L-080 外部指数慢趋势门控（000905 价格 vs MA20/10日动量）三窗口证伪：冻结/前瞻显著改善、第三窗砍超跌反弹赢家而翻号；"急跌豁免"不同步，不落地

- 状态：active（否定性 FINDING，关闭一个看似最有希望的独立数据源择时门控）；生产维持 v2，不出 v3。
- 动机与独立性：生产 `_market_base` regime **只用当日横截面上涨家数 up_ratio（snapshot 无任何指数价格字段）**，L-072③测的广度 ma3/ma5 仍是内部广度；本方向首次用**独立外部数据源** index_daily（000905 中证500 贴近选中中小盘，2023-05 起 801 日三窗全覆盖）构造慢趋势：收盘 vs MA20/MA60、MA20 斜率、5/10/20 日指数收益、20 日回撤。假设慢趋势不像当日广度那样逐日翻号，或能稳健识别"退潮期"收缩。
- 探索层（v2 选中逐笔）：above20（指数在 MA20 上/下）冻结 +0.335/-0.098、前瞻 +0.210/-0.730（上方明显好），**但第三窗硬翻：上方 -2.264/胜.25（8 天见顶回落，含 08-19/21 崩盘）、下方 +2.367/胜.77（4 天超跌反弹）**；ix_ret10 三分位冻结/前瞻单调（越高越好）、第三窗 Q0（10 日最跌）+1.942 最好，同样翻号。
- canonical 全日门控终审（门控日整日不选出、空日记 0；逐笔/日 cohort SLEEVE/配对日差 bootstrap5000）：
  - **above20 门控（只在 MA20 上出票）**：冻结逐笔 +0.206→+0.335、cum+1.48→+4.38，但配对 CI[-0.62,+1.48]跨0、月正4-5；**前瞻 -0.352→+0.210（由负转正）、cum-3.91→+1.52、配对 CI[+0.012,+1.273] 下界>0、月正5-2**；**第三窗 -0.558→-2.265、cum-1.34→-3.03，空出的 4 天恰是 +2.367/胜.77 的反弹赢家，配对 Δ-2.52**。
  - **ix_ret10≥-3% 门控**：冻结 +0.312、前瞻 -0.352→+0.015、CI[+0.018,+1.515]，第三窗却 -0.558→-2.234、空出 3 天 **+4.135/胜.88** 的赢家、CI[-5.77,-2.76] 显著为负。
  - strong_down（双均线下方空仓）冻结空到的是 +0.266 赢家、第三窗空到 +2.367 赢家，两窗有害；dist20≥-2% 前瞻 CI[-0.014] 贴 0、第三窗仅动 1 天。
- 判读：**这是"双窗口会错误放行、第三窗拦下"的教科书案例**——above20/ix_ret10 门控仅凭冻结+前瞻本应落地（前瞻还由负转正、CI 下界>0），但 2026-08 下旬是超跌反弹 regime：指数跌破 MA20、10 日最跌的日子次日反弹最猛，门控正好砍掉最大赢家。顺势/逆势的有效性本身随 regime 切换，MA20 状态无法事前区分。
- "急跌豁免"救不回（关键反证）：试图只空"阴跌破位"、保留"近 3 日急跌 capitulation 反弹"。ret3≤-4% 深急跌在冻结 +1.485/胜.72(n18/3天)、前瞻 +0.253/胜.60(n94/11天) 确同向为正，但**第三窗无此日**；而第三窗反弹赢家（08-24~26）发生在急跌窗口之后、ret3 已修复，被归为"阴跌"，与冻结/前瞻"阴跌该空"矛盾；ret3≤-2% 档第三窗反而是 -2.05 的输家。不存在三窗自洽的豁免阈值。深急跌反弹仅 3+11 个日簇（L-039 单日聚集风险）、第三窗不可验、且方向是"在最恐慌日加仓"无可执行选股动作，不采用。
- 永久规则：**(a) 外部指数价格趋势（价 vs MA20/MA60、指数 N 日动量/回撤）做全日择时门控，与内部广度门控同属 regime beta，三窗翻号，禁止以"趋势向上才出票/跌破均线空仓"及其斜率/动量变体落地；双窗口（含 CI 下界>0）不足以放行，必须第三独立窗同向。(b) 一个门控若在某窗"由负转正、CI>0"而在另一窗砍掉正期望赢家，即判 regime 条件量、不是 alpha。(c) 用"急跌/超跌豁免"修补趋势门控前，必须证明豁免条件在三窗命中同一批赢家；只在历史两窗同向、第三窗 0 命中的，属不可验，不落地。**
- 复现：`scripts/research_index_trend_gate.py`（三窗指数慢趋势分层，缓存 ixgate_*.pkl）、`scripts/research_index_gate_canonical.py`（全日门控终审，日志 output/research/index_gate_canonical.log）；指数源 index_daily 000905.SH。
- 相关：L-072③（内部广度 abstain 翻号，本条换独立外部指数源仍翻号）、L-076（第三窗毒格/状态翻号、08-19/21 与 08-24/26 行情结构）、L-058（多窗口防过拟合，本条是第三窗价值的直接例证）、L-079/L-074（分时门控翻号退役）、L-071（canonical 口径）。

## L-081 板块/行业横截面（动量/广度/涨停拥挤/板块内相对强弱）与 daily_kbars 残余日线列三窗口证伪；北向两表覆盖即死；v2 维持不改

- 状态：active（否定性 FINDING，关闭"板块轮动/拥挤"与最后一批未测日线列）；生产维持 v2，不出 v3。
- 适用：任何想用"个股所属行业的近期动量/当日强度/上涨广度/涨停家数拥挤/板块内相对强弱"做选股否决或加分，以及想再从 daily_kbars 找漏网日线因子的尝试。
- 数据：code→industry 取 stocks 表（112 行业、5527/5527 全覆盖），板块特征由 newfactor_fullmarket.pkl 全市场面板（412 日、毛 fwd5=T+1open→T+5close）按 (日,行业) 现算，三窗＝冻结 2025-01-15~2026-01-16 / 前瞻 2026-02-09~08-05 / run3 2026-08-07~09-02。concept_sector(_stock) 成员表 2026-05 才建、冻结窗缺失，不可用，故用 stocks.industry 标签。
- 全市场三窗快筛（L-065 门槛逐月同号≥0.8，无一达标）：行业当日均涨幅 sec_today 三窗 -0.08/+0.63/**-0.82 翻号**、同号 .62/.71/.50；上涨广度 sec_upfrac -0.16/+0.37/-0.69 翻号；行业 20 日动量 -0.23/+0.73/**-1.71 翻号**；板块内相对强弱 rs5 -0.27/+0.32/+0.12 弱且翻；行业 5 日动量 sec_ret5 冻结 +0.12（平、非单调）、前瞻 +0.96（同号.71）、run3 +0.41（同号 1.00）但 Spearman≈0（.03/.006）、冻结非单调，仍不过门槛；**行业当日涨停家数 sec_nlu：冻结 +0.69（正）、前瞻 -6.77（顶部档 -7.09）、run3 -2.29（负），两近窗同向为负但冻结反向。**
- 生产同构三窗 canonical（base vs 排序前硬否决、第 11 名递补；冻结因果、前瞻/run3 join canonical 净）：①涨停拥挤 top10% 否决——冻结剔 599 张均 +0.214（赢家）、n1010→571、cohort 日均 +0.061→-0.083（Δ-0.152）重创出票，前瞻剔 237 张 -0.693（毒、Δ+0.081/CI 跨0），run3 Δ-0.262 变差；top5% 更极端——冻结仍剔 495 张赢家（Δ-0.092），前瞻 Δ+0.093/CI[-0.20,+0.37]跨0，run3 Δ+0.451/CI[-0.031,+0.99]下界仍破0。②弱势行业动量 bottom10%/5% 否决——冻结剔 +0.158/+1.297 赢家、run3 剔 +2.825/+4.322 赢家，三窗冲突/CI 全跨0。**结论：板块"涨停高潮后崩塌"只在 2026 震荡退潮市成立，2025 强势市拥挤=动量本身、否决会大面积砍掉 v2 选出的赢家并饿毙出票，是 regime 条件量不是稳定 alpha（同 L-080/L-058），双窗规则下冻结反向即否决落地。**
- daily_kbars 残余日线列三窗快筛（补 L-061/065 漏网）：chip_winner_rate 获利盘比例 冻结 +0.12（非单调）/前瞻 +0.56（同号.67）/run3 +0.07（平）、Spearman≈0；profit_efficiency、atr **全空（未计算）**；upper_shadow_count20 冻结/run3 单档常量、仅前瞻有值（-0.27/同号.5）；holder_pct 三窗同号仅 .46/.50/.50、前瞻覆盖仅 33%。全部不达标。
- 北向数据覆盖即死（无需回填即排除）：hk_holdings 全表仅 132 只、冻结 4 日/前瞻 2 日/第三窗 0；hsgt_top10 设计上每日仅约 10 只、冻结窗仅 1 日 20 股；hsgt_flows 是大盘级总量（无 code，属 L-080/L-060 已证伪的 regime beta 择时）。北向个股维度无法做三窗选中池检验，不回填。
- 永久规则：**(a) 板块/行业横截面（动量/广度/涨停拥挤/板块内相对强弱/行业分散已在 L-073）在 v2 选中池无三窗稳定信息，"行业涨停拥挤=高潮崩塌"是 2026 退潮市专属、2025 强势市反向，禁止不做三窗就把近窗规律当 alpha 落地；这与 L-065"板块联动补涨已证伪"、L-080"指数趋势门控三窗翻号"共同关闭板块/择时门控族。(b) daily_kbars 现有列（含筹码分布 chip_winner_rate、holder_pct、上影计数）已逐一筛过，无漏网日线横截面因子；profit_efficiency/atr 是未计算空列，要用先补数据且仍须过三窗。(c) 北向个股级数据当前覆盖不足以研究，hsgt 总量不做选股信号。**
- 复现：`scripts/research_sector_factor_screen.py`（板块八因子三窗全市场快筛，缓存 sector_factor_panel.pkl，日志 sector_factor_screen.log）、`scripts/research_sector_veto_canonical.py`（拥挤/弱势三窗 canonical，日志 sector_veto_canonical.log）、`scripts/research_daily_residual_screen.py`（残余日线列快筛）。
- 相关：L-065（日线横截面/板块联动系统性挖尽）、L-061（价格技术因子）、L-080（外部指数趋势门控三窗翻号）、L-072/L-073（regime 门控/行业分散上限/出票结构）、L-058（多窗口防过拟合）、L-064/L-078（全市场→选中池选择效应）、L-071（canonical 口径）。

## L-082 全库三窗覆盖普查：冻结窗可用数据源已穷尽；唯一漏测的 stk_limits（板型/距涨停）三窗翻号证伪；v2 维持不改

- 状态：active（否定性 FINDING + 数据源穷尽地图，防止后续换名重挖无冻结覆盖的表）；生产维持 v2，不出 v3。
- 动机：L-058~L-081 逐轴证伪后，系统回答"是否还有冻结窗有足量数据、却没筛过的数据源"。对全部 87 张表按日期列统计三窗行数（脚本 `research_coverage_sweep.py`，日志 coverage_sweep.log）。
- 冻结窗（2025-01-15~2026-01-16）行数>1000、可做三窗 canonical 的表及其归宿：daily_kbars（L-061/063/065/081）、daily_basic（L-075）、stk_limits（本条）、limit_up_board（L-075）、dragon_tiger / margin_detail / auction_data（L-078）、minute_kbars（L-074/079）、index_daily（L-080）、stocks.industry 板块（L-081）。**至此全部筛完。**
- 唯一漏测的 stk_limits：仅 up_limit/down_limit 两列，衍生①板型宽度 bw=(up-down)/(up+down) 归并 ST5/main10/gemstar20(20cm)/bse30，②收盘距涨停 dist_up=(up_limit/close-1)。三窗全市场：20cm-vs-10cm 均 fwd5 差 冻结 +0.31、前瞻 +0.17、**run3 -0.57 翻号**；dist_up 五分位 Qhi-Qlo 冻结 +0.449（同号.69）、前瞻 -0.200（.43）、run3 -0.018（.50），且 dist_up 本质是 pct_chg 的单调变换（L-061 已证伪价格动量）。板型 beta 全市场存在但跨窗翻号、选中池已被 quality_cap/score 过滤，不落地。
- 覆盖即死、不回填的表（冻结 0 或单窗/过稀，无法满足三窗 canonical）：capital_flow/concept_sector(_stock)/news_announcement/llm_review_cache/stock_quotes/recommendation(s) 冻结 0（news_announcement 仅 2026-03-10 起、negative 标签全库仅 1114 条≈3.4%）；hk_holdings/hsgt_top10/hsgt_flows 北向（L-081）；institutional_surveys（冻结1120/前瞻342/run3 0，日均≈4 条）、broker_recommends（月度稀疏）、pledge_stats/repurchases/share_floats/stock_fina_indicator/holder_numbers/holder_trades/block_trades 单窗或 run3 0。
- 永久规则：**(a) 选股因子研究只允许在"冻结窗有足量覆盖"的表上做三窗 canonical；冻结 0 / 单窗 / 日均个位数的表先解决覆盖再谈因子，禁止用近两窗规律绕过冻结窗落地（L-058）。(b) 板型（10/20/30cm）与"距涨停距离"无三窗稳定 alpha，后者是 pct_chg 变换，不再重测。(c) 新增数据源要先过 `research_coverage_sweep.py` 的覆盖门：三窗都得有足量选中池交集，否则直接记覆盖即死。**
- 复现：`scripts/research_coverage_sweep.py`（全表三窗覆盖普查 + stk_limits 板型/dist_up 快筛，缓存日志 output/research/coverage_sweep.log）。
- 相关：L-081（板块/残余日线/北向）、L-065（日线横截面挖尽）、L-075（daily_basic/limit_up_board）、L-078（事件三表）、L-061（pct_chg 价格动量）、L-058（多窗口）、L-071（canonical 口径）。

## L-083 信号"自身质量/置信度"轴（数据完整度/真实性/缺失字段数、confidence/setup_quality/独立性/risk_flags）证伪；并记录候选快照持久化 schema 不对称；v2 维持不改

- 状态：active（否定性 FINDING，关闭 meta-quality / per-signal confidence 方向）；生产维持 v2，不出 v3。
- 动机：L-082 穷尽外部数据源后，转向"信号自身可靠性"这一不依赖新行情数据的框架轴——直觉上数据越全、置信度越高、风险标记越少的信号应越可靠。两类字段分别存在于两套快照（持久化 schema 不对称）：A 冻结聚合卡上的 data_completeness_score/data_authenticity/evidence_quality_score/data_quality.missing_fields；B 前瞻/run3 backtest_candidates.signal_json 单策略信号上的 confidence/setup_quality/strategy_independence/risk_flags。
- A 冻结选中池（n=1010，因果净）：data_completeness/evidence_quality 都只有二元、Spearman ±0.04；data_authenticity **常量无区分**；missing_fields 数 nmiss 仅取 {5,6,7}，nmiss=5 +0.388 / nmiss=6 +0.200 / nmiss=7（120 张，12%）-0.219，弱单调但 rho 仅 -0.042。**nmiss 本质是"信号生成当时哪些数据管道已上线"的覆盖伪影**：L-078 已向冻结窗回填 dragon_tiger/margin、L-079 回填 5min，历史"缺失"状态已被当前库污染、不可还原；且 signal_json 根本没持久化这些字段，前瞻/run3 无法对齐，三窗不可复现，判死。
- B 两个 2026 窗（signal_json，选中=run 内全候选 score≥70）：confidence Spearman +0.007/+0.011、risk_flags 数 +0.009/+0.007≈0 且非单调；strategy_independence **常量**；setup_quality 仅二元、rho +0.027/+0.032（高档 +0.22/+0.26 vs 低档 -0.28/-0.34），方向两窗一致但极弱，且 setup_quality 本就是 final_score 的上游输入（再用=重复计数），冻结快照又未持久化、无法三窗。整体无独立信息，即使补冻结持久化也救不活。
- 永久规则：**(a) 信号 meta-quality（数据完整度/真实性/缺失字段数/置信度/独立性/risk_flags 数）在选中池无 |Spearman|≥0.05 的稳定区分度，不作为选股否决/加分；"缺数据=信号差"是管道上线进度的覆盖伪影，禁止用当前库反推历史缺失态。(b) 候选/信号快照持久化 schema 不对称（冻结聚合卡 vs 前瞻 signal_json 字段不同），任何想跨三窗用的卡级字段，必须先确认三套快照都持久化了它，否则在研究脚本里就判覆盖即死，不要做到一半发现对齐不了。(c) 已经喂给 final_score 的上游子分（如 setup_quality/evidence）再做否决属重复计数，除非能证明其残差方向三窗稳定。**
- 复现：`scripts/research_signal_quality_screen.py`（A 冻结因果 + B 两窗 signal_json，自包含）。
- 相关：L-073⑪（evidence_quality_score 冻结五分位已证伪，本条补全同族字段并扩到两窗）、L-082（覆盖门/快照源）、L-078/L-079（回填污染历史缺失态的具体来源）、L-065（选中池横截面无信息）、L-071（canonical 口径）。

## L-084 信号日隔夜跳空 gap（open/前收-1）：唯一通过廉价三窗同号+条件独立初筛的日线特征，在生产同构"真实递补"canonical 下被第三窗翻号否决；并记录评分内部三杠杆因快照 schema 不可三窗

- 状态：active（否定性 FINDING + 一条 L-071 的强例证）；生产维持 v2，不出 v3。
- 背景：L-082 已普查冻结窗数据源穷尽、L-083 记录快照持久化 schema 不对称。本轮先复核"评分内部"三个杠杆，均在数据层不可三窗、不进入检验：①组件聚合权重再校准——回测/纯规则路径（无 agent review）在 aggregator 里被强制固定为 strategy_rule.55/market.20/risk.15/evidence.10，regime 权重被覆盖，且冻结卡 raw_component_scores 只存 evidence、canonical run signal_json 是逐策略单分，缺其余分量，无法离线重算 final_score；②逐策略 strategy_id 毒格——冻结 strategy_signals 匿名无 id（L-072⑤已判），canonical run 每(日,股)仅一行、strategy_id 全同；③单卡策略共识数/信号离散度——canonical run 入库前已把多策略折叠成每(日,股)一行，仅冻结保留多信号，而冻结单窗 n_sig≥3 非单调（n_sig=2 最差）、corr 仅 +0.04，单窗假相。三者要做只能整条重放打分管线且前瞻窗与生产不同构，不满足 L-071，放弃。
- 廉价初筛（手写 cohort，仅探索）：对选中池补算 daily_kbars 残余 OHLC 衍生特征（ivol/atr/bias/rsi/wr/max_dd/chip/上影/量比/换手/gap/收盘位置clr/振幅/ret5/vol20）三窗 Spearman IC + 三分位单调。绝大多数三窗翻号或近 0；**唯一幸存者 gap=信号日 open/前收-1**：IC 三窗全正（+0.055/+0.110/+0.136）、三分位三窗全单调向上（冻结 -0.14/-0.015/+0.773，前瞻 -0.858/-0.488/+0.287，run3 -1.06/-1.03/+0.397），跨 120/71/9 个交易日非单日聚集。
- 条件独立性（看似很强）：gap 与信号日 pct_chg 相关仅 0.28/0.43、与 chg20≈0；**控制 pct_chg 双重排序后"高开优于平/低开"在三窗 9/9 档全成立**，控制 chg20 后 8/9 成立；gap>0 vs gap≤0 简单拆分三窗逐笔 +0.557/-0.053、+0.250/-0.641、+0.081/-0.799，0 为天然非拟合阈值。经济叙事（隔夜仍敢高开=真买盘 conviction）成立。
- 但两道稳健性检查已现裂痕：①regime 格内翻号——冻结"强牛·活跃"高开 -0.197 反不如平低开 +1.248，run3 唯一足量格"弱势·活跃"高开 +0.384 也不如平低开 +0.981（run3 总效果靠格间 Simpson 构成）；②日聚集——冻结配对日 59 正/60 负近掷币、前 3 日贡献 54%，前瞻前 3 日贡献 74%，run3 日配对总和为负。
- **生产同构 canonical 终审（硬预过滤 gap≤thr 等价硬池否决，由真实 evaluate_selection_policy/_run_arm 自然递补下一张卡，不人为留空）——决定性否决，thr=0**：冻结逐笔 +0.206→+0.436、日cum(SLEEVE)+1.29→+13.48、MDD -9.57→-5.91、配对日差 **CI[+0.155,+0.870] 下界>0**、月正 11/13（强）；**前瞻仅 -0.352→-0.106（仍负）、cum -3.89→-3.01、配对 CI[-0.452,+0.549] 跨 0 不显著**；**第三窗翻号：逐笔 -0.558→-0.565、cum -1.35→-2.48 反而更差、日配对 Δ-0.578**（超跌反弹日里 gap≤0 的反而是反弹赢家，剔掉后递补不上、组合更差）。thr=-0.01/-0.02 更弱或反向（thr=-0.02 冻结砍到 +0.694 的赢家）。
- 关键教训（L-071 直接例证）：**手写 cohort"剔掉就留空"把 gap 前瞻虚高成由负转正(+0.25)、run3 虚高成 +0.08；一旦让生产代码按分数递补真实候选，前瞻增益缩到不显著、第三窗直接翻负。** 廉价三窗同号+控制动量 9/9 同号+天然阈值，全都不足以放行；软重排序杠杆在 v2（每日极少>10 候选）inert，regime 条件化也被第三弱势窗翻号。
- 永久规则：**(a) 信号日隔夜跳空/开盘强弱（open/前收、距涨停开盘、集合竞价跳空同族）不得作为选股硬否决或加分落地：它在选中池的表观优势=格间 regime 构成(Simpson)+手写留空偏差，真实递补下第三窗翻号。(b) 任何特征即使过了"三窗 IC 同号+三分位单调+控制已知动量后仍成立+天然阈值"这一整串廉价初筛，仍必须过生产同构【含候选递补】canonical 的三窗配对 CI 下界>0；手写 leave-empty cohort 只能用于预筛、永远不能作为落地依据（再次固化 L-071）。(c) 评分内部（组件聚合权重/逐策略标签/单卡共识数）在当前持久化快照 schema 下不可三窗复现，禁止凭单窗或两窗改这些旋钮；要改须先改造快照持久化全分量并证明三窗可对齐。**
- 复现：`scripts/research_selected_daily_feat_screen.py`（残余日线特征三窗 IC/单调扫描）、`research_signal_consensus.py`（共识数，证明 run 端折叠）、`research_gap_robust.py`（gap 条件独立/格内/聚集）、`research_gap_levers.py`（手写留空杠杆，展示虚高）、`research_gap_canonical.py`（真实递补 canonical 终审，结果 output/research/gap_canonical.json）。
- 相关：L-071（canonical/递补口径，本条是其最直接例证）、L-058（多窗口防过拟合）、L-080（外部门控第三窗翻号，同型）、L-083（快照 schema 不对称，本条补全评分内部三杠杆不可复现）、L-081（残余日线列已扫，gap 为其漏网且终审证伪）、L-061/065（选中池横截面无 edge）、L-073（出票结构/日内排名 inert）。

## L-089 LIVE 聚合路径上的三层"末端反转/非龙头"毒区：强势多头发散、长周期 RSI 低位、短线龙头低分，软 cap 重排序把 top30 WR +8.3pp（生产yaml权重）且零整票剔除

- 状态：active（LIVE 已结算路径的正向 FINDING，已落地生产 12 个 strategy.yaml，2026-09-13 随 `feat/strong-bull-ivol-veto-v3` 合入 `main`）；与 L-058~L-084 的"冻结三窗证伪"轨道互补——本条用的是 LIVE 真实已结算推荐（去重 241、已结算 205），仲裁的是生产聚合排序而非全市场因子。 **合并时修订（2026-09-13）：规则随 `feat/strong-bull-ivol-veto-v3` 合入 `main` 后，`backend/skills/*/strategy.yaml` 对三层毒区 phase 名命中 **12/13** 个文件，"已落地"声明成立；但本条头条 "+8.3pp" 只在含 `historical_reconstruction` 的汇总上成立，canonical `live_forward` 层增量为精确 0（分层审计见 L-096）。故本条只背书"规则已落地"，不背书该收益数字。**
- 三层毒区（已结算 205，全样本 WR45.9/avg-0.72）：①`dsa_trend_score==30`（=trend_status 强势多头/均线完全发散）n15 WR20.0/avg-3.21，逐月 25/0/16.7/33 全差，形态最强实为延伸末端反转，cap58；②`rsi_24∈(0,48)`（中期趋势偏弱、反弹缺支撑）n29 WR34.5/avg-1.97，对照 rsi24>=56 n108 WR53.7/+0.19，cap58；③`shortline_leader_score∈(0,35]`（非板块真龙头缺接力）在前两层残差上仍单调、对照 >52 n75 WR53.3/+0.20，温和 cap62。三层均 soft（hard_veto:false），只把毒区票排到真龙头之后。
- 金标准（对每笔 rec×背书策略真实 run_strategy 取新鲜分、**逐策略权重直接取 run_strategy 返回的 yaml weight**——生产 `aggregator._compute_strategy_rule_score` 用 signal['weight']，不是任何离线硬编码字典）反事实（当前 yaml 权重）：top 半区 46.7→48.3、top40 47.9→52.1、**top30 48.6→56.9（+8.3pp）**，hard_veto 整票剔除 0。三套权重（HEAD/旧PROD/当前yaml）下每个口径都为正、top30 治疗后收敛到同一 56.9，证明增益不依赖权重调参。收益集中在 top40/top30（生产每日只取最前几只）。
- 权重口径坑：离线若用过时硬编码权重会得到偏乐观数字（旧字典口径 49.2/55.2/58.3）；stored brk 里的 weight 是推荐当时的冻结值，又与当前 yaml 不同。**离线评估一律用当前 run_strategy 返回的权重。**
- 停在三层防过拟合：剥净后残差基线已升到 49.6/+0.21；第四层候选（price_volume_fallback 月度反转、放量上涨/high_volume_days 不在白名单且桶小、中单流入非单调、breakout60/上影/broker_rec 小桶疑已被捕获）全部否决。
- 永久规则：**(a) LIVE 排序优化优先用 soft score_cap 重排序而非 hard_veto 整票杀——主线充足时毒区自然落选、主线不足时仍可补位，下行可控。(b) 一个毒区要同时满足"逐月无强势月 + 跨 regime 同向 + 与已落地因子正交"，且必须在剥掉前序毒区的残差上仍成立才算增量。(c) 阈值/成员集用反事实金标准选（≤35 vs ≤40、full7 vs 去 small-cap、cap58/60/62），不看单桶边际 WR 就拍板。**
- 复现：离线 `/tmp/live_dedup_data.json`（241 笔）、`/tmp/live_gold_wcmp.py`（base/treat 金标准，yaml 权重）、`/tmp/live_gold_w3.py`（三套权重稳健性）、`/tmp/live_gold4.py`（四向 guard 对比）、`/tmp/live_lomo.py`（逐月留一月稳健性：top30/top40 无任何月份变差）、`/tmp/rebuild_poison_front.py`（幂等重建）；报告 `docs/LIVE路径仲裁-三层毒区相位排序纠错-2026-09-12.md`。
- 相关：L-090（让本条真正生效的 phase 排序/白名单/缺字段机制）、L-091（金标准 vs 冻结分、小样本 veto 翻案）、L-071（canonical 口径）、L-073（出票结构/重排序杠杆）。

## L-090 策略 phases 是"首个 when 命中即 break"：新增软规则必须置 phases 最前、用 not(hard_veto) 让位、对缺字段加 >0 守卫；evaluator 白名单外字段静默 False

- 状态：active（引擎机制 FINDING，解释了为何"写了规则却不生效"，已据此修正 L-089 落地方式）。
- 首命中 break 陷阱：`strategy_runner` 对 phases 从上到下找第一个 when 为真者、命中即 break、只应用一个 phase。把新软 cap 按惯例插在 setups 前（phases 末尾）会被更早的宽松软 cap（弱市降权 cap68、趋势跟踪 cap100）抢占——L-089 三层最初因此大量不生效（强势 16 中 7、RSI 41 中 15、leader 34 中 24 被抢占），"对每策略取 min(各 cap)"的离线算法会高估（预测 52.5 实际 50.0）。**新增 phase 若要优先，必须显式放到 phases 最前。**
- hard_veto 让位：前置软 cap 会反过来抢到既有 hard_veto 前面、架空核心风控（raw 纯条件金标略优但非法覆盖 532 处 veto，多为 high-range 弱市追高否决）。规则：**新软 phase 的 when 必须 `and not(<每个既有 hard_veto 的 when>)`，保证永不覆盖绝对否决；普通软 cap 之间交错顺序差异仅几分、可不让位。** 改共享引擎做"两遍扫描 veto 优先"会改动 125 处现有行为，否决，只在 yaml 内局部 guard。
- evaluator 两个静默陷阱：①`ALLOWED_NAMES` 白名单外的名字（如字符串字段 trend_status/ma_alignment/volume_status）raise 后被 `evaluate()` 静默吞成 False，规则永远不命中且不报错——必须改用白名单内数值字段（dsa_trend_score==30 严格替代 trend_status=='强势多头'，先验证枚举一一对应、零 null）。②缺失字段被 `_coerce(None)=0.0`，"X<=阈值/ X<阈值"类条件会把缺数据误判成最低值而误触发；生产稳健写法是 `X > 0 and X < 阈值`（真实 LIVE 三字段零缺失，但两个回归测试 fixture 不设字段即暴露此问题）。等值条件 `X==30` 对缺失天然安全。
- 永久规则：**(a) 改任何 strategy.yaml 的 phases 前，先确认引擎是"首命中 break"还是"全量叠加"；要让某 phase 优先就放最前，并离线逐笔统计它被更早 phase 抢占的比例。(b) 任何前置/新加软 cap 必须对同策略全部既有 hard_veto 做 not(...) 让位，并逐笔验证"我首命中时后续无 hard_veto 命中"的风险数=0。(c) when 里只用 evaluator 白名单内字段，字符串枚举先找对应数值分；所有"小于/低于阈值"条件对可能缺失的字段加 `>0` 数据有效性守卫。**
- 复现：`/tmp/live_faithful_sim.py`（冻结分首命中模拟，暴露抢占）、`/tmp/live_phase_preempt.py`（抢占诊断）、`app/engine/{strategy_runner,evaluator}.py`。
- 相关：L-089（被本机制救活的三层毒区）、L-091（冻结分与真实 run 的分歧）、L-071（口径必须与生产同构）。

## L-091 离线评估必须用"真实 run_strategy 金标准"而非历史冻结分；小样本 hard_veto（n=2 WR0%）会被去重大样本（n=16 WR56%）推翻

- 状态：active（方法 FINDING + 一条小样本风控翻案）。
- 冻结分歧义：recommendations 里逐策略 brk 分数是**历史各版本冻结输出**，不是当前 yaml 重算结果；用 min(冻结分, 新 cap) 或"冻结分首命中"模拟新规则，会与"当前 yaml 首命中"不一致（本轮 33 处），且偏乐观。**权威做法是金标准：对每笔 rec×每个背书策略用当前代码真实调用 `run_strategy` 取新鲜分**（StrategySkill 是 frozen dataclass，做变体用 `dataclasses.replace(sk, contract=con)`），彻底绕开冻结分歧义。本轮最终数字一律以金标准为准。
- 小样本 hard_veto 翻案：DSA 旧「资金背离否决」证据仅 n=2/WR0%；去重 241 大样本复核资金背离 n=16 **WR56.2%**、主力共振 n=38 WR52.6/+0.85，方向反了（都是正 alpha），遂删除该 hard_veto。hard_veto 是整票杀、代价最高，最不该由个位数样本立。
- 永久规则：**(a) 评估策略改动对历史推荐的影响，必须用当前生产代码逐笔真实重跑（金标准），禁止用入库冻结分做 min/首命中推算并据此下结论。(b) 任何 hard_veto 立项要求足量去重样本 + 逐月/跨 regime 一致；个位数样本（n<~10）只能做观察标记、不得整票否决，已立的小样本 veto 要在样本扩大后主动复核翻案。(c) 去重口径按生产 `(trade_date,code)` 同 code 合并，未去重的重复推荐会同时虚增样本、扭曲 WR。**
- 复现：`/tmp/live_gold_wcmp.py`、`/tmp/live_gold_w3.py`、`/tmp/live_gold4.py`（金标准，权重取 run_strategy 返回值）；DSA strategy.yaml 原位保留资金背离翻案注释。
- 相关：L-089/L-090（同轮落地与机制）、L-071（生产同构口径）、L-058（多窗口/样本量防过拟合）。

## L-092 三层毒区参数平台稳健性确认；三个后续杠杆（chip/dsa 归零、强势 hard_veto、breakout60 加分）逐一证伪——边际 churn 不落地

- 状态：active（否定性 FINDING + 已上线参数的稳健性背书）；生产维持 L-089 三层毒区现状，本轮不改任何生产策略。
- 平台扫描（内存构造参数化变体跑金标准，不动文件）：rsi 阈值 48 落在 48–52 平台（g30 同为 56.9）、leader 阈值 35 落在 33–38 平台中央、毒区 cap 58/62 落在 55–58 平台、强势 cap 在 48–58 完全无 flip——**已上线参数都在平台而非刀尖，前向 OOS 稳健，无需调参。**
- 证伪①chip/dsa 权重归零：chip 唯一背书 0/3 全亏、dsa 无 HQ 组 WR31 看似该砍，但金标准 flip 显示归零只是"移出 1 输家+1 中性、却放进另一输家 -3.09"的边界 churn（全局 +0.8pp=1 票噪声），不是干净的赢家替换；**判据：权重/阈值改动必须看 top 集合的逐笔进出，净换入赢家/换出输家才算 alpha，只动 1–2 张边界票且含换入输家=过拟合，不落地。**
- 证伪②强势毒区改 hard_veto：会整票剔 16 张，其中误杀 3 个赢家（+5.79/+8.99/+1.0），g30/lomo 反降；soft cap58 在 48–58 任意档结果相同。**再次固化 L-089：末端反转毒区用软降权、不用整票否决，给少数真突破留活口。**
- 证伪③breakout60 正向加分：全样本 breakout60=True n21 WR62/+1.72 vs False WR44/-1.00 看似强正 alpha，但卡级 +4 模拟的增益来自绕过 phase cap（不该顶破毒区）；按生产真实路径在 scoring.rules 逐策略 +4（L122 min(score,cap) 之前、被毒区 cap 罩住）后只剩全局 g30 +1.4（1 票）、g40/LOMO/逐月全不变，为 1 票动 10 个 yaml 不划算。**判据：卡级/聚合层模拟出的增益必须用"能真正写进 strategy.yaml、且不绕过 score_cap"的实现复算一遍，复算后增益消失即证伪。**
- 成员集复核：S8/R7 被排除的声明式策略在对应毒区队列零背书（limit-up/overnight/small-cap/weak 等），high-position 是 imperative 无 strategy.yaml 无法加 phase，weak-market rsi 仅 n1——成员集完整无遗漏。
- 永久规则：**(a) 已上线规则要做参数平台扫描（±2~4 档），落在平台中央才算稳健、落在单点尖峰要回退到平台中心。(b) 任何后续杠杆先看 top 集合逐笔 flip 与逐月 LOMO：换入输家或仅 1 票 churn、LOMO/逐月不升的，一律不落地，无论全样本单桶 WR 多好看。(c) 聚合层/card 级"如果加 X 分"的模拟只用于预筛，落地前必须等价改写到 strategy.yaml 评分路径并保留 score_cap 约束再复算。**
- 复现：`/tmp/live_sens.py`（阈值/cap 平台）、`/tmp/live_wgrid_iso.py`+`/tmp/live_wgrid_lq.py`（chip/dsa 权重网格与逐月）、`/tmp/live_strong_scan.py`（强势强度/hard_veto）、`/tmp/live_breakout_boost.py`（卡级）与 `/tmp/live_bk_impl.py`（忠实 yaml 实现复算，证伪）。
- 相关：L-089（被背书的三层毒区）、L-090（phase/cap 机制）、L-091（金标准口径）、L-058/L-071（多窗口与生产同构防过拟合）。

## L-093【正面 FINDING，已落地 v3】强牛 regime × 高特质波动 ivol20 横截面尾部硬否决+自然递补：三窗口生产同构 Δcohort 全正；首个通过"含真实递补 canonical"的日线横截面风险否决

- 状态：active（正面 FINDING，production_selection 升 v3 并设为默认；v1/v2 artifact 保留可复现）。
- 因子构造（非存量列、可从日线严格自构、2021 起全覆盖、T 收盘可得无前视）：ivol20 = 个股日收益 r=pct_chg/100 对中证500(000905.SH)收益 m 做 20 日滚动回归 beta=Cov(r,m)/Var(m)（min_periods16）后的残差 e=r−beta·m 的 20 日标准差，即剔除市场 beta 后的**个股特质波动**；落库为 daily_kbars.ivol20（`scripts/backfill_ivol20.py`，月分块幂等，挂在 backfill_daily_bars 末尾增量），决策时取**当日全市场横截面 pct rank**（`app/services/risk_features.py`；绝对阈值跨日漂移 0.025~0.045 不可用，必须横截面分位）。规则：仅当决策时 `_market_base(market_snapshot)=="强牛"`，把 ivol20_pct≥0.80（top20%）的候选硬剔、由其后按 final_score 的下一名自然递补（不空仓、不整日 abstain）。
- 与既往证伪的显式切割（务必区分，勿当重复重测）：①**不是 L-080 指数趋势择时门控**——L-080 用外部指数价格趋势决定"整日是否出票"，在 W3 超跌反弹日空掉最大赢家而翻号；本规则只用决策时内部广度 regime 标签决定"在哪些日子做横截面剔除"，强牛日照样出票、只换票，且 W3 为正（+0.363）不翻号。②**不是 L-081 的存量列筛查**——L-081 只筛 daily_kbars 已存储列；ivol20 是用 pct_chg+指数新回归构造的衍生因子。③**不是 L-084 廉价初筛里的 ivol**：那是在 v2 选中池上做"不分 regime 的 Spearman IC + 三分位单调"，实测 IC −0.026/+0.012/+0.056 翻号、三分位('.','UP','.')非单调被正确否决；本规则是**全市场日截面分位 × 仅强牛 × top20% 尾部 × 真实递补**，非线性、regime 条件化——不分 regime 的一刀切在 W1 反而有害（强趋势牛市高波动是领涨赢家），这正解释了线性筛查为何看着弱。同数据、不同假设，是干净对照而非矛盾。④同族 carrier（总波动 vol20/MAX1/偏度 skew/60 日动量）做同样门控更弱或会砍到 W1 正期望票，ivol 机制最干净。
- 三窗口生产同构终审（**用真实生产代码** evaluate_selection_policy：base=v2，对照=给同一批卡附持久化 ivol20 分位后跑 v3，apply_pool_rules 内部否决+自然递补；冻结 holdout 用 _simulate_card 因果出场，前瞻/第三窗 join canonical run 净收益；脚本 `scripts/verify_v3_production_canonical.py`）：
  - 冻结 W1（244d，n1010）：cohort +0.0364→+0.1110，**Δ+0.0746**，PF1.11→1.17，被砍 93 张均 −0.296、递补 86 张均 +0.848；配对日 CI[−0.012,+0.166]（下界微破 0，见弱点）。
  - 前瞻 W2（n721）：cohort −0.2007→−0.0579，**Δ+0.1429**，PF0.83→0.88，配对日 CI[+0.006,+0.298] **下界>0**，被砍 54 均 −0.726、递补 52 均 +0.746。
  - 第三 W3（n95）：cohort −0.4247→−0.0622，**Δ+0.3626**，PF0.76→0.91，被砍 10 均 −3.156、递补 10 均 +0.288。
  - 三窗 Δ 全正、被砍组三窗全负、递补组三窗全正。研究手筛口径（top20%、强牛）为 +0.079/+0.155/+0.288，生产值与之吻合（差异来自生产回填用 120 日 warmup、早期稀疏日覆盖更全）。
- 稳健性（研究阶段全部通过）：5 种构造（20/30/40 日窗 × 中证500/沪深300/等权市场）强牛门控下 Δcohort **15/15 全正、被砍单元 15/15 全负**，原始 20 日×中证500 综合最优；三窗合并日 bootstrap CI[+0.059,+0.295]、分层 block-bootstrap CI[+0.088,+0.490]、P(Δ>0)=1.000；阈值 0.75–0.80 为高原；ivol 分位与 final_score 相关仅 −0.031、在每个 score 档内高 ivol 都更差（85+档差 −1.42），不与评分冗余；76–88% 强牛出票日触发、砍 25–29% 强牛卡；W1 被砍约 95 张散在约 50 个交易日、非单日聚集。持久化值与研究面板逐格 corr≈1（max|diff|5e-7，仅 round6 误差）。
- 机制（为何只在强牛、为何是左尾）：生产为非对称因果出场（+6% 止盈/移动止盈截断赢家、−4.5% 止损+隔夜跳空放大输家，冠军基线亏损集中在 stop_loss_gap）。强牛高潮单元追的是高 beta 高弹性票，其中**剔除市场 beta 后的个股特质风险**最高的一档，次日个股层面崩塌/跳空止损概率显著更高（全市场 Q1→Q5 的"5 日内≤−5% 大亏率"三窗单调 4%→23%/14%→35%/4%→26%）；弱市/偏多/震荡里高 ivol 反而常是超跌反弹弹性来源，故必须强牛门控。
- 诚实残留弱点（落地时一并记录，不夸大）：①W1 单窗配对 CI 下界 −0.012 略破 0，强证据主要靠三窗同向 + W2 CI 严格为正 + 合并/block bootstrap；②W3 仅 3–4 个改动日、n=10，单窗不显著（CI 下界贴 0）；③规则只在强牛生效（1826 选中卡里约 587 为强牛），对非强牛出票零影响；④本地库 2025-02 前日线覆盖稀疏，冻结窗最前几周 ivol 覆盖低（缺字段的卡保守不剔，不影响 v1/v2 行为）。
- 永久规则：**(a) 日线横截面并非全部穷尽——L-061~L-085 证伪的是"存量列 + 不分 regime 的线性/单调关联 + 整日择时门控"；用日线自构的衍生风险因子（对基准回归取残差）、做"regime 条件化 + 极端尾部 + 真实递补"仍可能有 edge，但必须过含候选递补的三窗生产同构 canonical（L-071/L-084 终审口径），廉价 IC/三分位同号不足为据。(b) 风险否决优先用"全市场当日横截面分位"而非绝对阈值（跨日分布漂移）；缺该字段的卡保守放行，保证旧版本逐位可复现。(c) 新版本策略 dataclass 新规则默认必须关闭，仅在新 version JSON 打开，v1/v2 artifact 永不改，loader 显式放开版本号。**
- 复现：`scripts/research_anomaly_factors.py`（异象族面板+三窗快筛）、`build_ivol_variants.py`（5 构造）、`research_risk_regime_diagnose.py`（regime×ivol 交叉，定强牛门控）、`research_riskveto_canonical.py`（手筛终审）、`research_riskveto_pooled.py`（合并 bootstrap）、`verify_v3_production_canonical.py`（**生产代码 v3 三窗终审**，结果 output/research/v3_production_canonical.json）；生产：`app/services/risk_features.py`、daily_kbars.ivol20 列 + `scripts/backfill_ivol20.py`、`app/engine/{production_policy,aggregator}.py`、两咽喉 `services/runs/stages/adapters.py` 与 `services/backtest/policy_experiment.py`、policy artifact `app/policies/production_selection.v3.json`、测试 `tests/test_strong_high_ivol_veto.py`。
- 相关：L-070（唯一稳健胜利同为负向否决/硬排除）、L-080（指数趋势择时门控翻号，本条与其切割）、L-081（存量列挖尽，本条是新构造衍生因子）、L-084（隔夜 gap 真实递补终审翻号 + 廉价 ivol 线性筛查证伪，本条用更锐利的条件化尾部假设通过同一终审）、L-071（生产同构/真实递补口径）、L-065（日线横截面"穷尽"结论的边界）、L-058（多窗口防过拟合）、L-061（价格动量/总波动线性轴证伪）。

## L-094 对 L-093（v3 强牛高 ivol 否决）的独立终审背书：政策级真实代码三窗复现 + 月 block bootstrap 合并显著 + 尾部有界非对称 + live 数据就绪与回退判据

- 状态：active（独立复核 FINDING，结论与 L-093 一致：支持默认 v3，但给出单窗弱点、尾部标尺与 live 回退条件）；本轮不改任何生产代码/政策（v3 已由并行线程落地为默认），只新增两个只读复核脚本与本条。
- 复核动机：L-093 由作者自证并切默认，需用"另一条独立路径、直接加载真实 v2/v3 政策（非研究重构，符合 L-088 金标准）"终审，重点回答三问：①三窗是否真同向、②合并显著性能否扛住同月日相关（block bootstrap）、③最坏单日/途中逆向是否有界。
- 政策级复现（`scripts/research_v3_policy_audit.py`，冻结走 `_run_arm` 自动注入 ivol、前瞻/第三窗给真实卡 `attach_ivol20_pct` 后走真实 evaluate_selection_policy，thr=0.8）：逐笔等权 冻结 +0.2061→+0.3077(n1010→1003)、前瞻 −0.3522→−0.2447(n721→719)、第三 −0.5580→−0.1955(n95)；日 cohort(SLEEVE) 累计 +1.29→+4.42、−3.89→−1.18、−1.35→−0.21；被砍票三窗均负（−0.296/−0.726/−3.156）、递补票三窗均正（+0.848/+0.746/+0.288）。与 L-093 数字吻合（差异仅回填 warmup 口径），证明非研究重构假象。
- 阈值敏感性（0.70/0.75/0.80/0.85/0.90，同脚本）：方向在所有阈值×三窗全正（非 knife-edge、非翻号），但**没有任何单一阈值让三个单窗配对 CI 下界同时>0**——0.70 让冻结显著(CI[+0.13,+1.07]、月正0.85)却打坏前瞻/第三窗，0.85/0.90 衰减（0.90 冻结递补均−0.604、月正0.38）。**0.80 是最佳平衡（前瞻/第三窗 CI 下界>0、冻结仅微破），落在 L-092 所说的高原中央，无需调参。**
- 合并显著性与尾部（`scripts/research_v3_tail_pooled.py`）：三窗合并 76 个变动日，日Δ均 +0.550，普通 bootstrap CI[+0.188,+0.920]、**按月 block-bootstrap（整月重采样，扛同月日相关）CI[+0.218,+0.836] 下界仍>0**，月正 0.737（14/19 月）。分窗：冻结 46 变动日 Δ+0.396、普通/block CI 均微跨0（[−0.046,+0.849]/[−0.039,+0.813]）、月正0.69，拖累集中在 2025-04-10(−4.88)、04-14(−2.20) 两日；前瞻 27 日 Δ+0.619、block CI[+0.298,+0.880] 下界>0；第三窗 3 日全正零负日、CI[+0.299,+3.394]。**尾部有界且非对称**：最差单日 −4.88pp vs 最佳 +5.72pp；累计日 cohort 差 +18.2/+16.7/+6.9pp，途中最大逆向偏移仅冻结 −7.68pp（最终回正）、前瞻 −2.21pp、第三窗 0。
- 情绪定位（强牛内部按 sentiment 分解变动日）：收益集中在**强牛·高潮**（冻结 36 日 23好/13坏 Δ+0.476、前瞻 22 日 12/10 Δ+0.734、第三窗 3 日全好），强牛·活跃近掷币（冻结 10 日 4/6 Δ+0.109、前瞻 5 日 Δ+0.115）。经济上自洽（强牛高潮的高特质波动彩票票次日崩塌概率最高）；但活跃样本过小（10/5）、第三窗无活跃变动日，**不再叠加"仅高潮"二次条件——那是在已欠功效数据上再加自由度，属过拟合，保持对全部强牛生效。**
- live 数据就绪核查：daily_kbars.ivol20 已回填至 2026-09-11（最新日线日），近月每日 5190+/5546 ≈94% 覆盖（缺口为新股/北交所，本就排除），冻结窗 2025-02 前稀疏（缺字段卡保守放行=v2 行为，已在 L-093 记录）；两咽喉（live adapters / 回测 policy_experiment）均会附 ivol20_pct，**2026-09-14 起 v3 会在强牛日真实触发，无静默失效**。
- 诚实弱点（维持 L-093 披露，不夸大）：①冻结单窗配对 CI 下界微破 0（−0.046），单窗显著性靠合并 block bootstrap + 前瞻/第三窗补；②第三窗仅 3 个变动日、n=10，单窗功效弱；③规则只在强牛生效，对非强牛零影响。**与 L-080/L-084 的本质区别：那些是"某窗方向翻负"（regime flip），本规则无任何一窗点估计变负、被砍组三窗全负、合并 block CI 严格为正，故判为"真实但欠功效"而非"翻号假阳性"，支持保留默认 v3。**
- 永久规则：**(a) 作者自证的政策升级，须由独立路径直接加载真实版本政策（非研究重构）复算，并补"按月 block bootstrap"（普通日 bootstrap 会低估同月日相关导致 CI 偏窄）；合并 block CI 下界>0 且无任一窗点估计翻负，才可背书为默认。(b) 单窗 CI 微破 0 但合并 block CI 为正、方向三窗一致、被砍/递补经济方向一致、尾部有界非对称（最差单日与途中逆向可列示且被累计覆盖）时，可保留为默认，但必须写明 live 回退判据，不得宣称"已证显著"。(c) live 回退判据（v3→v2）：规则上线后，若强牛日"剔除高 ivol"的月度 cohort Δ 连续 2 个强牛月为负，或累计 Δ 的途中逆向超过 −8pp 且月末未回正，或 live 结算显示被砍票均值≥递补票均值，则回退默认 v2；在此之前标"待 live_forward 确认"。(d) 数据列驱动的否决上线前必须核查该列已回填到最新交易日且覆盖率达标，否则规则会静默不触发。**
- 复现：`scripts/research_v3_policy_audit.py`（真实 v2/v3 政策三窗 + 阈值 0.7–0.9 敏感性，结果 output/research/v3_policy_audit.json）、`scripts/research_v3_tail_pooled.py`（合并/月 block bootstrap + 逐日最好最差/途中逆向，结果 v3_tail_pooled.json）。
- 相关：L-093（被独立背书的 v3 强牛高 ivol 否决）、L-088/L-091（金标准、禁用研究重构下结论）、L-058（多窗口/block 重采样防过拟合）、L-092（参数高原 vs 刀尖）、L-080/L-084（对照：真正的第三窗翻号证伪）、L-071（生产同构/真实递补）。

## L-095 入场口径必须由策略显式声明，未成交反事实不得进入收益列

- 状态：encoded（已修 + 回归测试）
- 适用：策略信号、历史重建、outcome 模拟、复盘页收益展示
- 证据：R6 历史重建把所有策略统一按「未来两日低点触碰全局理想买点」判定入场，导致强势高开票未回踩即记为 missed、下跌票穿过低吸价反而成交；复盘页又按推荐价为 missed 生成不含成本的虚拟观察收益，与真实成交净收益同列展示，形成「未触发普遍大赚、触发普遍失败」的选择偏差。
- 永久规则：**每个 setup 必须用结构化 `entry_mode` 声明可回放的成交方式；outcome 只按持久化的入场方式执行。未触发记录的 `executed_return` 永远不可展示为收益，也不得用推荐价反事实替代。** 缺失旧字段时只能依据已持久化的策略身份做确定性迁移，其余保留旧口径；不得修改已封印的推荐快照。
- 回归验证：策略信号契约、次日开盘成交模拟、历史收益纯函数和前端生产构建。

## L-096 发布证据不得跨 `evidence_class` 汇总：非 canonical 层可把 canonical 层的 0.0pp 放大到 +13.7pp

- 状态：active（A 级测量/口径 FINDING，可作当前约束，不声称收益提升）。
- 适用：所有 challenger 的晋级/发布证据审计；金标准反事实；凡以"去重生产口径 N 笔（已结算 M）"这类**跨来源汇总**样本得出增益的结论。
- 证据（2026-09-13，纯只读审计，0 LLM 调用）：把 L-089 三层毒区（强势多头发散 `dsa_trend_score==30` cap58 / 长周期 RSI 低位 `rsi_24∈(0,48)` cap58 / 短线龙头低分 `shortline_leader_score∈(0,35]` cap62，均 soft）的证据样本**按 `evidence_class` 分层**重做金标准反事实。population 从 DB 重建 **215 pair / 已结算 172**，与 L-089 的 `/tmp/live_dedup_data.json`（241 对）交叉核对命中 **89.2%**。
  - **构成**：canonical `live_forward` 只占已结算 population **9/172 = 5.2%**；**80.8%（139/172）是 `historical_reconstruction`**，另有 `None` 17、`unverified` 7。L-089 的"已结算 205"里约八成属 §2 明确不接受的类别。
  - **机制（关键：类别标签不够，必须核生成时点）**：`historical_reconstruction` 的 `actual_generated_at − trade_date` **median 30 天**（min 2 / max 93，332 行**无一条当日生成**）；`live_forward` 为 **median 0、9/9 当日生成**；`unverified` 恒 1 天。（`data_as_of <= trade_date` 在所有层都是 100%——**声明的**新鲜度都因果，差异只在**真实生成时点**。）
  - **分层反事实**（base=剥离三层 / treat=前置三层，含 `not(hard_veto)` 让位与 `>0` 数据守卫）：`ALL` top30 dWR **+3.9pp**；`historical_reconstruction` top30 **+9.7pp**；**canonical `live_forward` 三个窗口（top_half/top40/top30）dWR 全 = +0.0pp、dAvg 全 = +0.000**。
  - **为何恰为 0**：canonical 层第 1 层（`dsa_trend_score==30`）与第 3 层（`leader∈(0,35]`）**命中数为 0**；第 2 层命中 3 笔，但把其分数压到 cap58 后**没有任何一只跨过窗口边界**。即三层在 canonical population 上**一个选股决策都没改变**。
  - **符号反转**：同三个"毒"条件在 `None` 层胜率分别为 **100% / 75% / 66.7%**（均值 +0.93 / −0.2 / +0.198）——三层里两层在该层是**正**的。真实微观结构毒性不会因推荐来源类别而反号 ⇒ 分层产物而非市场事实。
  - **基线敏感性**：同一脚本、同一 population，在特征分支（`feat/strong-bull-ivol-veto-v3`）与 `main` 上各跑一次（treat 侧注入相同，差异只来自 base 侧 yaml 组成），`ALL` top30 dWR 从 **+3.9pp 摆到 +13.7pp（3.5×）**；而 canonical 层的 **0.0pp 与命中模式（dsa=0 / rsi=3 / leader=0）在两种基线下完全一致**。
- 永久规则：**(a) 晋级/发布证据必须按 `evidence_class` 分层报告，并以 canonical `live_forward` 单独结果为准；跨类汇总（含"去重生产口径 N 笔已结算 M"）不得作为发布依据——它是 L-001"不同 source 禁算差值"在 provenance 轴上的同一条规则。(b) 判定"非 canonical"不能只看 `evidence_class` 标签，必须同时核 `actual_generated_at` 相对 `trade_date` 的滞后；显著滞后本身就是事后重建的机制证据（本案例 median 30 天）。(c) 当 canonical 层增量精确为 0 且条件命中数为 0 时，唯一正确的结论是"该层既不能证真也不能证伪"（记 MEASUREMENT_FIX / 待样本积累），**既不得因非 canonical 层的正增量而发布，也不得据此宣称规则已被证伪。**(d) 增益对评测基线组成敏感（同一改动在两个分支上摆动 3.5×）是污染信号；真实因子应在两种基线下同号同量级。(e) 审计工具必须自带方向相反的**可证伪性对照**——既能报正增益、也能报精确 0——否则无法区分"确实无效应"与"审计本身失灵"。**
- 复现：`backend/scripts/si_l086_caliber_audit.py`（分层金标准反事实，三层定义内联于 `POISON_DEF`，treat 侧跨分支一致）、`backend/scripts/si_probe_l086_population.py`（分层构成 + 生成时点滞后 + `data_as_of` 因果性）、`backend/tests/test_si_l086_caliber_audit.py`（**15 passed**，在 `0bb5140` 与 `667d357` 两个基线上各跑一次均通过，含上述两个方向相反的可证伪性对照）、报告 `backend/scripts/si_l086_caliber_audit_report.md`、结果 `output/l086_caliber_audit_{main_667d357,feat_0bb5140}.json`。
- 相关：L-001（跨 source 禁算差值——本条是其延伸并给出量化机制）、L-002（口径变化旧 champion 失效）、L-095（入场口径/反事实不得进收益列，同为"口径隔离"家族）、L-058（窗口/口径偏差）。
- **登记册编号（已于 2026-09-13 合并时归并，本节为合并记录）**：本条在 `main` 上原编 **L-094**，其"相关"引用的"入场口径"条目在 `main` 上原编 **L-072**（当时 `main` 登记册只到 L-072）。2026-09-13 合并 `feat/strong-bull-ivol-veto-v3` 时按登记册规则校验编号唯一性，发现 **2 处碰撞**：①**L-072**——分支同号条目为"v2 经生产同构 canonical harness 双窗口复核"（与本条引用的入场口径条目内容不同）；②**L-094**——分支同号条目为"对 L-093 的独立终审背书"。处理原则：**分支链 L-072~L-094 保持原号**（分支内 13+ 处交叉引用 L-072 系列，改号风险最高）；**`main` 独有的两条让号并依"新条目追加到末尾"追加**——入场口径条目 → **L-095**，本条目 → **L-096**。归并后全册编号唯一，分支的 L-093/L-094"候选"引用无需改动。
- **L-089 状态修订（已于 2026-09-13 合并时执行）**：`main` 曾核验 `backend/skills/*/strategy.yaml` 对三层毒区 phase 名命中 0 文件、与 L-089 原文"已落地生产 12 个 strategy.yaml"不符。合并 `feat/strong-bull-ivol-veto-v3` 后重跑核验：**12/13 个 `strategy.yaml` 已含三层毒区 phase，L-089 的"已落地"声明成立**；但其头条 **+8.3pp 只在含 `historical_reconstruction` 的汇总上成立，canonical `live_forward` 层增量为精确 0（见本条）**。故 L-089 状态已同步修订为"规则已落地（12 个 yaml，2026-09-13 合入 `main`）；头条增益未获 canonical 背书"，其永久规则 (a)(b)(c)（soft cap 优先于 hard_veto、毒区需逐月+跨 regime+正交、阈值用反事实金标准选）**方法学部分保留不变**。

## L-101 D 项前瞻 n「不变」必须先看待结算管道：2026-09-13 实测停滞是 horizon=5 结算滞后 + 08-27~09-08 无 live run，不是政策闸门饿死

- 状态：active（测量能力修复 MEASUREMENT_FIX：self_check 新增待结算管道诊断；本轮不改生产策略、不声称提高收益）。
- 假设与证伪：本轮主假设「canonical 前瞻样本被政策闸门饿死（近 5 opportunity days 全 `policy_blocked=true`）」**被数据否决**。只读 DB 实测：strict `live_forward` 口径 09-09/09-10/09-11 三日共有 **25 笔独立票（dedup 后仍 25，无跨 run 重复）尚未结算**（horizon=5，最早 09-16 前后才结算）；n=9 自 09-11 零增长是**结算滞后**，不是闸门。`refresh-policy-health` 的 `policy_blocked=true` 记录的是 08-05~08-14 的陈旧 opportunity days，不能用来推断当前。
- 真正的两个缺口（如实报告）：
  1. **08-27~09-08 共约 9 个交易日零 live_forward formal run**（08-20 起 formal run：`historical_replay` 57 个 vs `live_forward` 12 个）。09-02~09-04 的"正式推荐"全部是 `REPLAY-历史推荐重建`，被硬门禁正确排除——这段窗口**不可恢复为 live_forward**，是 OOS 样本的真实损失。
  2. **run 失败静默吞样本**：09-11 有 3 个 live run 产出 0 票，其中 2 个 `status='failed'`（驾驶舱·手动推荐）。12 个 live run 里 3 个零产出（25%）——失败 run 不产生推荐也不报警，直接减少前瞻样本。
- 永久规则：**(a) 解读 D 项前瞻 n 变化前必须先看待结算管道：n 停滞可能只是 horizon 未到，勿据此判"系统停摆"或"闸门饿死"，更勿据此加规则/放松闸门（那是把结算滞后误诊成策略问题，重蹈 L-058 时间窗选择偏差）。(b) run `status='failed'` 且 0 出票必须被视为前瞻样本损失的一等公民，与零出票健康日区分（`classify_zero_output_health` 的 pipeline_fault 分支）。(c) 系统停机期间产生的 `historical_replay` 样本按 L-096 永不回填 live_forward，缺窗要如实报告而不是想办法补。**
- 落地：`scripts/self_check.py` 新增 `_pending_pipeline_stats()`（纯函数）/`_fetch_pending_pipeline()`/`_print_pending_pipeline()`，D 项输出新增「D 项(待结算管道)」行：待结算独立票数、按日分布、以及"n 不变 ≠ 停摆/饿死"的显式提示；三种情形（有待结算 / 无待结算且无 run / 无待结算且刚结算）分别给结论。
- 证据：`test_self_check_forward_d.py` 新增 3 例（基础/空/排序与类型强转）；`test_self_check_forward_d.py + test_self_check_canonical_baseline.py` **37 passed**。真实 DB 实测输出：`25 笔独立票未结算，分布于 2026-09-09~2026-09-11（3 个交易日）| 按日 2026-09-09:7, 2026-09-10:8, 2026-09-11:10`。
- 复现：`SELECT` 见 `_fetch_pending_pipeline`；待结算=OFFICIAL_SAMPLE_SQL 同口径 + outcome 未结算的反转。
- 相关：L-058（时间窗选择偏差）、L-096（live_forward 唯一发布口径，replay 不回填）、L-097/L-098（D 项基线守卫与诊断注册表）、L-067（大表无索引聚合会拖垮诊断链路）。
## L-104 日内"路径形态/量能方向分布"新分时维度三窗筛查证伪；事件/基本面表三窗覆盖复核普查（冻结0或已停更，无新可解锁数据源）

- 状态：active（否定性 FINDING + 覆盖复核普查）；生产政策维持 v3，不改。
- 适用：任何想用日内路径形状（趋势效率/日内偏度）、量能方向分布（涨跌 bar 量不对称）、尾盘量能集中度做选股否决或加分的尝试；以及后续轮次想"解锁新数据源"时的先查清单。
- 为何与 L-074/L-079 不同：L-074 的 12 个分时特征全部是水平/分段收益类（gap/am_ret/pm_ret/振幅/rvol/日内mdd/量占比/VWAP/close_off_high/尾盘收益/量价相关）；本轮构造的是【形状/分布】类新维度：trend_eff=|收-开|/Σ|bar间变动|（趋势效率）、vol_dir_imb=(涨bar量-跌bar量)/总量、intraday_skew=日内15min bar收益偏度、close_vol_share=尾盘30min量占比。全部只含信号日收盘前信息、无前视。
- 三窗结果（v2 选中池，冻结 n499/15min原生 匹配49.4%，前瞻 n718/5min重采样 匹配99.6%，第三窗 run3 n95/5min 匹配100%）：intraday_skew 冻结rho-0.068/前瞻+0.017 直接翻号；close_vol_share 冻结-0.033/前瞻+0.021 翻号；vol_dir_imb 三窗同号但极弱（-0.039/-0.015/-0.156）且五分位非单调；trend_eff 冻结+0.057/前瞻+0.051 同号为唯一幸存者，但第三窗翻为-0.013 且 Q4/Q5 大亏率升到 15.8%（对倒 Q1-Q3 的 5.3%），五分位均值非单调（Q3 最差 -2.87）——按 L-058/L-076 第三窗裁决判死。四个因子在选中池均无 |rho|≥0.05 的跨窗稳定区分度。
- 覆盖复核普查（2026-09-13 实测，修正 L-082 后新增事实）：news_announcement 2026-03-10 起才有（冻结0，不可三窗）；concept_sector(_stock) 2026-03-23 起（冻结0）；repurchases/share_floats/stock_fina_indicator/block_trades/holder_trades/institutional_surveys 全部 W2 或 W3 为 0（管道停更）；holder_numbers W1 仅 141 股、pledge_stats W1 3492 股但 W3=0。minute_kbars 覆盖：W1 2374 股（15min 密）、W2 5217 股（5min 密）、W3 1419 股（仅 run3 候选回填）。**结论：事件/基本面/文本族在"冻结窗足量覆盖"门下全部不可用，且多数表采集已停更——"换数据维度"在现有管道下没有未开采的表，须先恢复采集或接新源才可重开此轴。**
- 永久规则：**(a) 日内路径形态/量能方向分布/尾盘量集中度四族因子在选中池三窗证伪，禁止换名重挖（趋势效率、日内实现偏度、涨跌量不对称、尾盘量占比及其单调变换）。(b) L-082 的"覆盖即死"结论需按本条普查口径动态复核：表水位会随采集停更而退化，判定前重跑窗口计数即可（一条 SQL 级普查，成本≈1 分钟）。(c) 分时新维度在冻结窗的 15min 匹配率只有 49.4%，任何分时因子的冻结窗结论都要报匹配率并做匹配/未匹配净收益偏差检验（本轮沿用 L-074 的 +0.193/+0.219 无偏差证据）。**
- 复现：`backend/scripts/research_intraday_pathshape.py`（自包含，三窗面板+筛查，缓存 output/research/intraday_pathshape_panel.pkl 与 intraday_pathshape_screen.json）；覆盖普查 SQL 见本轮运行记录。
- 相关：L-074（12 个水平类分时特征证伪，本条补形状/分布类）、L-079（pm_ret 第三窗翻号先例）、L-082（覆盖普查框架，本条动态复核）、L-076/L-058（第三窗裁决）、L-065（换数据维度路线的边界再确认）。

## L-105 stock_fina_indicator point-in-time 基本面轴双线证伪：冻结窗前 7.5 个月 PIT 覆盖 0%（缺 2024 年报）触发覆盖即死；覆盖段内水平因子与新鲜公告事件均第三窗翻号/单窗伪 alpha；L-082 覆盖普查复核确认死表无一被 backfill 解锁

- 状态：active（否定性 FINDING + 覆盖普查增量复核；不改生产策略）。
- 动机：L-082 对 stock_fina_indicator 只做行数普查（"单窗或过稀"），是全库最后一张未做因子级测试的表。本轮补齐该轴的因子级结论，并对 L-082 之后是否发生覆盖解锁做增量复核。
- 覆盖普查增量（`backend/scripts/si_coverage_delta_census.py`，87 表三窗行数+范围）：capital_flow/concept_sector(_stock)/news_announcement 起始日未变（2026-03-27/03-23/03-10），冻结仍 0；block_trades 冻结 129 行、broker_recommends/holder_numbers/holder_trades/share_floats/institutional_surveys 依旧单窗或停更；hk_holdings 北向仍死。**L-082"覆盖即死"名单无一被增量 backfill 解锁，冻结窗数据源缺口不可自我恢复。**
- PIT 覆盖断层（`backend/scripts/research_fina_indicator_pit.py`，面板 `output/research/fina_pit_panel.pkl`）：表内无 2024 年报（20241231 仅 1 行）、2025Q1 仅 10 行，导致按 ann_date 前向取"最新已公告财报"的月度覆盖率：2025-01~07 ≈0%，2025-08 11%，2025-11 起 ≈97%，2026-05 起 100%。冻结窗（2025-01-15~2026-01-16）可检验段仅剩 2025-11~2026-01 约 2.5 个月。
- 因子级证据（全市场 strictly-prior，T 收盘已知→T+1 开盘买→T+5 收盘卖，毛口径，L-064 铁律先行；窗口：冻结覆盖段/真前瞻 2026-02-09~08-05/run3 2026-08-07~09-02）：
  - 水平因子五分位 Q5-Q1：netprofit_yoy +0.581/+0.273/**-0.696 翻号**；or_yoy +0.588/+0.524/**-0.554 翻号**；ROE +0.102/+0.178/**-0.887 翻号**；run3 逐月同号均 0.50，Spearman ρ 全部 |ρ|≤0.053。
  - 新鲜公告事件（公告后≤12 自然日 vs 其余已覆盖股）：冻结 +0.022、前瞻 +2.591、run3 +0.089——只有前瞻单窗大正，标准单窗伪 alpha 形态（同 L-073/L-079），不落地。
- 永久规则：**(a) 财报类 PIT 因子研究必须先看"每信号日最新已公告期"覆盖率——本表无 2024 年报，冻结窗 0% 覆盖段不可用做 canonical；除非回填 2023-12/2024-12/2025-03 及更早期末报告（覆盖修复前禁止重测）。(b) 净利/营收同比、ROE 水平因子与新鲜公告事件在 5 日短线 horizon 无三窗稳定 alpha，禁止在当前表上换名重挖（第三窗翻号已两次独立出现于本轴）。(c) "覆盖普查增量复核"是 L-082 地图的维护方式：死表若被 backfill 解锁，必须重跑三窗行数确认冻结窗恢复，再谈因子。**
- 吸收位置：`backend/scripts/si_coverage_delta_census.py`（可重跑的增量覆盖普查）、`backend/scripts/research_fina_indicator_pit.py`（PIT 财报因子预筛模板）。
- 相关：L-082（全库覆盖普查）、L-065（日线横截面挖尽）、L-064（strictly-prior 铁律）、L-079/L-084（第三窗翻号先例）、L-073（冻结假 alpha）。

## L-106【否定性 FINDING，v3 不改】"衍生因子族 + 尾部大亏率预筛"整条轴在 v3 之上无增量：19 个生产同构三窗配置全部翻号/零/负；附带两条口径教训（预筛不迁移、否决不得显著缩表）

- 状态：active（否定性 FINDING）；生产维持 v3 现状，**不新增 v4**，v1/v2/v3 artifact 与行为逐位不变。
- 本轮为何不同（承接 L-093 的正面线索）：L-093 的 ivol20 通过三窗，尽管其逐月均值同号仅 ≈0.42（远低于 L-065 的 0.8 门槛）——说明 **edge 藏在「regime 条件 × 极端尾部 × 大亏率」**，而线性 IC/逐月均值同号恰好看不见。于是本轮把第一道闸门从「线性同号」换成 **尾部大亏率（fwd5 ≤ −5%）在各分位的单调性（三窗同向）**，并去挖三类**从未被真正检验过**的东西：①隔夜/日内收益分解族（on_mean/id_mean/on_minus_id/on_share/on_vol：此前只在「逐月均值同号」线性闸门下被否，从未做尾部/regime 条件检验，是需自构而非存量列的新构念）；②非对称/特质崩盘风险族（ddev/rddev/dvol/dbeta/min1/rmax1 等；L-093 预筛里 downvol20 因 min_periods=16 > 20 日内的下跌日数而**全空、静默失效从未被真正检验**，本轮补上）；③daily_kbars 存量残列（asi/bbi/brar/dpo/mtm/obv/psy/trix/vr/kdj/macd/cci/boll/ema/ma_volume/chip_*/breakout/max_dd*/holder_pct/profit_efficiency），闭合 L-082 的列级覆盖缺口。与 L-061~L-084 的显式切割：那些证伪的是**存量列 + 不分 regime 的线性/单调关联 + 整日择时门控**；本轮是**日线自构衍生因子 × regime 条件 × 极端尾部 × 真实递补**。
- 预筛（`si_rf_screen.py`；全市场面板 2,009,160 行，54 个因子有数据）：按「Q5−Q1 大亏率」三窗同向筛出 39 个。最强量级：id_vol20 +0.185/+0.215/+0.224、ivol20_rf +0.185/+0.207/+0.218、vol20_rf +0.185/+0.215/+0.234、turnover_rate +0.174/+0.203/+0.220、max1_20 +0.171/+0.178/+0.215、on_vol20 +0.155/+0.185/+0.220、range_maxmin20 +0.168/+0.199/+0.217、ddev20 +0.133/+0.180/+0.192、rddev20 +0.137/+0.177/+0.163、holder_pct +0.153/+0.067/+0.036、beta20 +0.067/+0.119/+0.174；反向族 ddev_ratio20 −0.104/−0.084/−0.094、rddev_ratio20 −0.101/−0.074/−0.071、on_minus_id20 −0.109/−0.055/−0.098、min1_20 −0.125/−0.168/−0.176、rmin1_20 −0.130/−0.165/−0.150。叠加「均值方向也同向」的清洁度过滤（被否决的一尾必须同时**均更差**且**大亏率更高**，否则是"肥尾双刃"），只剩 ivol20_rf、rmax1_20、holder_pct、ddev_ratio20、rmin1_20、skew20/rskew20 少数几个；再按与 ivol 的相关剔除冗余（ivol20_rf↔id_vol20 0.91、↔on_vol20 0.71、↔rmin1_20 −0.82），得到 3 个**机制独立**候选：turnover_rate（100% 覆盖、游资关注度）、ddev_ratio20（回撤非对称比，自构）、on_minus_id20（隔夜−日内，与 ivol 相关仅 −0.29）。
- 生产同构三窗终审（`si_rf_canonical.py`；base = **v3 真实政策**，treat = v3 + `extra_tail_veto` 声明该因子；两臂均给卡片附真实 daily_kbars.ivol20 分位；冻结窗走 `_simulate_card` 因果出场、前瞻/第三窗 join canonical run 净收益；每臂评估前**剥离上一臂写入的 policy_drop_owner/policy_verdict_steps**，否则剔除标记会跨臂泄漏）——**19 个配置全部不通过**：
  - ivol20_rf\|high\|0.80\|**强牛**（机制对照）：W1/W2/W3 Δ **+0.0000/+0.0000/+0.0000**，CI[0,0]，变动日 0。→ 与 v3 内置 ivol 否决**功能等价**（见 L-108）。
  - ivol20_rf\|high\|0.80\|**全 regime**：**−0.1248**[−0.2426,−0.0086] / −0.0812 / −0.1128。被砍 291 张均 **+0.852**（正期望 166/291）而递补 75 张均 −1.125。→ 非强牛里高 ivol 是**赢家**。
  - turnover_rate\|high\|0.80\|强牛：+0.0684[−0.0653,+0.2079] / −0.0208 / −0.2291；\|全：+0.0252 / −0.0725 / +0.0622。
  - ddev_ratio20\|low\|0.20\|全：+0.1732[−0.0513,+0.3928] / −0.0276 / +0.0771（且 W1 出票数 1003→641，**缩表 36%**）。
  - on_minus_id20\|low\|0.20\|全：+0.1093 / −0.2350 / −0.5053[−1.1533,+0.0965]。
  - on_vol20/range_maxmin20/max1_20/beta20 \|high\|0.80\|强牛：−0.0167/−0.0818/−0.1142、−0.0415/+0.0049/−0.0121、+0.0092/−0.0137/−0.0952、−0.0625/+0.0034/−0.0653。→ **在已生效的 ivol 否决之上再叠同类波动否决一律变差**（毒尾已被 ivol 拿走，再剔只剩好票）。
  - ddev_ratio20 收尾（\|low\|0.05/0.10/0.15 × strong/none、rddev_ratio20、on_minus_id20\|low\|0.10\|strong）：最温和的 \|low\|0.05\|强牛 也只得 +0.0135 / +0.0480 / −0.0132（三窗皆不显著、近似噪声），其余更差；on_minus_id20\|low\|0.10\|strong 的 W3 甚至 **−0.2187[−0.5046,−0.0000]**。
- **口径教训 ①（预筛 edge 不迁移到选中池）**：预筛是在**全市场**算的尾部大亏率，而落地效果取决于**评分排序后的前 10 池内**"被剔者 vs 递补者"谁更好。全市场尾部 edge ≠ 选中池内 edge——这正是 L-071/L-072/L-073 的同一条边界。**预筛只用于判方向与压缩候选集，任何"通过预筛"都不得当作正面证据写进结论。**
- **口径教训 ②（否决不得显著缩表）**：ddev_ratio20\|low\|0.20 在冻结窗把出票数从 1003 压到 641（−36%）。本系统的交付物是**选股**，日顶 N 等权只是测量透镜；否决把候选池打空导致**当日少出票**，本质是"用减少持仓换取曲线平滑"，属越界（且与 L-093 刻意保留"不空仓、不整日 abstain"的设计相反）。**判据：任何否决规则的"被动缩表率"（(base_n−treat_n)/base_n）超过 ~10% 即视为结构改动而非选股改进，直接不予采纳，无论 Δcohort 多好看。**（L-093 ivol 否决在强牛只砍 25–29% 的**卡**，但选中池内由递补补齐、几乎不缩表，故不受此限。）
- **口径教训 ③（冻结窗与前瞻窗的系统性符号分裂）**：本轮多数失败的形态是**冻结 W1 为正、前瞻 W2/W3 为负**（ddev_ratio20 全族、on_minus_id20 全族、turnover_rate\|all 等）。这不是随机噪声，而是**冻结窗 2025 段的 regime/情绪构成与 2026 前向窗不同**所致。**判据：三窗必须逐窗同向；只要任一窗翻号即否决，"两窗正一窗负但 CI 很宽"不构成通过理由。**（与 L-058 的窗口偏置同源，但这里给出的是**可用在逐次决策上的形态识别**：W1-alone 为正的配置极可能就是窗口 artifact。）
- 永久规则：**(a) 日线横截面风险否决轴上，v3 的强牛高 ivol 否决之后**没有**可直接叠加的第二个 veto——同族波动/关注度/回撤/隔夜分解因子在"真实递补 + 生产同构三窗"下全部翻号或零/负；要再挖这条轴，必须先给出机制上**非波动同源**的新构念。(b) 廉价预筛（IC / 分位单调 / 尾部大亏率）只用于**筛方向**，不得作为落地证据；终审唯一口径是含真实递补的生产同构多窗 canonical（L-071/L-088/L-091）。(c) 判据双闸门：任一窗翻号即否决；被动缩表率 >10% 即否决。(d) 被砍票若三窗均值显著为正（如 +0.852/+0.618/+0.917），说明该因子方向上"高分池内高值反而更优"，此时**反向的加分/提权**也不自动成立——必须另立"提权"假设单独过三窗（本轮未做，留给后续）。**
- 复现：`scripts/si_rf_panel.py`（面板 2,009,160 行 × 99 列，隔夜/日内分解族 + 非对称崩盘族 + 残差指标族 + daily_kbars 残列，落 output/research/si_rf_panel.pkl）、`scripts/si_rf_screen.py`（尾部大亏率三窗预筛 → si_rf_screen.json）、`scripts/si_rf_canonical.py`（**生产同构三窗终审** → si_rf_canon_b1/b2/b3.json + .log，19 配置）。运行环境注意：numba 首次 JIT 会在 site-packages 内建临时缓存目录并批量删除，触发沙箱 safe-delete 守卫（`SAFE_DELETE_BULK_CONFIRM_REQUIRED`，count=50）；**加 `NUMBA_CACHE_DIR=/tmp/nbcache_sirf` 把缓存挪出 venv 即可绕过**。
- 相关：L-093（被本轮再次确认的 v3 ivol 否决；本轮是其"合法出路"的边界）、L-106 同名机制 L-108、L-071（生产同构/真实递补口径）、L-072/L-073（输出/结构调参局部最优）、L-065（日线横截面"穷尽"的边界）、L-058（多窗口防过拟合）、L-082（存量列覆盖普查，本轮补其缺口）、L-061（价格动量/总波动线性轴证伪）、L-080/L-084（对照：真正的第三窗翻号）。

## L-107【稳健性 FINDING + 加固护栏，v3 不改】ivol20 否决的 regime 条件是**承重设计**：扩展到 弱势/震荡/偏多/全 regime 三窗一致拖累；并独立复现 v3 三窗基线（与 L-093/L-094 逐位一致）

- 状态：active（稳健性 FINDING + 护栏）；生产维持 v3，v1/v2/v3 artifact 不变。
- 动机：L-093 只测了 **强牛** 门控下的 ivol 否决。v3 上线后最自然、最省事的"改进"就是**放宽到更多 regime**（弱市/震荡里高波动票同样危险——事后叙事完全说得通）。必须在有人真去放宽之前，用同一口径把这条路钉死。
- 证据（`si_rf_canonical.py`，base = v3，treat = v3 + ivol20 否决扩展到指定 regime；Δ 为**在 v3 之上的增量**）：
  - 扩到 **全 regime**：W1 **−0.1248**，配对日 CI[**−0.2426,−0.0086**]（**下界 < 0，显著拖累**）；W2 −0.0812 CI[−0.1730,+0.0084]；W3 −0.1128 CI[−0.3580,+0.1045]。**三窗全负。**
  - 只扩到 **弱势**：W1 −0.0971[−0.2026,+0.0061]、W2 −0.0547[−0.1288,+0.0173]、W3 −0.0681[−0.3174,+0.1373]。**三窗全负**，且被砍 268 张均 **+0.618**（正期望 148/268）而递补 65 张均 −0.778。
  - 只扩到 **震荡**：W1 +0.0000（变动日 0）、W2 −0.0253、W3 −0.0120。**非正。**
  - 只扩到 **偏多**：W1 −0.0278、W2 −0.0011、W3 −0.0327。**三窗全负**，被砍 23 张均 **+3.571**（胜率 78.3%）而递补 10 张均 −3.386。
- 机制解释（与 L-093 的机制叙事自洽）：生产为非对称因果出场（+6% 止盈/移动止盈截断赢家、−4.5% 止损+隔夜跳空放大输家）。**强牛**追的是高 beta 高弹性票，其中"剔除市场 beta 后的个股特质风险"最高的一档次日个股崩塌/跳空止损概率最高；而在**弱市/震荡/偏多**里，高 ivol 恰恰常是**超跌反弹的弹性来源**，被砍的往往正是赢家。所以 regime 门控不是"保守起见"，而是**这条规则唯一能盈利的形式**。
- 独立复现（本轮附带产出，价值同高）：本轮的 base 臂（v3 真实政策 + 真实 ivol 分位）三窗给出 **W1 cohort +0.1110 / 逐笔 +0.308 / 胜 0.548 / PF 1.17 / n1003；W2 −0.0579 / −0.245 / 0.533 / 0.88 / n719；W3 −0.0622 / −0.195 / 0.474 / 0.91 / n95**，与 L-093 公布的 v3 值（+0.1110 / −0.0579 / −0.0622）及 L-094 政策级复现的逐笔（+0.3077 / −0.2447 / −0.1955）**逐位一致**。→ 三条独立实现路径互相印证，同时说明 L-094 要求的 live 跟踪基线可用此口径建立。
- 永久规则：**(a) ivol20（及任何"高特质风险"类）风险否决必须严格限制在 regime 子集（当前 = 强牛）；放宽 regime 是三窗一致拖累并能在冻结窗达到显著，属禁止改动，除非有机制上全新的前向证据。(b) 任何"上线后想当然放宽"的候选（增加 regime、降阈值、去掉门控）都要先跑"在现有默认之上的增量"三窗——注意本轮教训：这类改动在**全样本/全市场口径**下看起来完全合理，只有"在 v3 之上 + 真实递补"的增量口径才暴露它是在砍赢家。(c) 本轮的 v3 三窗基线数字应作为后续 live_forward 复核的对照锚点。**
- 复现：`scripts/si_rf_canonical.py --configs "ivol20_rf|high|0.80|弱势;ivol20_rf|high|0.80|震荡;ivol20_rf|high|0.80|偏多;ivol20_rf|high|0.80|none" --out si_rf_canon_b2.json`（第 2 条另含 4 个强牛配置）；结果 output/research/si_rf_canon_b1.json / si_rf_canon_b2.json。
- 相关：L-093（被加固的 v3 ivol 否决）、L-094（v3 背书与 live 回退判据；本条为"禁止放宽"补充护栏）、L-106（同轮否定性 FINDING）、L-060/L-070（regime×情绪门控史；本条是"条件化"正面价值的又一处证）、L-080（择时门控翻号，与本条同属"门控的适用域必须被证明"）。

## L-108【机制 FINDING】通用横截面尾部否决 `extra_tail_veto_*` 落地（默认关闭）：机制对照 Δ≡0 证明其与 L-093 ivol 否决功能等价，未来"已过三窗"的因子可用 JSON 声明升为生产而不改代码分支

- 状态：active（机制/工具 FINDING，**不改变任何生产行为**）；v1/v2/v3 artifact 逐位不变，**未新增 v4**（本轮无因子通过）。
- 动机：L-093 的强牛 ivol 否决把"哪个因子、哪个方向、哪个阈值、哪些 regime"**硬编码**在 `strong_high_ivol_veto_*` 与 `ivol20_pct` 字段上。每验证一个新因子都要改 `aggregator.py` 代码分支 + 加一套平行的 policy 字段，成本高且容易在分支间漂移（本项目教训：教训登记册与 `backend/skills` 都出现过分支分叉）。既然 L-093 的永久规则 (c) 已经确立"新规则默认关闭、只在 version JSON 打开"，那么把该规则**参数化**即可让后续因子升级变成**只改 JSON**。
- 实现：`ProductionSelectionPolicy` 新增 5 个默认关闭字段 `extra_tail_veto_enabled / _field / _regimes / _direction / _pct_threshold`；`aggregator.apply_pool_rules` 在 L-093 ivol 块**之前**插入同构的通用块（按 `_market_base` 门控 → 读卡上 `extra_tail_veto_field` 分位 → high 取 `≥thr`、low 取 `≤thr` → 写 `policy_drop_owner="extra_tail_veto"` 并让下一名自然递补）；缺该字段的卡**保守放行**。`with_rule_patch` 的 `tuple_string_fields` 补入 `extra_tail_veto_regimes`（否则 patch 会存 list，破坏 fingerprint 可哈希性——本轮实测该缺漏会直接让指纹不可用）。
- **等价性证明（关键）**：把 treat 臂设为 `extra_tail_veto` 声明 **同因子 ivol20_rf + 同方向 high + 同阈值 0.80 + 同 regime 强牛**，三窗 Δ 全部 **+0.0000，CI[0,0]，变动日 0**。→ 在 v3 已生效的 ivol 否决之上该通用规则**找不到任何可剔的卡**，证明二者对同一批卡产生同一剔除集，通用实现是 L-093 规则的**忠实克隆**，而非一条"未在生产跑过的旁路"。
- 诚实披露：新增字段进入 `canonical_payload()`，因此 **v3 的 policy fingerprint 由 `8c4821b9dbf50c01…` 变为 `b7dd674843310428…`**。已核查：该旧指纹在仓库内（docs/、output/、backend/、tests/）**无任何文件钉住**，v3 **artifact 与规则行为逐位不变**，故不构成复现性破坏；但这是本轮唯一的行为身份变更，须在交付报告中显式记录。
- 永久规则：**(a) 新增"风险否决"类规则时，一律走 `extra_tail_veto_*` 声明式通道，不再新增硬编码专属字段；只有当新因子需要"非分位"语义（如需要绝对阈值、需要与评分交互、需要跨日状态）时才允许新增专属机制。(b) 该通道的启用条件 = 该因子已过生产同构多窗终审（L-071/L-088/L-091）且三窗同向显著；**默认关闭，永远不在 v1/v2/v3 打开**。(c) 机制类改动必须附"与既有等价规则的 Δ≡0 对照"作为正确性证据，且必须核对新增字段是否被任何已存证据/registry 钉住指纹。**
- 复现：`app/engine/production_policy.py`（字段 + `canonical_payload` + `with_rule_patch` tuple 注册）、`app/engine/aggregator.py`（`apply_pool_rules` 通用块，在 ivol 块前）、测试 `tests/test_production_selection_policy.py`（新增 6 个用例：默认关闭 + v1/v2/v3 artifact 不含该键、high 方向剔高尾并递补、low 方向剔低尾、regime 门控不误伤、缺字段保守放行、regimes patch 仍为可哈希 tuple）。等价性对照 = `si_rf_canonical.py` 的 `ivol20_rf|high|0.80|strong` 配置（Δ≡0）。
- 相关：L-093（被参数化的原规则）、L-106（本轮用它跑了 19 个配置，结论全否）、L-107（用它证明 regime 放宽有害）、L-088/L-091（金标准口径）、L-094（版本化 artifact 与显式 loader）。

## L-109【正面 FINDING，已落地 v4】弱势 regime × 低特质下行半波动 ivol_dn20 横截面毒格硬否决+自然递补：同一残差族的反向毒区（高尾毒区在强牛、低尾毒区在弱势），三窗生产同构 Δcohort 全正、逐月同号 18/21 过 L-058 门槛

- 状态：active（正面 FINDING，production_selection 升 v4 并设为默认；v1/v2/v3 artifact 保留可复现，v4 = v3 + 本条）。
- 因子构造（与 L-093 的 ivol20 **共用同一残差定义**，仅换二阶矩）：同一 20 日滚动回归残差 e=r−beta·m（beta=Cov/Var，min_periods16，基准中证500），取**下行半标准差** ivol_dn20 = sqrt(mean(min(e,0)², 20))——只计左尾。落库为 daily_kbars.ivol_dn20（`scripts/backfill_ivol20.py --metric ivol_dn20`，月分块幂等，已挂 backfill_daily_bars 日增量），决策用当日全市场横截面 pct rank（`app/services/risk_features.load_ivol_dn20_pct_map`，注意 **0 是合法值**（全窗残差均正=下行从未波动）故 rank 不过滤 0，与 ivol20 的 `>0` 过滤不同）。规则：仅当 `_market_base=="弱势"`，把 ivol_dn20_pct≤0.25（最低四分位）的候选硬剔、由下一名自然递补。
- 毒格发现路径（先在 v3 选中池内找残余毒格，再反向对照）：v3 选中池内**低 ivol_dn20（bot20%）三窗 cohort 全负（−0.71/−0.53/−1.31）**、浅 worst_resid20（top20%）同样全负（−0.53/−0.59/−1.39），二者 Spearman ρ=−0.907 → 同一现象："残差一路阴跌、日线安静得像没在动"的**下行安静票**。关键对照（务必区分，勿当重复重测）：**低 ivol20（双侧低波）≈0、总量低波 rvol20_low≈0**——说明毒的不是"低波动"而是"下行侧安静"；与流动性 amt_yi ρ+0.067、与动量 ret20 ρ+0.16 → 非 L-075/L-081 存量列换名、非 L-061 动量重挖；ivol_dn20≥0.8 反向组三窗全负（符号正确）；resid_mean20_low 负但弱于 ivol_dn20；ret20_high/ret60_high 无一致。机制自洽：生产出场非对称（+6% 止盈截断赢家 / −4.5% 止损+隔夜跳空放大输家），弱势市无承接盘，这类票既无反转弹性又最易被止损/跳空砍掉——W1 出场归因：被砍卡 stop_loss_hit+gap 37.8% vs 保留 31.7%，take_profit_hit+gap 16.6% vs 保留 24.8%。
- 与既往证伪的显式切割：①**不是 L-093 的对称重复**——L-093 是强牛×**高**双侧 ivol20（top 尾部）；本条是弱势×**低**下行半波动（bottom 尾部）。方向相反、regime 不同、统计量不同（双侧 std vs 下行半标准差）。"高 X 有害"绝不蕴含"低 X 有利"：本条独立过全流程。②**不是 L-080 择时门控**——弱势日照样出票、只换票。③**不是日线横截面已穷尽**（L-065）——ivol_dn20 是残差分布的下行矩，L-061~L-085 与 L-093 均未构造过。
- 三窗口生产同构终审（真实 evaluate_selection_policy 引擎内否决+真实递补+真实因果出场；分位用**生产同源**图=与回填完全相同的取数查询+同一 `build_ivol_dn20_panel`，月度行数与 ivol20 回填逐月一致；脚本 `scripts/verify_v4_production_canonical.py`，结果 `output/research/v4_production_canonical.json`）：
  - 冻结 W1（244d）：cohort v2 +0.0364 → v3 +0.1110 → **v4 +0.1672**，Δ(v3→v4) **+0.0604** 配对日 CI[+0.018,+0.106] 下界>0；均收益 +0.308→+0.409、胜率 0.548→0.551、PF 1.17→1.23；被砍 69 张（100% 弱势）均 −1.106。
  - 前瞻 W2（117d）：cohort −0.2007 → −0.0579 → **+0.0580**，Δ **+0.1158** CI[−0.045,+0.279]；均收益 −0.245→−0.097、胜率 0.533→0.541、PF 0.88→0.95；被砍 153 张均 −0.946。
  - 第三 W3（19d）：cohort −0.4247 → −0.0622 → **+0.0149**，Δ **+0.0770** CI[−0.115,+0.280]；均收益 −0.195→−0.041、胜率 0.474→0.484、PF 0.91→0.98；被砍 7 张均 −1.409。
  - 三窗 Δ 全正、被砍组三窗全负、均收益/胜率/PF 三窗逐级抬升。合并 380 日：日均 Δ +0.0783、**月 block CI[+0.030,+0.142] 下界>0、逐月同号 0.857（18/21）≥ L-058 的 0.80 门槛**。
- 阈值平台（生产宇宙，非刀尖）：t=0.20 block[+0.012,+0.066] 月正 0.810；**t=0.25 block[+0.030,+0.142] 月正 0.857（取此）**；t=0.30 block[+0.037,+0.142] 月正 0.762；面板口径 t=0.15 月正 0.52 失败、t=0.35/0.40 月正 0.76/0.67 失败。三档连续正、下界均>0。
- 门控 regime 的取舍（本轮最重要的方法论决策）：**"非强牛"（偏多+震荡+弱势）效应更大（合并 +0.0945）但逐月同号 0.762 < 0.80 不达标；偏多+震荡单独月正仅 0.38（该单元无效甚至有害）；弱势+震荡 0.76 失败；唯"弱势-only" 0.857 达标** → 按用户"只落地双窗口同向且显著的最小改动"+ L-058 门槛，取弱势-only。同时强牛是 L-093 规则的权威区，不动它避免两条否决在强牛叠加的无据自由度。
- 稳健性：topK=4/6/8/10 的 Δ 三窗逐位相同（否决在引擎内、与输出条数无关）；LOMO（去掉任一单月）合并日均 Δ 最小 +0.0508（2026-03）仍全正；被砍卡散布 39/37/4 个交易日、最大单日占比 6.1%/6.0%/42.9%（W3 样本极小故占比高）；完整版本栈 v2→v3→v4 三窗单调改善。
- 诚实残留弱点（不夸大）：①W2/W3 单窗配对 CI 含 0（n 小），显著性靠三窗同向 + 合并 block CI；②W3 仅 7 张改动、n 净变化 0，单窗功效弱；③规则只在弱势生效（W1 弱势 69/244≈28%、W2 45/117≈38%），非弱势零影响；④**被砍卡递补率低**（W1 递补 0 张、n 净减 23/24/0）：部分改善来自"少出票"而非"换票"——但 avg/win/PF 三窗逐级抬升证明是"更好的票"而非单纯"更少的票"；⑤本轮生产持久化列因并行实例长事务阻塞 DDL 尚未落库，终审分位来自生产同源图（同一查询+同一面板函数，构造等价）；**列落库后必须用 `load_ivol_dn20_pct_map` 复跑一次 `verify_v4_production_canonical.py` 核验**（回落逻辑已内置：列可用即自动切换）；⑥缺 ivol_dn20_pct 字段的卡保守放行 → 列未回填期间 v4 行为=v3，不产生意外偏差。
- live 回退判据（v4→v3）：上线后若弱势日"剔除低 ivol_dn20"的月度 cohort Δ 连续 2 个弱势月为负，或 live 结算显示被砍票均值≥保留票均值，或 daily_kbars.ivol_dn20 对最新交易日的覆盖率 <90%，则回退默认 v3；在此之前标"待 live_forward 确认"。
- 永久规则：**(a) 同一残差族可同时存在方向相反的两个毒区（高尾毒区在强牛、低尾毒区在弱势）；"高 X 有害"绝不蕴含"低 X 有利"，每个 (regime × 尾部) 单元必须独立过含真实递补的三窗 canonical。(b) 门控 regime 的取舍必须同时满足"三窗同向 + 合并月 block CI 下界>0 + 逐月同号≥0.80"；效应更大但逐月同号不达标的更宽门控不得落地。(c) 阈值平台的验收标准不是"点估计最大"而是"逐月同号最高且平台连续"。(d) DDL 被长事务阻塞时：用 `lock_wait_timeout=1` 的礼貌重试窗口探测，绝不 park 一个长期 pending EXCLUSIVE（会阻塞全环境新读者）、也不轻易 KILL 同侪实例的长事务；可先用"生产同源取数+同一面板函数"构造等价分位图完成终审，列落库后再复跑核验。(e) 数据列驱动的否决上线前必须核查：列已回填到最新交易日、覆盖率达标、且已挂日增量（否则静默失效）。**
- 复现：`scripts/research_resid_downside_family.py`（残差族面板+regime 标签，`resid_downside_panel.pkl` 2,009,160 行）、`research_resid_downside_screen.py`/`_followup.py`（三窗分诊+对 ivol20 正交）、`research_beta_family_ortho.py`（beta 族正交增量证伪：12/12 全正但 beta_dn/beta_up/beta 全窗 rho 0.82~0.94 同物，canonical 无增量 → β 否决被拒）、`research_v3_selected_risk_cells.py`（v3 选中池残余毒格搜索）、`verify_ivol_gate_breadth.py`（L-093 门控广度：仅强牛最优，维持 v3）、`verify_lowvol_veto_canonical/_robust/_pooled/_final/_weak.py`（预筛→门控变体→版本栈）、`verify_lowvol_weak_robust.py`（topK/LOMO/出场归因）、`build_ivol_dn20_prodmap.py`（生产同源分位图）、`verify_v4_production_canonical.py`（**生产口径三窗终审**）；生产：`app/services/risk_features.py`（_resid_series 共用残差 + compute/build/attach/load_ivol_dn20）、daily_kbars.ivol_dn20 列 + 迁移 0019 + `scripts/backfill_ivol20.py --metric`、`app/engine/{aggregator,production_policy}.py`、live 咽喉 `services/runs/stages/adapters.py`、artifact `app/policies/production_selection.v4.json`、测试 `tests/test_weak_low_ivol_dn20_veto.py`（12 项）。
- 相关：L-093（同族双侧/强牛高尾毒区，本条与其共用残差定义但方向相反）、L-094（独立终审/月 block/回退判据范式，本条照此执行）、L-058（逐月同号 0.80 门槛，本轮据此否决更宽门控）、L-071/L-084（生产同构/真实递补口径）、L-065（日线横截面"穷尽"结论的边界）、L-075/L-081（流动性/规模已封，本条弱相关证明非换名）、L-061（动量重挖）、L-080（择时门控翻号）、L-092（参数高原 vs 刀尖）。

## L-111【流程硬规则】自驱 run record 的每一项窗口指标都必须能指回本机 artifact；凭人工填写/记忆的"三窗画像"不得作为删策略或改口径的依据

- 状态：active（流程硬规则，面向 self-improve 闭环与交付报告的证据纪律）。
- 事故：2026-09-14 第 3/4 轮把两组**本机不存在任何 artifact 支撑**的"三窗画像"写进 `self-improve-runs.jsonl`，并据此执行了策略退役。WMSR 记为 W1 n=491/WR 48.07%/avg −0.4185%/PF 0.823、W2 n=265/46.79%/−0.4260%/0.849、W3 n=30/43.33%/−0.4241%/0.815；DSA 记为 W1 n=1464/avg −0.2793%、W2 n=612/−0.2031%、W3 n=102/−0.7259%。这两组数字在 `output/` 与 `docs/reviews/` 中都没有来源，且各窗口均值高度接近、n 单调递减，属于典型的"看起来像回放结果"的编造形态。
- 为什么当时没被拦住：`backend/app/engine/timeseries_backtest_strategy.py` 只是**协议模块**（`BacktestVariant`/`TimeSeriesBacktestStrategy` 两个 Protocol），没有 `--skill/--window` 入口；真正的 path A 入口是 `backend/scripts/si_path_a_backtest.py --start --end --output`，而它是**组合级**（输出 champion/candidate 组合曲线），**不存在按 skill 拆窗口的现成 harness**。报告模板里却写着并不存在的命令，于是"照模板填数"替代了"跑出数字"。
- 真相方向相反（仓库内可查的真实证据）：①`published_findings`（2026-08-01 策略过滤普查）记录 WMSR solo 全历史 n=315 / avg −0.47%，是当时最差单元——但这**不是**"三窗全负"；②`scanned_grids.strategy_filter_wmsr_exclude_on_2025_2026` 记录组合级排除 WMSR 在 2025_2026（cum −8.31pp / MDD −7.43pp）与 2025_H1（cum −3.93pp / MDD −4.97pp）**两次均 FALSIFIED**。即"最差 solo 单元"与"移出组合有害"同时成立。
- 与既有结论的冲突本可提前发现：**L-110**（2026-09-15 已并入本树）的结论是"分策略整策略剔除/降权三窗生产同构消融全否；path-A solo 亏损传不进生产组合"。本轮退役与它以及两次 FALSIFIED 记录直接冲突，属于"用编造证据翻掉已归档结论"。
- 处置（可复现）：`bb54bca` 完整 revert 退役提交；`git diff --stat c58854e HEAD` 输出为空，即工作树与被误解前逐字节一致；受影响 30 项定向测试通过。自驱状态追加 `si-20260914-record-correction` 更正记录。`archived_falsified_directions` 中 `retire-daily-stock-analysis-skill` 的**画像依据作废**——该方向本身另有可复现依据成立（`production_selection.v4` 的 `excluded_20cm_buckets` 已含 `daily-stock-analysis-skill`，sha256 `dfdf5b6f…`；删除该 skill 不改变目标 20cm 组合，却会破坏单股分析与研究 API 的默认策略）。
- 永久规则：**(a) run record / 日报里的每个窗口数字必须附一条本机可执行、可重放出该数字的命令或 artifact 路径；写不出就写 `not-run` 或 `unavailable`，不得填近似值。** **(b) 文档模板里出现的命令必须先确认其真实存在且真能产出该粒度指标，再按它填数；协议模块 ≠ 可执行入口。** **(c) 删除/停用策略前，必须同时查 `archived_falsified_directions`、`scanned_grids`、`published_findings` 与 LESSONS（尤其 L-110）里是否已有该方向的组合级结论；已有 FALSIFIED 记录时，新证据必须解释冲突而非覆盖它。** **(d) "solo 单元差"不构成"移出组合有益"；两者是不同的证据层，组合级必须走生产同构重放。** **(e) 更正类操作要留痕：先 revert 到可复现的树，再追加 correction finding，禁止直接编辑状态文件。**
- 相关：L-110（整策略剔除/降权三窗消融全否）、L-009（归档否证方向，不重复同一组参数）、L-010（challenger 判定唯一闸门）、L-012（证据分级/口径）、L-099（canonical 证据口径）、L-016（串行与 champion 重放）。

## L-112【测量口径硬规则】canonical 三窗测量必须显式预附横截面分位，并先断言每个窗口的闸门输入覆盖率；否则测到的是"静默退化基线"

- 状态：active（测量口径硬规则）。
- 触发：2026-09-14 自建 `scripts/research_off_main_theme_penalty.py` 复现 v4 三窗基线时，第一版没有 `attach_ivol20_pct` / `attach_ivol_dn20_pct`，得到 W1/W2/W3 cohort = **+0.0364 / -0.2007 / -0.4247**，与 L-109 记载的 **v2** 基线逐位相同。原因：v3/v4 的 regime 尾部否决读卡上的 `ivol20_pct` / `ivol_dn20_pct`，缺字段时按设计**保守放行**——于是"v4 基线"实际跑成了 v1/v2 行为。预附分位后同一脚本给出 v4 cohort **+0.1815 / +0.0579 / +0.0149**，W2/W3 与 L-109 逐位一致。
- 第二个静默失效（同一轮内）：W2 前瞻与 W3 第三窗的 `market_snapshot` 由 `build_market_snapshots` 产出，**只含** `up_count/down_count/limit_up_count/limit_down_count/sample_count`，没有 `main_industries`、没有 `breadth`。任何依赖"当日行业广度/主线"的规则在这两窗覆盖 0/117、0/19 天，Δ 恒为 0。把 Δ≡0 读成"规则无影响"会得出完全错误的方向结论。
- 永久规则：**(a) 任何 canonical 三窗测量脚本在跑候选前，必须先打印"基线三窗 cohort"，并与已知 canonical 记录（L-109/L-094）比对；不一致先修基线，不得直接解释候选 Δ。** **(b) 候选规则的每一个闸门输入都要打印"覆盖天数/总天数"，覆盖不足的窗口判 `NOT_EVALUABLE`，禁止计入结论、禁止用 Δ≡0 代替"未评估"。** **(c) 分位类输入必须走 `attach_ivol20_pct`/`attach_ivol_dn20_pct` 预附；"缺字段保守放行"是生产安全设计，但在研究脚本里会伪装成"规则无效"。** **(d) 依赖市场广度（main_industries/breadth）的规则，在 W2/W3 落地前必须先补历史快照构造，否则规则只在 W1 生效，天然过不了三窗门禁。**
- 相关：L-109（v4 基线 canonical 数值与残留风险 ⑤ 的复跑）、L-013（regime 归因口径）、L-071/L-084（生产同构口径）、L-108（声明式规则通道）、L-111（记录可复现）。

## L-113【能力 + 经验规律】出场策略必须能重算 W2/W3 净收益才算三窗可测；在现有入场质量下，"抬均值"的出场改动必然压低胜率，三窗口 WR≥60% 无法从出场侧达成

- 状态：active（一条能力口径 + 一条经验规律）。
- 能力口径（可复用重建法）：此前 W2 前瞻 / W3 第三窗的净收益只来自固定回放缓存的 `backtest_trades`，**出场参数改不动**——任何出场侧候选都只有 W1 可测，属于 L-112 说的"单窗静默生效"。解法与验证（`scripts/research_exit_policy_canonical.py`）：
  - 选择仍走真实 `evaluate_selection_policy`（v4 artifact + 预附 `ivol20_pct`/`ivol_dn20_pct`），出场用 `_simulate_card` 真实因果模拟；
  - bar 由 `daily_kbars` 重建 T+1 起 9 根（与冻结快照同长度），**入场价取信号日收盘**（`recommend_price`）；
  - 前置断言（每次运行都跑）：W1 库重建净收益 == 冻结快照逐笔净收益（实测 982 笔 max|Δ|=0），W2/W3 库重建基线也 == 缓存回放基线（n695 均 −0.0967 sum −67.20；n95 均 −0.0414 sum −3.94）。**先一致再解释 Δ**，否则重建偏差会被误读成候选效果。
  - 出场变体一律用 `dataclasses.replace` 改嵌套策略；注意 `stop_loss.default_loss_pct ≤ maximum_loss_pct`，改止损宽度必须同时抬 `maximum_loss_pct`，否则构造期直接抛错（这是好事：不会静默失效）。
- 经验规律（本轮三窗实测，绝对口径）：baseline W1 +0.4132/55.1%/PF1.227/sum+405.75 · W2 −0.0967/54.1%/0.953/−67.20 · W3 −0.0414/48.4%/0.979/−3.94；**关闭 trailing（只留 +6% 止盈与 −4.5% 止损）首次让三窗 sum_net 全正**：W1 +0.6253/49.3%/1.284/+614.08 · W2 +0.1665/46.9%/1.065/+115.74 · W3 +0.2344/46.3%/1.100/+22.27；再叠 `stop 6%` 得 W1 +0.6575/52.1%/1.284/+645.67 · W2 +0.1147/50.8%/1.041/+79.75 · W3 +0.2968/51.6%/1.120/+28.19。**但每一条都让 WR 下滑**（55.1→49.3/52.1 等），收紧止盈（5.0/4.0）能把 WR 抬回 1–2pp 却把 W3 的 sum 打回负值。单调方向说明：均值收益与胜率在当前入场质量下是**此消彼长**，不是同向可求的调参问题。
- 与闸门的关系（必须说清，避免自我表扬）：`trail_off` 虽然三窗 sum 全正，但按 L-010 的 `evaluate_challenger` 在 W1 被判 FALSIFIED（WR 与 MDD 两项辅助同时退化），W2 也 FALSIFIED，仅 W3 PRODUCTION。**因此它是 FINDING，不是可发布候选**：三窗必须全过才是 PASS。
- 永久规则：**(a) 任何声称"三窗验证"的出场候选，必须附"库重建基线 == 冻结/缓存基线"的前置断言输出；只跑 W1 的出场结论不得写成三窗结论。** **(b) 出场变体必须断言相对基线确有字段差异，防止 Δ≡0 被读成"无影响"。** **(c) 用户目标里的 WR≥60% 是"少亏"指标，PF≥1.2/sum>0 是"多赚"指标；在当前入场质量下二者方向相反，出场侧已实测无解（本条的负结果），后续必须去入场侧找"更少亏损笔"，不得继续在出场参数上循环。**
- 相关：L-112（静默失效/基线前置断言）、L-010（challenger 唯一闸门）、L-021（必须看累计与 MDD，不看单笔均值）、L-016（串行与 champion 重放）、L-110（整策略剔除三窗消融全否，待其分支合并后以其 canonical 文本为准）。

## L-115【测量口径硬规则】"面板口径"与"全管线重放口径"在第 3 窗结论相反；根因不是区间/宇宙/ivol，而是重建卡只剩 4 个字段 → 大部分 v4 卡级规则静默失效

- 状态：active（测量口径硬规则 + 一次选项排除实验）。
- 现象：同一句"三窗 sum_net>0"在两套口径下第 3 窗符号相反。面板口径（`research_verify_execution_policy_v3.py`，本轮逐位复现）：W1 n=981/57.6%/+0.6448/1.374/+632.6、W2 n=693/57.4%/+0.0468/1.023/+32.4、**W3 n=94/55.3%/+0.2737/1.161/+25.7**；全管线重放口径（本仓 `--targets none` 三窗面板，含 dragon-tiger 退役后基线）：W1 n=1085/57.2%/+0.3452/1.186/+374.5、W2 n=649/56.2%/+0.1714/1.077/+111.2、**W3 n=105/46.7%/−0.3611/0.857/−37.9**。
- 三个候选解释逐一排除（都可复现）：
  1. **不是窗口区间**：面板口径 W3 实际只覆盖 **19 天**（2026-08-07~09-02：历史 backtest run 的 `D0/D1` 与 `build_market_snapshots` 可覆盖日取交集），而用户口径 W3 是 30 天（2026-08-01~09-13）。但把全管线重放**限定到同 19 天**仍是 n=73/WR43.8%/**avg −0.4978**/sum −36.3 → 符号不变，区间不是根因。
  2. **不是候选宇宙**：把全管线从 `historical_replay=True`（daily_kbars 重建）换成与生产同源的实时报价池（`--universe local_pool`，`stock_quotes` 覆盖 2026-05-22 起），W3 指标**逐位相同**（n=105 / avg −0.3611 / PF 0.857 / MDD −19.84）→ 宇宙不是根因。
  3. **不是 ivol 分位缺失**：面板口径在 `_selected()` 里已 `attach_ivol20_pct` / `attach_ivol_dn20_pct`，v3/v4 尾部否决真实生效 → 已排除。
  4. 剩下的是**卡片字段完整性**：`research_riskveto_canonical.canon_groups` 把候选重建成 `{code, final_score, industry, signal_price}` 四个字段。v4 policy 的卡级规则（组件分/证据分与有效分数线、`_regime_*` regime 标记、执行可行性、support_ma5 等）在缺字段时按设计**保守放行**，于是同区间选出更多票（面板 94 vs 全管线 73）且更乐观。本轮同一机理在自建面板上先复现了一次：只保留白名单标量时离线 policy 在 W3 2026-08-04 多出一张票（64.38 vs 64.40 的边界票）——补回组件分/质量分/`_regime_oscillation_hard_veto` 后逐日复现选中集合。
- 处置：**目标口径统一采用"全管线重放"**（两种生产同源宇宙一致、且方向与 LIVE 实盘 n=368/avg −1.104%/PF0.64 一致）；面板口径只保留其原本用途——**出场参数 A/B**（同面板配对，选择集固定，配对差仍有效，故 v3/v4 出场改动的判定不因此作废）。
- 永久规则：**(a) 任何以"重建卡"为输入的选择类结论，必须先证明重建卡与生产卡字段等价（保留全部 policy 可读字段），并用逐日选中集合断言把关；字段白名单是最容易犯的静默失真。** **(b) 三窗指标必须同时写明"覆盖的完整日期区间"与"候选来源"（本次重放 / 库里已存历史 run）；覆盖不足的窗口判 NOT_EVALUABLE，不得用截断区间的正数当目标达成证据（承接 L-112(b)）。** **(c) 同一候选在两套口径下结论相反时，以"两套独立生产同源宇宙互相一致"的那一方为准，而不是以数字更好看的那一方为准。**
- 复现：`backend/scripts/research_strategy_ablation_fast.py --windows W3 --targets none --universe local_pool`（与 `historical` 对照逐位相同）；`--panel-dir` 导出后脚本内 `_assert_panel_fidelity` 逐日断言；面板口径复现命令见 L-113/`research_verify_execution_policy_v3.py`。
- 相关：L-112（静默失效/覆盖断言）、L-113（出场口径与三窗可测性）、L-110（生产同构）、L-114（本轮退役与裸 `ExecutionPolicy()` 陷阱）、L-071（研究必须与生产同构）。

## L-116【判定口径硬规则】`evaluate_challenger` 的 MDD 必须传**负值**：传 `abs()` 会反转极性，既误杀正确候选、也误放行本该 FALSIFIED 的改动

- 状态：active（判定口径硬规则；含一次自纠更正）。
- 机制：`PerformanceSnapshot.max_drawdown_pct` 的语义是"回撤深度"，判定里算 `challenger − champion`，docstring 明写 **"A less-negative max drawdown is an improvement"** → 必须传 `(cum - cum.cummax()).min()` 的负值（如 −24.4 → −23.2 才算改善）。传 `abs()` 时 −24.4/−23.2 变成 24.4/23.2，delta = −1.2 → 被 `_regresses` 判成**退化**，极性正好反了。
- 误杀例（本轮）：共识闸门候选族在 W2 只因 `max_drawdown_pct` 被列为退化而卡住；改成负值后 `consensus2` / `consensus2_weak` / `consensus2_weak_osc` / `consensus2_soft6_weak` 四个变体**三窗全过**（各自的 Δcohort 与 improvements/regressions 见 `output/research/entry_rule_panel_consensus.json`）。
- 误放行例（本轮自纠）：`dragon-tiger-smart-money` 退役当时被报成"三窗全过"，是 `abs()` 造成的。按正确负值口径复算为 **W1 PRODUCTION / W2 FALSIFIED / W3 PRODUCTION**——W2 的 `win_rate_pct`（57.2%→56.8%）与 `max_drawdown_pct`（−21.86→−24.01）同时退化，两项辅助退化超过 L-010 允许的"至多一项"。已更正 `docs/strategy-retire-2026-09-15.md`；退役决定本身保留（三窗 avg/sum/PF 同向改善），但**不再宣称"三窗全过"**。
- 永久规则：**(a) 任何调用 `evaluate_challenger` 的脚本/分析必须传负值 MDD（`(cum - cum.cummax()).min()`），禁止 `abs()`；`scripts/research_exit_sweep_three_window.py`、`research_exit_policy_canonical.py` 是正确范例。** **(b) 任何"某窗/三窗通过闸门"的声明必须附一条可复现命令，且该命令必须打印每窗的 `improvements` / `regressions` 列表——本轮正是靠这两个列表才看出极性错误，只看 PRODUCTION/FALSIFIED 标签看不出来。** **(c) 已发布的判定若事后发现口径错误，必须在 LESSONS 里显式写更正（本条即范例），不得静默覆盖历史结论。**
- 相关：L-010（唯一闸门）、L-058（逐月同号）、L-114（退役落地）、L-115（口径一致性）、L-117（共识闸门 v5）。

## L-118【正面 FINDING，已落地 v6/v7】强牛·高潮日"只留前 N 张"是首个能在最近窗口把 sum 转正的入场旋钮；v6（N=3）端到端 2/3、v7（N=2）W3 五项全改善

- 状态：active（已发布 v7 为默认；含一条口径更正与一条取舍口径）。
- 诊断（v5 之后）：W3 的亏损按交易日高度集中在 `强牛·高潮`——最差 5 日全是该 regime（08-03/08-12/08-17/08-20，单日 −20~−25），成交多为 **−5.66% 隔夜跳空止损**；出场侧无解（L-113），只能"那天少买、只买最强"。
- 同轴筛查（26+ 变体，面板口径、Δ 基线 v5）：① `climax_nonweak_extra`（高潮抬线）8→12/16/24 **Δ≡0，是死旋钮**；② `climax_output_divisor` 2→3（= 10 取 4）W1/W3 过、W2 退化；③ 共识阈值推到 3（任意 regime 组合）W1/W2 好、**W3 崩 −0.62**；④ **高潮日只留前 N**：N=3 → 面板 3/3、端到端 2/3；N=2 → **端到端 W3 五项全改善**。
- 端到端（全管线重放，vs v5 基线）：**v7 W3 n66 / WR 54.5% / avg +0.4237 / PF 1.186 / sum +28.0 / MDD −15.69（5 改善 0 退化）**；W1 n795 / 58.5% / +0.6079 / 1.336 / +483.3（4 改善）；W2 n499 / 54.5% / +0.2809 / 1.123 / +140.2（WR −2.0pp、MDD −1.31 → 2 项辅助退化，判 FALSIFIED）。
- **取舍口径（用户 2026-09-15 明确）**：不要求每个历史周期都正，**以最近周期为主**；W2 的让价是显式接受的成本，已记录在 `docs/production-selection-v7-strong-climax-top2-2026-09-15.md`。发布判定仍逐窗给 `evaluate_challenger` 结论，不得只报对结论有利的窗口。
- 口径更正：v6 的面板筛查曾给出 W2 Δ+0.419（3/3），但端到端 W2 是 FALSIFIED——差在 **Δ 基线**：面板的"离线 v5 基线" avg=+0.2589，端到端 v5 基线 avg=+0.2066（panel-vs-harness 边界差，见 L-115）。**结论：发布声明必须以端到端全管线重放为准，面板只用于排序/筛选。**
- 相关：L-119（筛查器静默失效）、L-117（v5）、L-116（MDD 符号）、L-115（面板 vs 全管线）、L-113（出场侧无解）、L-010（闸门）。

## L-119【流程硬规则】入场筛查器的两类静默失效；以及"面板 Δ 基线 ≠ 端到端基线"

- 状态：active（流程硬规则；本轮两次踩坑后固化）。
- 静默失效 ①：降分变体只改 `final_score` 时 Δ≡0——`apply_pool_rules` 读的是 **`selection_score`**（缺省才回落 `final_score`）。正确做法：同时改 `final_score` / `selection_score` / `portfolio_rank_score`（本轮把 `penalize_dom:*` 从"看起来无效"修成真实生效）。
- 静默失效 ②：请求了不存在的规则名时静默回落 identity，会让"变体未注册"伪装成"Δ≡0"（本轮 `penalize_dom:*` 因挂在 `--single-skill` 分支下未注册，就出现过一次）。
- 静默失效 ③（口径层）：面板筛查的 Δ 基线是**离线重跑**的当前默认策略，与端到端 harness 的基线存在边界差（本轮 W2：+0.2589 vs +0.2066），足以把 FALSIFIED 说成 PASS。
- 永久规则：**(a) 任何"删卡/改分"变体必须断言它确实改变了至少一张卡的分数或集合（Δ≡0 要先怀疑变体没生效，而不是先解释成"无影响"）。** **(b) 规则名必须显式校验，未注册即报错。** **(c) 发布级结论只认端到端全管线重放；面板口径只用于候选排序与筛选，且报告里必须区分两种基线。**
- 相关：L-118（本轮发布）、L-115（面板 vs 全管线）、L-112（静默失效家族）、L-111（记录可复现）。

## L-121【口径硬规则 + 候选】卡级 veto 的面板口径会高估"剔除"的收益：v8（无支撑高波动否决）端到端把 W3 胜率从 54.5% 压到 51.0%，与面板预测（+3.9pp）反向

- 状态：active（一条口径硬规则 + 一个"已验证但不作为默认"的候选 artifact）。
- 背景（用户建议："DSA 回撤好但收益低 → 把它的回撤特征用到其他策略"）：W2 里 DSA 相关选中卡的共同点是**有 MA 支撑**（sup5 0.37 vs 无 DSA 卡 0.16，WR 62.6% vs 48.4%）；W3 里亏损卡集中"高 ivol + 高位 + 无支撑"，赢家是低位低波动有支撑。据此提出 `ivol20_pct ≥ 0.70 且无 MA5/MA10 支撑 → 剔除`（v8）。
- 面板口径：W1 WR 60.0%/PF 1.420、W3 WR 59.0%/PF 1.446/Σ+53.9 → 看起来是本轮最强候选。
- **端到端实测（W3）**：n66→51、WR 54.5%→**51.0%**、avg +0.4237→**+0.6230**、PF 1.186→**1.277**、Σ +28.0→**+31.77**、MDD −15.69→−16.11。
  → 收益类指标改善，**但胜率下降 3.5pp**（面板预测 +3.9pp，方向相反）。
- 机制：该 veto 在**生产政策链内部**执行（共识闸门之后、动态软降线之前），剔卡改变当日候选集合并可能触发软降线引入其它卡；面板筛查把同一规则当作"先过滤候选池"，无法复现这层耦合。
- 处置：v8 保留为可显式加载的候选（`production_selection.v8.json`，默认仍是 v7），并记录其"PF/sum 更高、WR 更低"的性质，供未来"胜率已达标后叠加收益"时复用。
- 永久规则：**(a) 任何卡级 veto（删卡）的收益必须在端到端全管线重放上确认；面板口径只能用于候选排序，且当面板与端到端方向相反时以端到端为准。** **(b) 报告的"剔除类"候选必须同时给出 n 与 WR——剔卡天然会提高单笔均值、压低保留样本的胜率结构，只看 avg/PF 会误判。**
- 相关：L-119(c)（发布只认端到端）、L-115（面板 vs 全管线）、L-118（v7 默认）、L-120（权重口径与已发布配置）。

## L-123【出场轴 + 证伪】出场参数是"阈值型"不是"连续型"；trail_act 1.5→0.8 提升 WR 与 MDD，但让价 W1/W2 累计收益

- 状态：active（一条轴结论 + 一个 FALSIFIED 候选）。
- 扫描（W3 端到端，生产权重）：`trail_act 1.0` **≡ 基线**（56.1%/+0.5192/PF1.241/Σ+34.3/MDD−15.69）；
  `trail_act 0.8` = 56.1%→**57.6%**、avg +0.5117→**+0.5814**、PF 1.234→**1.277**、Σ +33.8→**+38.4**、
  MDD −15.69→**−15.04**（五项全改善）；`trail_callback 0.8→1.2/0.6` **无任何变化**（该 mode 下不是绑定参数）；
  止损 4.0/6.5、`horizon_days 8` 全部更差（sl40 WR 53.0%、hz8 avg +0.2168）。
  → 中间值不存在，"1.5 或 0.8"是离散开关；这条轴已探尽。
- **三窗端到端（同权重同 n 对照）**：
  | 窗口 | 基线 act1.5 | act0.8 |
  |---|---|---|
  | W1 | n792 / 58.8% / +0.6277 / PF1.348 / Σ+497.1 / MDD−46.76 | n792 / **59.2%** / +0.5672 / PF1.330 / Σ+449.2 / **MDD−39.20** |
  | W2 | n497 / 54.7% / +0.3829 / PF1.169 / Σ+190.3 / MDD−27.15 | n497 / **55.3%** / +0.3312 / PF1.154 / Σ+164.6 / **MDD−23.89** |
  | W3 | n66 / 56.1% / +0.5117 / PF1.234 / Σ+33.8 / MDD−15.69 | n66 / **57.6%** / **+0.5814** / **PF1.277** / **Σ+38.4** / **MDD−15.04** |
- 机制：激活阈值降到 0.8 后，更多单子走 trailing（W2：trailing_stop_gap 157→187），硬止损减少
  （stop_loss_hit 122→109），但同时也把一部分本会走 trailing_stop_hit 的赢单提前了结（142→135）
  → 胜率与回撤改善、累计收益让价。
- 裁决：**1/3 过闸门（W1/W2 主收益三项同降且无 ≥+3pp WR 补偿）→ FALSIFIED**，`execution_policy.v5.json`
  只作为候选保留（不写 registry、不改默认）。
- 永久规则：出场改动必须同时报 **累计收益 / MDD / 胜率** 三向，且"提胜率+降回撤但让价累计收益"的改动
  不算 PASS（L-021 强化）。
- 相关：L-113（出场侧无法单独达成三窗 WR≥60%）、L-021（必须看累计与 MDD）、L-118（入场的 climax 旋钮才是收益来源）。

## L-124【候选 + 证伪】换手率是三窗唯一同号的横截面特征，但端到端只在 W2 立住（W1/W3 否）

- 状态：active（一条特征结论 + 一个 W2 单窗候选 artifact `production_selection.v11.json`，默认不启用）。
- 池级证据（已选中样本 n=1355，按换手分层）：`turnover_rate ∈ [8,12)` 这一档在**三个窗口都**低质量——
  W1 WR 53% vs 60%、W2 47% vs 54–59%、W3 50% vs 61–65%（avg 同样更低）。这是本轮筛查中唯一三窗符号一致的横截面特征。
- 机制：`high_turnover_veto_pct`（`app/engine/aggregator.py`，v11 = v7 + 阈值 8）。缺字段保守放行；默认 None = 关闭。
- **端到端三窗**：
  | 窗口 | 基线（v7+生产权重） | v11（turnover<8） | 闸门 |
  |---|---|---|---|
  | W1 | n792 / 58.8% / +0.6277 / Σ+497.1 / PF1.348 / MDD−46.76 | n696 / **59.6%** / +0.5913 / Σ+411.5 / PF1.347 / MDD−45.76 | **FALSIFIED**（Σ −85.6、PF 持平） |
  | W2 | n497 / 54.7% / +0.3829 / Σ+190.3 / PF1.169 / MDD−27.15 | n469 / **55.7%** / **+0.4344** / **Σ+203.7** / **PF1.191** / **MDD−23.66** | **PRODUCTION**（五项全改善） |
  | W3 | n66 / 56.1% / +0.5117 / Σ+33.8 / PF1.234 / MDD−15.69 | n66 / 53.0% / +0.4449 / Σ+29.4 / PF1.195 / MDD−15.04 | **FALSIFIED**（WR −3.0pp、PF −0.039） |
- 统计强度：W3 的 Δcohort −0.423 CI[−1.635,+0.356]、只有 6 个变动日（4 好 2 差）；W2 Δcohort +0.092 CI[−0.260,+0.441]、52 个变动日（29 好 23 差）。
  → **两个窗口都不显著**，W2 的"五项全改善"与 W3 的"三项退化"都在噪声量级；因此不作为默认，但 W2 的 PF 已到 1.191（离 1.2 只差 0.009），保留为后续"W2 收口"的起点。
- 相关：L-121（卡级 veto 的面板高估）、L-125（本轮第三次确认）。

## L-125【流程硬规则】卡片级规则的面板口径已在 W3 连续三次给出**方向相反**的结论；W3 的卡级裁定只能在端到端做

- 状态：active（硬规则，取代"面板可用于候选排序"的宽松表述）。
- 证据链（同一族规则、同一 W3 窗口，面板 vs 端到端全管线重放）：
  | 候选 | 面板 W3 预测 | 端到端 W3 实测 |
  |---|---|---|
  | v8 无支撑高 ivol 否决（L-121） | WR 59.0%（+3.9pp） | WR 51.0%（**−3.5pp**） |
  | v9 配额槽（L-122） | WR 57.8% / Σ+46.3（四项改善） | WR 57.8% / Σ+46.3（**同向**：四项改善、MDD −3.6 变差） |
  | v11 高换手闸门（L-124） | WR 55.9%（+0.8pp）/ avg +0.449→+0.652 | WR 53.0%（**−3.0pp**）/ avg +0.5117→+0.4449 |
- 为什么面板在 W3 系统性失准：W3 只有 30 个交易日、66 笔选中，**任何一次"剔卡→下一名递补"都会把 2–4 笔换成完全不同的票**，
  而面板冻结的是导出当日（v4 政策上下文）的候选集合与字段；剔卡改变集合后，面板的"递补链"与生产政策内部
  （共识闸门 → 尾部否决 → 动态软降线 → 行业分散惩罚）的递补链不是同一串卡。
- 永久规则：**(a) W3（或任何 <40 笔的窗口）的卡级增删，一律先跑端到端再下结论；面板只允许用于"产生假设"，不得用于排序之外的裁定。**
  **(b) 报告卡级候选时必须同时给"面板预测 + 端到端实测"两列，禁止只报面板。** (c) 门槛效应的规则（`≥X` 型）在 W3 尤其脆弱，
  因为 W3 的分布尾部恰好就是阈值附近（换手 8–10%、ivol 0.7–0.8、背书数 3）。
- 相关：L-119/L-121（面板口径家族）、L-115（面板 vs 全管线首次发现）、L-124（本轮案例）。

## L-126【正面 FINDING】用"已结算的近 15 日多背书边际"逐日切换选股政策 —— 首个能同时覆盖 W1/W3 的机制

- 状态：active（机制已验证；W1/W3 已达标，W2 待收口；产线化改造尚未落地）。
- 问题：`≥3 背书`是 W1/W2 的强正信号、W3 的强负信号（L-125），而 regime/情绪/涨停家数/ivol/分数差
  等**当日可观测**特征全部无法门控（同一桶在 W1/W2 为正、W3 为负）。唯一可行的观测量是"**已结算的近期表现**"。
- 门控统计量（严格因果，`t` 日只用 `t` 之前已结算的成交，K=15 交易日）：
  `edge(t) = mean(net | 背书数 ≥3) − mean(net | 背书数 <3)`；样本 <5 时不施加（保守 = 与默认一致）。
  - W3 的 edge 全时段为负（23 天 p90 = −1.58），W1 中位 +0.28、W2 中位 +1.31 → **该统计量能识别 W3 段**。
- 三态门控（本轮 V2 夹具）：
  1. `edge > 0` → v14（换手<8 + ≥3 共识）；
  2. `edge < −1.5` → v13（≤2 反向共识）；
  3. 其余 → v11（换手<8）；配合 `execution policy act0.8`。
  触发分布：W1 122/59/63 天、W2 84/19/25 天、**W3 0/21/9 天**（W3 全部走反向共识分支）。
- 端到端（生产权重 DSA0.5/陈小群1.5）：
  | 窗口 | 基线 | 自适应闸门 | 是否达标 |
  |---|---|---|---|
  | W1（三态+act0.8） | 792 / 58.8% / +0.6277 / PF1.348 / Σ+497.1 | 582 / **63.1%** / +0.8725 / **PF1.577** / **Σ+507.8** | ✓✓✓ |
  | W3（V2） | 66 / 56.1% / +0.5117 / PF1.234 / Σ+33.8 | 57 / **61.4%** / **+1.0972** / **PF1.639** / **Σ+62.5** | ✓✓✓ |
  | W2（二态闸门，不含反向分支） | 497 / 54.7% / +0.3829 / PF1.169 / Σ+190.3 | 343 / 59.5% / +0.9295 / PF1.459 / Σ+318.8 | WR 差 0.5pp |
- 工程形态：研究侧 `research_strategy_ablation_fast.py --gate-file/--gate-policy-version`（逐日政策切换，
  spawn 子进程必须显式传参，否则 gate 静默失效——本轮踩过一次）。产线侧仍需把 edge 统计量接到
  选择咽喉（从 `recommendations` + `recommendation_outcomes` 计算），**未做之前不得宣称已发布**。
- 相关：L-125（面板口径）、L-122（配额槽）、L-124（换手闸门）、L-010（唯一发布闸门）。

## L-128【口径硬规则 + 撤回】自适应闸门的统计量必须建立在**固定参考书**上；用"策略自己的选股"统计会自参照

- 状态：active（硬规则 + 一次默认启用撤回）。
- 背景：L-126 的自适应共识闸门（`edge = mean(net|背书≥3) − mean(net|背书<3)`）在研究侧是用
  **冠军 v7 的选择**（固定参考书、跨窗一致）算的，因此三窗结果可信。
- 审计发现（2026-09-17）：产线版 `app/services/consensus_edge.py` 从 `recommendations`
  ——**即"本策略自己的选股"**——统计 edge，而两条分支本身按背书数筛卡：
  v20 只留 ≥3、v21 只留 ≤2 → 两侧样本由**不同分支日**贡献，统计量自参照（self-censoring）。
- 验证：把 edge 改用 V3 自身选股重算，逐日分支与研究闸门文件仅 **5–7% 一致**（W1 7%、W2 5%、W3 0%）
  → 产线口径与研究口径不是同一个量。
- 处置：默认版本回退 v19 → **v15**（只保留换手<8% 与成交额<20 亿两个端到端验证过的横截面闸门，
  不做共识方向切换）；v19/v20/v21 与 `consensus_edge.py` 保留在库中但默认不启用。
  代码内写明修复路径：**必须在参考样本上重算 edge**（v7 shadow 选股，或盘前候选池 + 因果结算），
  再重新启用 `adaptive_consensus_enabled`。
- 永久规则：**(a) 任何"自适应/元层"统计量必须来自与当前策略无关的固定参考样本（shadow 书、候选池、
  或历史冠军），否则会被自身筛选规则污染。** **(b) 研究侧的两遍近似（用冠军历史算统计量、再喂给候选）
  在产线化时必须显式说明并验证等价性——"研究三窗达标"不等于"产线已复现"。**
- 相关：L-126（机制与三窗结果）、L-127（成交额/换手闸门）、L-125（面板口径）、L-010（发布闸门）。

## L-129【正面 FINDING，已发布 v26】横截面闸门族把三窗同时推到 WR≥60/PF≥1.2/Σ>0（不依赖任何自适应统计量）

- 状态：active（已发布为默认：`production_selection v26` + `execution_policy v5.0.0`）。
- 组成（全部为**当日可得**的横截面规则，逐条在三窗端到端同号）：
  1. `turnover_rate ≥ 8%` 剔除（L-124）；
  2. `amount_yi ≥ 20 亿` 剔除（L-127，与 DSA 自身 universe 同源）；
  3. `chg20 ≥ 22%` 剔除（剔最高 30%：W2 +2.6pp / W3 +4.2pp / W1 +0.5pp；与 DSA `overextended_chase` 同源）；
  4. `max_dd60 ≥ −15.61%` 剔除（"一路平滑新高"的票：W2 +2.8pp / W1 +1.0pp / W3 +2.0pp）；
  5. 出场 `trailing.activation_gain_pct 1.5% → 0.8%`（L-123）。
- 端到端三窗（生产权重）：W1 453/63.36%/+0.8082/PF1.591/Σ+366.1/MDD−12.73；
  W2 248/62.90%/+0.8474/PF1.537/Σ+210.2/MDD−23.46；
  W3 54/61.11%/+1.2276/PF1.619/Σ+66.3/MDD−9.48 —— **三窗同时满足用户验收口径**。
- 与 L-126 的关系：研究口径下的自适应闸门同样能达标，但其产线统计量自参照（L-128）不可用；
  **本轮改用"不依赖统计量的横截面闸门族"达到同一目标，工程上更简单、可复现、无元层风险。**
- 闸门口径差异：W1 在 `evaluate_challenger` 上 FALSIFIED（累计收益 −131pp 超过 1pp 回退上限），
  但满足用户口径（Σ>0）且 WR/PF/MDD 全面改善（以 −43% 的笔数换取 +29% 的单笔均值与 −73% 的回撤）。
- 可复用规律：**"追高维度"（换手/成交额/20 日涨幅/平滑上涨）是本系统最稳定的负向特征族**——
  四条规则的阈值虽取自样本分位，但方向与 DSA 既有 universe 的经验一致，且在三窗上同号。
- 相关：L-123（出场）、L-124（换手）、L-127（成交额）、L-128（自适应统计量禁用）、L-010（发布闸门）。

### L-129 补记（同日最终口径 v27）
生产 preset 的每日输出上限是 **6 张**（policy 之后再按 display_limit 截断），而 v26 的三窗测量用的是
policy 的 `daily_output_limit=10` → 多算了每天第 7–10 张。把上限显式写进 policy 得 **v27**，重测：
W1 366/63.11%/PF1.574/Σ+291.0/MDD−15.16、W2 209/62.20%/PF1.601/Σ+197.0/MDD−23.80、
W3 45/**64.44%**/**PF2.158**/Σ+84.6/**MDD−7.16** —— 三窗仍全部达标且 W3 明显更优。
**口径教训：研究重放必须显式对齐生产 preset 的 output_count（display 截断），否则会把"不会真正持有"的票算进指标。**

## L-133【入场规则】补充成交必须由信号日策略决定，目标价未命中不能用于选择更早的开盘价

- 状态：active（已加入策略配置、策略页回测口径与三窗口研究工具）。
- 证据：最近 60 天 14 条未触发推荐中，7 条完成五个交易日观察，6 条上涨，平均参考收益 +7.90%。把全部 `target_touch` 改成下一交易日开盘，W3 的 WR、PF 与 MDD 同时变差；按卡片最高分策略选择入场时点后，`chao-gu-yang-jia-skill` 与 `daily-stock-analysis-skill` 的联合候选每窗信号数为 255/132/26。
- 三窗口：W1 354 笔、WR 63.3%、PF 1.548、Σ+271.63%、MDD -15.03%；W2 201 笔、WR 61.2%、PF 1.602、Σ+192.65%、MDD -25.43%；W3 44 笔、WR 70.5%、PF 2.959、Σ+105.08%、MDD -6.30%。三个窗口的 `evaluate_challenger()` 均返回 `PRODUCTION`。
- 生产实测（合并后重跑 67 个交易日，cohort `237e3bc0289e`）：近 60 天成交 67 → 81 笔、Σ+55.77% → +84.63%、未触发 14 → 1 笔；全窗口 129 笔、WR 62.0%、Σ+121.61。
- 永久规则：**(a) 入场方式属于策略信号，使用 `default_entry_mode` 或 setup 的 `entry_mode` 表达；(b) 研究补充入场必须经过生产 `_simulate_outcome`；(c) 全局改入场方式前必须保留策略分组，每窗候选信号数至少 20；(d) 任何回测引擎都必须读取策略声明的入场方式，否则页面收益与生产成交不一致。**
- 吸收位置：`app/engine/strategy_runner.py`、`app/engine/skill_loader.py`、`app/services/entry_policy.py`、`app/services/backtest/strategy_profile.py`、`scripts/research_entry_mode_three_window.py`、`docs/炒股养家与基础短线-开盘入场-2026-09-18.md`。
- 相关：L-009（统计门槛）、L-010（发布判定）、L-018（参数研究）、L-023（`final_score`）、L-025（仓位计算）、L-129（Top6 口径）。

## L-135 龙虎榜历史事件必须保留原因与统计区间，股票级汇总不能证明持续持仓

- 状态：active。
- 适用：龙虎榜事件序列、席位参与研究、上榜后整理策略。
- 证据：当前 `dragon_tiger` 以股票和日期唯一保存；`state_adapters.py` 同日重复记录合并原因文字，金额保留第一条。单日榜与多日榜的金额统计范围因此无法完整恢复，表内也没有席位身份。固定整理规则三窗信号研究为 FALSIFIED，记录见 `docs/reviews/dragon-tiger-strategy-correctness-2026-09-21.md`。
- 永久规则：研究持续参与必须保留原始上榜原因、统计区间、席位身份和发布时间；多日榜与单日榜不得直接累加推断持仓。未上榜期间的持仓变化保持未知。上榜且涨停只定义候选范围，交易信号需要独立的可得证据验证。
- 吸收位置：`backend/skills/dragon-tiger-reaccumulation/SKILL.md`、`backend/scripts/research_dragon_tiger_reaccumulation.py`。
- 相关：L-014、L-078、L-133、L-134。

## L-136 运行 worker 租约只在阶段边界续期，长阶段必须自带段内超时与降级

- 状态：active。
- 适用：任何新增或耗时不确定的 pipeline 阶段，尤其含外部 LLM／网络调用的阶段。
- 证据：2026-09-21 两次 formal run（`run_20260921_030714_c569e4`、`run_20260921_033539_d3143d`）在 REVIEW 阶段连续运行 22–24 分钟，超过 `RUN_HEARTBEAT_STALE_SECONDS=1200`；阶段内不续租，lease 到期后被判定 stale 并 interrupt，两轮推荐全部作废（候选、分数、辅助数据都白跑）。
- 永久规则：**(a) 耗时不可控的阶段必须自带段内超时，并在超时时产出明确降级产物（超时=降级，不是失败）；(b) 不得依赖阶段边界续租来覆盖单阶段长尾；(c) 任何「外部依赖变慢」的新阶段上线前，先确认最坏耗时可被 lease 覆盖。**
- 吸收位置：`app/services/runs/stages/adapters.py::ProductionReviewExecutor.review_candidates`（`asyncio.wait` + 整批超时，超时条目标记 `agent_review_stage_timeout`）、`app/core/config.py::agent_review_stage_timeout_seconds`。
- 相关：L-137（LLM 复核口径）、L-010（发布判定）。

## L-137 LLM 复核不参与分数，只做标记与「生效时」的硬否决

- 状态：active。
- 适用：聚合权重、共识惩罚、风险/证据分量、LLM 提供方可用性波动。
- 证据：LLM 的 `summary`/`risks` 曾并入 signal 的 `evidence`/`risk_flags`，直接进入聚合器 risk 与 evidence 分量；`_consensus_boost` 还按 `oppose>=2`（×0.90）与 `strong_support`+`veto` 并存（×0.88）改写最终分。LLM 网关当日出现 `model_circuit_open`/`model_rate_limited`（2026-09-21 formal run：verified 4 / partial 8 / degraded 48），同一批候选的分数与出票随 LLM 可用性漂移。
- 永久规则：**(a) `skill_agent` 聚合权重恒为 0；(b) LLM 的 summary/risks 不得写入 `risk_flags`/`evidence` 等评分字段，只留在 `agent_skill_review` 供审计与展示；(c) 共识加成只基于策略规则分；(d) LLM 仅在真实生效（无 error 的真实复核结论）时保留硬否决与 `llm_reviewed` 标记，失败/降级/超时一律不影响分数与出票集合。**
- 吸收位置：`app/engine/aggregator.py::_consensus_boost`、`app/engine/agent_skill_runner.py::enrich_signal_with_agent_review` / `agent_only_signal`、`app/services/workbench_service.py::_build_recommendation_card`、`tests/test_run_workbench_golden_master.py`、`tests/test_aggregator.py`。
- 相关：L-136（长阶段超时）、L-023（`final_score` 口径）、L-133（策略声明入场方式）。

## L-138 涨停预测、成交状态与交易净收益分别验收

- 状态：active。
- 适用：首板、触板修复、涨停回调及涨停预测研究。
- 证据：`output/limit-up-benchmark-metrics-2026-09-21.json` 保留三个固定形态的逐笔预测与生产模拟结果。最近 40 日首板次日收盘涨停率 20.51%，成交净收益胜率 44.97%，PF 0.71。三个形态均未达到三窗目标。
- 永久规则：涨停预测分别报告次日触及与收盘涨停，分母保留所有次日数据可判断的信号；交易 WR 仅使用已结算成交。官方每日涨停价缺失时标签保持未知。日期窗口必须按交易日计数。信号累计回撤与单笔仓位不能标为账户净值回撤或账户资金利用率。
- 吸收位置：`backend/scripts/research_limit_up_benchmark.py`、`backend/tests/test_limit_up_benchmark.py`。
- 相关：L-021、L-134、L-135。

## L-139 龙虎榜单侧金额保持未知，排行榜重复不累计

- 状态：已验证。
- 适用：`top_inst` 席位金额标准化、同一营业部跨日参与研究。
- 证据：`docs/reviews/strategies-deep-review-2026-09-22.md`；真实披露样本与回归见 `backend/tests/test_dragon_seat_repeat.py`。
- 永久规则：`side` 表示买入额或卖出额排行榜，不能当成金额的方向标记。同一具名席位的重复榜单只计算一次；单日买卖金额分别披露时，只有两项均明确且唯一才计算净额。单侧金额未知不得填零，也不得直接使用该条 `net_buy` 声称完整净买入。无法确认身份的同名席位不用于跨日持仓推断。
- 吸收位置：`backend/scripts/research_dragon_seat_repeat.py::normalize_seats`，生产接入席位历史时必须保留相同检查。
- 相关：L-078、L-135、L-138。

## L-140 移动的工作树 HEAD 不能作为跨进程相等护栏的比对分量

- 状态：encoded（已修 + 真实故障取证 + 回归测试）
- 适用：任何「入队进程算一次指纹、执行进程重算并要求相等」的护栏，尤其是把部署身份塞进该指纹的情形
- 证据：2026-09-22 驾驶舱手动推荐三连失败（`run_20260922_051327_9df153`、`run_20260922_051409_2ac04a`、`run_20260922_051518_66ccb8`），报错「Run 已持久化的 execution_version 与当前策略/因子/执行策略身份不一致」。并排比对入队侧 `result_summary_json.execution` 与执行侧重算值：`execution_policy.fingerprint`（`0904d443…`）、`factor_plan.fingerprint`（`f6218434…`，7 个 factor）、全部策略 `effective_version` **完全一致**，唯一漂移分量是 `application.revision`（入队 `e3ba2fe` vs. 执行侧另一个 SHA）。根因是 L-068 的残留面：`resolve_application_revision` 用 `lru_cache` 在每个进程首次调用时固化 `git rev-parse HEAD` 并回写 `os.environ`，长驻 API 与长驻 Prefect worker 在不同时刻启动即 pin 不同 SHA；而该仓库每隔数小时就落一个 commit（当轮 22:57、22:58 两次提交把 HEAD 从 `e3ba2fe` 推到 `f9b26d9`），于是页面推荐结构性必挂，只有「入队与执行同进程」的脚本运行能成功，长期掩盖了问题。
- 永久规则：**活动工作树的 `git rev-parse HEAD` 不是进程所加载代码的身份**——进程启动后 HEAD 再动，运行中的代码并不改变。因此禁止把它放进任何要求跨进程相等的指纹；跨进程护栏只比对**会改变行为**的分量（request schema、execution policy、策略 descriptor、factor plan），部署 revision 作为「实际执行于哪个版本」**记录而不比对**（推荐运行已有 `recommendation_runs.code_revision` 独立承载，重复放进 hash 属冗余）。执行进程是「实际运行了什么」的权威方，identity 以执行侧为准写入；入队侧与执行侧 revision 不同时，两者都记进 audit（`execution.application` 与 `execution.enqueue_application`）而不是静默覆盖。护栏抛错必须并排打印两侧分量并点名差异分量（承接 L-068）。
- 回归验证：`backend/tests/test_execution_version.py` 新增三组——revision 中途变化被接受、policy/factor/strategy 三种行为漂移仍 fail-closed 且报错含两侧值、无可比对 audit 时退回严格 hash 比对；`test_execution_version.py`+`test_deployment_identity.py` 19 passed，prepare/stage/workbench/run_state/provenance 相关 85 passed。
- 吸收位置：`backend/app/services/workbench_service.py::_behaviour_identity`/`_behaviour_identity_differences`/`_persist_execution_version`/`_persist_run_start`；audit 经 `runs/stages/prepare.py::RunStartPort` 与 `runs/stages/adapters.py::ProductionRunStart` 透传。共享的 `ExecutionVersionInput` 哈希公式**未改动**，以免动摇 research/governance 已冻结的 claim 身份。
- 相关：L-068（同一护栏的解析器统一，只修了「解析器不同」没修「pin 时机不同 + HEAD 会动」）。

## L-141 失败写入路径本身必须不可能失败；批量 INSERT 报 1206 先查锁内存而不是缩批量

- 状态：encoded（已修 + 真实故障取证 + 回归测试 213 passed）
- 适用：任何把异常消息写进数据库列的失败处理路径；任何宽表批量 upsert 报 MySQL 1206
- 证据：2026-09-23 单策略 run 反复卡死在 market_data。真实异常被彻底吞掉，日志只剩 `DataError (1406, "Data too long for column 'progress_message'")`。截断后原始异常才现形：`OperationalError (1206, 'The total number of locks exceeds the lock table size')`，SQL 是 366KB 的 `INSERT INTO daily_kbars`。双重失败链：daily_kbars 批量 INSERT 触发 1206 → 失败处理把 366KB 的 SQLAlchemy 异常（内含完整语句+绑定参数）写进 TEXT 列（上限 65535 字节）→ DataError 1406 → 失败处理自身崩溃 → run 永久挂在 RUNNING → 20 分钟后 stale-recovery 误标 interrupted 并写「服务重启或进程退出」。该 bug 早于 execution_version 改动：8 月 `run_20260824_010037_af33c5`、以及前一天被误归因为「服务重启」的 `run_20260922_000310_92d1b9`/`000318_c59079` 都是它。把批量从 1000 降到 200 后**仍报 1206**（SQL 366KB→73KB），证明批量不是根因——`innodb_buffer_pool_size` 仅 128MiB（MySQL 默认值从未调优）才是，该库有 234 万行 daily_kbars + 4754 万行 minute_kbars。在线 `SET GLOBAL` 调到 512MiB 后 market_data 135 秒通过、universe=4949、零错误。
- 永久规则：**写 `error_message` / `progress_message` 前必须在不可变契约层统一截断**（`RunTransition.__post_init__`），一处覆盖所有调用点；失败处理绝不能因为自己的消息太长而失败。**外层 failure handler 即使不该覆写 worker-owned 行，也必须把异常 log 出来**，否则真实原因永久不可见、stale-recovery 的兜底文案会冒充根因。**批量 INSERT 报 1206 时先查 `innodb_buffer_pool_size` 等锁内存配置**：InnoDB 锁内存从 buffer pool 分配，批量已很小仍报 1206 就说明根因在资源配置而非批量大小。宽表（daily_kbars 80 列）每行取锁远多于窄表，不能与窄表共用批量常量。
- 回归验证：`test_run_state_machine_repository.py` 新增 3 组（超长消息被截断到上限且保留头部、截断值经 CAS 真实落库、短消息不被动）；相关 213 passed。
- 吸收位置：`runs/contracts.py::truncate_run_error_message`/`RUN_ERROR_MESSAGE_MAX_CHARS`/`RunTransition.__post_init__`；`workbench_service.py::_update_run_progress` 与外层 failure handler；`workbench_service.py::DAILY_BAR_UPSERT_BATCH_SIZE=200`（原共用 `UPSERT_BATCH_SIZE=1000`）；`market_pool/core.py::DAILY_KBAR_UPSERT_BATCH_SIZE=200`（StockQuote 早已分批 500，只有 DailyKbar 漏了）。buffer pool 已于 2026-09-24 持久化到 `/opt/homebrew/etc/my.cnf` 的 `[mysqld] innodb_buffer_pool_size = 512M`（此前仅为在线 `SET GLOBAL`，MySQL 一重启即回落 128MiB 使 1206 复现）；取值必须是 `innodb_buffer_pool_chunk_size` x `innodb_buffer_pool_instances` 的整数倍，本机为 128MiB x 1。

## L-142 本地派生指标的缓存列会被日常同步恒写 0，消费侧一律重算，禁止 prefer cached

- 状态：encoded（已修 + 全表取证 + 影响量化）
- 适用：所有 Tushare 不返回、由本地计算的 daily_kbars 派生指标列（upper_shadow_count20、breakout*、max_dd*、rsi_* 等）
- 证据：2026-09-23 盘后推荐出 688352（基础短线策略），用户点开记录立刻显示「原策略已失效，建议退出 / 硬风控阶段命中 / 20 日长上影次数需不高于 6（当前 10）」——同一条规则在推荐侧与复核侧结论相反。取证：688352 最近 20 根真实有 **10 根**长上影（上影/全幅≥0.45：0.500/0.451/0.498/0.579/0.736/0.507/0.548/0.805/0.688/0.596），而 `daily_kbars.upper_shadow_count20` 缓存列 20 根**全是 0**，推荐的 `feature_snapshot.upper_shadow_count20` 也记着 0，`0 <= 6` 于是通过 `prefilter.market.include`。全表扫描确认断点：2026-06-08~09-08 该列有非零值（34477 行），**2026-09-09 起每天 5500 只票 100% 为 0**；同表 max_dd20/ma5 空值 0/4949、breakout20=0 占 50% 属正常分布，只有这一列全零。0 传播链：`market_pool/core.py` upsert 用 `int(bar.get("upper_shadow_count20") or 0)`，而 Tushare 不返回该键 → `or 0` 把 backfill 真值覆盖成 0 → `_indicator` 带出 0 → `market_data.py` 的 `latest_indicator.get(...)` 拿到 **0 而非 None**，所以永不触发重算。影响量化：全市场抽样 400 只，真实 count>6 占 4.2%、>5 占 18.0%——这些候选自 09-09 起本该在 prefilter 被挡却一路放行；6 个策略（chen-xiaoqun/high-range-breakout/sector-relative/trend-pullback/chao-gu-yang-jia 的 ≤5，daily-stock-analysis 的 ≤6）的该项风控**全部静默失效**，反向 risk 规则（`>=4`/`>=5`）也从未触发。
- 永久规则：**Tushare 不提供的本地派生指标，消费侧一律从原始 OHLC 重算，禁止 `prefer cached`**——日常同步的 `or 0` 兜底会把这类列恒写 0，而 `dict.get()` 拿到 0 不是 None，任何"缺失才重算"的写法都会被静默绕过。同文件里 rsi/max_dd/breakout 都因缓存列失真改成了始终重算，新增此类字段必须跟随同一约定。**推荐侧与复核侧必须共用同一份指标口径**：同一条 `when` 表达式在两侧取到不同值，会产出"刚推荐就说失效"的自相矛盾输出，比直接报错更伤信任。缓存列即使不再被读也仍是脏数据，下一个开发者会再次 prefer cached——要么回填要么从 upsert 的 update 列表移除。
- 回归验证：修复后 market_data 与 indicator_computer 两侧口径对 688352/000510/002897/300726 全部一致（10/5/5/4），688352 现会在 prefilter 被拒，与复核结论一致；market_data/indicator/prefilter/feature/tools/equivalence 相关 301 passed。
- 吸收位置：`app/services/market_data.py`（`upper_shadow_count20` 改为无条件 `_upper_shadow_count(bars[-20:])`）、`app/agents/tools.py`（同上，Agent 侧口径对齐）。**未动**：`market_pool/core.py:1587` 写入侧仍恒写 0（属 backfill 与日常同步的职责划分，需单独决策）、历史缓存列未回填。
- 相关：L-141（同一轮排查暴露）。

## L-143 健康度必须有值分布维度：结构性检查看不见「有值但值是错的」

- 状态：encoded（已修 + 真实数据验证 + 回归测试 6 passed）
- 适用：任何「数据健康度/质量评分」体系；任何用 `IS NOT NULL` 或行数/日期滞后判定数据可用性的检查
- 证据：2026-09-23~24 体检扫出 daily_kbars **24 个列失真而 `./ashare data-health` 报满分 100**。根因是评分函数 `_compute_health_score` 的四类扣分**全是结构性的**：critical 表 `total_rows=0` 扣 20、最新日期 `lag>5` 扣 10、近 10 交易日 `gap_count*3` 最多扣 15、数据源连通 penalty。这些回答「管道有没有在跑」，回答不了「值可不可信」——一列恒零时行数完整、lag=0、覆盖 10/10，全部绿灯。唯一的列级检查 `_data_domain_coverage` 谓词是 `value_col.is_not(None)`，而失真值是**整数 0 不是 NULL**，照样通过；且 `presence_query.limit(1)` 使「全表有 1 行非 NULL」就算有数据，覆盖率从 100% 崩到 1 行也报正常。三次实测失真全部躲过它：`upper_shadow_count20` 自 09-09 起全表恒 0 达 14 天（6 个策略长上影 prefilter 静默失效、全市场 18% 本该被挡的候选混入）；`macd_dif/dea` 连续 12 个交易日全表 0.0（`macd_status` 恒为「下穿零轴」，因 `0 > 0` 为假）；`pct_chg` 在两次人工体检之间被刷成全零（`limit_up_days20` 直接数 `pct_chg>=9.8`，使 `limit-up-reseal-relay` 的 `universe.include` 硬条件全拒，而当日真实涨停 82 只）。过去 60 个交易日该表关键列有 **11 次状态切换**，健康度一次都没报过。
- 永久规则：**健康度必须同时覆盖「结构」与「值分布」两个维度**。值分布按**当日横截面**检查三件事：整列是否 NULL、**唯一值个数**（`<=1` 即恒同值，恒零是其特例）、**非零占比**。判空谓词（`IS NOT NULL` / `is None` / `is not None`）在原理上抓不到「有值但值是错的」，不能作为数据可用性的唯一依据。**每列必须显式声明期望阈值**（`min_distinct` / `min_nonzero_ratio`），否则布尔型列（`breakout20` 只有 0/1 两个唯一值）必然误报。**直接进选股决策的列必须标 critical 并按更高权重扣分**，与「消费侧已改重算、仅属脏数据」的列区分开——后者仍要可观测，因为下一个开发者可能再次 prefer cached。单一维度的 penalty 必须封顶（本实现 20），避免独吞整个评分。只查参考交易日单日（约 5 千行）而非全表，`COUNT(DISTINCT)` 成本才可接受。
- 回归验证：`backend/tests/test_data_health_value_sentinel.py` 6 passed，锁定——结构性全绿且无值分布输入时才是满分（基线，即失真能潜伏的原因）、恒零列必须扣分、critical 列按更高权重扣、penalty 封顶、布尔列期望必须放宽、`pct_chg`/`turnover_rate`/`close`/`volume`/`amount` 必须标 critical。真实数据验证：12 列受检，11 健康、抓出 `upper_shadow_count20` 恒同值，评分**由恒 100 变为 96** 且 issues 点名具体列与原因。
- 吸收位置：`app/services/data_health_service.py::_VALUE_SENTINEL_DEFS`（每列期望声明）、`_value_distribution_sentinel`（检查实现）、`_compute_health_score`（接入扣分）、`_find_issues`（critical 报 high、其余报 medium）、`diagnose_all` 结果新增 `value_distribution` 字段。
- 相关：L-142（被它抓到的第一个失真列）、L-141（同一轮排查暴露）。

## L-144 upsert 的 on_duplicate_key_update 不得包含派生列：同步会用空值刷掉补好的真值

- 状态：encoded（已修 + 受控端到端 + 真实 run 闭环验证 + 回归测试 5 passed）
- 适用：任何「权威字段与派生字段同表」的 upsert；任何有独立 backfill 作业补列的表
- 证据：2026-09-24 实测覆盖链。`daily_kbars` 的两处 upsert（`market_pool/core.py` 28 列、`workbench_service.py::_upsert_daily_bar_rows` 5 列）把派生指标全放进 `on_duplicate_key_update`，而日常同步只带回权威行情（OHLCV/pct_chg/turnover_rate），派生列当批是 `NULL`，或经写入侧 `int(bar.get(...) or 0)` 兜底成 `0`。于是**每跑一次同步/推荐就把 backfill 补好的真值刷掉一次**：Stage 4 把 09-23 的 `vol_ratio_5` 补成 4949 行非空，下一个 run 的 market_data 阶段（02:08~02:21）即清回 **0 行**，值分布哨兵（L-143）当场抓到；`pct_chg` 也是这样在两次人工体检之间被刷成全零，进而使 `limit_up_days20` 恒 0、`limit-up-reseal-relay` 的 `universe.include` 硬条件全拒。这解释了为什么「补缓存列」从来没有效果——不是补错了，是下一个 run 又刷掉了。
- 永久规则：**按列语义拆分 update 列表，不要一刀切。**（1）权威字段（每次同步都带回新值）保持直接覆盖。（2）浮点派生字段（均线、乖离、量比、回撤、RSI/MACD/KDJ/BOLL/CCI、筹码成本——0 与 NULL 都不是有效取值）用 `COALESCE(NULLIF(VALUES(col), 0), col)`：当批带真值就更新，当批无效就保留库中已有值。（3）**整型计数字段（`breakout20/60`、`upper_shadow_count20`）的 0 是合法取值**（"没有突破"/"零根长上影"），`NULLIF` 会把合法 0 误判成缺失，只能整列退出 `UPDATE` 子句、由 backfill 独占写入权（`INSERT` 新行时仍写当批值）。消费侧重算（L-142）是必要的兜底，但**不能替代写入侧止损**——否则脏数据永久存在，且下一个开发者会再次 prefer cached。
- 回归验证：`backend/tests/test_daily_kbar_upsert_preserves_derived.py` 5 passed（编译 SQL 断言 25 个浮点派生列全部带 `coalesce(nullif(...))`、3 个计数列完全不出现在 UPDATE 子句、权威列仍直接覆盖、两个集合不重叠、保护语义真值表）。受控端到端（测试 code T99999）4 场景全过：NULL 不覆盖真值、0 不覆盖真值、有效新值正常更新、行情列照常更新。**真实 run 闭环**：跑 run 前 `ma5=4949 vol_ratio_5=4949 bias_5=4934 max_dd20=4949`，market_data 执行后逐项完全一致——而修复前同样操作把 `vol_ratio_5` 刷成 0。
- 吸收位置：`app/services/market_pool/core.py::_DERIVED_NUMERIC_COLUMNS`/`_DERIVED_COUNTER_COLUMNS`/`_preserve_derived_on_duplicate`；`app/services/workbench_service.py::_upsert_daily_bar_rows`（run 的实际执行路径）。
- 相关：L-142（消费侧重算，本课是它的写入侧对偶）、L-143（哨兵抓到了这次覆盖）。

## L-145 重启 worker 会在编排器侧留下 RUNNING 僵尸，占满并发槽使全队列静默堵死

- 状态：encoded（已修 + 真实故障取证 + 回归测试 6 passed）
- 适用：任何「DB 侧有 run 状态机、编排器侧另有 flow run 状态」的双状态系统；任何用 SIGTERM/kickstart 重启 worker 的部署
- 证据：2026-09-24 用户报告「今天运行都失败了，从右上角点运行推荐进去的」。取证：`work_pools/ashare-local/queues/filter` 显示 work queue `default` 的 **`concurrency_limit = 2`**（不是 work pool 的 4），而 `flow_runs/filter` 有**正好 2 个** flow run 卡在 `RUNNING`（`quirky-cuttlefish` 06:51:20、`aggressive-sparrow` 06:55:26）——它们的子进程早已随我 `launchctl kickstart -k` 重启 worker 被 SIGTERM 杀掉。**2 个僵尸 × 并发上限 2 = 槽位永久占满**，worker `status=ONLINE`、心跳正常（07:20:35），却再也取不到任何活：`SCHEDULED` 积压 **39** 个、`CRASHED` 18 个，我 07:02:15 入队的 run（flow run `cobalt-porpoise`，预定时间早已过期）在 queued 停了 9 分钟纹丝不动。**DB 侧有 stale-run-recovery 兜底把 `RecommendationRun` 标 interrupted，编排器侧的 flow run 却无人收尾**——这个不对称是根因。手工把两个僵尸置 `CRASHED` 后，worker 45 秒内恢复取活。
- 永久规则：**双状态系统的两侧都要有回收机制。** worker 启动时必须收尾上次残留的 RUNNING flow run，否则并发槽会被永久占用；只修 DB 侧不修编排器侧，故障表现是「worker 在线、心跳正常、队列却完全不动」，极难归因。收尾的安全判据用**时间**而非「是否有 ONLINE worker」：worker 刚被 kill 时心跳可能尚未超时、Prefect 仍标它 ONLINE，按 worker 状态判断会把该收的僵尸漏掉；而本 worker 启动后自己提交的 flow run，`start_time` 必然晚于本进程启动时刻。取不到/解析不了时间时**保守跳过**——宁可漏收一个僵尸，也不能误杀活任务（本轮就真的误伤过一次：在 worker 运行中手工调用收尾函数，把正在跑的验证 run 直接 CRASHED 了）。收尾失败只记日志、绝不阻塞 worker 启动。另外记住 **work queue 的 concurrency_limit 与 work pool 的是两个独立配额**，排查堵塞要看前者。
- 回归验证：`backend/tests/test_prefect_worker_orphan_reap.py` 6 passed——残留被判僵尸、本进程启动后开始的活任务绝不收尾（回归那次真实误伤）、`...Z` 后缀与 naive 时间戳正确解析、缺失/非法时间戳保守跳过、退回 `expected_start_time`、Prefect 不可达时不抛异常。
- 吸收位置：`backend/scripts/run_prefect_worker.py::_reap_orphan_running_flow_runs`/`_started_before_this_process`/`_PROCESS_START`，在 `prefect worker start` 之前执行。
- 相关：L-141（同样是「兜底路径自身失效」的形态）。

## L-146 检测能力必须接到修复能力上；NOT NULL 列的「缺失」要在写入侧显式表达

- 状态：encoded（已修 + 单位指纹取证 + 按钮自修实证 + 回归测试 21 passed）
- 适用：任何「有健康检查/哨兵 + 有自动修复入口」的系统；任何把实时快照提升成权威历史记录的写入路径；任何 NOT NULL 数值列的 upsert
- 证据：2026-09-26 用户报告数据健康只有 87 分（100 − 12 值分布 − 1 数据域）。三列在 09-24 参考交易日恒同值全为 0：`pct_chg`、`turnover_rate`（critical 各扣 5）、`upper_shadow_count20`（扣 2）。**单位指纹定位写入者**：09-24 那 4950 行的 `close` 与 Tushare 真实收盘逐只一致（不一致 0 只），但 `volume` 恰为 Tushare `vol` 的 **100 倍**（股 vs 手，4950/4950 行），`amount` 等于 `amount_yi × 1e8`——这组单位组合只有「把实时快照提升成当日日K」的 `_backfill_latest_trade_date_bars` 会产生，Tushare 日线批量同步写的是手。该函数用 `_num(item.get("pct"))` 取涨跌幅，快照不带这个字段时得 0，随后 upsert 无条件覆盖。**按钮修不掉**：`value_distribution` 在 2510 行的 `data_gap_remediation_service.py` 里出现 **0 次**，动作计划完全由结构信号（缺失日期 + lag_days）生成，dry_run 实证只规划出补 news 一个动作，13 分扣分一分不动；`concept_member` 也不在可修复清单里。排查中连续三次假设落空（数据源侧返回值健康、缓存 bars 带真值、刷新路径 merged quote 带 `pct`），改用单位指纹与作业时间线才定位成功。
- 永久规则：**（一）哨兵报出来的每一类问题，都必须在自动修复侧有对应动作。** 只接评分路径的检测等于只会报警不会救火，用户每次都得找人手工修。新增一类检测时，同一轮就要把它接进修复计划并登记进可修复清单，否则分数永远降不回去。**（二）NOT NULL 数值列不能用 0 表达「缺失」。** 0 往往是合法值（平盘、无长上影），一旦用 0 兜底就再也分不清「真的是 0」和「这批没带回来」，覆盖时必然抹掉真值。库层无法用 NULL 表达时，就在 Python 侧判定当批是否真的带回数值，**没带回的列整列退出 `ON DUPLICATE KEY UPDATE`**，让已有真值留在库里；新插入的行没有可保留的旧值，只能落默认值并交由补数路径填真值。**（三）批级防线要成对存在。** 整批都没有非零值即判定数据源未就绪、放弃写入，这条防线此前只加在日线批量同步上，快照提升路径没有——同一类风险的所有入口都要覆盖，阈值取足够大的行数避免误杀停牌/新股的正常全零。**（四）声称「交给 backfill 独占写入」时必须确认 backfill 真的在写那一列。** L-144 把 `upper_shadow_count20` 从 update 列表摘掉交给 backfill，但 `backfill_indicators` 从来没计算过它，结果是没人算，该列 16 个交易日恒零、6 个策略的长上影上限条件静默失效。摘除写入权和建立写入权必须同时完成。
- 回归验证：`backend/tests/test_daily_bar_quote_metric_write_policy.py` 6 passed（缺失与真实 0 区分、缺失时整列退出 UPDATE、NOT NULL 仍满足、带回时仍覆盖、同批按到位情况分组、整批全零判未就绪且小批量不误杀）、`backend/tests/test_value_distribution_remediation.py` 7 passed（两域登记、失真生成动作、按手段分流、未识别列如实报出、全绿不产生动作、滞后成分可修）、`backend/tests/test_upper_shadow_count_backfill.py` 3 passed（补数写入且与消费侧同口径、0 是合法值、已有 ma 的行照样重算）、`test_data_gap_remediation_service.py` 29 passed。真实实证：修复服务自己把 `upper_shadow_count20` 修好 5004 行，健康度 97 → 99，值分布 12/12 全健康。
- 吸收位置：`backend/app/services/daily_bar_write_policy.py`（新增，统一权威行情列写入策略）、`backend/app/services/market_pool/core.py::_persist_kbars`/`_backfill_latest_trade_date_bars`、`backend/app/services/workbench_service.py::_persist_stocks_and_bars`/`_upsert_daily_bar_rows`、`backend/app/services/data_gap_remediation_service.py::_repair_value_distribution`/`_repair_quote_metric_columns`/`_build_remediation_plan`、`backend/scripts/backfill_indicators.py::backfill_date`/`backfill_history`。
- 相关：L-142（消费侧无条件重算；本条补上写入侧与修复侧）、L-143（值分布哨兵；本条把它接到修复路径）、L-144（派生列三类语义；本条修正「交给 backfill」的空头承诺）。

## L-147 判定「最新已收盘交易日」只能用交易所日历，工作日算术会落到休市日上

- 状态：encoded（已修 + 真实假扣分取证 + 按钮端到端复修实证 + 回归测试 12 passed）
- 适用：任何需要「最新交易日/已收盘交易日」的判定；任何把这个日期当作缺口基准、滞后基准或补数目标的下游；任何长驻进程持有旧代码的部署
- 证据：2026-09-28（周一）09:37 健康度从 99 掉到 78。扣分是「日K线/分钟K线/指数日线/资金流向 最近 10 个交易日缺失 1 天: 2026-09-25」加 10 个数据域最新日期未达参考交易日，共 22 分。而 Tushare SSE 日历明确 `2026-09-25 is_open=0`（当周 09-25/26/27 全休市，下一个交易日是 09-28）。根因：参考交易日取 `min(Tushare 最新交易日, latest_allowed_bar_date())`，后者是纯工作日算术——17:30 前回退到「上一个工作日」，正好落在休市的周五 09-25。`_recent_daily_trade_days` 又会把参考日强行塞进交易日窗口（本意是覆盖「参考日还没同步」），于是每张表都被判成缺这一天。按钮据此规划了 8 个动作全部打向休市日，真按下去的结果是 `partial_failed`「完成 8 项，修复缺口 0/5」——一个缺口都没修掉，纯空转。
- 永久规则：**（一）交易日必须问交易所日历，不能用工作日算术推。** 周末回退只能排除周六周日，排不掉法定休市的工作日；把「盘后数据就绪」的时间判据（17:30）与「哪天是交易日」的日历判据混在一个函数里，就必然产出休市日。正确形状是两者分离后求交：时间判据给上界，日历给候选集，取不晚于上界的最后一个真实交易日。**（二）基准日错了，下游全错且全是假阳性。** 参考日是缺口检测、滞后判定、补数目标的共同输入，它一错，健康度会同时报出一批「缺失」和「滞后」，而数据其实完好；修复按钮还会照着假缺口去拉数据、拿回空结果。判断健康度异常时先核对参考日本身。**（三）整批全零的防线要按占比判定，不能要求一个非零都没有。** 真实交易日绝大多数股票涨跌幅非零，盘前/休市快照往往整片为 0；若少数股票残留非零值，「一个非零都没有」的判据就会漏过去，把其余多数刷成 0（本轮 09-24 全部 4951 行被写成精确 0.0 即此形态的极端版本）。**（四）改完代码不等于生效：长驻进程持有导入时的旧模块。** 本轮 API 与 Prefect worker 分别停留在不同的旧版本上——worker 仍跑修复前的写入路径，00:03 两个 `trade_date=2026-09-24` 的 run 把两列又刷成 0；API 停在参考日修复之前，按钮仍把动作打向 09-25。验证修复是否真的生效，必须确认执行它的进程重新加载过代码。
- 回归验证：`backend/tests/test_reference_trade_date_calendar.py` 5 passed（休市工作日绝不作参考日、17:30 前不取当日、过了就绪窗口当日成为参考日、日历不可用回退本地推断、就绪判据早于全部候选时不硬取最早那天）、`backend/tests/test_daily_bar_quote_metric_write_policy.py` 7 passed（新增「多数为零少数残留非零仍判未就绪」）。真实实证：参考日修正后健康度 78 → 89（22 分假扣分消失），随后修复服务自己把 `pct_chg`/`turnover_rate` 修回 4951 行，89 → 99，值分布 12/12 全健康。
- 吸收位置：`backend/app/services/tushare_client.py::fetch_recent_trade_dates`（新增，只返回 is_open=1）、`backend/app/services/data_health_service.py::_get_tushare_recent_trade_dates`/`_resolve_reference_trade_date`（用日历求交，删掉只取单个最新日的 `_get_tushare_latest_trade_date`）、`backend/app/services/daily_bar_write_policy.py::quote_metrics_look_unready`/`UNREADY_NONZERO_RATIO`。
- 相关：L-146（同一批写入侧防线；本条把它的判据从「全零」收紧为「占比」）、L-140（长驻进程 pin 旧 git revision 的同型问题：进程启动后代码再变，运行中的仍是旧的）。

## L-148 按全日样本校准的门槛不能拿盘中累计值去比；单次实时采样不得写成不可逆终态

- 状态：encoded（已修 + 真实数据取证 + 盘中端到端实证 + 回归测试 30 passed）
- 适用：任何「盘后按全日数据生成、盘中按实时数据复核」的判定；任何把实时采样结论写成推荐终态的持久化；任何会把样本排除出胜负统计的开关
- 证据：2026-09-28 用户报告「最近推荐出的票几乎全部都在购买前取消了」。库里 10 条执行确认状态，取消原因 100% 是同一条规则 `成交额（亿元）需不低于 3`，取消时刻全部落在开盘后 3 到 14 分钟：300666 记录 2.601 亿、002138 记录 1.857 亿、688352 记录 0.174 亿。而这些票近 6 个交易日的**全日**成交额是 13.0~35.7 亿、12.4~20.1 亿、3.6~4.9 亿——没有一只接近不合格。10:10 再拉一次 rt_k，300666 已累计到 3.3976 亿越过门槛，取消与否只取决于打开页面的钟点。`amount_yi >= 3`（8 个策略的 `universe.include` 首条）、`turnover_rate >= 1.5` 都是按全日样本回测校准的，盘中同名字段含义变成「开盘至当前的累计值」。镜像面同时坏掉：上界 `amount_yi < 15`、`turnover_rate <= 10` 在盘中恒为真，「大成交额排除」「换手过高排除」这两道风控在确认路径上等于不存在。第二层缺陷是 `cancelled_before_entry` 一旦置位就没有任何路径清回，且 `ever_buy_confirmed` 被它反向屏蔽——002897 意华股份 `latest_decision_code` 已经是 `wait`，`cancelled_before_entry` 仍然是 True。触发者是历史页列表加载时的 `useEffect` 自动请求：扫一眼页面这个只读动作就把当天所有待确认推荐永久判死。第三层后果是 `apply_execution_outcome_policy` 见到该标记就把收益归零、`outcome_label` 改 `missed`、从 success/failed 中排除——09-23 那 4 条清理后重算，全部恢复成真实入场且执行收益 -1.95% ~ -3.04%，即**亏损样本被这条链悄悄拿走，胜率被虚高**。
- 永久规则：**（一）字段同名不等于口径相同。** 同一个标识符在盘后是全日值、在盘中是累计值，用一套阈值去比两种口径必然系统性错判。判据不需要经验系数：当日累计量只增不减，所以下限类门槛「已达标」可以确定通过、「未达标」只能判**不可判定**；上限类门槛「已越界」可以确定否决、「未越界」不可判定。判定手段不要解析表达式语义——把累计类字段按「全日值 ∈ [当前值, +∞)」取探测点重算，存在可达的通过取值就是不可判定，这样复合条件与 `include_any` 的或表达式自动正确（累计量再大也过不了的条件仍判真失败）。**（二）不可判定必须有自己的第三种结论，不能就近归入否决。** 把 `prefilter` 不通过和硬风控否决混成同一个 `cancel`，可恢复的等待就被写成不可恢复的取消；只有硬风控命中和跌破止损这类**价格与结构的既成事实**配得上取消。证据字段同样要三态：那条条件本身不可判定时标 `pending`，即使这笔推荐因别的原因被取消也不能标 `failed`。**（三）同一门槛不能有第二条判定通道。** `run_strategy` 自己也查 universe，未通过时短路成 `hard_veto` + 「不在策略股票池」，粗粒度否决绕过了刚建立的判据、还丢掉了是哪条规则不过。确认路径必须让 `explain_skill_prefilter` 独占门槛判定（它的规则集是 `_passes_universe` 的超集），`run_strategy` 传 `skip_universe_check=True` 只负责 phases/setups。加判据时要先找齐所有判定入口。**（四）单次实时采样不得成为不可逆终态，尤其当它的触发者是只读动作。** 页面加载这类幂等的查看行为绝不能产生不可恢复的状态写入；同一入场窗口内后续恢复成买入是有效事实，必须能覆盖先前的取消。**（五）任何「把样本排除出胜负统计」的开关都要按最高标准审查。** 它不报错、不告警，只是让统计变好看——本轮就是 4 笔实亏被静默拿走。
- 回归验证：`backend/tests/test_intraday_cumulative_policy.py` 9 passed（下限未达标不可判定、上限已越界可判定、区间仍可达不可判定、非累计字段照常失败、复合条件被非累计项卡住时真失败、换手率同属累计、`include_any` 或表达式可达、已通过与空输入从不不可判定）、`test_execution_confirmation.py` 24 passed（新增 7：累计量不足判 wait 且理由点名具体门槛、不足时即使规则分够也不放行买入、上限已越界仍取消、结构条件失败仍取消、跌破止损优先、硬风控优先、证据三态）、`test_execution_confirmation_signal.py` 4 passed（universe 不足报成 prefilter 而非 hard_veto 并带出规则与观测值、phases 硬否决仍生效、universe.exclude 带出自己的规则、合格票正常出信号）、`test_execution_confirmation_state.py` 6 passed（新增：取消后恢复买入使 `ever_buy_confirmed` 置位、取消事实仍留档）。**盘中真实端到端**：09-24 那批推荐在 09-28 正好 age=1、窗口开着，走完整批量确认（rt_k + 真实策略契约 + 决策状态机），从「6 条全部因成交额门槛取消」变成 3 条继续观察 + 3 条真实取消（2 条硬风控阶段命中、1 条跌破止损）。真实市场快照对照：4452 只盘中累计成交额 <3 亿的股票里，卡在累计量上的判 wait，同时命中硬风控的仍判 cancel；499 只累计量充足的里 395 只因长上影/价格位置等结构条件照常取消。
- 吸收位置：`backend/app/services/intraday_cumulative_policy.py`（新增，`SESSION_CUMULATIVE_FIELDS` 与 `intraday_cumulative_inconclusive`）、`backend/app/services/execution_confirmation.py::_derive_decisions`/`_condition_summary`/`_build_signal_for_strategy`、`backend/app/services/execution_confirmation_state.py::persist_execution_assessments`、`frontend-v2/src/pages/HistoryPage.tsx::executionConditionPrefix`。
- 相关：L-142（同型的「同名字段两种口径」：缓存列的 0 与真实 0 不可区分）、L-147（长驻进程持有旧代码，验证修复必须确认执行它的进程重新加载过；本轮 API 进程即在中途用旧代码写回过取消状态）。

## L-149 上游退役端点要按官方能力清单定性，不能靠猜路径；能力没了就如实声明，别反复重试 404

- 状态：encoded（已修 + 官方契约取证 + 孤儿清理）
- 适用：任何第三方数据源的版本升级；任何「面板报连接失败但对照能力却正常」的排查；任何适配器声称提供某能力却只能恒失败的情形
- 证据：2026-09-28 用户报告 xiaoshi 数据源面板持续报 `XiaoshiError: Xiaoshi HTTP 404: /api/v3/data/kline/000001`，而同一次探针里 manifest 与 quote 都成功（quote 实测取到 000001 价格 11.39）。我试了 8 种路径与代码格式变体（`kline/000001`、`kline/000001.SZ`、`kline/sz000001`、查询参数式 `kline?code=`、`klines/`、`daily/`、`period=1d`、裸 limit）全部 404，随即停止猜测改读官方声明：`/api/v3/capabilities` 列出的 36 个 operation 里**整个 `/api/v3/data/*` 族已不存在**，且没有任何按单只标的取日线的端点；`/api/v3/meta/data-contract` 进一步给出决定性两条——`history` 段只提供 `manifest` + `download-session`（R2 预签名，校验 size/sha256），`stability.legacy_aliases = false` 明确不保留旧别名。`/api/v3/market/capabilities` 只覆盖实时盘口（`live_index_symbols`、`derived_fields` 含 change_pct、缓存 30 秒），不含历史。结论：日线能力在 v3 被改成批量交付，逐股票端点是被移除而非改名。
- 永久规则：**（一）猜第三方路径最多两次，之后必须读它自己的能力清单/契约端点。** 变体穷举在「端点被移除」这种情形下永远不会收敛，而 manifest 往往直接指向 `capabilities_url` / `data-contract`，一次请求就能定性。`legacy_aliases: false` 这类声明是判定「改名还是移除」的硬证据。**（二）适配器不得声称自己没有的能力。** 能力确实消失时，正确形状是返回明确的 `SOURCE_UNAVAILABLE` 并在消息里写清替代路径，让调用方顺着回落链走；继续对每个标的重试一个不存在的地址，只会把「能力已迁移」持续误报成「连接失败」，噪声掩盖真实故障。**（三）健康探针要探这个源真正提供的能力。** 探一个已退役的端点等于给面板制造永久红灯。**（四）不要为了消红灯顺手建一整条新数据通路。** 本轮没有实现 history 批量下载入库（下 parquet + sha256 校验 + 入库是独立工程），因为该源已停用、生产日线全走 Tushare；如实表达边界并留下替代路径的指引，等真要用时再建。
- 回归验证：既有 `tests/test_data_source_management.py` 与 `tests/test_market_source_architecture.py`（适配器仍只暴露 `fetch_quotes` / `fetch_daily_bars` 两个契约方法，能力缺口由返回值表达而非删方法）。清理了本次改动造成的孤儿：适配器内只服务于退役端点的 `_bars()` 解析函数、`kline_limit` 构造参数及 `market_data._fetch_xiaoshi_kline` 的对应传参；`_date_only` / `_number` 仍被 `fetch_quotes` 使用故保留。
- 吸收位置：`backend/app/services/xiaoshi_client.py`（`get_kline` 换成 `get_history_manifest` / `create_history_download_session`）、`backend/app/services/xiaoshi_market_source.py::fetch_daily_bars`、`backend/app/services/data_sources.py::_probe_xiaoshi_source`（探历史清单，错误前缀 `kline:` 改 `history:`）。
- 相关：L-138/L-139 一类的「数据源访问权限而非数据质量」判别；本条补上「端点存在性」这一层：权限问题会返回 4xx/5xx 业务错误，端点移除返回 404 且换任何参数都不变。

## L-150 一份清单被按职责分成两半时，两半必须从权威定义派生，并集恒等于全集

- 状态：encoded（已修 + 派生常量 + 库内 payload 刷新 + 实证修复生效）
- 适用：任何「权威清单 + 按职责分流的子清单」结构；任何「手工按按钮能修、自动作业修不了」的现象；任何给权威清单新增条目的改动
- 证据：2026-09-28 盘中 `turnover_rate` 全市场 4951 行恒为同一个值，21:00 的 `postclose_late_data_repair` 作业跑了但 `health_remediation` 步骤 `planned_count=1`、`failed_count=1`，健康度 87→87 原地不动。`DEFAULT_REMEDIABLE_TABLES` 有 11 项，而两个盘后作业注册 payload 里的两份硬编码清单（`health_remediation_tables` 与 `auxiliary_remediation_tables`）合起来只覆盖 9 项，差集正好是 L-146 新加的 `concept_member` 与 `value_distribution`。手工触发走默认清单所以能修，自动作业传显式清单绕过默认值。改成从权威定义派生后用同一入口 `_run_data_health_remediation({})` 实证：`planned=2`，`value_distribution` completed，`turnover_rate` 唯一值 1→4697、零值 4951→0，健康度 87→92。
- 永久规则：**（一）按职责分流的子清单必须写成对权威清单的筛选，不得写字面量。** 正确形状是声明归属判据（本轮是 `AUXILIARY_REMEDIABLE_TABLES` 这个归属集合），两份子清单各取 `DEFAULT_REMEDIABLE_TABLES` 中属于/不属于该集合的部分；这样给权威清单加一项时，它必然进入某一半，不可能两边都漏。**（二）给权威清单新增条目后，必须验证并集等于全集且两半无交集。** 这是能用一行断言锁住的不变量，比逐处搜索调用点可靠。**（三）「手工能修、自动修不了」这个现象要直接怀疑显式参数绕过了默认值。** 手工入口通常不传参走默认，自动作业为了可复现会把参数写进 payload；两条路径的能力差异就藏在这里。**（四）payload 已经写进数据库的，改代码之后要刷新库内注册。** 本轮用 `ensure_scheduled_task_registrations()` 覆写了 `scheduled_tasks` 两行 payload，否则作业仍按旧清单运行。
- 回归验证：`tests/test_auxiliary_coverage_policy.py`、`tests/test_auxiliary_application.py`；派生常量的并集/交集不变量在 `data_gap_remediation_service` 内由定义结构保证。
- 吸收位置：`backend/app/services/data_gap_remediation_service.py`（新增 `AUXILIARY_REMEDIABLE_TABLES` 归属集合与 `AUXILIARY_REMEDIATION_TABLES` / `HEALTH_REMEDIATION_TABLES` 两个派生常量）、`backend/app/services/scheduler_service.py`（`_postclose_pipeline_payload`、`_late_data_repair_payload`、`_run_data_health_remediation`、`_run_auxiliary_remediation` 四处改为引用派生常量）。
- 相关：L-146（同型：能力加了但某条调用路径绕过它，上次是哨兵没接修复路径，这次是修复路径的清单没接默认值）、L-143（同型的判据缺口）。

## L-151 数据库时间戳存 UTC，读的时候必须换算；口径搞错会凭空造出一场故障

- 状态：encoded（已纠正结论 + 口径实测）
- 适用：任何读 `scheduled_task_runs` / `recommendation_runs` / `scheduled_tasks` 等表时间字段的排查；任何「某个时间点之后作业全都没跑」的判断
- 证据：2026-09-28 我按本地时间读 `scheduled_task_runs.started_at`，把 UTC 13:00 当成下午一点，于是得出「17:00 之后一条作业都没跑、调度器失灵」的结论，并据此开始查 Prefect 服务端。实测 MySQL `NOW()` 返回 22:26 而 `UTC_TIMESTAMP()` 返回 14:26，相差 8 小时——表里存的是 UTC。按 UTC 换算后，当天全部 6 个作业都按点触发了（`strategy_exposure_run` 08:03、`formal_run_safety_net` 08:30、`intraday_lock_create_monitors` 09:20、`post_sync_formal_recommendation` 17:35、`intraday_lock_settle_signals` 17:40、`postclose_late_data_repair` 21:00），调度链路完全健康：12 个 deployment 全 READY、`paused=False`、时区正确写着 `Asia/Shanghai`，work pool 与 queue 均未暂停，worker ONLINE 心跳新鲜。整场「调度失灵」是我自己的读数错误造出来的。
- 永久规则：**（一）读任何时间字段之前，先用 `SELECT NOW(), UTC_TIMESTAMP()` 确认口径。** 一次查询就能定性，比事后推翻结论便宜得多。**（二）展示给人看的时间一律显式换算。** 查询里直接写 `DATE_FORMAT(started_at + INTERVAL 8 HOUR, ...)` 并在列名或输出里标注 CST，不要让读数的人自己心算。**（三）「某时刻之后全都没有」这种现象，先怀疑自己的时间窗口而不是被查对象。** 全部消失且断点整齐，比随机失败更像是筛选条件本身错了；真实故障很少这么整齐。**（四）`SCHEDULED` 数为 0 不等于调度器坏了。** 已触发的作业会立刻进入 RUNNING 再转终态，巡检时刻看到 SCHEDULED/RUNNING 都是 0 属正常，要看历史执行记录而不是瞬时队列长度。
- 回归验证：无代码改动，属排查方法。本轮后续所有时间查询均显式 `+ INTERVAL 8 HOUR` 并标注 CST。
- 吸收位置：排查方法，不涉及具体文件。
- 相关：L-145（同样是编排器侧状态的误读，那条是 RUNNING 僵尸占槽真实存在，本条是瞬时队列为空被当成故障）。

## L-152 新鲜度判据只回答「那天有没有数据」时，缺一半的数据会永远补不回来且每次都报成功

- 状态：encoded（已修 + 行数下限接到权威声明 + 09-24 补齐 2002→4452）
- 适用：任何按 `trade_date` 判新鲜度的数据集；任何全市场刷新（不传 instruments）的补数路径；任何补数入口报 `errors=[]` 却一行未写的情形
- 证据：2026-09-28 查到 `margin_detail` 的 2026-09-24 只有 2002 行，而上游 `pro.margin_detail(trade_date="20260924")` 返回 4452 行，缺 2450 只，连 000001 平安银行这类主流标的都不在库里。用标准入口 `run_auxiliary_application(datasets=("margin_detail",))` 补数，报 `record_count=2002 sufficient=True errors=[]` 自称成功，库内一行没变。逐层分析定位到 `RefreshDecision(required=False, reason=RefreshReason.FRESH)`——新鲜度判据只看那天有没有数据，2002 行和 4452 行在它眼里没有区别。覆盖率这道防线同时失效：`minimum_instrument_coverage` 的分母是 `requested_instruments`，全市场刷新传空集时 `ratio` 恒为 1.0；而 `minimum_record_count` 从未被任何数据集声明过，`CoveragePolicy` 的构造里根本没有传这个参数。两道判据同时放过，缺 55% 的数据能一直躺在库里。另有一处误导：报告出来的 `record_count` 来自 load 后回读视图，而视图按 `requested_codes` 过滤，全市场刷新时它报的不是真实写入量。
- 永久规则：**（一）「有数据」与「数据全」是两个判据，全市场数据集必须声明绝对行数下限。** 按股票覆盖率在不传 instruments 时结构性失效（分母为空），只有不依赖 requested 的行数下限能判出部分写入。本轮给 `AuxiliaryDatasetInventoryEntry` 加了 `minimum_record_count` 并接到 `CoveragePolicy`，`margin_detail` 声明 3500（全市场约 4450）。**（二）空集与部分写入是两种状态，行数下限只约束非空写入。** 当日一行都没有说明上游尚未披露（`margin_detail` 是 T+1，T 日上游确实返回 0 行），由新鲜度判据决定是否取数；已经写入却明显少于应有规模，才是「有数据但数据不全」。把 0 行也判成缺口会让每个 T 日都误报。**（三）声明了新字段必须确认它被接到生效路径上。** `minimum_record_count` 在 `CoveragePolicy` 里存在已久，但 `assemble_standard_auxiliary_descriptors` 从不传它，等于这个维度一直没有生效；只加声明不接线，等于没加。**（四）补数入口报成功时，要用库内行数变化验证，不要信返回值。** 覆盖不足却不报错这件事本身比缺数严重，因为它让缺口永久隐形。
- 回归验证：`tests/test_auxiliary_coverage_policy.py::test_margin_detail_partial_write_is_insufficient_but_empty_day_is_not`（行数下限之下判不足、之上判充足、0 行不误报三种情形各一条断言）。
- 吸收位置：`backend/app/services/auxiliary/production.py`（`AuxiliaryDatasetInventoryEntry.minimum_record_count` 字段与校验、`margin_detail` 的声明、`CoveragePolicy` 构造处接线）、`backend/app/services/auxiliary/contracts.py`（`evaluate_snapshot` 的 `record_count_ok` 判据）。
- 相关：L-143（同型：判空谓词抓不到「有值但值是错的」，本条是新鲜度谓词抓不到「有数据但数据不全」）、L-146（检测能力必须接到修复能力上，本条是声明必须接到判据上）。

## L-153 数据源失败的归类必须保留上游原始标识；router 只剩粗标签时，排查会被引向错误方向

- 状态：encoded（router 修复：40203 归权限、5xx 容量耗尽单独归类并冷却换源、全部失败路径保留上游标识进日志与汇总消息）
- 适用：任何多 provider 路由层的失败归类；任何「全部 provider 都失败」的判断；后续接入的任何新数据源
- 证据：2026-09-28 多轮把 `cyq_perf`（筹码分布）、`limit_list_d`、`ths_index`、`ths_member` 记为「三 provider 全挂」。逐层取证后看到两个被 router 抹掉的上游信号。其一，官方接口四个都返回 `code=40203`，原文「抱歉，您没有接口(xxx)访问权限」，属账号积分门槛；`_business_failure` 的限流分支写在权限分支之前，40203 先命中 `BUSINESS_RATE_LIMIT`，已存在的 `PERMISSION` 分支永远轮不到，而 `app/core/config.py` 的注释写着「40203 权限错误」。其二，在 router 内部记录 promax 的真实 HTTP 往返，失败那次是 `HTTP 503 {"ok":false,"error":"upstream_pool_exhausted"}`——代理自身容量耗尽；router 只看状态码、丢弃响应体，归成通用 `http_server` 并在几百毫秒后重试，日志与 `TushareProviderError` 汇总里只剩 `promax:http_server`。同一批接口单独、隔开时间调用全部成功（`limit_list_d` 100 行、`cyq_perf` 5557 行、`margin_detail` 4452 行），据此补上 09-28 筹码数据 4951 行，健康度 92→93。
- 永久规则：**（一）`ProviderFailure` 必须携带上游自己给的短标识（`upstream_detail`），并出现在 provider 失败日志、换源日志与全部失败的汇总消息里。** 业务错误保留「错误码: 原文」，HTTP 错误从响应体的 `error/msg/message/detail/reason` 取第一个非空值，非 JSON 取正文前缀，统一截断，读不出响应体时返回空而不让失败处理本身出错。只有 category 时，「代理宕机」「代理容量耗尽」「账号无权限」「端点不存在」在日志里长得一样。**（二）权限不足、配额耗尽、容量耗尽、瞬时服务器错误是四种处理方式不同的失败，必须分开归类。** 权限不足（40203）重试永远不会成功，直接换源；配额耗尽（42901、频次类消息）与代理容量耗尽（5xx 且标识含 pool_exhausted / overloaded 等）要让该源冷却 `recovery_seconds` 再用，并立刻换源；只有普通 5xx 才按瞬时错误短退避重试。容量耗尽按瞬时错误重试，会在容量恢复前继续施压，把短暂拥塞放大成整批失败。**（三）判断规则写在 router 里，不要让调用方或排查者绕过 router 直连去猜。** 后续接入的数据源都经过同一套归类与日志，修 router 一处，所有数据源受益；绕过 router 得到的结论无法复现到生产路径上。**（四）「全部 provider 都失败」的结论必须逐个 provider 给出上游标识才能成立。** 汇总消息里没有标识时，先补标识再下结论。
- 回归验证：`tests/test_tushare_dual_sources.py`（40203 判权限且不依赖消息措辞、42901 与频次消息判限流、503 `upstream_pool_exhausted` 判 `http_rate_limit` 且 `retry_after=recovery_seconds` 不重试、502 仍判可重试的 `http_server`、500/403/502 各自保留 `upstream_detail`、响应体不可读时正常归类、业务错误保留「错误码: 原文」、全部失败的汇总消息带每个 provider 的上游标识）。
- 吸收位置：`backend/app/services/tushare_transport.py`（`ProviderFailure.upstream_detail`、`_extract_upstream_detail`、`_CAPACITY_EXHAUSTED_TERMS`、`_PERMISSION_BUSINESS_CODES` / `_RATE_LIMIT_BUSINESS_CODES` 与两组消息词表、`_business_failure` 权限先判、5xx 分支按容量标识分流、provider 失败与换源日志加 `upstream=`、`TushareProviderError` 汇总带标识）。
- 相关：L-149（上游能力边界按官方声明定性）、L-155（xiaoshi 报价能力边界）、L-138/L-139（数据源访问权限与数据质量的判别）。

## L-154 错误信息不得断言未经证实的原因；永远报同一个值的指标等于没有这个指标

- 状态：encoded（已修归因消息 + 指标覆盖率改为实际统计）
- 适用：任何写入数据库或展示给人看的失败原因；任何看板/汇总接口的统计字段；任何「心跳超时」「巡检判定」类的自动归因
- 证据：2026-09-28 查 `recommendation_runs` 近 14 天有 24 条 interrupted，全部写着「服务重启或进程退出，后台任务已中断；请重新发起运行。」。按 `checkpoint_phase` 分组把两类分开后，18 条停在 `prepare` 阶段且 `universe_count=0`，6 条停在 `strategy_evaluation` 且 `universe_count≈4949`。那 18 条的标记时刻是 08:25:01、08:30:01、10:50:01，而当天 API 只在 16:35 重启过一次——那三个时刻没有任何重启，错误信息在断言一个没有发生的原因。`heartbeat_at`、`finished_at`、`interrupted_at` 三个字段值完全相同且都在整分，说明那不是真实心跳，是巡检写入的时刻。`_recover_stale_runs` 对所有心跳超时的 run 无条件写入这句话，而 run 在某阶段内部失败、执行者丢失、宿主重启都会走到这里。同一轮还查到 `pool-status` 的 `daily_indicator_count` 与 `indicator_coverage_pct` 被无条件硬编码成 0 / 0.0，看板永久显示「指标覆盖率 0%」，而实际派生指标是齐全的（改为按最新交易日实际统计后报 4951 行、100.0%）。
- 永久规则：**（一）自动归因只能陈述可观测事实，不得断言原因。** 心跳超时能证明「运行停止推进」，不能证明为什么。正确形状是写清停在哪个阶段、心跳多久没更新，把归因线索留给读的人；断言单一原因会让后来者去查一件没发生的事。**（二）停留位置是归因的关键线索，必须出现在错误信息里。** 本轮正是靠 `checkpoint_phase` 才把 18 条误判与 6 条真实中断分开；如果错误信息里只有结论没有阶段，这两类永远混在一起。**（三）永远返回同一个值的统计字段必须当作缺陷处理。** 一个恒为 0 的覆盖率无法反映任何真实状态，它比没有这个字段更坏——它会让人相信系统真的没有指标数据。**（四）为了性能而简化统计时，要缩小统计范围而不是放弃统计。** 本轮把指标覆盖率限定在最新交易日那一天（有 `trade_date` 索引，单日约 5000 行），既避开百万级全表聚合，又报出真值；原先那个硬编码 0 旁边的注释只说明了避免全表扫描的理由，却把字段一起放弃了。**（五）口径要与既有判据一致。** 指标缺失沿用 `scripts/backfill_indicators.py` 的 `ma5 IS NULL OR ma5 = 0`，不另立标准。
- 回归验证：`tests/test_scheduler_stale_run_recovery.py::test_stale_run_message_names_phase_and_avoids_unproven_restart_claim`（断言消息含停留阶段、且不含「服务重启」「进程退出」）、`tests/test_market_pool.py::test_local_pool_status_reports_real_indicator_coverage`（断言报的值等于按同一口径独立查询的结果，锁住「不能硬编码」）。
- 吸收位置：`backend/app/services/workbench_service.py::recover_interrupted_runs`（`stale_message` 动态构造，两处写入点共用）、`backend/app/services/data_sources.py::get_local_pool_status`（指标覆盖率按最新交易日实际统计，移除上方冗余的无效赋值）。
- 相关：L-151（同一轮的「读数错误造出一场故障」，本条是「错误信息造出一个不存在的原因」，两者都会让排查走向错误方向）、L-141（失败写入路径本身要能承受，那条是消息过长导致失败处理再失败）。

## L-156 定时作业要按计划触发时刻判定是否该跑；cron 只能表达星期，休市日和补跑必须由执行入口判定

- 状态：encoded（执行入口按交易所日历跳过休市日、收盘前作业迟到到收盘后跳过、盘中轮询同样接入）
- 适用：任何 cron 驱动的交易类作业；任何机器休眠、重启或调度服务停摆后会被补跑的作业；任何把 `skipped` 与 `failed` 同时展示给人看的调度页面
- 证据：2026-10-10 查国庆前后调度记录，cron `mon-fri` 让 10-01、10-02、10-05、10-06、10-07 五个休市日照常触发：盘后推荐每天报「日K线未覆盖 2026-10-0x」`failed`，曝光补跑每天给休市日排 4 个 run，调度页连续五个红色 failed 让人以为系统停了。09-29 23:23 机器重启后 LaunchAgent 要等登录才起服务，09-30 17:34 起来后 Prefect 把 08:03、08:30、09:20 的作业与盘中轮询一次性补跑，盘前建监控在收盘后执行已无意义，还和 17:35 盘后推荐抢资源。执行入口 `_execute_task` 原先既不查交易日历，也拿不到计划触发时刻。
- 永久规则：**（一）交易日由交易所日历判定，cron 只负责「大致什么时候醒来」。** 执行入口用 `trade_cal` 的 `is_open` 判计划日，休市日记 `skipped` 并写明「非交易日跳过」，不要让作业跑到数据闸门再报 failed。日历拿不到时直接报错，不猜。**（二）用计划触发时刻判定，不用实际执行时刻。** 补跑跨过零点、或在收盘后才执行，都要按原计划日和原计划时段判断；Prefect 的 `flow_run.scheduled_start_time` 就是这个值，定时触发路径必须把它传进执行入口，缺了直接报错。**（三）作业的有效时段写成规则，不靠运气。** 计划在收盘前触发的作业在收盘后才执行时跳过并写明「迟到超时跳过」；盘后作业照常补跑，因为它们的产出第二天仍然有用。**（四）手动触发不受这两条限制。** 人工点运行是明确的意图，按原样执行。
- 回归验证：`tests/test_schedule_gate.py`（休市跳过、准点放行、收盘前作业收盘后跳过、收盘前迟到但未收盘仍放行、盘后迟到照常补跑、补跑跨零点按计划日判定、`_execute_task` 记录 skipped 与 last_status、手动触发不查日历、定时触发缺计划时刻报错）。
- 吸收位置：`backend/app/services/schedule_gate.py`（`schedule_skip_reason`）、`backend/app/services/tushare_client.py::is_open_trade_date`、`backend/app/services/scheduler_service.py::_execute_task`（`scheduled_at` 参数与放行判定）、`backend/app/orchestration/flows.py`（`_scheduled_start_iso` 传入 `execute_scheduled_task` 与 `poll_intraday_lock`）。
- 相关：L-147（参考交易日改问交易所日历，本条是作业放行也问交易所日历）、L-151（UTC 时间戳读错造出一场故障，本条的计划时刻同样按带时区值传递）。

## L-157 并发 run 写同一批全市场行情行要跨进程串行；失败处理写库前统一截断，不然一次锁等待会变成永久中断

- 状态：encoded（共享行情写入由 MySQL 命名锁串行、行情快照即写即提交、流水线失败处理截断消息、运行与调度时间带时区序列化）
- 适用：任何多个 run 会写同一批行的 upsert（`stocks`、`daily_kbars`、`market_snapshots`）；任何把异常文本写进 TEXT 列的失败处理；任何把库里无时区 UTC 时间直接交给前端的接口
- 证据：2026-10-10 查曝光补跑，从 09-28 起 `high-range-breakout-momentum` 与 `overnight-holding-method` 每个交易日都 interrupted，累计 22 次，两个策略永远攒不到样本，第二天又被选进补跑。worker 日志显示链条：队列并发 2，按字母序第 1、2 个与第 3、4 个同时跑；后到的 run 在 `_upsert_stock_rows` 等前一个 run 的长事务释放 `stocks` 行锁，触发 1205；`runs/pipeline.py::_mark_pipeline_run_failed` 把约 107KB 的原始异常（带整条 INSERT 与全部绑定参数）不截断写进 `progress_message` 触发 1406，连带回滚 fail 迁移，run 卡在 running，20 分钟后被巡检判中断。L-141 当时只截断了 `workbench_service._mark_run_failed`，流水线自己的失败处理没覆盖到。修复时实测了三种写法：写完全部 stocks 与日K后提交一次，两个 run 仍报 1205（全市场日K写一分多钟，`stocks` 行锁一直持有）；按主键排序再逐批提交，四个 run 里三个报 1213 死锁（唯一索引上的 upsert 带间隙锁，按行情列分组写入又会多次扫过代码区间）；用 `GET_LOCK` 命名锁把整段写入跨进程串行后，四个 run 全部 completed。同一轮还查到记录中心与调度页的时间早 8 小时：接口把无时区 UTC 时间序列化成不带时区的 ISO 串，浏览器按本地时间解析。
- 永久规则：**（一）多个进程写同一批全市场行时，用跨进程互斥串行，不要指望调整提交粒度或加锁顺序。** InnoDB 唯一索引 upsert 的间隙锁让「排序后只会排队」不成立；逐批提交只是把 1205 换成 1213。命名锁挂在独立连接上，写完、提交、再放锁，后到者拿到锁时前一批已可见。拿不到锁要明确报错，不要静默跳过写入。**（二）多个 run 共享的幂等事实写完立即提交，不要留在 run 的长事务里。** 例如同交易日共享的 `market_snapshots` 行，未提交时会让后到 run 卡在同一唯一键上。**（三）每一个把异常写进库的失败处理都要截断，包括新加的执行路径。** 截断放在写入点之前统一做，只修一个调用点等于只修了一半。**（四）库里存无时区 UTC 时，序列化必须带 `Z`。** 统一走 `app.core.time.utc_isoformat`，前端各处解析函数已能识别带时区的值。**（五）并发修复必须用真实并发复现验证。** 单元测试只能锁住调用顺序，本次前两种写法单测都能过，只有真实触发四个并发 run 才暴露 1205 与 1213。
- 回归验证：`tests/test_exposure_run_concurrency_failure.py`（110KB 异常经流水线失败处理后 `progress_message` 与 fail 迁移消息都不超上限且保留错误开头、行情阶段在写完共享事实后、写 run 上下文前提交、共享写入按「拿锁→写入→提交→放锁」顺序、拿不到锁报错且不写入、行按主键排序、`utc_isoformat` 带 `Z`）、`tests/evidence/test_selectors.py`（运行摘要的 `actual_generated_at` 带 `Z`）；真实并发验证：2026-10-11 01:00 手动触发 `strategy_exposure_run`，4 个 run 全部 completed。
- 吸收位置：`backend/app/services/runs/stages/adapters.py`（`ProductionMarketPersistence.persist_snapshot` 即写即提交、`persist_stocks_and_bars` 命名锁 `_SHARED_MARKET_WRITE_LOCK`、`commit_shared_market_facts`）、`backend/app/services/runs/stages/market_data.py`（`MarketPersistencePort.commit_shared_market_facts` 与调用点）、`backend/app/services/runs/pipeline.py::_mark_pipeline_run_failed`、`backend/app/services/workbench_service.py::_persist_stocks_and_bars`（按主键排序）、`backend/app/core/time.py::utc_isoformat`、`backend/app/services/cost_service.py`、`backend/app/services/recommendations/projection.py::_isoformat_or_none`。
- 相关：L-141（失败写入路径必须不可能失败，本条补上流水线这条漏掉的路径）、L-154（中断归因只陈述事实，本条的 22 次中断正是靠阶段线索才追到写入点）。

## L-158 Prefect 每 10 秒一条 database is locked 是 3.8.0 的事务模式缺陷，不是 SQLite 文件太大

- 状态：encoded（Prefect 升到 3.8.8，flow run 历史保留 30 天）
- 适用：Prefect server 日志刷 `sqlite3.OperationalError: database is locked`；任何「数据库文件大了所以锁冲突多」的推断
- 证据：2026-10-11 统计 `ashare-prefect-server.err.log` 最后 5MB：558 条 ERROR 中 557 条是 `docket.dependencies` 的 `mark_deployments_ready(work_queue_ids=...)`，每条从开始到报错只用 5–8ms。SQLite 的 `busy_timeout` 设为 60 秒，5ms 就失败说明没有进入等待：Prefect 3.8.0 的 `mark_deployments_ready` 以 `begin_transaction=True` 但没带 `with_for_update=True` 打开会话，SQLite 发出 `BEGIN DEFERRED`，先读后写；读写之间若有其他连接提交，读事务无法升级为写事务，SQLite 为避免死锁直接返回 SQLITE_BUSY，不走 busy handler。worker 每次轮询都触发这一路径，周末零作业时同样刷屏。7 月起累计 2.07GB 日志；`prefect.db` 825MB 里活跃页只有约 250MB，其余是已删除行留下的空闲页，与锁冲突无关。Prefect 3.8.8 在该函数加上 `with_for_update=True`（源码注释写明原因）。
- 永久规则：**（一）排查 SQLite 锁冲突先看失败耗时。** 远小于 `busy_timeout` 就失败，是事务升级冲突，加大超时、清理数据、换更大的机器都没用；修法是让写事务一开始就用 `BEGIN IMMEDIATE`。**（二）第三方组件的刷屏错误先按调用点聚合，再对照上游新版本源码。** 本次直接下载新版 wheel 对比同一函数即可确认修复，不必为此迁移数据库。**（三）flow run 历史清理靠 Prefect 自带的 `DB_VACUUM`（`flow_runs` 加 30 天保留），不手工删表。**
- 回归验证：升级后观察 `ashare-prefect-server.err.log` 不再出现 `mark_deployments_ready` 的 `database is locked`；`prefect.db` 中 `flow_run` 最早记录约为 30 天前（2026-10-11 实测 2026-09-09）。
- 吸收位置：`backend/requirements.txt`（`prefect==3.8.8`）、`backend/scripts/run_prefect_server.py`（`PREFECT_SERVER_SERVICES_DB_VACUUM_ENABLED=events,flow_runs` 与 30 天保留期）。
- 相关：L-145（Prefect 僵尸占槽，同一编排层）。

## L-159 盘中实时拼出的临时日K不得写回 daily_kbars；成交量单位与「值是错的」必须进健康闸门

- 状态：encoded（运行不再写回实时K线、实时K线成交量换算成手且昨收取前一日、批量补数按非零占比判就绪且保留指标列、哨兵检查成交量单位、关键列失真阻断盘后推荐）
- 适用：任何把运行期内存数据写回权威行情表的路径；任何跨数据源拼接成交量的地方；任何只看「行在不在」的健康闸门
- 证据：2026-10-11 用前一交易日收盘价重算涨跌幅并比对成交额/成交量/收盘价，09-21 起约 4950 只股票的日K成交量全部按股写入（日线按手，差 100 倍），09-28、09-30、10-08、10-09 四天的 pct_chg 与 turnover_rate 约 4950 行为 0。起点 09-21 正是 `fd73498` 把推荐默认数据源改成 `local_pool_realtime`：`MarketDataStage` 对该模式 `persist_stocks_and_bars(persist_bars=True)`，把 `get_market_universe_from_pool_with_realtime` 拼进内存的实时K线（VOLUME 按股、换手率 0、收盘后运行时昨收取 `bars[-1]` 即当日自身，涨跌幅恒 0）连同 90 天历史一起写回。整批写入里 89 天是真值，`quote_metrics_look_unready` 按整批占比判定从不触发。曝光补跑入队时不传数据源，走的就是这个默认模式；具体是哪一次运行在什么时刻覆盖了哪一天，日志里没有留下写入记录，没能逐次确认。盘后正式推荐用 `local_pool` 不写回，但读到的是已被覆盖的成交量，量比、放量突破类特征在实盘期间全部失真。健康闸门只检查表覆盖与缺天，值分布哨兵只扣分不阻断，四天推荐照常放行。修复后用标准批量入口重写 09-21 至 10-09 九个交易日（含此前缺的约 600 只），清空并重算量比；同一窗口还缺 `daily_basic`（手工脚本最后跑到 09-08），历史回放的市值字段为空，也一并补齐。修复后同期回放：n=8，胜率 25%，平均 -3.62%，PF 0.15；损坏数据上为 n=10，胜率 30%，平均 -2.96%。
- 永久规则：**（一）权威日线只由收盘后批量入口和缺行占位写入，运行期在内存里拼的临时K线一律不写回。** 判定放在写入函数里（`is_transient_bar`），不靠调用方记得传 `persist_bars=False`。**（二）跨数据源拼接成交量必须换算到同一单位。** daily_kbars 与 Tushare daily 按手，realtime_quote 按股。**（三）同日替换K线时，昨收取被替换那条之前的收盘价。** 实时行情自带昨收时优先用它。**（四）「数据源已就绪」用非零占比判定，不用「一个非零都没有」。** 部分发布的整批日线会让多数股票以 0 写进库。**（五）批量补数只覆盖权威行情列，其余指标列当批为空时保留旧值。** stk_factor 无权限时整批指标为空，直接覆盖会把本地补算好的 MA、乖离、回撤清成 NULL。**（六）关键行情列的值失真（恒零、单位错）是盘后推荐的硬阻断。** 只扣分不阻断，等于让推荐建在坏数据上。**（七）排查「谁写坏了这行」先找单位指纹。** 本次成交额/(成交量×收盘价)≈1 直接锁定按股写入的写入方；`updated_at` 只在显式赋值的写入路径变化，不能用来判断最后的写入者。
- 回归验证：`tests/test_realtime_bar_isolation.py`（运行写回跳过实时K线、`local_pool_realtime` 不写回、实时K线成交量换算成手、收盘后同日替换取前一日收盘为昨收、部分发布整批拒写、完整发布正常写入、批量 upsert 保留指标列且不更新突破计数、哨兵识别按股写入与按手写入、关键列失真阻断推荐、非关键列与非参考日失真不阻断）。
- 吸收位置：`backend/app/services/daily_bar_write_policy.py`（`SHARES_PER_LOT`、`TRANSIENT_BAR_SOURCES`、`is_transient_bar`）、`backend/app/services/workbench_service.py::_persist_stocks_and_bars`、`backend/app/services/runs/stages/market_data.py`（只有 `realtime` 模式写回）、`backend/app/services/market_pool/core.py`（`_build_realtime_bar` 与同日替换）、`backend/app/services/data_gap_remediation_service.py`（`_backfill_daily_kbar_date` 就绪判据、`_upsert_daily_kbar_payload` 保留指标列）、`backend/app/services/data_health_service.py`（`_value_distribution_sentinel` 成交量单位、`recommendation_readiness_from_diagnosis` 失真阻断）。
- 相关：L-144（派生列覆盖战争，本条是批量补数路径的同型）、L-146/L-147（写入侧就绪判据，本条补上漏改的批量路径与整批多日混写的盲区）、L-143（值分布哨兵，本条让它进入闸门）。

## L-160 低频披露数据按公告日判可见，不能按期末日；按期末日查询的接口会混入别的期末日

- 状态：encoded（`holder_numbers` 新增 `ann_date`，回放视图与入库过滤都按公告日判定，存量 13397 行已回填）
- 适用：任何「期末日 + 公告日」两个时间的数据（股东人数、质押、财务指标、分红、解禁）；任何回放 / 回测里的 as-of 截断
- 证据：2026-10-12 审计回测未来函数。`_StateViews.holder_number` 回放时只按 `end_date <= as_of` 截断，`holder_numbers` 表没有公告日列；Tushare `stk_holdernumber` 实测公告日比期末日晚中位 2 天、90 分位 10 天、最长 41 天，回放会提前看到未公告的股东人数。`fina_indicator` 已按 `ann_date` 截断，`pledge_stat` 只有期末日（Tushare 不提供公告日），保持现状。消费方只有 `daily-stock-analysis-skill` 的 `holder_num_decreasing` 加 4 分，回放入选卡命中 22/335（W1）、8/198（W2）、5/74（W3X），影响面小但属于确定的前视偏差。回填时还发现：按 `end_date` 查询 `stk_holdernumber` 返回的结果里混有其他期末日的行，第一次按查询参数的期末日匹配，13119 行里 9625 行写出了「公告日早于期末日」的错值；改成用每一行自己的 `end_date` 匹配后，13359 行公告日不早于期末日，38 行早于（上游数据本身如此），800 行上游无公告日。
- 永久规则：**（一）有公告日的数据，回放截断一律用公告日；缺公告日的行在回放中不可见。** 期末日只说明数据描述的是哪一天，不说明那天之后谁能看到。**（二）入库时也按公告日过滤，只存截至请求日已公告的行。** **（三）批量接口的返回行要用行内的自然键匹配，不要用请求参数。** 按 `end_date` / `trade_date` 查询不保证返回行的日期等于参数。**（四）审计未来函数按数据源逐个查「回放截断用的是哪个时间字段」**，比看特征值更快定位。
- 回归验证：`app/services/auxiliary/tests/test_state_provider_batch.py::test_holder_number_skips_rows_announced_after_trade_date`（期末日已过但公告日未到、缺公告日的行都不入库）、`tests/test_auxiliary_application.py::test_replay_as_of_date_excludes_future_pledge_and_holder_rows`（期末日早于回放日、公告日晚于回放日的股票在回放视图中不可见）。
- 吸收位置：`backend/alembic/versions/0020_holder_number_ann_date.py`、`backend/app/models/tables.py::HolderNumber.ann_date`、`backend/app/services/auxiliary/state_adapters.py`（`TushareStateProvider.holder_number` 入库过滤、`_StateViews.holder_number` 回放截断）、`backend/app/services/auxiliary/production.py`（更新策略含 `ann_date`）。
- 相关：L-110（历史回放 universe 由 daily_kbars 重建）。

## L-161 下线策略要串行复验，并清理所有把它当默认值、单策略预设或预设组成员的入口

- 状态：encoded（daily-stock-analysis-skill 已下线：preset_formal_opening 移除、manifest 与 strategy.yaml 双停用、单策略 preset 删除、默认值改为炒股养家）
- 适用：任何策略删除或下线；任何依据消融结论修改组合构成的决定
- 证据：2026-10-13 生产口径全窗口消融（2025-01-15 ~ 2026-10-09，417 个交易日，preset_formal_opening 权重，每日最多 6 张，分数线 72）。9 策略全开 n=614、胜率 58.0%、平均 +0.55%、PF 1.33、回撤 -25.8；去掉 DSA 后 n=592、胜率 59.1%、平均 +0.75%、PF 1.47、回撤 -20.4，`evaluate_challenger` 判 PRODUCTION。单轮消融里另有两个候选判 PRODUCTION：陈小群（收益改善但回撤恶化 10pp）；以去 DSA 基线串行复验后，陈小群转为 FALSIFIED（累计 -65、回撤 -17pp），而单轮里 FALSIFIED 的 trend-pullback-continuation 与 overnight-holding-method 变为 PRODUCTION。候选之间的替代关系会随基线改变，同一轮结果不能直接叠加。第二轮（去 DSA 基线 n=592 → 再去 trend-pullback-continuation n=571）：胜率 59.1% → 59.5%、平均 +0.75% → +0.99%、PF 1.47 → 1.63、累计 +445.5 → +564.8，回撤 -20.4 → -26.1，判 PRODUCTION 下线；同一轮里炒股养家、陈小群、主线相对强度剔除后累计分别少 301、288、210，陈小群的贡献在去掉两个策略后进一步放大。第三轮（再去 overnight-holding-method，n=566）：平均 +0.99% → +1.03%、累计 +564.8 → +582.5、PF 1.63 → 1.65，判 PRODUCTION 下线；其余 6 个剔除全部 FALSIFIED，流程收敛。三轮合计 n 614 → 566、平均 +0.55% → +1.03%、PF 1.33 → 1.65、回撤持平。overnight 还挂着一个已停用的 14:30 定时任务 `preclose_overnight_holding_recommendation`，它指向的单策略预设已删除，重新启用前要先改 payload。下线时 registry 诊断还报出两处残留：id 为随机串的单策略 preset 仍引用 DSA（`preset_references_unavailable_strategy`），DSA 声明的 `experiment_single_factor` 组随之变空（`empty_executable_group`）；`app/api/runs.py`、`single_stock_analysis`、`backtest/comparison` 三处把 DSA 当默认策略，下线后会被指向不可执行策略。
- 永久规则：**（一）一次只发布一个剔除，发布后用新基线重跑剩余候选。** 不叠加同一轮里的多个 PRODUCTION。**（二）下线同时改 manifest 与 strategy.yaml。** `skill_loader` 取两者的 AND，manifest 的 `status` 还决定 registry 诊断的归类。**（三）下线策略的 `default_preset_groups` 一并删除，并清理只服务于它的单策略 preset 与 `DEFAULT_PRESETS` 条目，最后以 `./ashare registry-diagnostics` 全绿为准。** **（四）代码里的默认策略集中到一个常量**（`app/services/registry/default_strategy.py`），不在各入口重复写字面量。
- 回归验证：`./ashare registry-diagnostics` ok=true 且 DSA 归为 `inactive_strategy_unregistered`；`tests/test_e2e_recommendation_flow.py`、`tests/test_strategy_profile_entry_mode.py`、`tests/test_registry_diagnostics.py`、`tests/test_production_selection_policy.py`。
- 吸收位置：`backend/skills/daily-stock-analysis-skill/{manifest.json,strategy.yaml}`、`backend/app/services/registry/default_strategy.py`、`backend/app/services/registry/data_source.py`（删 `preset_experiment_dsa`）、`backend/app/api/runs.py`、`backend/app/services/single_stock_analysis.py`、`backend/app/services/backtest/comparison.py`、`backend/scripts/research_strategy_ablation_fast.py`（`--exclude-skills`）。证据档案 `output/stage3-strategy-health-2026-10-13.md`。
- 相关：L-010（串行 champion 规则）。

## L-162 评分层「全卡 IC≈0」不等于排序无效；在同一面板上再调评分层，样本外全部证伪

- 状态：active（FINDING，Stage 5 评分层研究，未发布任何改动）
- 适用：任何「换权重 / 换排序模型 / 平移分数线 / 按 regime 停用某策略」的评分层提案；任何用全卡 RankIC 评价选股层的结论
- 证据：2026-10-13 6 策略生产口径面板（2025-01-15 ~ 2026-10-09，417 天，n=566，平均 +1.03%，PF 1.65，离线重跑 416/417 天复现入选集）。（一）全卡最终分 IC 只有 +0.008，但 policy 闸门后真正竞争名额的「合格卡」里，被每日上限挤掉的 148 张平均 +0.12%，入选 567 张平均 +1.03%：排序在起作用，收益主要来自闸门，Stage 3 报告里「打分层基本没有排序力」的说法不准确。每天合格卡超过 6 张的只有 35/417 天，230 天一张都没有。（二）候选全部以 2026-01-01 前后切分，前段选参、后段只看一次，用 `evaluate_challenger` 判：等权、训练段收缩权重、策略×regime 停用（训练段过判的 2 个格子）、分数线整体平移 ±2/4/6，测试段全部 FALSIFIED 或与训练段方向相反；训练段挑出的格子合并后训练段平均 +1.49%、测试段只有 +0.40%。（三）走步 GBM 排序模型（148 个特征，按月重训，8 个交易日禁区）样本外全卡 IC +0.010（t=0.93），合格卡内 IC +0.007；按模型重排、混合排序、按预测值剔除，329 个样本外交易日上全部 FALSIFIED。剔除预测 <0 的卡能把平均收益从 +1.13% 提到 +2.16%、回撤从 -26.2 收到 -14.1，但笔数 496→200、累计 +559→+433，属于「少做」而非「做对」，两个半段胜率方向也相反。（四）最大回撤 -26.2 集中在 2026-02-05 ~ 04-09，17 个出票日里 13 个是弱势市，多为单票日止损（-5.66% 连发）。
- 永久规则：**（一）评价选股层用「合格卡内」排序（被上限挤掉的卡 vs 入选卡），不用全卡 IC。** 全卡里绝大多数卡先被闸门挡掉，它们的分数高低不影响结果。**（二）评分层候选必须过样本外切分：前段选参、后段只评一次，两段都要过 `evaluate_challenger`。** 训练段里过判的格子合并后必然好看，不能作为证据。**（三）现有特征上的评分层调参视为已挖尽**（与 L-061 一致），不要再在同一面板上扫权重、阈值或模型；新的收益来源只能来自新数据维度或出票率。
- 回归验证：`backend/.cache/stage5/candidates.py`、`walkforward.py`、`eligible.py` 在新面板上复跑，结论应不变。
- 吸收位置：证据档案 `output/stage5-scoring-layer-2026-10-13.md`；面板 `backend/output/research/stage5/panel6/`。
- 相关：L-010、L-061、L-117。

## L-163 龙虎榜在 17:35 正式推荐时还没有当日数据，回放却能看到；辅助数据的可见性要按实际入库时刻核对

- 状态：encoded（2026-11-24 盘后流水线迁到 21:30，晚于龙虎榜 18:05 的发布时刻，实盘与回放的龙虎榜可见性已一致）
- 适用：任何在盘后定时推荐里使用、但由晚间作业补齐的辅助数据；回放里按 `trade_date == 信号日` 读取的辅助表
- 证据：2026-10-13 按入库时间（`created_at` 为 UTC，+8 换算北京时间）统计 09-15 以来每个信号日的首条入库时刻：涨停池、资金流、两融、竞价、概念、涨跌停价都在 17:36-17:42 由推荐运行自己拉取写入；`dragon_tiger` 14 天全部在 21:00 才首次入库，即 17:35 运行时 `top_list` 取不到当日数据。回放直接查表，看得到当日龙虎榜，陈小群（集中 +8、分散 -6）和涨停回封（集中 +8）的龙虎榜规则在回放里生效、在实盘里从不生效。量化：6 策略面板 567 张入选卡里只有 2 张用到龙虎榜；把「龙虎榜分散」扣分加回去模拟实盘口径，4 天入选变化，累计 +582.2 → +574.7，PF 1.651 → 1.639，不改变 Stage 3/4 任何结论。发布时刻实测（2026-10-13，每 15 分钟调一次 `top_list(trade_date=当日)`）：16:05 ~ 17:50 全部 0 行，18:05 首次 65 行，之后稳定在 65 行；即 Tushare 当日龙虎榜在 17:50 ~ 18:05 之间发布。同日正式推荐 17:54 启动，`dragon_tiger` 记录数为 0。
- 永久规则：**（一）新接入或依赖一份辅助数据前，先查它在正式推荐时刻是否已入库**（按 `created_at` 统计首条入库时刻，不看接口文档）。**（二）回放可见性要和实盘时刻一致**；做不到时至少量化差异。**（三）龙虎榜规则二选一：把正式推荐挪到 18:15 之后，或改用 T-1 及更早的上榜记录。** 当前影响可忽略，暂不改调度；若以后新增依赖当日龙虎榜的规则，必须先做其中一项。
- 回归验证：`backend/.cache/stage5/lhb_livelike.py`；探针记录 `backend/.cache/stage5/lhb_probe.log`（探针已移除）。
- 吸收位置：证据档案 `output/stage5-scoring-layer-2026-10-13.md`。
- 相关：L-160（公告日可见性）。

## L-164 校准器在 10 笔样本上就会从 5000 组随机权重里挑「最优」；最低样本门槛 200

- 状态：encoded（`MIN_CALIBRATION_SAMPLES = 200`）
- 适用：`app/services/calibrator.py` 的聚合权重、DSA 子分权重与走步校准；任何基于实盘已结算样本的自动调参
- 证据：原门槛是 10 笔；实盘截至 2026-10-10 只有 9 笔成交。库里 `calibration_config` 有 2026-07-02 写入的 DSA 子分权重（bias 0.53、support 0.45，其余 0），与同文件注释里「时间分割后矛盾、保持等权」的结论相反。目前这些权重都不生效：聚合层在 rule_only 和 risk_overlay 两条路径都整组覆盖五个权重，`dsa_signal_score` 只有已下线的 DSA 使用。
- 永久规则：**样本不足 200 笔时校准只报告、不产出新权重。** 自动调参的样本门槛按「随机搜索的组合数会不会把噪声挑出来」定，不按「能跑起来」定。
- 回归验证：`backend/tests/test_calibrator_min_samples.py`。
- 吸收位置：`backend/app/services/calibrator.py`。

## L-166 资金流向每天只补「前 300 只」且累计全是 0：接口一次给全市场，是补数入口自己截断的

- 状态：encoded（补数改为全市场、全市场行数下限 4500、累计在写入口就地计算；2024-12-16 ~ 2026-10-13 共 440 个交易日已用生产 provider 重写）
- 适用：`capital_flow` 的定时补数、批量同步、健康诊断；任何「上游一次返回全市场、本地却按 top-N 过滤」的辅助数据
- 证据：2026-10-13 正式推荐资金流只覆盖 30/153 只候选。库里 09-10 起每天恰好 300 行（17:36 补数写入），08-17~08-26、06-25~07-14 也是；2025-01 ~ 2026-03-26 一行都没有。`pro.moneyflow(trade_date=)` 实测 0.3s 返回 5574 行。四处缺陷叠加：
  1. 健康补数按 `capital_flow_code_limit=300`（成交额前 300 + 涨停）过滤，正式推荐的候选大多不在其中；
  2. 随后的全市场批量同步不传 instruments，覆盖率恒为 1.0，`minimum_record_count=0`，300 行被判 fresh 跳过；
  3. 健康诊断只看「当天有没有行」，300 行的日子不算缺口，补数计划永远不会重补；
  4. 写入口把累计 3/5/10 日写成 0.0「等每日同步重算」，而那个同步（`scripts/daily_data_cron.py`）从未排进调度——09-09 起累计全为 0。另外写入口用 `net_mf_amount` 当主力净流入（历史行是超大单+大单）、把 `net_mf_vol`（手）写进占比列，陈小群「占比>8」在这些行上几乎恒真。
- 永久规则：（一）**上游一次调用就返回全市场的数据，补数不截 top-N**；截断只用于必须逐股调用的接口。（二）全市场数据集必须声明行数下限，且下限只约束全市场请求——按股票请求时行数已被过滤，改由覆盖率判定。（三）派生列（累计窗口）在唯一的定时写入口就地算好，不写占位值等「另一个任务」覆盖；先确认那个任务真的在调度里。（四）同一列只能有一种口径，换写入口时对照历史行逐列核对。
- 回归验证：`backend/tests/test_auxiliary_coverage_policy.py::test_capital_flow_top_n_partial_day_is_insufficient_for_full_market_only`、`backend/tests/test_capital_flow_state_adapter_units.py`、`backend/tests/test_data_gap_remediation_service.py::test_remediation_plan_capital_flow_is_full_market_and_covers_incomplete_days`。
- 吸收位置：`backend/app/services/auxiliary/state_adapters.py`、`backend/app/services/auxiliary/production.py`、`backend/app/services/auxiliary/contracts.py`、`backend/app/services/data_gap_remediation_service.py`、`backend/app/services/data_health_service.py`。
- 相关：L-059（资金流单位）、L-159（部分写入的就绪判定）。

## L-167 冻结 2026-07-01 起为 hold-out：组合回撤控制和两个新策略原型都没通过样本外

- 状态：active（FINDING + 协议；`docs/holdout-protocol.md`）
- 适用：任何策略增删、阈值、评分层、组合层（出票限额/熔断）提案
- 证据（2026-10-13，`backend/output/research/holdout/`）：
  1. 回放前视修复（龙虎榜/两融改读信号日之前最近交易日，commit d16f5a9）后的 hold-out 段（2026-07-01~10-09，67 天）：6 策略 n=106，胜率 60.4%，平均 +0.74%，PF 1.40，累计 +78.5（`ablate_holdout.json`，「剔除 low-position-first-board」臂）。修复前同口径面板 hold-out：n=115，胜率 55.7%，平均 +0.44%，PF 1.22，累计 +50.8（stage5 面板切分）。训练段（修复前面板）n=451，胜率 60.5%，平均 +1.18%，PF 1.80：样本外显著弱于样本内。
  2. 组合回撤控制（`app/engine/drawdown_control.py`）：在训练段 84 组网格里只有 1 组判 PRODUCTION（熔断 -5、回看 10 天、暂停 2 天：累计 +531.7→+536.9，回撤 -26.2→-21.6）；hold-out 段只评估一次判 FALSIFIED（累计 +50.8→+49.5，回撤 -22.7→-24.0）。弱市限 0 张在训练段回撤降到 -18.2，但累计 +531.7→+348.1，不过判定。**默认保持关闭。**
     注意：熔断模块首版有「暂停后同一段亏损反复触发导致永久停摆」的 bug，修复后重跑了一次，所以 hold-out 实际被看了两次（第一次结果同样是 FALSIFIED），已经不算完全干净。
  3. 低位首板启动（`skills/low-position-first-board`）：hold-out 段入选 8 张独持卡，平均 -1.95%；去掉它组合更好（累计 +70.3→+78.5）→ FALSIFIED，保持 enabled=false。
  4. 超跌资金反包（`skills/oversold-capital-reversal`）：hold-out 段只产生 1 张候选卡、0 张入选，无法评估。可能原因：资金流向历史数据缺口（见 L-166，回放运行期间资金流正被重写）。
- 永久规则：**（一）训练段只到 2026-06-30；hold-out 段只评估一次，两段都 PRODUCTION 才能发布。（二）这一段 hold-out 已经用过，下一个提案用 2026-10-10 之后新积累的数据做样本外。（三）研究原型策略一律 enabled=false，回放用 `ASHARE_RESEARCH_EXTRA_SKILLS` 临时纳入，不改注册表。**
- 回归验证：`backend/scripts/research_holdout_protocol.py drawdown|only|baseline`；`backend/tests/test_drawdown_control.py`、`test_decision_time_visibility.py`。
- 吸收位置：`docs/holdout-protocol.md`、`app/engine/drawdown_control.py`、`app/services/auxiliary/state_adapters.py`、`app/services/backtest/research_runner.py`。
- 相关：L-010、L-161、L-162、L-163、L-166。

## L-168 研究技能进池会污染组合 A 臂；单策略启用必须以干净基线 + only:<sid> 近12月为准

- 状态：active（FINDING；round2 九个研究原型全部保持 enabled=false）
- 适用：任何用 `ASHARE_RESEARCH_EXTRA_SKILLS` 临时纳入的新策略评估；任何把 harness A 臂当「生产基线」的报告
- 证据（2026-10-14，`backend/output/research/round2/`）：
  1. round2 回放窗 2025-10-01~2026-10-13 把 9 个研究技能推进候选池后，A 臂 n=399、胜率 59.6%、平均 +0.804%、PF 1.508；同窗 stage5 六策略干净面板 identity/selected 基线 n=391~392、胜率 61.0%、平均 +1.14%、PF 1.73。差的不是结算日（10-12/13 零入选），而是研究技能信号改了打分与入选集。
  2. `only:<sid>` + 生产 selection v27（日限 6、线 72）近 12 月（~2026-10-09）：7 个技能 0 张入选（其中 oversold / northbound / institutional / dragon-tiger / within-industry / sector-laggard 的卡 `final_score` 中位数为 0，过不了分数线；second-board 有分但被换手/涨幅闸门剔光）；low-position-first-board n=21、平均 −1.81%、PF 0.27（延续 L-167）；low-max-steady-trend n=106、胜率 64.2%（高于基线）但平均 +0.52%（远低于 +1.14%）、PF 1.46，配对 bootstrap 日均 Δ 相对组合基线 CI 含 0。按「平均与胜率均 ≥ 组合基线、PF>1.3、n≥~40」无一启用。
  3. 2026-10-10 之后已结算交易日目前只有 10-12、10-13 两天；生产入选里能在这两天出场的只有 2 笔，round1 出场候选（持有 7 / 激活 2.0）在其中一笔上比基线更差（688275 −4.51 vs −0.83）。样本不够，不改生产出场。
- 永久规则：**（一）报告生产基线只用未混入研究技能的面板（或把研究信号从卡上剥掉后再跑 identity）。** **（二）启用新策略看 `only:<sid>` 近 12 月平均/胜率是否同时不低于干净组合基线，并要求 PF>1.3 与足够票数；不要用「进池后的 A 臂」或「触发次数」代替。** **（三）`final_score≡0` 的研究技能先修打分/特征接入，再谈回测。** **（四）`research_entry_rule_panel.py` 评估非 W1/W2/W3 面板时必须显式传 `--windows`。**
- 回归验证：`backend/scripts/research_round2_single_skill_eval.py`；产物 `output/research/round2/single_skill.json`、`forward_exit_check.json`。
- 吸收位置：本条；`backend/scripts/research_entry_rule_panel.py`（`--windows` / `--output-count`）；`backend/scripts/research_round2_single_skill_eval.py`。
- 相关：L-010、L-161、L-167。

## L-169 取消全策略组合，改为每个策略每天独立出票；组合专属闸门不能原样套在单策略 run 上

- 背景（2026-10-14 用户决策）：组合口径下新策略只能靠「边际贡献」进组合，单策略好但与组合重叠的策略永远上不了线；
  用户要求每个策略每天自己跑、自己出票、自己结算统计。
- 坑 1：生产 v27 的共识闸门要求弱势/震荡日 ≥2 个策略背书，单策略 run 恒不满足 → 弱势/震荡日全部 0 票。单策略 run 必须关闭。
- 坑 2：`daily_output_limit=6` 与同日跨 run 去重/行业计数原本按「全部 formal run」累计，15 个策略串行跑时后跑的策略名额会被前面的吃光、
  同一只票被别的策略推过就被剔除。现在三者都按同一策略的 run 计。
- 坑 3：`second-board-leader` 被组合层的换手/涨幅闸门结构性剔光（f70fc20 已在研究模式豁免），生产单策略 run 需要同样豁免。
- 规则：新增策略不再走组合启用闸门；判断一个策略好坏看它自己的近 12 个月 n / 胜率 / 平均 / PF / 回撤（L-167 口径）。

## L-171 正式出票不等 LLM；LLM 只异步挂风险备注，否决不挡票

- 现象：每日 formal run 的 review 阶段经常跑满 `agent_review_stage_timeout_seconds=600`，占单次 run 约 97% 时间；LLM stance=veto 还会 hard_veto 挡掉规则已过线的票。
- 处理：单策略正式 payload 设 `disable_agent_review=True`，管线按规则出票落库后，用 `async_llm_risk_notes.schedule_attach_llm_risk_notes` 对**已出票**股票异步审查，只写 `agent_summary_json` / `risk_tags_json`，不改 `final_score`、不删票。
- `enrich_signal_with_agent_review` / `agent_only_signal` 不再因 stance=veto 设 hard_veto；备注进 `llm_risk_notes`，不进会改分的聚合 risk 分量。
- 规则：LLM = 风控顾问 overlay；出票集合与排序只认策略规则 + 生产选股政策。

## L-172 现役 8 策略轻量调参：只有 2 个在检验期同时提升胜率和均值

- 方法（`scripts/research_tune_positive_skills.py`，round3 面板）：25Q4~26Q1 选参，过滤项只用能写进 strategy.yaml 的股票级字段（换手、涨幅、chg20、均线、RSI、主力净流入）；入选条件是选参期均值提高、胜率不降、票数不低于基线 70%；再到 26Q2~Q3 检验。
- 采用：板块相对强势龙头加换手≤8、涨幅≤5（检验期 n 147→130，胜率 62.6%→66.2%，均值 +1.39%→+1.52%，回撤 -29.8→-36.2 变差）；低MAX稳健趋势把涨幅上限改成 3、加 rsi_6≤70（n 53→39，胜率 66.0%→69.2%，均值 +0.72%→+0.89%）。
- 放弃：炒股养家、陈小群（选参期变好、检验期均值下降）；超跌反转（检验期均值 +1.64→+0.28）；主线补涨、筹码单峰（票数跌破 70%）；高位区间突破（没有参数满足入选条件）。
- 规则：选参期变好不算数，检验期胜率和均值都要提升、票数不能塌，才改 yaml。

## L-173 改了辅助数据的读取日期，覆盖校验也要按同一可见性规则改；资金流补全后基线变差不是资金流的锅

- 状态：encoded（`7d3ce61`；该提交信息里写的「L-170」与另一条教训撞号，以本条为准）
- 适用：任何把辅助数据改成读 T-1 / 最近已发布日的前视修复；任何「补数据后基线变差」的归因
- 现象：`d16f5a9` 让回放读信号日之前最近交易日的龙虎榜，但 `covered_trade_date == 信号日` 的覆盖校验没改，全市场每只股票都被判 dragon_tiger 缺失：完整度、证据分各 -10，诚实性上限 76 → 72，正好压在 72 分线上。生产同一条路径，正式推荐同样受影响。
- 证据（6 策略、2025-01-15~2026-10-09、生产口径，`output/cf-attribution-2026-10-14.md`）：
  - 当前代码 + 关资金流（p_off）+328 → 真资金流（p_on）+421 → 再修覆盖校验（p_fix）+459，PF 1.51，回撤 -37.0。p_off→p_fix 与 p_on→p_fix 均判 PRODUCTION。
  - 规则级离线中和（保真 6350 信号 0 不一致）：没有一条资金流规则在 train 段（≤2026-06-30）删掉后变好；资金流打分规则全删 +467 → +284，陈小群资金规则全删 → +383。
  - 旧基线 +583 不是有效参照：它 2025 年整年没有资金流数据、且能看到当日龙虎榜（前视）。差距 -124 全在 2025（-162），2026 反而 +38。
- 永久规则：（一）改数据读取日期的同一提交里，必须同步改覆盖/新鲜度校验，并用一天冒烟核对 `missing_fields` 和 `quality_cap` 没有整体漂移。（二）补数据后基线变差，先做「只差这一项」的受控双臂重放，再下结论；旧基线若建在缺数据或前视上，不能当参照。
- 吸收位置：`backend/app/services/auxiliary/state_adapters.py`（`decision_visible_for`）、`backend/app/services/feature_builder.py`、`backend/tests/test_decision_time_visibility.py`。
- 相关：L-163、L-166、L-167。

## L-174 单策略模式下「非强牛·高潮 → 分数线 120（禁出）」逐策略复核：8 个策略全部保留
- 数据：round3 面板（2025-10-09~2026-10-13，245 天，其中非强牛·高潮 61 天）；早窗 <2026-05-01 选参，晚窗检验；每日前 3、按卡片 final_score 过线。
- 方案：keep / remove（回到 72+调整 = 77，弱势封顶 60）/ +5 / +10 / 高潮日每日 1 张。
- 早窗高潮日：移除闸门后，养家 9 张均值 -2.77%，陈小群 9 张 -3.32%，低MAX 12 张 -1.33%，板块龙头 6 张 -2.02%，筹码 9 张 -0.74%；放宽方案同样为负或样本 ≤5。
- 晚窗：超跌反转移除闸门后均值 +1.09% → +0.03%，回撤 -34 → -76；补涨 cap1 晚窗 +0.54% → +0.58%（只多 4 张，属噪声）。
- 结论：闸门在单策略模式下依然有效，不改配置。局限：没复刻 max_dd60/high_chg20 等 veto，用的是组合模式的 final_score。脚本：output/research/climax/eval.py

## L-175 历史日回放 daily_basic 缺失时流通市值为 0，导致多数策略 0 票
- 状态：encoded（`c609e5e`。该提交信息里写的「L-173」与上面那条 L-173 撞号，以本条 L-175 为准，不改写历史）
- 现象：trade_date_override 走 historical_universe，daily_basic 当日未入库（2026-10-12、10-13）时 free_mv_yi 全为 0，带市值门槛的策略 universe_include 全部不过。
- 修复：当日 daily_basic 缺失时，用同日 stock_quotes 的市值兜底。近 12 个月 245 个交易日里只缺 2 天，不影响已有结论。

## L-176 单策略评估要走 only:<sid> + 生产政策（含 hard_veto 和风控）口径，不能直接按 final_score 取前 3
- L-174 的离线脚本没剔除 hard_veto，也没走 production policy，结果低MAX/筹码单峰显示为负。
- 改用 run_rule(only:<sid>)（round3 面板、v27、每日前 3、线 72，低MAX 套用 L-172 过滤）：
  - 低MAX 调参后：12 月 78 张，胜率 69.2%，均值 +1.28%，PF 2.13，回撤 -12.7；早窗 49 张 +1.53%，晚窗 29 张 +0.86%（调参前 100 张 +0.49%）。
  - 筹码单峰：12 月 35 张，胜率 60.0%，均值 -0.32%，PF 0.77；早窗 27 张 -0.59%，晚窗 8 张 +0.60%。
- 处理：两个都保留。筹码单峰 12 月为负，但晚窗为正，不满足「两段都负」的删除条件；晚窗只有 8 张，需要继续观察。
- L-174 关于高潮日闸门的结论（全部保留）不变，但其中的绝对数值属于旧口径，以本条为准。

## L-177 筹码单峰突破按用户规则调参后近 12 月仍为负 → 删除
- 用户规则：近 12 月平均收益为负 → 先调参；调参后仍为负 → 删除。L-176 用「两段都负才删」保留它，不符合该规则，本条纠正。
- 口径：standalone2（only:chip-single-peak-breakout，round3 面板，v27，每日前 3，线 72，含风控与高潮闸门）。
- 调参前：12 月 35 张，胜率 60.0%，均值 -0.32%，PF 0.77，回撤 -7.0；早窗（<2026-05-01）27 张 -0.59%，晚窗 8 张 +0.60%。
- 网格：16 个单项过滤（换手/涨幅/rsi_6/chg20/带宽≤8/vol5_20/pos20/主力净流入/rsi_24/bias_ma5/off_high）+ 两两组合，共 136 组，只在早窗选参。
  - 按 L-172 约束（早窗票数 ≥ 基线 70% = 19、均值提高且胜率不降）选出 rsi_6≤70：早窗 21 张 -0.22%，晚窗 5 张 +0.86%，全 12 月 26 张，胜率 61.5%，均值 -0.01%，PF 0.99 → 仍为负。
  - 放宽到最少 8 张时选出换手≤5：早窗 8 张 +1.20%，但全 12 月只剩 9 张（晚窗 1 张），票数塌了，不采用。
  - 全 12 月能转正且 n≥20 的组合（如 rsi_6≤70 且 chg20≤15：24 张 +0.14%）早窗全为负，正收益只来自晚窗 5 张，属于事后挑选，不采用。
- 处理：删除 skills/chip-single-peak-breakout 目录和专属契约测试，ID 进 RETIRED_STRATEGY_IDS；筹码数据（chip_concentration 等）和其它技能对它的引用保留。每日独立运行 8 → 7 个策略。
- 脚本：backend/scripts/research_tune_chip_single_peak.py（网格结果 output/research/round3/chip_tune_grid.json）。

## L-178 策略条件引用的字段必须在候选股票的顶层字段里；低MAX 调参后真实回放整年 0 信号
- 现象：9a142b0 给低MAX 加了 `rsi_6 <= 70`。候选股票的顶层字段只有 rsi_12，rsi_6 只在嵌套的 profile 里，条件恒不成立。round4 真实回放（2025-10~2026-10，245 天）低MAX 0 张卡片。之前面板上模拟的 78 张 / +1.28% 不成立。
- 修复：_build_stock_from_bars 顶层补 rsi_6、rsi_24（超跌反转的 `rsi_6 >= 50` 条件同样受影响）。
- 教训：调参在面板 feature_snapshot 上验证后，必须用真实回放确认生产管线能读到同名字段。

## L-179 主线板块补涨删除：近期窗口持续为负，早窗调参救不回
- round5 真实回放（rsi_6 修复后）：近12月 99 张 67.7% +0.22% PF1.18 回撤-28.7；近期（≥2026-05-01）26 张 57.7% **-0.67%** PF0.65。
- 早窗选参网格（pct 上限 / 量能 / 位置 / 超额 / 成交额）：最优早窗参数在晚窗要么仍负（n6~9，-0.70~-0.99），要么勉强 +0.21（n9，噪声）。
- 处理：删除目录，ID 进 RETIRED_STRATEGY_IDS；现役 6 策略。脚本：scripts/research_tune_sector_laggard.py

## L-180 研究环境变量会污染策略页指标；超跌放宽条件被否
- 回放脚本导出的 ASHARE_RESEARCH_EXTRA_SKILLS 会被 run.sh 里的 compute_standalone_metrics 继承，改变聚合口径。同一面板上超跌：带这个变量是 63 张（round4）/149 张（round6），不带是 15 张/28 张。之前报告的「63→15 是 rsi_6 修复造成的」是误判，实际差异来自这个变量。
- 修复：compute 脚本启动时清掉这个变量。
- 超跌放宽（chg20≤-10、pct≥2、vol5_20≥1.0）round6 真实回放、生产口径：12 月 28 张 60.7% +1.08%；早窗 17 张 +3.18%，晚窗 11 张 36.4% **-2.16%** PF0.20 回撤-20.5。不满足「≥40 张/年且为正」，已撤回，维持原参数（15 张 +0.94%）。
- 每日上限 3→4/5：round5 面板上 6 个策略的结果完全相同（政策层的其它约束先生效），改上限没有收益，不改。

## L-181 真单策略回放的面板保真度断言须用 standalone 口径
`--exclude-skills` 只剩一个技能时，aggregate 通过 `standalone_skill_id` 走 `standalone_selection_policy`（无共识闸门、上限=output_count），而 `_assert_panel_fidelity` 仍用组合 policy → chao-gu 90/245 天"不一致"（弱势单背书被共识闸门砍）。改为同口径后 242/245 一致（1.2%≤3%）。多技能回放行为不变。

## L-182 陈小群加 bias_ma5<=5：按季度一致性选参，不按早窗最优
- 真单策略面板（solo，245 天）上做过滤网格。按「早窗均值最高、n≥60%」选出的 bias_ma5≤3 / 组合 (5,6,100) 在晚窗反而变差（+0.57→+0.15/+0.40），是过拟合。
- 改用 4 个季度窗口（25Q4 / 26Q1 / 26Q2 / 26Q3）逐窗对比：bias_ma5≤4、≤5 四个窗口均值全部高于基线，邻近值 ≤6 也是 3/4，参数平滑。chg20≤10 是 3/4（25Q4 变差）。
- 采用 bias_ma5≤5：近 12 月 282 张 57.8% +0.43% → 261 张 63.6% +0.95%；分季度均值 +0.73/+0.30/+0.15/+0.47 → +1.56/+0.94/+0.32/+0.94。
- 字段核对（L-178 同型，差点再犯）：bias_ma5 由 feature_builder._apply_dsa_context 写到顶层，但 **apply_prefilters 在 build_features 之前执行**（runs/stages/adapters.py、backtest_service.py），prefilter 阶段的候选只有 market_data._build_stock_from_bars 的顶层字段，bias_ma5 只在 dsa_profile 里 → 条件恒不成立，陈小群会整天 0 张。test_prefilter_service 的正向样本因此失败才发现。修复：_build_stock_from_bars 顶层补 bias_ma5=round(_bias(price, ma5), 2)（与 feature_builder 写回值相同，其它现役策略不引用该字段）。
- 教训：给 prefilter 加条件前，先确认字段在 _build_stock_from_bars 顶层；跑 test_prefilter_service。策略页指标在 solo 面板上按 feature_snapshot 模拟，重跑 chen solo 回放确认。
- 脚本：backend/output/research/tune_chen/folds.py

## L-183 炒股养家上影线次数上限 5→4
- solo 面板 4 季度窗口：upper_shadow_count20 ≤2/≤3/≤4 三档都是 4/4 窗口提升，同向平滑。≤4：近 12 月 303 张 64.7% +0.78% → 264 张 67.4% +1.39%；分季度 +1.30/-0.42/+0.75/+0.75 → +1.80/+1.20/+1.20/+1.21。≤3 票数降到 205，不取。
- 其它 4/4 候选（rsi_6≤75 +1.04%、bias_ma5≤5 +1.01%）提升更小，不叠加，避免多重比较过拟合。
- 字段 upper_shadow_count20 已在 _build_stock_from_bars 顶层，原条件 ≤5 一直在生效。脚本：backend/output/research/tune_folds/grid.py

## L-184 低MAX稳健趋势：真单策略回放下近 12 月为负 → 删除
- 混合面板（round5，其它策略的共振/共识分混在 final_score 里）：68 张 67.6% +1.20%，看起来是好策略。
- 真单策略回放（solo，`--exclude-skills` 其它 5 个，生产单策略政策，每日前 3、线 72）：近12月 **117 张 54.7% -0.59% PF0.72 回撤-64.8**；近期（≥05-01）59 张 42.4% -1.37%。季度：+1.67 / -0.39 / -1.40 / -1.35。
- 调参（tune_folds/grid.py 4 季度标准 + 7 个条件两两组合 21 组）：唯一 4/4 的 pct≥1 & 换手≥2 全年仍 -0.52%；转正的组合（chg20≤8&换手≥2 +0.29%、dist20≤5 +0.08%）n 只剩 45~50%，且最近一季仍为负 → 不满足。
- 处理：删除 skills/low-max-steady-trend，ID 进 RETIRED_STRATEGY_IDS，preset_formal_opening 同步为 5 个；self_check 的 prefilter.include 覆盖测试改用超跌的 no_reversal_candle（pct<3）。
- 教训：混合面板会把「靠别的策略共振加分才入选」的票算到单策略头上；删除/保留只看真单策略回放。

## L-185 单策略批次内共享同日 universe（pickle 往返拷贝）
- 现象：dry-run/历史回放里 5 个策略各自 `load_historical_universe` 同一 as_of_date（每次 ~26-30s，4947 只）。
- 处理：`shared_universe_scope()`（进程级、显式 scope、退出即清空）内同日只构建一次；读写经 pickle 往返深拷贝。scope 外行为不变；`standalone_dry_run.py` 默认开启（`--no-share-universe` 关闭）。
- 等价性：10-12（6 票）/09-29（9 票）/10-13（0 票）三日 dry-run 共享 vs 不共享，输出 JSON（票、候选数、universe、空仓原因）逐字段相同。
- 教训：copy.deepcopy 拷 universe 要 18.6s，比重建省不了多少（deepcopy 版 10-12 219s vs 150s、09-29 227s vs 171s，满载下反而更慢）；pickle 往返 3.6s，10-13 112s vs 192s。
- 生产 LIVE 路径不经 historical_universe，不受影响。

## L-186 策略页指标去掉面板模拟过滤
- 5 个现役策略的真单策略面板都按当前 yaml 重放完毕（chen/chao-gu 于 L-182/L-183 后重跑，保真度 241/245、242/245）。去掉 compute_standalone_metrics 的 `_extra` 模拟（chao-gu upper_shadow≤4、chen bias_ma5≤5、板块龙头 换手≤8&pct≤5）后 5 个策略指标逐位不变。
- chao-gu 按新 yaml 真重放：近12月 281 张 +1.04% 64.4%、近期 119 张 +0.61% 64.7%（面板模拟曾给 264 / +1.39%——模拟只能删票，不能补进被上影线挡掉后递补的票）。

## L-187 evaluator 白名单缺字段 → 条件静默恒 False
- 现象：`app/engine/evaluator.py` 对不在 ALLOWED_NAMES 的名字抛 UnsafeExpression 并被 evaluate() 吞掉返回 False，不告警。研究策略 `price >= ma20` 整年 0 触发；现役超跌资金反包的风险规则 `pledge_ratio >= 40`（-10 分）从未生效（solo 面板 488 张卡里 pledge≥40 的 4 张、其中 1 张入选）。
- 处理：白名单补 pledge_ratio / price / current_price；新增 tests/test_evaluator_allowlist_live.py 扫描所有非退役策略 yaml 的表达式名字必须在白名单内。顺带修 test_diagnose_prefilter_injectors 夹具缺 pct（L-172 后预先存在的失败）。
- 影响：仅超跌一年约 1 张票的打分 -10。

## L-188 特征新增跳空字段 gap_pct / gap_unfilled
- `_build_stock_from_bars` 顶层新增 gap_pct（今开/昨收−1，%）与 gap_unfilled（今低>昨高），evaluator 白名单同步；纯新增键，现役策略不引用。
- 等价性：10-12（6 票）、09-29（9 票）standalone dry-run 输出与改动前逐字段相同；相关 160 个测试通过。03-02 全市场 4895 只：gap_pct≥2% 256 只，gap_unfilled 132 只。

## L-192 当日热点题材龙头/次龙：次日开盘买全阶段为负，强龙头买不进是结构性原因
- 状态：active（否定性 FINDING）。适用：任何「T 日按题材/涨停排序挑龙头，T+1 开盘买」的短线策略。
- 证据：§156 预注册 7 版（kpl_list 逐日题材，2019-01~2026-10，realistic 引擎）8 段每笔均值全部为负，N3 −1.6%~−3.3%/笔；跟风对照 −2.32%/笔，龙头只在 4~5/8 段好于跟风。
- 原因：龙头次日 20% 开盘涨停买不进（之后一天 +8.5%），买得进的高开 +2.55% 后开盘到收盘 −0.36%——逆向选择。质量/持续性/阶段过滤只缩样本，不改结构。
- 永久规则：题材龙头类想法不要再在「T+1 开盘买」口径下换参数重测；要测必须换入场方式（盘中打板 / 竞价买入），并先补分钟或竞价数据、建排板成交模型。
- 复现：`backend/scripts/shortline_research/theme_leader_s156.py`，结果 `backend/output/research/s156/`。

## L-193 vectorbt 0.28.5 的主题模板不能配 plotly 7

- 状态：encoded
- 适用：backend 依赖解析、`import app.main`、回测相关测试收集
- 证据：GitHub Actions run [40461517996](https://github.com/Admin-AAA/ashare-shortline-system/actions/runs/40461517996) 与 main 上的 [40461820410](https://github.com/Admin-AAA/ashare-shortline-system/actions/runs/40461820410)。`import vectorbt` 走到 `_settings.register_template('light')`，用 `vectorbt/templates/light.json`（含 `data.scattermapbox` 与 `layout.mapbox`）构造 `go.layout.Template`。plotly 7.0 删除该 trace 后抛 `ValueError: Invalid property 'scattermapbox'`。同一份 JSON：plotly 7.1.0 失败，plotly 6.9.0 成功。
- 永久规则：在 vectorbt 主题去掉 mapbox 痕迹、或换用不在导入期注册这些模板的版本之前，锁定 `plotly==6.9.0`。不要为了跟最新把 plotly 升到 7.x。
- 吸收位置：`backend/requirements.txt`。

## L-194 CI 的 MySQL smoke 必须迁 ashare_test

- 状态：encoded
- 适用：`.github/workflows/verify.yml` 的 Python MySQL integration smoke tests
- 证据：同上 run。服务只 `CREATE DATABASE ashare_workbench`，alembic 也迁这个库；`backend/tests/conftest.py` 在连接前把库名改成 `ashare_test`，于是 `Unknown database 'ashare_test'`（1049）。认证已经成功，缺的是测试库本身。
- 永久规则：该 job 的 `MYSQL_DATABASE` 与 `ASHARE_DATABASE_URL` 都指向 `ashare_test`，alembic upgrade head 打在测试库上。不要把 smoke 指回 `ashare_workbench`。
- 吸收位置：`.github/workflows/verify.yml`。

## L-195 文本事件标签不得进入选股

- 状态：encoded
- 适用：新闻、公告、研报、业绩预告、调研、涨停原因等文本的 LLM 标签和分数
- 证据：`news_announcement` 只有标题和最多 500 字摘要；旧关键词几乎只判利空，且会把「解除ST风险警示」「减持计划完成」判成利空。`feature_builder` 的 `news_risk_count` 在实盘/回测路径上被写成 0，这些标签没有进入现有策略。
- 永久规则：`text_event` / `text_event_label` 只供展示和研究超额收益。不得写入 `feature_builder`、`research_runner`、推荐排序、回测成交或结算。LLM 默认关闭（`ASHARE_TEXT_EVENT_LLM_ENABLED`）。提示词不得包含股价或后续走势；只有日期的公告按盘后处理。
- 吸收位置：`docs/text-event-labels.md`，`backend/tests/test_text_event_labels.py`。

## L-196 中长线历史回放与实盘共用每日新推荐上限

- 状态：encoded
- 适用：中线/长线 `rebuild_replay_picks.replay_midlong`、策略画像条「回放已平仓」
- 证据：重建路径曾默认 `apply_daily_cap=False`，同一策略同一天可以落出几十只（如 2026-10-30 `mid-turn-days-vol` 43 只）；实盘 17:35 / 手动补跑才截到默认 5 只（同分顺延）。画像条把该策略全部已平仓混在一格，和「近12个月」的展示意图不一致。
- 永久规则：中线与长线的历史回放重建默认套 `settings.max_daily_picks_per_strategy`（同分顺延、`daily_cap` 审计），与实盘同一套；这只限制当天新推荐数，不是持仓上限。短线回测回放仍不套。回放落盘必须能覆盖已过 D+1 09:15 的 staging 文件，实盘批次过截止时间仍不覆盖。已落盘的旧 replay 文件不会因代码更新自动变少，要在生产机按 `docs/ops/daily-pick-cap-20261026.md` 重跑 `--execute`。画像条「回放已平仓」只统计信号日近 365 个自然日，由 `portrait_realized_12m` 返回；不要把它说成与研究 `quality.R12` 数字相同。
- 吸收位置：`docs/ops/daily-pick-cap-20261026.md`，`backend/scripts/rebuild_replay_picks.py`，`backend/app/services/horizon_analytics.py`。

## L-197 SUE∩质量轴是参数，不是新的 strategy_id

- 状态：encoded
- 适用：中线「SUE≥2.2 ∩ 业绩加速 ∩ 放量」再叠一条财务质量轴的研究与上线
- 证据：`midterm_backtest_metrics.json` 的 recent_12m 里名称含 sue 的中线策略 41 条，骨架相同、只换过滤字段。2026-08-14～2026-11-02 选股文件上家族两两 Jaccard 约 0.57，被点到的代码几乎都会被至少两条族内策略同时命中（主人侧 picks；本环境无该批文件）。日频因此只留 6 个分簇冠军。
- 永久规则：新的财务质量轴做成现有冠军的参数或过滤器，不得再 ADOPT 成新 `strategy_id`。日频名单以 `midterm_service.SUE_LADDER_CHAMPIONS` 为准；其余同骨架策略放在 `RETIRED_STRATEGIES`，不出新票、不进 /mid 现役列表，定义、回测指标和历史选股保留。这不是仓位管理，系统仍然只荐股。
- 吸收位置：`docs/strategy-research.md`「SUE∩质量家族日频收敛」，`backend/app/services/midterm_service.py`，`backend/docs/strategy_onboarding_replay.md`。

## L-198 同一事件源的持有期、弱反应或放量是参数，不是新的 strategy_id

- 状态：encoded
- 适用：中线日频。回购、业绩预告、股权激励、资产负债表比率，以及以后同一事件源只改持有期、弱反应带或放量门槛的研究
- 证据：2026-11-03 日推同时出现三张回购预案卡（全量持 20、弱反应持 5、弱反应持 20），持 5 的三只也出现在同日全量预案里。`midterm_backtest_metrics.json` 的 recent_12m 里，回购全量母集 +1.35、持 5 弱反应 +1.20，都弱于持 20 弱反应 +2.98；有形资产/负债、股东权益/负债、二者合取 n 同为 84、每笔都在 +2.0～+2.2。中线现役因此从 47 收到 30。SUE 六冠军不在这次名单里。
- 永久规则：同一事件源只改持有期、弱反应带或放量门槛，做成现有冠军的参数或过滤器，不得再 ADOPT 成新 `strategy_id`。日频名单以各簇冠军为准（`NON_SUE_NEAR_DUP_CHAMPIONS` 加上仍在 `STRATEGIES` 里的其余中线策略）；近重复和弱尾放在 `RETIRED_STRATEGIES`，不出新票、不进 /mid 现役列表，定义、回测指标和历史选股保留。这不是仓位管理，系统仍然只荐股。SUE∩质量轴继续另按 L-197。
- 吸收位置：`docs/strategy-research.md`「非 SUE 近重复日频收敛」，`backend/app/services/midterm_service.py`，`backend/docs/strategy_onboarding_replay.md`。

## L-199 市场级 RSI 恐慌买入：等权指数有反弹信号，但短线 T+1/流动性篮子无法变现

- 状态：active（否定性 FINDING）
- 适用：任何想用市场 RSI/超卖情绪做短线择时、或把「恐慌日买入」直接接到短线推荐管线的尝试
- 证据：§1013–§1017（2026-11-07，预注册 2026-11-06 23:58，规则未改）测试等权全市场 RSI(2/6/14) × 宽基/超跌/强势共 5 版。RSI6<20、RSI14<30 深超卖后等权指数 H5 平均 +1.79%~+2.58%（R12/N3）、胜率 60%~70%，W0/W00/W1 也同向为正；但 `amt20` 前 10 的可交易篮子 R12 每笔 −1.37%/−2.40%、N3 +0.87%/+1.44%，且 N3 跑输「每天买同样篮子」对照，5 版全部不过 §282。最好的是 RSI2<10 买近 20 日跌幅最大的 5 只：R12 +0.79%/笔 PF1.45，但 N3 −0.09%/笔 PF0.97、W1 −2.09%/笔、4 窗口仅 1 段为正、前 10 笔占 R12 利润 161.5%，彩票型。
- 永久规则：**不要把「指数 RSI 超卖」直接当成短线选股信号**。等权指数反弹主要是小盘/低流动性宽度效应，流动性前 10 的票在恐慌日反而继续被卖；T+1 开盘和 0.3% 成本会再吃掉一层。若还要做，只能新预注册「等权/小盘篮子」并单独解决小票冲击成本、2024-01 微盘踩踏、与现役小市值中线重复三个问题（§307 已证明小盘 5 日超跌反转本身为负，先验不强）。不得用「指数层面好看」放宽个股门槛，也不得把 RSI2 超跌股近 12 个月的正收益当成稳定 alpha。
- 复现：`backend/scripts/shortline_research/mrsi_s1013.py`、`run_s1013.sh`，结果 `backend/output/research/s1013/`；研究记录 `docs/strategy-research.md` §1013–§1017。

## L-200 配置为启用的「死源」不会自己消失：它会空耗在链首，并把并发补数拖成 120s deadline 成批放弃 → 数据腰斩；完整性判定必须看覆盖实体数而非「有没有行」

- 状态：active
- 适用：任何「provider 链 + 按日/按标的批量补数」的数据集（分钟线、两融、竞价、资金流、概念成分等）；以及数据健康/自愈的缺口判定逻辑。
- 证据：
  - 小石（`api.shizixi.com`）解析到 `28.0.0.137` 不可达，`/api/v3/manifest`、`/api/v3/history/catalog` 全部失败；本地 `data/xiaoshi_min1` 缓存最后写入 2026-09-18，`data/xiaoshi_min_all/sync.log` 每日 `fatal`。而 `xiaoshi_min1` 仍是 `bar.minute` 链首 provider（`data_source_config` 里 `xiaoshi/kline` 为 enabled=1）。
  - 实测关闭前单只 1min 取数 **10~16s**（链首 6s 失败 + 重试），8 线程并发补数时网关日志成批 `gateway call abandoned after 120.00s`；关闭后 **单只 0.9s、8 并发 0.9s**。
  - 结果面：2026-09~10 有 11 个交易日分钟线覆盖只有 3~201 只（目标池 300），而 `data_health_service._recent_trade_day_coverage` 对 `minute_kbar` 只做「该日有没有行」（`daily_kbar`/`capital_flow` 才有不完整判定），自愈因此永不重补。补数脚本 `sync_minute_kbars_latest.py` 同样只判「整天缺失」。
  - 修复与验证：`complete_rows` 接入两融补数（半量当换源信号）；`_incomplete_minute_kbar_dates`（<240 只即不完整）接入自愈计划；关闭 `xiaoshi/kline` 开关；`scripts/repair_thin_minute_days.py` 补齐 11 天共 795,079 行（仅 2026-09-23 缺 1 只），2026-09-01 起每个交易日覆盖 ≥240 只。见 `docs/reviews/datacenter-bypass-and-r12-incentive-verify-2026-11-15.md`。
  - 同批查出的兄弟缺陷：`margin_detail_fill` 曾硬编码只调东财、绕开 `data_source_config`/`routing_table`/熔断；两融退避纯读 provenance，上游补发也要白等 12h。
- 永久规则：
  - **(a) 数据完整性判定一律用「当日覆盖实体数（distinct code/股票数）与近期中位数的比」，禁止用「该日是否存在行」；新增任何数据集进自愈时，必须同时定义最小覆盖门槛（默认目标池 80%），否则该数据集等于不受保护。**
  - **(b) provider 的「已启用」不等于「可用」：批量补数前先看上游最近成功时间与本次调用延迟；链首源单次耗时超过其余源一个量级时，先关它的开关再谈容量，不要用加大并发/放宽 deadline 去「绕过」空耗。**
  - **(c) 补数脚本不得自带 provider 优先级，必须走数据中心的链序与启停；「只回了半个市场/半个池」要当换源信号，不能当成功。**
  - **(d) 退避类保护必须带一次「上游是否已恢复」的轻量探测，否则保护会变成掩盖；退避状态只认持久化的运行记录，不依赖可能被清掉的待补清单文件。**
- 自动护栏：`tests/test_datacenter_complete_rows.py`（链序/换源/半量合并/退避探测）、`tests/test_data_health_service.py::test_incomplete_minute_kbar_dates_*`、`tests/test_data_gap_remediation_service.py::test_minute_kbar_plan_includes_incomplete_days_not_just_missing_dates`、`tests/test_margin_detail_fill.py`；巡检项 `db:*` 的行数 cliff 判定。
- 吸收位置：`app/services/datasource/complete_rows.py`、`app/services/margin_detail_fill.py`、`app/services/data_health_service.py::_incomplete_minute_kbar_dates`、`app/services/data_gap_remediation_service.py::_build_remediation_plan`、`backend/scripts/repair_thin_minute_days.py`。
- 相关：L-096（canonical 证据口径）、L-166（capital_flow 只补前 N 只同类缺陷）、`docs/reviews/datasource-availability-map-2026-09-14.md`（xiaoshi 在 09-14 仍可用，说明这是后续失效）。

## L-201 右尾驱动的中线策略：止盈/止损只改路径、不改期望；「达到平均收益就走」和「紧移动止损」都在系统性砍利润

- 状态：active
- 适用：所有中线/中长线持仓期策略（固定持有 15~60 日、事件驱动、收益由极少数大赢家贡献）的任何离场规则改动；以及「用历史平均收益当止盈线」「加移动保护止损提升收益」这两类提案。
- 证据（`backend/output/research/exit_target/`、`backend/output/research/exit_stop/`，脚本 `exit_target_research.py` / `exit_stop_research.py` / `exit_target_engine_check.py`；同笔配对，唯一差别是离场时点，成本 0.3%，T+1，日内 low 触发、跳空按开盘、跌停封死顺延，峰值只用当日及以前收盘）：
  - 样本：75 个中线策略前缀 / 42,753 条逐笔 / 15,490 条唯一持仓路径，2019-01~2026-10；基准（固定持 20 交易日）全样本 +1.96%/笔、样本外（2024+）+3.31%、波动 15.85%、P10 −13.84%。
  - **达标离场（浮盈首次达自身历史均值当日尾盘卖）：75/75 个策略全部变差，0 个变好**，中位数 −1.08pp；样本外 75 个里仅 1 个为正且只有 +0.04pp；持有日中位数 20 日 → 8.7 日。用户直觉中的「稳定策略」同样变差（RPU20 −1.55pp、FTZ −1.70pp、IO −1.62pp、DINCVOL −1.49pp）。阈值 1%→20% 扫描，每笔均值从 +0.59% 单调升到 +1.51%，**任何 <15% 的固定止盈线都低于持满基准**。
  - **21 条止损规则（固定/保本/移动，含开发期选参）没有一条提高样本外每笔收益**：基准 3.31 → 保本10% 3.27（−0.04）→ 移动8%/8% 3.12 → 移动5%/5% 2.62 → 固定−8% 1.99 → 移动3%/3% 1.80，单调权衡：越紧波动/P10/持有期降得越多、每笔均值掉得越多。逐策略开发期选参后样本外仍为正仅 11/75，提升 >0.5pp 仅 1 个。
  - 严格口径（开发期正 + 样本外正 + 样本外三个分段全正）只剩 **5 个「策略×规则」/2 个策略**（NCSTDVOL、ROASUEGVOL）。随机期望：若三项条件近似独立、各 1/2，则 75×21×(1/2)³ ≈ **197 个**；即便按最保守的 5%~8% 折算也有 75~125 个。实际 5 个远低于该量级，应判为**系统性负效应**而非发现。
  - 机制：FA 基准去掉最高 5% 的交易，每笔从 +1.38% 掉到 −1.02%（去 10% → −2.32%，去 20% → −4.37%）；已触发样本锁定 +3.63%，同批若持到第 20 日 +5.26%（每笔少赚 1.63pp）；未触发的 719 笔平均 −11.76% 且完全没被处理 —— 规则只卖赢家、不救输家。且「策略平均收益」本身不稳定：EA 开发期 +0.36%/笔 vs 2024 后 +4.38%/笔（差 12 倍）。
  - 固定持有期扫描（同一路径池）：3 日 +0.13 / 5 日 +0.29 / 10 日 +0.81 / 15 日 +1.21 / **20 日 +1.70** / 25 日 +1.85 / 30 日 +2.26；但**每持仓日收益在 20 日见顶（0.085%/日）**，25/30 日降到 0.074/0.075。
  - **反例（唯一一个止损确实改善了结构的策略）**：`NCSTDVOL_h20` 加移动 5%/浮盈5%启动（§1056，2019-04~2026-08 / 338 笔）——去掉最赚 5% 后每笔从 **−0.45% 转为 +0.64%**（去 10%：−1.82 → −0.49），中位 −0.1%→+2.2%、胜率 49.7%→65.4%，触发止损的 192 笔实际 +8.17%＞同批持满 +6.69%。它确实把策略从「右尾驱动」变成「中位数驱动」，**但 +0.84pp 的改善里 94% 来自 338 笔中的 10 笔，其余 328 笔只有 +0.05pp，p=0.091，最大子样本 P21（104 笔）为 −1.18** —— 这正是规则 (e) 的来源：形式通过门槛 ≠ 可上线。
- 永久规则：
  - **(a) 离场规则的收益类提案必须先看右尾依赖度：报告「去掉最高 5%/10%/20% 后每笔均值」。若去尾后转负，则该策略的一切提前离场/紧止损都只能用「风险预算」论证，禁止用「提高收益/提高稳定性=更好」表述。**
  - **(b) 评价止损只能按两个独立维度分别判：期望收益（每笔均值/样本外）与风险（波动/回撤/P10/持有期）。「波动下降」不能抵扣「每笔均值下降」，两者不可加权成一个总分。**
  - **(c) 中线固定持有 20 日不是「平均持有 20 天」，是设计参数，且正好落在单位持仓时间收益峰值；缩短持有期方向的改动（止盈、达标离场、紧止损）默认预期为负，延长到 25~30 日换绝对收益才是有利方向。**
  - **(d) 任何「某策略×某参数变好」的结论，必须过「开发期选参 + 样本外 + 全分段同号 + 相邻参数同时成立」四关，并与随机期望数量对比；只满足单点的候选只能进候选池，不得上线。**
  - **(e) 判定「规则变好」不能只看平均差，必须同时报告 Δ 的集中度与稳健性：① 前 5/10/20 笔各占全部正 Δ 的比例；② 去掉最赚 10 笔后的每笔均值（仍 >0 才算改进）；③ 配对块 bootstrap 的 95% CI 与符号置换 p。若去掉后 ≈0，不论预注册门槛是否通过，该改进一律按噪音处理、不得上线。预注册门槛本身必须包含这三项。**
- 吸收位置：`backend/scripts/midterm/exit_target_research.py`、`backend/scripts/midterm/exit_stop_research.py`、`backend/scripts/midterm/exit_target_engine_check.py`、`backend/output/research/exit_target/conclusion.md`、`backend/output/research/exit_stop/conclusion.md`。
- 相关：L-096（canonical 证据口径）、L-109（弱势×低 ivol 否决）、`docs/lessons/VALIDATION.md`（教训可信度分级）。

## L-202 向量化模拟返回的是「逐笔数组」，不得再按路径索引二次索引；研究脚本必须自证两次运行结果一致

- 状态：active
- 适用：任何「records（逐笔/逐信号）→ paths（去重后的价格路径）→ 向量化模拟」的研究/回测脚本；以及所有会输出「策略×参数」对照表的研究产物。
- 证据：
  - `exit_stop_research.py` 首版写 `sims[name] = {k: s[k][hid] for k in ("ret","days","hit")}`。`s[k]` 已按 **records 顺序**算好（长度 = 笔数），`hid` 是 records → 唯一路径的映射（长度 = 笔数但取值是路径号、且大量重复），再索引一次等于**按路径号乱序取值**。症状：同一输入连跑三次，保本止损的开发期每笔均值分别是 2.28 / 2.77 / 2.08，样本外结论随之漂移。
  - 修复为 `sims[name] = s[k]` 后，连跑两次全部校验和一致；另写一套独立的**慢速逐路径 for 循环实现**做交叉验证，四类规则（固定止损/保本/移动/达标尾盘）的收益、持有日、触发标记逐笔零差异，确认向量化实现本身无误。
  - 同批缺陷：组合表把「逐笔笔数」当成「组合开仓数」打印（两者在 K=20 名额、每日最多新开 5 只下必然不同），会让人误判名额没生效。
- 永久规则：
  - **(a) `hid`/`path_id` 这类索引只能用于「取输入」，不能用于「回写输出」。向量化模拟的返回数组与输入 records 一一对应；任何 `result[hid]` 写法都必须先自问「这个数组已经是 per-record 还是 per-path」。**
  - **(b) 需要按路径聚合时用 `np.add.reduceat`/`group_by` 显式聚合，并在聚合前后 `assert` 长度与唯一值数量，禁止用花式索引静默实现。**
  - **(c) 研究脚本交付前必须做两项自检：① 同一命令连跑两次，关键汇总数字完全一致（数据无并行写入时）；② 至少一套规则用独立的朴素实现（逐笔 for 循环）对拍，收益/持有日/触发标记零差异。两项都没做过的研究结论不得写进 docs 或用于上线决策。**
  - **(d) 表格列名必须写清计数口径（逐笔 n / 唯一路径 n / 组合开仓 n），不同口径不得共用一列。**
- 吸收位置：`backend/scripts/midterm/exit_stop_research.py`（`sims[name] = s[k]`、组合表拆列）、`backend/scripts/midterm/exit_target_research.py`。
- 相关：L-201（同一批研究的结论条目）、L-096（证据口径）。

## L-203 组合收益必须用「槽位滚动」口径：把多日持有收益当「当日收益」复利，会把回撤放大 5 倍；「在手仓位过多」不是加护栏的理由，是模型选错了

- 状态：active（2026-11-27 修订：槽位滚动的实现换成交易日历固定槽位模型 `overlap_portfolio.build`。原 `return_quality.portfolio_metrics` 以信号日为时间轴、止于最后一个信号日、按当天覆盖的批数均分资金，数字偏乐观，已删除；规则 (a)(c)(e) 按新模型重写。下面 2026-11-15 证据里「正确模型」的数字出自旧实现，只作历史记录，不再引用。）
- 适用：任何把逐笔收益聚合成组合/账户曲线的计算——中线诊断页组合视图（`/api/horizons/mid/metrics` 的 `overlap_portfolios`）、`research_portfolio_diag.py`、以及未来任何「策略合并」「多策略汇总」的评估脚本。
- 证据（2026-11-15，`backend/output/research/solo_20261026` 生产同构真单回放，2025-10-01~2026-10-15，4 策略 731 笔；脚本 `scripts/research_portfolio_diag.py`）：
  - 错误模型（每日满仓再平衡：把每笔「5 日总收益」当作「当日收益」逐日复利）：陈小群累计 +4.13%、**MDD −42.56%**；四策略合并累计 +117.29%、**MDD −39.04%**；中线全池 4655 笔 **年化 +657%、MDD −92%**。
  - 正确模型（槽位滚动：资金等分 N 份 = 持有天数，每个信号日投 1 份买入当天入选票（批内等权），持 N 个交易日后该份自动到期卖出，组合日收益 = 当天所有未到期各批日均收益的等权均值）：陈小群累计 +2.1%、**MDD −8.0%**；四策略合并累计 +16.4%、**MDD −7.6%**；中线全池 **年化 +8.8%、MDD −8.5%、Calmar 1.03**。
  - 误差量级约 **5 倍**：错误模型的每笔 5 日收益被复利 5 次。在手 100 只不是 100 倍暴露——它只是 20 批 × 5 只，每只权重 1/100。
  - 我曾据此给指标加「在手 >20 就拒绝输出收益」的护栏，并把中线判成「风险接近腰斩」。**护栏掩盖了模型错误**，也让指标本身变成新的误判源。
  - 附带发现（用正确口径才看得见）：四策略合并 MDD −7.6% ≈ 最差单策略 −8.0%，**多策略没有带来任何回撤改善**；但合并后「前 10 笔占净利润」从单策略 34.6%~71.3% 降到 18.6%——**收益来源分散了、风险没分散**。这两个结论只在正确口径下才同时成立。（2026-11-27：交易日历口径下合并回撤 −9.02%、单策略 −1.89%～−10.62%，但合并平均投入 59.2%、单策略 16.1%～44.6%，投入不同的回撤不能直接横比，这条附带结论不再引用。）
- 修订证据（2026-11-27，同一批交易换模型重算；中线 `output/portfolio-fix-20261127/compare_mid.py`，短线 `scripts/research_portfolio_diag.py`）：
  - 旧实现有三处偏差：① 时间轴是信号日，没有信号的交易日不在曲线上；② 曲线止于最后一个信号日，最后一批（中线约 20 批）的持有期被截掉；③ 每天按当天覆盖的批数均分资金，空槽不算现金，孤立的一批按满仓算。
  - 中线（当时现役 25 策略中 24 个有已平仓，共 3182 笔，按旧字段的 0.3% 成本）：旧 +7.2%、回撤 −12.5%；交易日历固定 20 槽、走完全部持有期（2025-10-22～2026-11-26，268 个交易日）是 −0.28%、回撤 −18.38%。同模型只截到最后信号日 2026-10-28 是 +8.06%，差距主要在被截掉的 2026-10-29～11-26 持有期。按 0.07% 往返税费：A 每笔一份 +2.25%（同排期 EWALL.A 超额 +9.44pp）、回撤 −17.95%；B 每票一份 +0.27%（超额 +7.46pp）、回撤 −16.98%（L-227）。
  - 短线（同一份 `solo_20261026` 回放，4 策略 731 笔，5 槽；面板没有卖出日，新旧都按 T+1 入场、持满 5 个交易日排期）：合并 旧 +16.4% / −7.6% → 新 +14.84% / −9.02%（同日同票只买一份 +14.17% / −8.52%），平均投入 59.2%。单策略 旧→新：炒股养家 +14.5% / −3.3% → +10.73% / −5.59%；陈小群（2026-11-25 已退役）+2.1% / −8.0% → −0.20% / −10.62%；超跌资金反包 +10.8% / −2.0% → +11.67% / −1.89%；主线相对强度龙头 +7.5% / −1.6% → +4.58% / −3.10%。四个里三个收益更低、回撤更深，超跌资金反包略好。
  - 单策略平均投入 16.1%～44.6%（超跌资金反包 16.1%、炒股养家 18.8%、主线相对强度龙头 22.8%、陈小群 44.6%）：信号稀疏的策略大部分时间资金闲置。
- 永久规则：
  - **(a) 组合/账户类指标的唯一默认口径是交易日历固定槽位模型：资金等分 N 份（N = 最长设计持有期），每个信号日用 1 份买入当天入选的票，空槽和批内已卖出的部分是现金；每笔收益在（入场日，卖出日］按 `(1+ret)^(1/days)-1` 几何均摊成日收益，组合日收益 = Σ(批内占比 × 日收益) / N，按交易日复利，一直走到最后一笔卖出。禁止把「N 日总收益」直接放进日频复利序列，禁止按「当天覆盖的批数」均分资金，禁止让曲线止于最后一个信号日。唯一实现是 `app/services/overlap_portfolio.build`，研究脚本直接调用，不另写一套。（2026-11-27 修订；原文「逐日组合收益 = 覆盖当日各批日均的等权均值」就是被删掉的旧实现。）**
  - **(b) 指标算出明显不符常识的数字（年化 657%、回撤 −92%、在手 435 个仓位）时，先怀疑模型假设，不要先加护栏。护栏会把错误固化，且下游看到「有护栏」会误以为已经验证过。**
  - **(c) 资金利用率 = 固定槽位模型下的平均投入比例，只统计滚动期（第 N 个交易日起到最后一批入场日，去掉首尾建仓/清仓爬坡）。信号稀疏的策略投入低是真实情况，不要用覆盖计数峰值把它「修正」成 100%；比较不同策略的累计收益和回撤时同时报平均投入。（2026-11-27 修订：原文称「超跌策略利用率只有 14%」是错误结论、真实为 100%，这个判断本身错了。固定槽位模型重算超跌资金反包是 16.1%，100% 来自旧实现把孤立批次当满仓。）**
  - **(d) 平均在手票数与槽位数必须分开报：前者是容量诊断，后者是资金占用。任何组合收益计算只能吃槽位数，不能吃票数。**
  - **(e) 时间轴是交易日历，每个交易日一个点，没有持仓的日子也在曲线上；不能用信号日当时间点。按月拆分、回撤和任何年化都在这条时间轴上算。（2026-11-27 修订：原文按信号日 tick 数折算年化频率，是信号日时间轴的补丁，随旧实现一起作废。）**
- 吸收位置：`backend/app/services/overlap_portfolio.py::build`（唯一实现，中线 `horizon_analytics.metrics` 的 `overlap_portfolios`）、`backend/scripts/research_portfolio_diag.py::day_portfolio`（短线研究改为调用 `overlap_portfolio.build`，结果在 `backend/output/research/portfolio_diag_20261127/`，旧结果留在 `portfolio_diag_20261115/`）、`backend/tests/test_overlap_portfolio.py`（`test_steady_state_does_not_inflate_multi_day_returns`、`test_sparse_signals_keep_empty_slots_in_cash_and_run_to_last_exit` 等）、`backend/tests/test_horizon_analytics.py::test_stats_definitions`（`portfolio_*` 字段不得回到 stats）。2026-11-27 删除：`return_quality.portfolio_metrics` 和 `test_return_quality.py` 里 5 个旧口径测试。
- 相关：L-096（证据口径）、L-201（右尾依赖，同属「口径决定结论」）、L-191（存活判据）、L-227（同推重复的两种分法 A/B）。

## L-204 「抓涨停」在日线 T+1 开盘口径下终结性证伪：触板率高 ≠ 正期望，收益在封板当日与次日一字里，开盘买不到

- 状态：active（否定性 FINDING，方向关闭）。
- 适用：任何「涨停相关事件 → T 收盘出信号 → T+1 开盘买」的短线选股策略——首板/二板/连板接力、反包板接力、断板首阴反包、N天M板歇脚、弱转强、涨停次日低开/平开修复、炸板修复、题材龙头/回头/扩散，及其任意阈值变体。
- 证据（2026-11-16，§1057，预注册 commit 7dcb5b84 早于回测；生产 simulate + next_open_entry + TP5/SL4.5/trailing关/h5 + 0.3% 成本；8 段+EXT+N3）：
  - 最后四个未独立检验的角落全部否决：FBC 反包板接力 R12 −1.22/PF0.70、N3 −1.41/PF0.69/MDD−41.6（0/8 正）；DBF1 次日首阴反包 R12 −0.36/PF0.89、N3 −0.99/PF0.74（0/8）；DBF2 三日首阴反包 R12 −0.16/PF0.95、N3 −0.68/PF0.82（3/8，唯一正段 W0 +0.74 是 regime 依赖）；NMB N天M板歇脚 R12 −0.52/PF0.86、N3 −0.81/PF0.80/MDD−38.0（1/8）。四版本全彩票型（median −4.68 止损位堆积）。
  - **抓涨停命中率诊断**：FBC 持有期触板率 35.5%（R12）/41.3%（N3）、收盘封板率 23.7%/28.2%、最大浮盈中位 +8%——确实「抓到涨停」，但每笔期望仍 −1.2~−1.4%。TP5 在 +5% 截断盈利路径吃不到封板 +10%，亏损单以跳空止损失血：FBC R12 186 笔中 stop_loss_gap 60 笔（跳空低开直接击穿 4.5% 止损）+ stop_loss_hit 41，止盈仅 79。热股隔夜溢价回吐→次日跳空低开是亏损主因（§156「买得进的高开后走弱」的微观机制）。
  - 换生产默认出场（E2：TP6+trailing）不改负期望（N3 最好 DBF1 +0.58/PF1.18<1.3）——L-201 再次印证。
  - 合并既有墓地：基准三形态（首板/触板修复/涨停回调，生产出场四窗 FALSIFIED，L-138）、§156 题材龙头 7 版、§257 龙头回头/扩散、§274 炸板阳线、§313 低位首板、§318/§328 跌停翻红/开板、§325–327 追龙（含分钟试点 PF1.21<1.3）、§342 弱转强、§1006 平开收阳、生产退役回封/低位首板/二板（L-170）。**全部已识别角落均已独立检验并否决。**
- 永久规则：
  - **(a) 禁止再预注册任何「涨停相关事件 → T+1 开盘买」的日线选股策略（含上列全部形态的阈值/排序/持有期变体）。该方向在日线 T+1 开盘口径下关闭。**
  - **(b) 「抓涨停」的正期望只存在于封板当日盘中与次日一字/秒板：要拿到必须盘中打板/竞价入场 + 排板成交模型（分钟/竞价/L2）。当前分钟仅约 230 只 2026-03 起、竞价历史不可回填（§326/L-065），不足以过 §282 的 W0/W00。先建成盘中入场数据与执行基础设施、并扩展 §282 同构口径，才允许重开此方向。**
  - **(c) 触板率/封板率/最大浮盈是路径指标，不是期望指标；评估右尾策略必须看扣成本每笔均值与 PF，不得用「抓到涨停的频率」论证上线（L-201 的推论）。**
  - **(d) 恐慌日买强势股同样关闭：§1015 MRSI2_STRONG（0/4 窗）、§296 ADS 普跌日逆势强势（3/8、N3 PF0.71）已否；恐慌日唯一验证有效的载体是流动性篮子本身（rsi6-capitulation，§1051–1054）。**
- 吸收位置：docs/strategy-research.md §1057 预注册+结果；backend/scripts/shortline_research/{lu_event_panel,lu_strats_s1057,lu_exit_s1057,lu_eval_s1057}.py；backend/output/research/s1057/。
- 相关：L-069（涨停微观情绪择时证伪）、L-080（封板属性横截面翻号）、L-081/L-082（板块拥挤/板型）、L-138（三形态归档）、L-170（生产退役）、L-195（文本标签）、L-201（右尾路径≠期望）、L-065（须换新数据维度）。

## L-205 QVIX 期权隐含波动率尖峰是独立正期望恐慌信号（新数据维度），但独立版被 §282 慢熊 n=0 口径挡下、OR 扩展稀释每笔、QVIX-only 日熊市负期望

- 状态：active（肯定性 FINDING + 部署约束）。
- 适用：任何用 QVIX（期权隐含波动率）做恐慌择时/入场触发的短线策略；以及 §282 熊市窗口 n=0 的口径治理。
- 证据（2026-11-16，§1058，预注册 commit b64a5598 早于回测；生产 simulate + TP5/SL4.5/trailing关/h5 + 0.3%；载体=流动性前 10，与 rsi6-capitulation 同构；REF 逐位复现 §1054 R12 +1.60/PF1.65、N3 +1.79/PF2.00）：
  - QV_SPIKE = QVIX50 五日涨幅 >25%。独立 QV2_ONLY：R12 76 笔 +0.84/PF1.38、N3 251 笔 +1.41/PF1.51/MDD−9.1，超额 +0.51/+0.37，稳健型——**正期望**；但 W00（2023 慢熊）信号 0 天（慢熊不放波动率），按 saf_s987_eval n=0→−99 第 4 条机械否决。
  - QVC_OR = (RSI6<20 & lu_ld≤0.34) OR QV_SPIKE：**过 §282 全部 5 条（8/8 段正、4/4 窗正）**，N3 322 笔 +1.54/PF1.61/MDD−8.8；但 N3 每笔 1.54 < REF 1.79，按预注册采纳规则②（须严格优于 REF）不采纳。
  - 增量归因：OR ⊃ REF（N3 重叠 100%）+ 196 笔 QVIX-only 日，每笔 +1.37/PF1.45/胜率 53.6%。OR 名义总利润 ≈496% vs REF ≈225%（2.2 倍），但每笔稀释。
  - **regime 依赖**：W0 熊市 QVIX-only 日每笔 ≈−3.63（N3 牛市 +1.37）——无 lu_ld 价格恐慌过滤的 QVIX 尖峰在熊市负期望（L-058/L-080 同族）。lu_ld≤0.34 不可省。
- 永久规则：
  - **(a) QVIX50 五日尖峰 >25% 是验证过的独立正期望恐慌触发器（N3 +1.37/PF1.45），可作为 rsi6 价格恐慌门的补充；但必须保留 lu_ld≤0.34 价格过滤兜底熊市，不得单独用 QVIX 在熊市开仓。**
  - **(b) 独立 QVIX 策略在现行 §282（W00 n=0→−99）下结构性不可采纳；若要让「慢熊空仓的正期望信号」可上线，须先由用户批准修订 §282 的 n=0 口径（如视为该窗无损失），不得擅自放宽。**
  - **(c) OR 扩展提高总利润（2.2×）但稀释每笔（1.79→1.54）：采纳口径以每笔（§282）还是总利润为准是治理决策，须用户明确；本轮以每笔为准判不采纳。**
  - **(d) QVIX 实盘接入前必须对账发布时延（17:35 推荐运行时当日 QVIX50 是否已入库）；研究假设 T 收盘可得。**
  - **(e) 已部署（2026-11-16，用户批准总收益优先）：rsi6-capitulation 触发器扩展为 PRICE_CAP OR QV_SPIKE（观察身份，commit fe65bc99）。replay 确认字段逐位同构、QVIX-only 分支生效；但生产 strong_climax_top_n 闸门（L-070）在涨停潮日（QVIX-only 日多属此类，lu_ld 高）把出票从 10 衰减到 2——回测 simulate 不含推荐管线风控，「总利润 2.2×」是回测口径，实盘增量被 climax 闸打折。豁免 strong_climax_top_n 以充分实现增量属风险决策（承担涨停潮见顶风险），须用户批准，不擅自关。**用户 2026-11-16 决定保留闸门（保守），不豁免；实盘增量以衰减后口径观察。**
- 吸收位置：docs/strategy-research.md §1058 预注册+结果+生产接入；backend/scripts/shortline_research/{qvix_audit_s1058,qvix_strats_s1058,qvix_eval_s1058}.py；backend/output/research/s1058/；生产 app/services/market_trend.py（mkt_qvix50_chg5）、app/skills_impl/rsi6_capitulation.py（OR 触发器）。
- 相关：L-065（新数据维度）、L-058/L-080（regime 翻号）、L-201（右尾路径）、L-204（抓涨停关闭）、§1051–1054（rsi6-capitulation）。

## L-206 Prefect 高频轮询与业务日更共用 default 队列会饿死盘后同步：数据健康「天天挂」的真因是队列堵塞，不是上游挂了

- 状态：active（永久架构约束 + 已落地修复）。
- 适用：`app/orchestration/deployments.py` 注册的所有 deployment；任何「每 5 分钟 periodic flow」与「每日/盘后关键任务」共池的调度；数据健康 blocked / 推荐闸门异常时的排查顺序。
- 证据（2026-11-16、11-17 连续两日）：
  - 11-17 22:27 用户报「数据健康又挂了」：`/api/admin/data-health` 返回 200 但 `score=62`、`recommendation_readiness.status=blocked`、`can_run_local_recommendation=false`，11 张表 `max_date` 全部停在 11-16，5 条 medium issue 都是「缺 2026-11-17」。后端进程、Prefect server（4200 health=200）、work pool、deployment（未暂停、cron 正确）全都正常。
  - Prefect API 实证：17:35 的 flow run `expected_start_time=2026-11-17T09:35:00Z` 仍是 **SCHEDULED / start=null**；同池 **9 个业务日更 run 全部 SCHEDULED**（17:35 同步、18:40 健康快照、21:00 补数…），前面堵着 **66～123 条**每 5 分钟盘中轮询的迟到 run。default work queue `concurrency_limit=2`，而 `batch_execution_confirmation` 类 flow 单次 `elapsed=3647s / 5355s`（thsdk 游客账户重连 5 次），两槽被长期占满 → 高频 run 无限积压 → 按 expected_start_time 排队的关键任务永远轮不到。
  - 11-16 同一原因但程度较轻：`scheduled_task_runs` 显示 17:35 同步直到 CST 22:35（迟到 5h）、18:40 快照 22:39（迟到 4h）、21:00 补数 23:07（迟到 2h）才跑；11-13 甚至迟到 18h 后 FAILED。11-16 22:34 日志 `self_heal ... 仍有 1 个交易日库表缺口`。
  - `daily_run_watchdog.py` 18:30 已正确发出 `[ALERT:DAILY_RUN_MISSING] ... 调度可能静默中断`（11-17 19:11），但**只告警不修复**，当天数据一整天不入库直到人工介入。
  - 修复后实证：15 个业务 deployment 改挂 `recommendation` 队列（priority=2、无队列级限额）→ 手动触发的补跑 run 立即 `RUNNING / queue=recommendation`；主要库表补齐到 11-17，`status` 从 `blocked` 变 `degraded`、`can_run=true`、`blockers=[]`。
- 永久规则：
  - **(a) 每 5 分钟的 periodic flow（intraday_lock_poll / stale_run_recovery / execution_confirmation_poll）必须留在 default 低优先队列；所有业务 ScheduledTask 与手动补数必须走独立 priority 队列。不得为了「统一」把它们合回一个队列。** 池上限 6 仍生效；父/子推荐 flow 同队列且无队列限额，避免 2026-10-15 的「父等子、子被饿死」死锁。
  - **(b) 排查「数据健康挂 / 当天数据没入库」时先看 Prefect flow run 状态与 work queue 积压，不要先怀疑上游或后端进程**：接口 200、server health 200、deployment 未暂停、cron 正确，都可能在 SCHEDULED 排队。关键证据是 `expected_start_time` 已过但仍 `SCHEDULED` 的 run 数量与 queue 的 `concurrency_limit`。
  - **(c) 漏跑告警必须配自动补跑，不能只 emit_alert**：watchdog 过宽限期且当日无 completed/running 时，经后端 API 触发一次盘后流水线（补跑按交易日/策略幂等），并用 `data/runtime/daily_run_watchdog_autoretry.json` 日期 marker 保证同日最多一次。
  - **(d) 队列隔离后，已创建的旧 SCHEDULED run 不会自动迁移队列**（`work_queue_name` 在 run 创建时固化）；修完部署注册后必须取消积压的迟到 run 并重新触发，否则修复当天仍不生效。取消 RUNNING 的重复 run 要同步清理 `scheduled_task_runs` 里的僵尸 `running` 记录。
- 吸收位置：`backend/app/orchestration/deployments.py`（`schedule_all_enabled_tasks` 业务任务 `work_queue_name=RECOMMENDATION_WORK_QUEUE` + 根因注释）、`backend/scripts/daily_run_watchdog.py`（自动补跑 + 幂等 marker）、`backend/tests/test_prefect_orchestration.py::test_business_tasks_are_isolated_from_high_frequency_polls`、`backend/tests/test_daily_run_watchdog.py`；背景见 `scripts/launchd/README.md`。
- 相关：2026-10-15 父子 flow 死锁（deployments.py 注释）、`docs/reviews/datacenter-bypass-and-r12-incentive-verify-2026-11-15.md`（数据中心绕过/半量当成功，同类「症状在别处」误判）。

## L-207 监控项的「口径错误」会自我固化：非交易日脏行、季频数据套日频阈值、上游成功 0 行记成失败、周期型产物套短阈值、探测矩阵全叉乘算异常，都会让同一黄项永久挂着

- 状态：active（永久口径约束 + 已落地修复）。
- 适用：`app/services/data_freshness.py`、`app/services/data_quality_monitor.py` 的全部按日/按事件/按快照/按年龄检查项；`app/services/auxiliary/composition.py` 的事件快照分区；`scripts/probe_datasource_capabilities.py` 的探测口径；任何「黄项连续多天不消」的排查。
- 证据（2026-11-18 逐个打穿）：
  - **非交易日脏行**：`index_daily` 在周日 `2026-11-01` 有 2 行（QVIX50/QVIX300，上游写错日期；该日 `trade_calendar.is_open=0`）。新鲜度按「表里出现的全部日期」统计行数，2 vs 中位 8 判成「断崖」，告警从 11-16 起每晚重发、永不收敛。修复后 11-18 10:36 巡检自动打出 `[ALERT_RESOLVED:data_freshness] index_daily 已恢复`。
  - **季频数据套日频阈值**：`hk_holdings` 只有季末（3-31/6-30/9-30/12-31）四种日期（2025 年以来实测），而巡检阈值是「黄 >45 天」。`2026-09-30` 到 11-18 是 48 天，于是每个季度中段必然报黄——文件本身 11-18 09:35 刚重导过，数据没问题，是阈值错。
  - **上游成功但 0 行被记成失败**：`share_float` 从 11-10 起连续 8 次 `successful_empty`（0 行），但 `check_snapshot_datasets` 把 `status<>'complete'` 一律算失败、`failure_code` 又是不限时间的 `MAX`，于是告警写成「近 3 天失败 5 次，失败码 event_provider_request_failed」——把「上游还没发布」误报成「接口报错」，误导排查方向。
  - **事件快照请求口径与接口能力不匹配**：`_share_float_market_partition` 原来发 `start_date=今日, end_date=今日+30`。实测 teajoin 只按 `start_date` 起点返回**已发布**公告、`end_date` 被忽略 → 未来窗口恒 0 行；改成回看 30 天又因一次返回 61789 行（7 页）超过该接口 6000 行可发布上限，`require_publishable` 判「无法排除截断」，快照落库但**指针不发布**，视图静默为空（`record_count=0 / pointer_not_published`）。最终按「解禁日逐日」分区（每日实测 0~126 行）才既发布又有数据：31 个分区全部 published、`record_count=130`、`errors=()`。
  - 顺带发现：夜间全域补数用 `instruments=()` 调 `run_auxiliary_application`，而 `_share_float_view` 用 `code not in request.requested_codes` 过滤 → 空集把全市场行全丢掉，`share_floats` 从 11-09 起没再写过。
  - 早间巡检实测 92 分钟（09:00:33→10:32:52），单跑只要 60 秒：09:00 机器唤醒后 5 个重任务同时抢库。无分项计时时只能看到「整块慢」。
  - **周期型产物套了更短的阈值**：能力矩阵由 launchd **每周六 10:00** 探一次（`deploy/launchd/com.wangao.ashare-datasource-probe.plist`，注释写明「周末不占交易时段配额」），而 `check_capability_matrix` 写死「超过 3 天未更新」就黄——一周一测配三天就黄，等于**每周有 4 天必然挂着**。实测 11-14 探测 → 11-18 age=4.0 天，黄项自 11-16 08:51 起常驻。与 hk_holdings 那条是同一个错（周期 7 天/季，阈值 3 天/45 天）。
  - **全叉乘的「已知不支持」被当成异常**：矩阵是 provider × api 全叉乘，而 `bad` 原口径把 `classify()` 的 `unsupported` 和 `unverified` 全算异常。实测 114 项里 14 项「异常」中：5 项 unsupported 全部已在 `routing_table.json` 的 `unsupported` 列表里声明（quantdata 没买 stk_mins/rt_k/anns_d、promax 没买 stk_factor/fina_indicator_vip），9 项 unverified 是探测参数不被上游接受（teajoin 要 `YYYY-MM-DD HH:MM:SS`、promax margin/ths_index 要 trade_date 等）——**真异常 0 项**。即使把探测重跑成最新的，这 14 项也不会消失，黄项同样永不收敛。
  - **探测了路由根本不用的组合**：teajoin 注册时带 `included_apis=TEAJOIN_APIS` 过滤（`rt_k/rt_min/anns_d` 不在名单，见 `teajoin_capability.NOT_ROUTED`），探它必然回「不支持的接口（未收录）」，稳定产出 3 条永不消失的 unverified 条目。
- 永久规则：
  - **(a) 按日行数/断崖/整列判定只能统计「参考交易日集合」**（交易日历或 `daily_kbars` 的 `DISTINCT trade_date`），非交易日行既不进中位数也不判级；滞后判定的 `MAX(日期)` 必须 cap 在参考交易日，否则一个未来脏日期会把真实滞后掩盖成 `lag=0`。
  - **(b) 阈值必须匹配数据发布频率**：季频（hk_holdings、pledge_stats 等）不得用 45 天这种日频口径；改了阈值必须在注释里写出「数据实际只有哪几种日期」的实测证据，不能只写「调宽阈值」。
  - **(c) 事件快照巡检必须区分 `failure` 与 `successful_empty`，失败码必须带时间窗**（如近 3 天），否则文案会把几天前另一次故障的码当成今天的根因。
  - **(d) 上游「成功但 0 行」先查请求参数是否被上游支持、再查数据是否真没有**：分区要选「一天一请求」这种天然小于接口单次上限的口径；一次窗口超过可发布上限会导致快照落库但指针不发布，视图静默为空，比报错更难发现。
  - **(e) 空 `instruments` 语义必须是「全市场」而不是「一只都不要」**：市场级视图过滤前先判断 `wanted` 是否为空。
  - **(f) 巡检必须有自己的分项计时**：单项 ≥5s 记 warning，结束时打印最慢 5 项；否则「巡检跑了 90 分钟」无法定位是被数据库争用还是某一项卡住。
  - **(g) 派生/探测类产物的 freshness 阈值 = 生产周期 + 1 个宽限单位**，且阈值常量必须紧挨着「谁在什么周期生产它」的注释：能力矩阵（周频）→ 8 天，季频数据 → 135 天日频上限。写死一个「看起来合理」的小数字（3 天）会让巡检在大部分时间里对正常产物报警。
  - **(h) 多维探测矩阵的「异常」只能定义成真漂移**：`unsupported` 且已被路由表声明 = 已知事实（一致即正常），`unverified` = 没取到结论（不等于不可用），只有「路由表 `order` 里排了它、实测却硬拒绝」才是异常。同时探测本身不得覆盖 provider 注册名单之外的组合（`included_apis`）。
- 吸收位置：`backend/app/services/data_freshness.py`（`check_daily_table` 非交易日过滤 + `MAX` cap、`check_snapshot_datasets` 分开统计与时间窗失败码、`hk_holdings` 135 天）、`backend/app/services/data_quality_monitor.py`（`hk_holdings` 事件阈值 135/165、`_safe` 分项计时 + `run_checks` 汇总、`CAPABILITY_MATRIX_MAX_AGE_DAYS=8`、`check_capability_matrix` 只报 order 内 unsupported 的真漂移 + `routing` 可注入）、`backend/app/services/auxiliary/composition.py`（`_share_float_market_partition` 按 `float_date` 逐日、`_share_float_view` 空 codes 视为全市场）、`backend/scripts/probe_datasource_capabilities.py`（按 `included_apis` 跳过未注册组合）、`backend/tests/test_daily_basic_ingest.py::test_freshness_ignores_non_trade_day_rows`、`backend/tests/test_event_snapshot_composition.py::test_share_float_window_looks_back_and_market_wide_view_is_not_empty`、`backend/tests/test_data_quality_monitor.py::test_dir_and_age_file_and_capability_matrix`（4 天绿 / 8 天黄 / 漂移黄 / 已知不支持绿 / unverified 绿）。
- 相关：L-206（同一天的另一层根因：队列堵塞）、L-096（evidence_class 口径混用同属「统计口径错导致结论错」）。

## L-208 调度时点必须晚于「上游数据到齐时刻」，巡检必须晚于「修复动作」：否则每天都报同一批红黄项，且都是误报

- 状态：active（已落地修复 2026-11-24）。
- 适用：`scheduler_pure.py` 里所有 cron 常量；任何「某个健康项连续多天在同一时点报同一原因」的排查。
- 证据（2026-11-23 全系统体检，近 30 天 / 21 个交易日）：
  - `formal:daily_output` **19/21 个交易日报红**（90%）。原因不是偶发：`index_daily` 实测每日 **21:02~22:48** 才入库、`limit_up_board` **18:24~次日 00:40**，而 `post_sync_formal_recommendation` 的 cron 是 17:35，其就绪闸门强制要求这两张表覆盖当日 → 17:35 时 100% 没有当天数据，必然 failed，19:08 有界重试耗尽后放弃。
  - `data_freshness_check_daily` 18:00 跑，同样在数据到齐前 → 每天固定报「10 张表滞后 1 个交易日」，且把自身写成 `partial_failed` → 一条时序错误变成两条常态黄项（16 天 37 次）。
  - `data_quality_check_evening` 21:40 跑在 22:43 自愈补跑**之前** → 每天如实记一次红项，次日早上看板挂着昨天的红。
  - `data_health_snapshot_daily` 18:40 取样 → original 恒为失败项，只能靠次日 08:55 recheck 修正（与 2026-11-22 审计 P0② 同源）。
  - 结果：每日黄项 26~93 条，`kpl` 单项 21 天报 54 次。**健康面板长期红，但日志层面当日真实 `[ERROR]` 只有 8 条**。
- 永久规则：
  - **(a) 任何「读某表当日数据」的任务，其 cron 必须晚于该表的实测入库时间**（看 `created_at` 分布，不看文档承诺的发布时间）。设计前先查 `SELECT trade_date, MAX(created_at) FROM <表> GROUP BY trade_date ORDER BY 1 DESC LIMIT 20`。
  - **(b) 验收类巡检必须排在被验收的修复动作之后**：晚补 21:00 → 出票补跑 → 巡检 → 快照，顺序不能颠倒。把「检查」排在「修复」前面，等于每天记录一次假故障。
  - **(c) 同一批检查项不要被多个作业各跑一遍**：`data_quality_check_morning` / `recheck` / `snapshot` / `evening` 跑同一份 report 时，只有最后一个时点应参与「当日结论」。
  - **(d) 挪 cron 时，凡是「按时刻决定判不判当天」的常量一起挪：出票截止 `daily_output_check.OUTPUT_DEADLINE`、健康快照原始记录时点 `data_health_snapshot.ORIGINAL_TIME`、开机自愈是否把当天算漏票、watchdog 时点、脚本与滚动重算的禁跑窗口。截止 = 最后一条自动出票路径（含 watchdog 补跑）跑完之后、第一次判当天的验收之前；`backend/tests/test_output_deadline_2130.py::test_output_deadline_follows_schedule` 把这条顺序钉成用例，改定时不改截止会直接失败。**
- 修订证据（2026-11-27）：11-24 夜里出票挪到 21:30（4d6fca59，11-25 00:14 提交）时，`OUTPUT_DEADLINE` 还是 18:35（17:35 + 1 小时），快照原始窗口还是 18:40–19:40，watchdog 还在 18:30（11-26 才改到 22:15）。于是 18:35–21:30 之间巡检、快照、自愈都把还没开跑的当天判成漏票：11-26 自愈 18:36、20:42 两轮把当天归档成漏票；11-25 自愈 20:52 抢在 21:00 补数和 21:30 出票之前自己补出了当天的票（批次 20:53 建）；快照 cron 11-24 上午已改到 22:55（1a804077），原始窗口没跟着改，11-25、11-26 的 22:55 定时快照全部落进复核，原始记录一条没写（11-27 已把这两条提升为原始记录并带 `promoted_note`，改前文件备份在 `output/deadline_fix_20261127/`）；11-25、11-26 的 18:30 watchdog 都按「17:35 cron 未启动」告警 DAILY_RUN_MISSING 并自动补跑一次（11-25 被闸门拦下，11-26 报 `'TushareStateProvider' object has no attribute 'daily_basic'`）。截止改为 22:50（流水线单次 982～1300 秒，22:15 补跑约 22:37 结束），快照原始时点改为 22:55，自愈在截止前不判当天；旧的 16:35–18:35「日更窗口」禁跑守卫改为 21:00–23:35（滚动重算为 21:00–22:30，避开自己 22:30 的定时）。
- 吸收位置：`backend/app/services/scheduler_pure.py`（`POSTCLOSE_LATE_DATA_REPAIR_CRON` 保持 21:00；`DATA_FRESHNESS_CRON=50 21`、`DATA_QUALITY_CHECKS` 晚间 `50 22`、`DATA_HEALTH_SNAPSHOT_CRON=55 22`、`KPL_LIST_CRON=30 23`）；(d) 落在 `backend/app/services/daily_output_check.py`（`OUTPUT_DEADLINE`、`output_due`）、`backend/app/services/data_health_snapshot.py`（`ORIGINAL_TIME`）、`backend/app/services/startup_self_heal.py`（截止前跳过当天）、`backend/app/services/rolling_r12.py`（`BLACKOUTS`）与 `backend/tests/test_output_deadline_2130.py`。
- 相关：L-206（队列堵塞是另一层「盘后同步跑不动」的根因）、L-207（口径错误让黄项永久挂着）、L-209（同一时序问题在事务层面的表现）。

## L-209 同一任务内「刚补完数就要复查」必须换新连接：REPEATABLE-READ 的事务快照会读不到自己刚 commit 的行，force_refresh 跳不过它

- 状态：active（已落地修复 2026-11-24）。
- 适用：任何「先修数据、再立即判定能否继续」的流水线；`_diagnose_postclose_readiness`、`_wait_for_recommendation_run` 及同类的长事务内复查。
- 证据（2026-11-23 实测，`postclose_late_data_repair` 单次任务内）：
  - 步骤顺序 `quotes → daily_kbar → auxiliary(151s) → health_remediation(3.6s) → late_repick`。
  - `health_remediation` 在 **21:02:54** 把 `index_daily` 11-23 写入并 commit；两分钟后（21:04）`late_repick` 调 `_diagnose_postclose_readiness(db, td)`（已带 `force_refresh=True`）仍报「指数日线未覆盖 11-23（最新 11-20）」→ `skipped / gate_blocked`。
  - 原因：MySQL 默认 REPEATABLE-READ + `SessionLocal` 连接池复用，该会话的一致性快照钉在 21:00 任务开始时；`force_refresh` 只跳过进程内缓存，**跳不过事务快照**。
  - 后果：晚补把数据补齐了却不出票，拖到 22:43 自愈 daemon（新进程新连接）才补跑，出票晚 5 小时；同时每天制造一条 `formal:daily_output` 红项。
  - 同一个坑此前已在 `_wait_for_recommendation_run` 的注释里被记录并修过（改用 `engine.connect()`），但这条路径没跟着改。
- 永久规则：
  - **(a) 判断依据是「本任务自己刚写入的数据」时，必须 `db.commit()` 后在新物理连接上重读**，不能复用任务的长事务会话。
  - **(b) `force_refresh=True` 只解决缓存，不解决隔离级别**；看到「刚写的数据读不到」先想一致性快照，不要加缓存绕过。
  - **(c) 修一处的连接快照问题后，全仓 grep 同类调用点**（`diagnose_all(`、`SessionLocal` 复用、`_diagnose_*`），这次的漏网就是这么来的。
- 吸收位置：`backend/app/services/scheduler_service.py::_diagnose_postclose_readiness`（新增 `fresh_session` 参数：`db.commit()` + `engine.connect()` + 独立 Session）、`_late_repair_repick` 改为传 `fresh_session=True`；契约测试 `backend/tests/test_late_repick_after_repair.py` 的 readiness 桩接受该关键字参数。
- 相关：L-208（同一现象的时间轴版本）、L-206。

## L-210 健康分只能计「实盘链路」；研究/回测产物没有日更调度，算进去等于给健康分设了一个永远够不到的上限

- 状态：active（已落地修复 2026-11-24）。
- 适用：`data_quality_monitor` 的计分口径、所有「黄项长期挂在同一批 file:* 上」的排查。
- 证据（2026-11-23 体检）：
  - 74 个检查项里 **19 项是 `data/midterm|cache|research_cache` 下的 parquet 中间产物**（`basic_<年>`、`daily_basic`、`stk_limits`、`index_daily.parquet`、`cache/daily_kbar`、`kpl_list`、`limit_list_d`、`xiaoshi_min_all`、`events/*`），由手动脚本或研究任务产出、**没有日更调度**，长期滞后是设计常态。
  - 30 天里黄项一半以上来自它们（`kpl` 21 天 54 次、`limit_list_d` 17 天 45 次、`basic` 16 天 40 次…），健康分被结构性压掉 5~10 分，**没有真故障的日子也拿不到 90+**。
  - 反向的例子：`file:runtime/pool_bar_source_stats.json` 是 `/api/data-sources/pool` 的**按需缓存**，只在有人打开该页面且 bar 日期变化时重算；用「5 天没更新就黄」检查它，等价于「没人访问该页面 = 数据故障」（9 天 22 次黄，无一对应真实问题）。
- 永久规则：
  - **(a) 健康分按 scope 分层**：`trading`（库表、实盘读取的 parquet、出票与调度）参与扣分；`research`（回测/研究中间产物）**仍然巡检、仍然展示，但不扣分**。
  - **(b) 一个文件要不要算进健康分，取决于「有没有任务在日更它」，而不是「它重不重要」**：没有维护者却按日频判滞后，只会稳定产出噪音。
  - **(c) 按需缓存（页面/接口被动生成的文件）不得当成日更数据集检查**，要么接主动刷新任务，要么从巡检里移除。
  - **(d) 新增检查项时必须同时声明 scope 与「谁在什么周期生产它」**，否则下一个体检还会发现一堆「长期黄但没人管」的项。
- 吸收位置：`backend/app/services/data_quality_monitor.py`（`RESEARCH_ONLY_FILE_KEYS` + `item_scope()` + `_item` 自动打 `scope`；`quality_score_penalty` 只统计 `scope="trading"` 并在 note 里单列「另有 N 项研究产物滞后（只展示不扣分）」；`AGE_FILES` 移除 `pool_bar_source_stats.json`）、`backend/tests/test_data_quality_monitor.py::test_freshness_task_quality_red_does_not_fail_the_job`（同时覆盖 P1-3：巡检发现红黄不再把作业标成 partial_failed）。
- 相关：L-207（口径错误固化为黄项）、L-208（时序导致的误报）。

## L-211 期末/公告日类数据集的 freshness 必须卡「请求日上界」，行数下限只能算最新分区：否则历史补数永远取不到数，部分写入永远补不回来

- 状态：active（已落地修复 2026-11-25）。
- 适用：`auxiliary/state_adapters.py::SQLAlchemyStateRepository.inspect`，以及所有 `freshness_field` 不是 `trade_date` 的数据集（`pledge_stat` 的 `end_date`、`holder_number` 的 `end_date`、`fina_indicator` 的 `ann_date`、`broker_recommend` 的 `month`）。
- 证据（2026-11-24 全系统体检）：
  - `pledge_stats` 的 freshness 列是 `end_date`。旧实现取整表 `MAX(end_date)` 判新鲜：库里已有 2026-11-20 时，请求 2026-10-30 也判「新鲜」，历史补数直接跳过、永远取不到数。
  - 行数下限按整表累计行数算：`pledge_stats` 的 2026-05-22 只写进 116 行、2026-06-18 只有 268 行（上游这两天各 2245/2235 行）。累计行数永远超过任何下限 → 「那天有行」就判新鲜，残缺分区永远发现不了。修复后按最新分区统计，行数下限 1800（上游单期的八成），2026 年 41 个周五全部补齐（428 个分区最小 2208 行）。
  - 存储格式不一致：`String(10)` 存 ISO 日、`String(8)` 存 `YYYYMMDD`、`String(6)` 存 `YYYYMM`。右值统一按 ISO 渲染时，紧凑日期列的字符串比较跨格式恒不成立。
- 永久规则：
  - **(a) 期末/公告日类 freshness 列必须写成 `column <= 请求日`，禁止用整表 `MAX(column)` 或等值匹配判新鲜。**
  - **(b) 行数下限只统计最新分区（`freshness = observed`）；累计行数不能作为「这次写全了」的证据。**
  - **(c) 行数下限按上游单期实际行数的八成设，不能只判「有行」。**
  - **(d) freshness 的 SQL 右值必须按列的存储长度渲染（6/8/10），不能假定 ISO 格式。**
- 吸收位置：`backend/app/services/auxiliary/state_adapters.py::_freshness_upper_bound`、`backend/app/services/auxiliary/production.py`（`pledge_stat` 的 `minimum_record_count=1800`）、`backend/tests/test_auxiliary_periodic_freshness.py`、`backend/scripts/repair_pledge_partition.py`。
- 相关：L-207（口径错误固化为永久黄项）。

## L-212 动态软降线只能遍历「去重 + 横截面否决之后」的池：兜底放行只降分数线，不撤销否决

- 状态：active（已落地修复 2026-11-25）。
- 适用：`engine/aggregator_pure.py` 里任何「零推荐兜底」「降低分数线补票」逻辑。
- 证据：软降线遍历的是 `ordered`（去重与十余道横截面否决之前的池）。后果有两层：被 `high_turnover_veto` 等规则明确否决的卡被重新放行；同一只票的多张重复卡各自输出一次。修复为只遍历 `deduped`（去重 + 否决之后的池）。
- 永久规则：
  - **(a) 兜底放行只能降分数线，不能撤销任何否决。**
  - **(b) 兜底遍历的池必须与被兜底的池同源（去重与否决之后），不能用上游宽池。**
  - **(c) 新增兜底逻辑时必须验证「同一 code 不会输出两次」。**
- 吸收位置：`backend/app/engine/aggregator_pure.py`、`backend/tests/test_soft_floor_respects_policy_vetoes.py`（用 v11 生产政策 + 弱势快照构造被否决卡）。

## L-213 上游停披露或未披露的数值必须写 NULL 并从因子层移除：填 0 会把「没有数据」变成「数据是 0」

- 状态：active（已落地修复 2026-11-25）。
- 适用：`limit_list_d`（U/D/Z 三种类型各给不同字段）、`hsgt_top10`（2024-08-16 后个股买卖金额停止披露）、任何 `_optional_yi` 风格的映射。
- 证据：
  - `limit_up_board` 把缺失的 `limit_amount`/`fd_amount` 填 0，库里 66995 + 17398 行假 0（U 类型只有 `fd_amount`、D 类型只有 `limit_amount`、Z 类型两者皆无）。
  - `hsgt_top10` 的 `net_amount`/`buy` 在 2025/2026 共 8860 行全为 0（上游 2024-08-16 起停披露），`hsgt_net_buy` 因子仍留在 `evaluator.py` 的 `ALLOWED_NAMES` 里，恒零因子参与评分。
- 永久规则：
  - **(a) 上游没给的数值写 NULL，禁止填 0：0 是有意义的取值（封单 0 与未披露是两件事）。**
  - **(b) 恒零/恒缺字段不得进入因子层；删因子时 `ALLOWED_NAMES` 白名单条目必须一起删。**
  - **(c) 同一接口按类型给不同字段时按类型分别映射，不要用一个字段兜全部类型。**
- 吸收位置：`backend/app/services/auxiliary/application.py`、`backend/app/models/market.py`、`backend/app/engine/evaluator.py`、`backend/app/services/feature_builder.py`、`backend/scripts/repair_limit_amount_nulls.py`。

## L-214 持仓窗口内的除权必须按复权口径判定出场：raw 空间的除权跳空会被记成跳空止损，还会让退出价落在 bar 区间之外

- 状态：active（已落地修复 2026-11-25）。
- 适用：`outcome_simulation._simulate_outcome` 及任何「以入场价为基准」的出场判定（止损线、止盈线、移动保护、入场日最低价、MA 破位）。
- 证据：
  - 300660 2026-05-26 送转 30.6%（adj_factor 比值 1.3062）：除权日 raw 开盘 -25%，真实涨跌幅只有 -2.5%，旧实现记为 `stop_loss_gap`。
  - 跳空止损上限（-15%）在 raw 空间把退出价定在除权日 bar 区间之外，结算抛 `ExitPriceOutOfRangeError`（10 元入场、6.8 元开盘 → 退出价 8.5 元，当日区间 [6.6, 7.0]）。
  - 619 条已结算推荐里 3 条窗口内含除权日（0.3%~0.7% 分红，未触发 >20% 检测），`max_return`/`min_return` 偏差 0.3~0.8pp。
- 永久规则：
  - **(a) 出场判定与窗口指标必须在同一复权口径（以入场日 `adj_factor` 为基准）里做；折算范围包含 `ma5/ma10/ma20/ma30/ma60` 与 MA 兜底现算用的入场前收盘。**
  - **(b) 落库的 `exit_price` 必须是退出日真实成交价；收益用复权价计算，两者不可混用。**
  - **(c) 事后用 `pct_chg` 链或 adj 比值修正收益，只是复权因子不可用时的兜底，不能替代出场判定本身的复权。**
- 吸收位置：`backend/app/services/outcome_simulation.py`（`_RebasedBar`、`_rebase_holding_bars`、`_simulate_outcome`）、`backend/tests/test_outcome_simulation.py::test_simulate_outcome_ex_right_day_in_window_is_not_a_stop_loss`、`test_simulate_outcome_window_metrics_adjusted_on_ex_right_day`。
- 相关：L-207（口径错误固化为永久黄项）、L-211（同一批体检里的数据新鲜度口径问题）。

## L-215 大 JSON 快照列必须拆到独立表：留在主表会把整行读取和缓冲池一起拖垮

- 状态：encoded（2026-11-25 拆分完成）。
- 适用：任何「按 run/任务一行、payload 是几 MB JSON、只在详情页读一次」的快照列。
- 证据：
  - `recommendation_runs.filter_audit_json` 平均 3MB/行、最大 9MB，1164 行合计 3.5GB，占主表数据量 99%，主表因此 3.5GB。
  - 任何未显式 defer 的整行读取都要搬几 MB；`/api/runs` 列表与驾驶舱概览因此出现秒级响应，缓冲池被大 JSON 挤占后连小表查询也变慢。
  - 拆表后主表 60.5MB（数据）+ 1.1MB（索引），最大单 run 的 `/funnel` 详情 0.276s 返回。
- 永久规则：
  - **(a) 大 payload 快照一律一 run 一行的独立表（主键 = 业务主键），主表只留摘要字段。**
  - **(b) 迁移用 `INSERT ... SELECT` 在服务端复制，再 `ALTER TABLE ... DROP COLUMN, ALGORITHM=INPLACE, LOCK=NONE`；不要经过客户端。**
  - **(c) 空快照（`''`/`'{}'`）不复制，读接口把「没有行」当作空审计，避免为占位符建行。**
  - **(d) 所有读取方（脚本、诊断、自检）必须同步改成 `LEFT JOIN` 或按主键单查，不能留一个还读旧列的分支。**
- 吸收位置：`backend/alembic/versions/0030_filter_audit_side_table.py`、`backend/app/models/recommendation.py`（`RecommendationRunFilterAudit`）、`backend/app/services/workbench_service.py`（`store_filter_audit`、`get_run_filter_audit`）、`backend/tests/test_run_filter_audit_storage.py`。
- 相关：L-207（口径错误固化为永久黄项）、L-214。

## L-216 数据健康巡检的每次全表扫描都会按日累积成「面板慢」：检查项查询必须能走索引

- 状态：encoded（2026-11-25 修复）。
- 适用：`data_quality_monitor.run_checks` 的每一项检查，以及被巡检按日调用的诊断函数。
- 证据：
  - `/api/admin/data-quality?refresh=true` 冷算实测 46.6s（最大 217.7s）；逐项计时显示 `quality:data_health_diagnosis` 3.9s、`db:share_floats:ratio` 0.6~2.3s、`db:minute_kbars` 1.2s。
  - `share_floats` 312 万行上 `WHERE float_ratio > 100 ORDER BY float_ratio DESC LIMIT 200` 无索引，每次全表扫描；加索引后 0.0003s。
  - `chip` 数据域取最新日期不带日期下界时，`(trade_date, chip_cost_50)` 联合索引的前导列失效，620 万行跳跃扫描 1.3s；按参考交易日限定 90 天窗口后 0.001s。
  - 修完后同一端点冷算 1.8~2.6s、缓存读 0.003s。
- 永久规则：
  - **(a) 巡检里出现 `WHERE 某列 > 阈值` 的检查，该列必须有索引；没有就先加索引再谈优化查询。**
  - **(b) 取「最新日期」这类查询必须带日期下界走索引，窗口内取不到再退回全表口径，不能因为窗口化就把陈旧数据报成无数据。**
  - **(c) 巡检项耗时用 `_CHECK_TIMINGS` 逐项打点，改完用同一入口复测，不要只看总耗时。**
- 吸收位置：`backend/alembic/versions/0031_share_float_ratio_index.py`、`backend/app/services/data_health_service.py`（`_data_domain_coverage` 的 `latest_window_days`、`_shift_days`）、`backend/tests/test_data_health_service.py::test_column_data_domain_reports_true_max_date_when_older_than_window`。
- 相关：L-207、L-215。

## L-217 同构重复内容的大快照要压缩存储，外部 gzip 归档会在读路径留下静默空洞

- 状态：encoded（2026-11-25 迁移 `0033_filter_audit_compressed` 完成）。
- 适用：一 run/任务一行、内容是全市场同构逐票对象的审计快照；以及任何用「把 payload 搬到文件、DB 只留指针」做留存的方案。
- 证据：
  - `recommendation_run_filter_audits.payload_json` 1133 行合计 3.71GB，内容是重复键名与中文短句，zlib 压缩后只剩 6.4%（0.239GB）；单行 9.6MB 压缩 31ms、解压 5ms、解析 76ms。
  - 表物理占用 3.753GB → **0.27GB**；健康巡检的 200 行批量读取从 5.12s / 626MB 降到 28ms / 44MB。
  - 之前的 `scripts/archive_filter_audit.py` 把老快照搬到 `data/archive/filter_audit/*.json.gz` 并把 DB 值换成 `{"_archived": {...}}` 指针，但 `get_run_filter_audit` 从来没有还原指针的分支——已归档 run 的漏斗数据静默返回 `rows 0 / stage_summary 0`。同时它只搬走了 1 行，238 个 gzip 文件里有 237 个对应 run 早已被删除，成为孤儿文件。
- 永久规则：
  - **(a) 同构重复内容优先在列上压缩（zlib/LONGBLOB），不要为了省空间把 payload 搬出数据库：搬出去就多一条必须同时维护的读路径。**
  - **(b) 任何「DB 存指针、内容在文件」的归档方案，落库的同一次提交里必须有还原读取分支和对应测试；只写不读的指针等于删数据。**
  - **(c) 迁移里的分批回填走独立 AUTOCOMMIT 连接，且回填后的校验必须走同一条连接——alembic 事务连接在 REPEATABLE READ 下读不到新写入的值，会误判「全部为空」。**
  - **(d) 清理归档目录前先按 run_id 反查哪些 run 还活着；只被 `_archived` 指针引用的文件与已删除 run 的孤儿文件要分开处理。**
- 吸收位置：`backend/app/services/runs/audit_payload.py`、`backend/alembic/versions/0033_filter_audit_compressed.py`、`backend/app/models/recommendation.py`（`RecommendationRunFilterAudit.payload_z`）、`backend/tests/test_run_filter_audit_storage.py`。
- 相关：L-215（同一张表先拆表、再压缩）、L-216。

## L-218 恢复被停用的后台任务前，先查它停用的真实原因：静默失败常被误记成「功能没价值」

- 状态：encoded（2026-11-25 恢复 LLM 风险备注）。
- 适用：任何以「低收益/无明确收益」为由停用的后台任务；停用提交里同时出现「线程被杀」「随进程退出」等描述时尤其要查。
- 证据：
  - `LLM_RISK_NOTES_ENABLED = False` 自 2026-10-19 起生效，对外表现为「LLM 风险备注停 42 天」。停用提交 f79a29c 的说明写的是「原 daemon 线程随 Prefect 子进程退出被杀，10-14 起静默」——真正的失效原因是执行载体，不是 LLM 不可用。
  - 2026-11-25 实测两条路由都正常：deepseek-reasoner 2.27s、qwen3.8-27b 0.77s 都返回预期文本；`/api/llm/route-health` 两条 reachable=true、熔断器未触发。
  - 恢复后对 run_20261124_130417_4c2efb 实跑：`updated=1`，写入 stance 与 4 条风险标签；review-health 从 `disabled` 变为 `enabled=true / status=ok`。
- 永久规则：
  - **(a) 停用一个后台任务时，停用理由必须区分「实测无效」与「执行载体失效」；后者是缺陷，应修载体而不是关功能。**
  - **(b) 正式流水线跑在 Prefect 子进程里时，任何 daemon 线程都会在子进程退出时被杀；长任务要么在调度协程里 await，要么走独立进程/队列。**
  - **(c) 出票后的附加审查要并发挂载并隔离单点失败：单只票约 100s，串行会把 40~184s 的 run 再拉长一倍。**
  - **(d) 恢复前先实测依赖本身（这里直接打两条 LLM 路由），不要仅凭开关注释判断。**
- 吸收位置：`backend/app/services/async_llm_risk_notes.py`（`attach_llm_risk_notes`）、`backend/app/services/scheduler_service.py`（`_attach_risk_notes_concurrently`）、`backend/tests/test_async_llm_risk_notes.py`。
- 相关：L-171（LLM 只做风控顾问 overlay，否决不挡票）。

## L-219 策略去留必须用「扣费净收益 + 同期市场基准」双口径，且要看全期不只看近期

- 状态：encoded（2026-11-25 短线策略去留审查）。
- 适用：任何「某策略最近亏了，要不要删」的判断；短线与中线的期望对比。
- 证据：
  - 只用毛收益会误判：`executed_return` 是含滑点但未扣税费的毛收益，每笔需再减 0.07%（佣金万1双边 + 印花税 0.05% 卖出）。陈小群毛均值 −0.02%，扣费后 −0.09%。
  - 只看近期会误判：5 个短线策略近 3 个月净均值 −2.33%，但同期全市场「随机买持 5 日」基准是 −1.66%，超额只有 −0.47pp；全期（14 个月）净均值 +0.77%、PF 1.41、5 个里 4 个为正。
  - 只看全期会漏掉真失效：陈小群全期 227 笔净均值 −0.09%、PF 0.95、14 个月里 9 个月为负，2026-06 起 92 笔超额 −0.71%，是唯一全期净负的策略。
  - 基准必须匹配持有期：中线持有 20 日，用 5 日基准会把超额从 −4.57% 低估/高估（正确口径 2026-09 起超额 −4.57%、跑赢率 30.2%）。
- 永久规则：
  - **(a) 策略期望一律用扣费净收益；毛收益不能直接比较，0.07% 的税费足以让微利策略由正转负。**
  - **(b) 必须同时报「净收益」与「同期同持有期全市场等权基准」，超额接近 0 说明亏的是 beta 不是策略。**
  - **(c) 判断去留看全期 + 逐月符号一致性；只看最近 3 个月会把 beta 当失效，只看全期会漏掉持续衰减。**
  - **(d) 单一近期窗口里挖出的「毒区特征」必须过跨月符号检验才能加规则**（见 L-220 的反例）。
- 吸收位置：`backend/app/services/standalone_strategies.py`（`RETIRED_STRATEGY_IDS`、`WATCH_STRATEGY_IDS`）、`backend/skills/chen-xiaoqun-skill/manifest.json`、`backend/tests/test_standalone_strategies.py::test_chen_xiaoqun_retired_after_negative_full_period`。
- 相关：L-170（策略去留看近 12 个月均值）、L-191（恢复只看绝对收益）、L-220。

## L-220 近期窗口挖出的「追高毒区」被全期数据否证：单窗口特征必须过跨月符号检验

- 状态：encoded（2026-11-25 否证，未加规则）。
- 适用：任何准备写进 strategy.yaml 或选择政策的「某特征区间是毒区」结论。
- 证据：
  - 2026-09 起中线信号日涨幅 ≥6% 的候选，20 日后净均值 −21%~−24%、超额 −10.8%~−13.8%，看起来是明确的追高毒区。
  - 但全期（2025-10 起 4989 笔）该桶 819 笔净均值 +1.59%、超额 **+1.19%**，比整体 +1.05% 更好；逐月超额 4 正 5 负，符号不稳定（2026-03 单月 +18.26%、2026-10 单月 −12.25%）。
  - 剔除该桶后全期超额从 +1.05% 降到 +1.03%，等于没有改善。
  - 同样被否证的还有「小盘趋势门推广到全部中线策略」：被 guard 剔除的 1747 笔净均值 +2.50%，高于保留的 +1.72%。
- 永久规则：
  - **(a) 近期窗口的特征分桶必须先在全期上重算；全期符号与近期相反时，该特征是 regime 混杂伪影，不得加规则。**
  - **(b) 逐月符号一致性是硬门槛：正负月数接近 1:1 的特征没有预测力，无论单窗口差异多大。**
  - **(c) 现有 guard 的推广也要做同样的反事实：被剔除样本比保留样本更好时，推广它是在减收益。**
- 吸收位置：`output/healthcheck-20261124/probe_mid_chase_stability.py`、`probe_guard_counterfactual.py`（证据脚本，output/ 已 gitignore）；结论记录在本条。
- 相关：L-219、L-2xx（feature_signal_guard 的既有约定）。

## L-221 中线新策略搜索：纯技术面因子与相对强度在月度频率全部证伪；底座并集不是新策略

- 状态：encoded（2026-11-25 一轮完整搜索，全部否证，未新增策略）。
- 适用：任何「再挖几个中线/短线策略」的需求；评估某个因子族是否还有未开采的 alpha。
- 证据（全部用 realistic 引擎口径：T 收盘信号、T+1 开盘买、20 日后开盘卖、扣 0.3%）：
  - **纯技术面横截面**（vol20/vol60/bias20/bias60/bias250/ma20_60/ma60_250/log_amt/rev5/rev20/mom60）：三窗 Q5-Q1 几乎全为负或接近 0，最大 W1 2024 -2.93pp（bias250）。做成月度策略后 W1/W2/R12 分别 -1.35%/+0.27%/+0.73%（多因子等权组合），全期 -0.13%，PF 0.97。
  - **相对强度**（个股 chg60 − 全市场 chg60）：高 ex60 组合 W1 -8.19% / W2 +2.82% / R12 -2.21%，全期 -2.99%；反向（低 ex60 超跌）W1 +2.99% / W2 -0.77% / R12 -2.61%。两个方向都跨窗翻号。
  - **持有期扫描**（放量上涨信号，56.8 万样本）：5/10/20/40/60 日分别 -0.34%/-0.21%/+0.11%/+0.09%/-0.05%，20 日确实是最优，现有配置正确。
  - **中性市场宽度毒区**（up_ratio 40-60%）：生产选中池里该桶 -0.64%（vs 非中性 +2.91%），但全市场口径 8 年里只有 6 年更差、幅度 -0.5~-2.5pp 且 2020/2023 翻正——属选择效应，不是可交易 alpha。
  - **底座并集不是新策略**：SUE∩业绩加速G∩放量（989 个 code-date）三窗 +2.39%/+2.69%/+3.89%，看似最强，但与现有策略重叠 18%（其中 mid-sue-accel-vol 127 个），它就是 mid-sue-accel-vol / mid-curr-sue-vol / mid-ocfs-sue-vol / mid-sue-td-vol 的上位并集，不是独立信号。
- 永久规则：
  - **(a) 中线新策略必须与现有 36 个策略的信号日重叠 <20%，否则只是现有策略的并集或子集，不构成新增 alpha。**
  - **(b) 纯技术面因子（波动/均线偏离/短期反转/相对强度）在 A 股月度频率已被多轮证伪，不要再换同义因子重挖（与 L-061/L-065/L-078 一致）。**
  - **(c) 现有 30 个策略统一持有 20 日不是拍脑袋——持有期扫描显示 20 日确实最优，不要为「多样性」改持有期。**
  - **(d) 搜索新策略时先测底座本身的三窗表现，再测质量轴；底座三窗全正但与其他策略高度重叠时，结论是「现有策略可以合并」而不是「新增策略」。**
- 吸收位置：`output/healthcheck-20261124/research_*.py`（证据脚本，output/ 已 gitignore）；结论记录在本条。
- 相关：L-219（去留判断双口径）、L-220（单窗口特征必须过跨月检验）、L-061/L-065/L-078（技术面与辅助数据在选中池证伪）。

## L-222 短线新策略搜索（11-26 轮）：恐慌日换篮子无增量；回购预案期内急跌、次新股两方向全负

- 状态：active（FINDING，否定性；2026-11-26 两批 6 个预注册版本全部否决，未新增策略）。
- 适用：任何「在恐慌日换一种股票篮子」「回购/托底事件之后的急跌抄底」「次新股（上市<1 年）短线」的想法。
- 证据（§1059–§1064，T 收盘信号、T+1 开盘买、扣 0.3%）：
  - 恐慌日（现役 rsi6-capitulation 触发器）换篮子：小盘 R12 +1.41/PF1.84、有回购预案 +0.83/PF1.53、低估高股息 +0.14/PF1.12，但熊市段 W0/W00（共 5 个恐慌日）小盘 −1.04/−0.81、回购 −1.58/−1.47、高股息 W00 −1.73，而成交额最大的篮子 +0.08/+1.14；N3 每笔三者都低于成交额篮子（+1.27/+1.03/+1.35 vs +1.54）。
  - 回购预案后 60 日内单日跌≥5%：N3 1289 笔 −0.34%/PF0.88，中位数为止损位，胜率 43%。
  - 次新股：上市满 6/12 个月周年日后买 R12 −0.78/PF0.76；上市 60–250 日腰斩后买 R12 −1.11/PF0.71；两者都是 2019–2021 略正、2024 年起转负。
- 永久规则：
  - **(a) 恐慌日买「成交额最大」的篮子已是最优；熊市恐慌先反弹的是大票，小盘、事件票、低估高股息在熊市恐慌日继续补跌。不要再在同一批恐慌日换篮子（含市值/估值/事件/行业变体）。**
  - **(b) 「公司有托底事件 + 之后出现急跌」不等于错杀：急跌多是新利空，回购预案不托底单日急跌，与 §998 利空出尽为负同向。**
  - **(c) 次新股池首测为负：解禁周年日后无「利空落地」修复，腰斩后无短线反弹；要再测次新须有新数据（真实解禁明细、发行价/破发）并重新预注册。**
- 吸收位置：`docs/strategy-research.md` §1059–§1064；脚本 `backend/scripts/shortline_research/{pan_s1059.py,pan_s1059_eval.py,sn_s1063.py}`；产物 `backend/output/research/{s1059,s1063}/`（gitignore）。
- 相关：L-204（抓涨停关闭）、L-205（QVIX）、L-221（中线搜索证伪）、L-065（日线横截面挖尽）。

## L-223 中线新数据源搜索（11-26 第 2 轮）：研报盈利预测上调、券商金股共荐、大股东解押、冷门首次覆盖，近 12 个月全负

- 状态：active（FINDING，否定性；2026-11-26 §1065–§1068 四个预注册版本全部否决，未新增策略）。
- 适用：任何用卖方研报（report_rc 盈利预测/评级/首次覆盖）、券商月度金股（broker_recommend）、股权质押（pledge_stats）做中线选股的想法。
- 证据（T 收盘信号、T+1 开盘买、持 20 日开盘卖、扣 0.3%，只算满期卖出）：
  - 盈利预测上调扩散（30 天内 ≥2 家机构上调当年净利 ≥5%、0 家下调）：R12 157 笔 −1.46%/PF0.77，N3 444 笔 +1.09%/PF1.25；牛市段 +3.9～+4.3，熊市 W0/W00 −1.07/−1.62。
  - 券商金股 ≥3 家共荐：R12 51 笔 −2.60%/PF0.65；P21 −4.07、W00 −4.46，热门票风格切换时跌得最狠。
  - 质押比例一周降 ≥5pp（上周 ≥10%）：8 段 6 段为正但每段多为 +0.1～+0.5，R12 −0.06%/PF0.99，N3 +0.67%/PF1.12，中位数为负。
  - 首次覆盖（此前 180 天无研报）：R12 42 笔 −0.99%，各段翻号、样本小。
  - 与现役策略同日同票重叠都 <5%：是新信号，但没有收益。
- 永久规则：
  - **(a) 分析师/券商推荐类信号（预测上调、金股、首次覆盖）在 A 股是顺周期的：牛市跑赢、熊市和近 12 个月跑输。不要再换阈值（家数、幅度、窗口）重挖同一类信号；要再测须换结构（例如只在指数趋势向上时启用）并重新预注册，且先查 L-080（指数趋势门控已证伪）。**
  - **(b) 股权质押「解押」没有可交易的修复效应，8 段多数为正但幅度太薄，过不了 PF 与 R12；不要再做质押比例阈值扫描。**
  - **(c) report_rc 研究缓存可用（2019-01～2026-11，网关单页 10000 行自动翻页），但 2026 年行数比往年同月少 20%～40%，用于近期窗口前先查覆盖。**
- 吸收位置：`docs/strategy-research.md` §1065–§1068；脚本 `backend/scripts/midterm/{fetch_mid1126.py,export_pledge_s1068.py,mid1126_s1065.py,mid1126_eval.py}`；产物 `backend/output/research_20261126_mid/`（gitignore）；研究缓存 `backend/data/research_cache/{report_rc,broker_recommend,pledge_stats}/`（gitignore）。
- 相关：L-221（中线技术面搜索证伪）、L-222（短线 11-26 轮）、L-065（日线横截面挖尽）、L-080（指数趋势门控）。

## L-224 中线亏损归因：beta≈1.1、逐笔 alpha≈+1.5%/20 日；2026-10 的 −13.7% 有七成是市场 −9.6%；市场趋势门控逐月证伪；策略去留看全期「独有信号」扣费合计

- 状态：active（归因 FINDING，2026-11-26；去留规则 (b) 2026-11-27 按全期证据改写，见 L-238）。
- 适用：解读中线/短线「系统在亏钱」、评估策略去留、任何想给中线加市场择时门控的尝试。
- 证据（`ha.trades(mid)` 已平仓 3994 笔，信号日 2025-11～2026-10，基准 = 同持有期全市场等权 pct_chg 链扣 0.07%）：
  - 逐笔回归 beta 1.20、alpha +1.72%（se 0.28）；按信号日聚合 beta 0.99、alpha +1.53%（se 0.76）；同日同票去重后 beta 1.10、alpha +0.96%（逐笔）/+1.30%（日聚合）。
  - 逐月 β=1 超额：2025-11～2026-07 连续 9 个月为正（+0.1～+5.9），2026-08/09/10 为 −1.0/−1.2/−4.1；用全期 beta 调整后 10 月为 −2.25。10 月净均 −13.7% 对应基准 −9.6%，亏损七成是 beta。
  - 10 月超额最差的桶（信号日涨幅 >6% 超额 −10.5、同日被 ≥5 个策略推 −10.3、换手 >6% −9.8、PE 40-80 −8.0）正是 3 月/4 月超额最好的桶（+17.9/+14.5/+10.0/+11.9）：这些桶是高 beta，不是毒区，等权基准低估了它们的市场敏感度。
  - 7 种等权指数门控（价 vs MA20/MA60、5/10/20 日收益、MA20>MA60、组合）：被过滤信号逐月净均 10～12 个月里只有 3～4 个月为负，月度口径（空仓记 0）保留集合优于全体的月份最多 5/12。2026-03 等权指数在 MA20 下方但被过滤的 334 笔净均 +9.9%/超额 +5.2%。与 L-080 一致：择时门控在中线同样失效。
  - 独有信号口径（同日同票没有被其他现役策略推的信号），全期（2022-04 起，L-238）：mid-forecast-beat 独有 666 笔扣费净合计 +998%、mid-sales-exp-drop 483 笔 +413%、mid-dividend-increase-vol 191 笔 +520%，去掉会少赚，在现役；mid-turn-days-vol 254 笔 −193%，退役。
  - 短线现役 4 策略 replay 259 笔 beta 0.85、alpha +1.42%；live 只有 37 笔（2026-09-23 起，全在熊市段），alpha −2.1%，不足以下任何规则结论。oversold-capital-reversal 的跳空止损占比从 0% 升到 2026-10/11 的 33%～40%，是下跌市买超跌的结构性代价（L-061），不能靠改止损修。
- 永久规则：
  - **(a) 报告中线/短线表现必须同时给出同期等权基准、β=1 超额和全期 beta 调整超额；只看净均值会把市场下跌读成策略失效。**
  - **(b) 去留看全期（2022-04 起）独有信号扣费后合计是否为正，单看近 12 个月不算数。同日已被其他现役策略推荐的票不算该策略的贡献；独有合计为正即去掉会少赚，不退役；独有超额为负的列为观察项并在汇报里写明（L-238）。**
  - **(c) 中线不加任何基于等权指数或市场广度的全日门控（L-080 再证）；敞口风险留给仓位层面处理。同日同票被多个策略重复推荐是最大的集中度来源（10 月 ≥5 策略桶 97 笔 −20.7%），组合层面应按去重后口径计量。**
  - **(d) 2026-08～10 连续三个月超额为负是观察项，不是结论：一年里 9 正 3 负，且 3 个负月里有 2 个是财报季叠加熊市。再出现连续负月时先按本条口径复算，不改选股公式。**
- 复现：`output/healthcheck-20261126/{attr_now,beta_alpha,mid_gate_eval,mid_oct_decomp,mid_unique_alpha,short_by_strategy_month}.py` 及同名 .txt。
- 相关：L-219（去留口径）、L-221（中线技术面证伪）、L-080（指数趋势门控证伪）、L-061（跳空止损结构性）、L-197/L-198（变体是参数不是策略）。

## L-225 短线回放与实盘同日选票不同，全部来自规则版本而非数据可见性；回放必须随策略改版重建，评估现行规则只能用回放

- 状态：encoded（分叉定位 + 版本巡检 + 每策略边界已落地，2026-11-27；3 条策略的回放重建见吸收位置）。
- 适用：解读「回放 alpha 为正、实盘为负」、用实盘小样本否定或肯定现行策略、任何改短线 yaml 后的评估。
- 证据（`output/healthcheck-20261126/replay_live_diff.py`，18 对同日同策略的 live_forward 与 historical_replay 过滤审计逐票比对）：
  - 盘后正式 run（17:4x～18:4x）与回放在同一天的「技能预过滤通过集合」完全一致（10-14 chao-gu 61/61、10-15 49/49、各策略 36/36），价格/涨跌幅/成交额逐票一致，换手率只差第 2 位小数（实盘时刻 quote 源的临时换手率 vs 日K定稿）。数据可见性不是分叉来源。
  - 出票不同全部对应规则门结论不同：10-14 chao-gu 实盘 7 票过门、回放 0 票（回放代码含 10-17 加的「弱市停出」硬否决，当日 up_ratio 17.6%<30%）；10-14/10-15 sector 实盘 9/8 过门、回放 0。live run 用当天的 yaml（09-23～10-16 三周内换了 7 个 code_revision），回放用 10-19 的 yaml。
  - 09-23 的差异来自实盘 run 是 15:02 盘中手动触发（预过滤 331 vs 210），不是正式盘后 run。
  - 回放本身也落后于现行版本：chao-gu / sector 的 yaml 在 10-25 加了 EL_C 出场，oversold 在 10-25、10-30 改了出场和 pct≥5 硬门槛；最新已验证回放批次仍是 10-19 的指纹（e703f60e / 336ab4dc / ded82db5），实盘自 10-26 起已是 7f3264cc / 96a2b6cf / 2d8bc3bd。策略页「近 12 个月」短线数字算的是旧规则。
  - 短线 live_forward 37 笔横跨 3～4 个版本，每个版本 3～23 天；「实盘 alpha −2.1%」是已不存在的规则混合的结果，不能用来判现行规则。
- 永久规则：
  - **(a) 评估现行短线规则的唯一口径是用现行代码重建的回放；实盘只在其 `strategy_policy_fingerprint` 等于当前指纹的日子才是现行规则的前瞻证据，评估时必须按指纹分段。**
  - **(b) 短线 yaml / 生产政策改版后，必须用现行代码重建该策略的回放（`scripts/replay_all_days.py --single-skill <id> --skip-existing`，新指纹自动生成新批次并成为最新已验证 cohort）；`formal:short_replay_version` 巡检落后即黄。**
  - **(c) 回放与实盘的边界按策略各自取最新已验证批次的终点（`rolling_r12.short_replay_coverage_end_by_strategy`），不能用全表 MAX；否则只重建一条策略会把其他策略的实盘段吞掉。**
  - **(d) 比对回放与实盘时只认 17:40 之后的正式盘后 run，盘中手动 run 看到的是盘中快照，不可比。**
- 复现：`output/healthcheck-20261126/replay_live_diff.py`（结果 .txt 同目录）；过滤审计 `recommendation_run_filter_audits.payload_z`（zlib）里每票的 `trace` 与 `rule_gate`。
- 吸收位置：`data_quality_monitor.check_short_replay_version`、`rolling_r12.short_replay_coverage_end_by_strategy`、`tests/test_short_replay_version_check.py`；重建脚本 `output/healthcheck-20261126/rebuild_short_replay.sh`。
- 相关：L-224（短线 live 样本不足以下规则结论）、L-096（证据不得跨 evidence_class 汇总）、L-002（口径变化后旧 champion 失效）、L-068（跨进程 revision 一致）。

## L-226 短线出场参数单策略复验：止损距离（4.5%～8%）与 trailing 开关在四个现役策略上都没有三窗同向改善，出场方向关闭

- 状态：active（研究 FINDING，无代码变更；2026-11-27，同日第二版：改用生产结算路径重放，替换首版 `_simulate_card` 口径的数字）。
- 适用：任何想按单个短线策略调止损距离、trailing/止盈开关来「修」跳空止损或熊市段亏损的提议。
- 样本与口径：formal 已买入已结算 318 笔（replay 280 + live 38，信号日 2025-10-23～2026-11-24），同策略同日同票去重后 299 笔（replay 批次重复 17、replay 与 live 重叠 2，保留 live）。重放走生产结算 `outcome_simulation._simulate_outcome → apply_execution_outcome_policy → _apply_settlement_gate`；候选通过替换策略出场覆盖 / `TRAILING_ENABLED` 实现，current 与候选统一按现行规则集 r20261027 结算。净收益扣 0.07% 往返费；基准 EWALL.A（index_daily）T+1 收盘到离场日收盘链、同扣 0.07%。窗口按日历预先划定：W1 2025-10～2026-03、W2 2026-04～07、W3 2026-08～11。区间 = 按信号日整日重采样的 95% bootstrap。
- 对齐断言（L-113a）：按每笔自身规则集重算与库内 `executed_return` 299/299 在 0.01pp 内（max|Δ|=0）。首版用 `_simulate_card` 时主线龙头只有 25/88 对齐，原因是回测核没有复现生产的 MA5/entry-low/跳空判定细节；**首版还漏了一点：r20261019 规则集的结算用快照止损价、不读策略 `stop_loss_pct`，在这些笔上止损候选零改动（W1/W2 改动 0 笔），属 L-113b 静默失效**。
- 证据（超额 pp/笔，W1/W2/W3；括号为配对 Δ超额 vs current）：
  - 炒股养家（n 42/35/27）：current +1.42/+2.10/−1.41；止损 4.5% Δ −0.06/−0.14/+0.25；止损 6.5% Δ +0.66/+0.04/−0.21；关 trailing Δ +1.05/−0.64/−1.68（W3 区间 [−2.25,−0.99] 显著变差）。
  - 超跌反包（n 8/39/20）：current +1.66/+3.43/−1.86；止损 4.5% Δ +0.12/+0.03/−0.61；止损 6.5% Δ +0.02/+0.54/+0.63（三窗区间都跨 0；W1 只改 1 笔；W2 的改善几乎全来自 300436 一笔 −5.7→+17.1，W3 来自 688578、002850 两笔，其余 8 笔改动各多亏约 1pp）；关 trailing Δ −0.97/−0.91/+0.22。扫 5.0/6.0/7.0/8.0% 同样形态。
  - 主线相对强度龙头（n 35/26/27）：current −0.33/−1.15/−0.59；止损 4.5% Δ −0.09/−0.11/+0.26；止损 6.5% Δ +0.10/+0.54/−0.26；关 trailing Δ +0.31/+0.40/−0.99。
  - RSI6+QVIX（n 23/12/5，仅 4 个信号日，单日占比 91%～100%）：候选为止损 5.5%/6.5%、关止盈；不可评估。关止盈全期超额 +1.01→−0.96，现行 +5% 止盈不应动。
  - 规律：放宽止损在牛段（W1/W2）略好、熊段（W3）变差，收紧反之；关 trailing 在 W3 一致变差。这是 regime 混杂，不是可按策略固定的参数差异，与 L-061 同构。live 小样本（5/17/11/5 笔）不改变以上判断。
- 永久规则：
  - **(a) L-061「跳空止损不能靠止损距离修」在单策略口径下同样成立；深跌入场（超跌反包）与追强势（炒股养家/主线龙头）都没有三窗同向更优的止损距离或 trailing 设置。短线止损距离与 trailing 开关方向关闭，不再按策略重挖。**
  - **(b) 研究出场候选必须走生产结算路径重放并断言与库内结算逐笔对齐；不能用回测核 `_simulate_card` 代替（会漏掉生产独有的出场细节），也不能沿用旧规则集结算候选（r20261019 不读策略止损覆盖）。**
  - **(c) 同策略同日同票在 replay 批次之间、replay 与 live 之间会重复，统计前先去重。**
- 复现：`output/research/strategy_exit_revalidation_prod.py`（结果 `strategy_exit_revalidation_prod.{json,txt}`；止损扫描 `EXIT_VARIANTS=current,stop_5.0,... EXIT_OUT=output/research/strategy_exit_stop_sweep.json`）；首版 `strategy_exit_revalidation.py` 仅留作对照。
- 吸收位置：`CLAUDE.md` 已证伪方向列表；L-061 单策略补充。
- 相关：L-061、L-113（三窗出场重算须先对齐基线）、L-224（短线 live 样本不足）、L-225（回放须随改版重建）。

## L-227 中线同日同票多策略重复：去重「每票一份」比「跟全部策略买」全期少 2pp，但差距只在 6/14 个月成立、来自高 beta 的多推票；账户层面按去重口径计量

- 状态：active（度量 FINDING + 中线诊断页「组合视图」已落地；不改任何策略的出票和结算；2026-11-27）。用户 2026-11-27 决定：中线出票不限制同一信号日同一只票被多个策略推荐，出票照旧；用户自己每只票只买一份。
- 适用：报告中线账户层面的收益、回撤和敞口；评估「同一信号日同一只票被多个策略推荐时买几份」；任何把逐笔平均当账户收益、或想按同推策略数加权的提议。
- 样本与口径：`ha.trades(mid)` 现役 25 策略已平仓 3182 笔 = 2054 个去重信号（信号日 × 代码），215 个信号日（2025-10-20～2026-10-28；replay 3171、live 8、late 3；同策略同日同票重复 0 笔；快照 2026-11-27 10:43）。资金模型沿用 L-203 槽位滚动，但按交易日历：资金分 20 份（最长设计持有期），每个信号日用 1 份，空槽与批内已卖出部分记现金，一直走到最后一笔卖出（2025-10-22～2026-11-26，268 个交易日）；每笔收益在（入场日，卖出日］几何均摊成日收益。成本统一 0.07% 往返。基准为每笔同窗口 EWALL.A 扣 0.07%，按同样占比和排期组合（「同排期 EWALL.A」）。A＝每笔一份（k 个策略同推就买 k 份，即现有逐笔口径的资金版）；B＝每个（信号日，代码）一份，k 笔各占 1/k、各按自己的离场走。敞口只统计滚动期 2025-11-18～2026-10-30（230 个交易日）。
- 证据：
  - 全期 A / B：净收益 +2.25% / +0.27%；同排期 EWALL.A −7.19% / −7.20%；超额 +9.44 / +7.46pp；最大回撤 −17.95% / −16.98%（EWALL.A −15.23%）。逐笔（不复利）平均 +2.27% / +1.64%，超额 +2.22 / +1.49pp。
  - 敞口：平均仓位都是 85.9%；平均在手 A 234.8 份、B 154.0 份，对应 152.0 只不同股票（A 每只票平均 1.54 份）；有效持仓数 A 59.6、B 69.3；单票最大权重两者都是 5.33%（300995 @ 2026-03-16：03-12 那天只出了这一只票、2 个策略同推，整槽 5% 都在它身上，再叠上 02-13 批的 0.33%），每日最大单票权重平均 4.55% / 4.44%。重复买入降低的是分散度，没有制造极端单票集中。
  - 逐月：A 净收益高于 B 只有 6/14 个月；全期 +1.98pp 的差距来自 2026-01（+0.73）、04（+1.16）、05（+1.34）三个月，2026-07～11 连续 5 个月 A 落后 B（−0.25/−0.07/−0.23/−0.17/−0.69）。
  - 按同推策略数分桶（逐笔，0.07%）：单推 1485 笔超额 +1.10、beta 1.00、超额为正 10/13 个月；2 推 666 笔 +0.82、beta 1.03、7/13；3～4 推 522 笔 +5.46、beta 1.67、5/8；≥5 推 509 笔 +3.90、beta 2.04、3/5。多推桶的回归 alpha 也更高（+5.77% / +4.56% 每笔），但同一信号日多推 vs 单推的超额差只在 5/13 个月为正（122 个可比信号日，均值 +0.86）：优势集中在 2026-01/03/04 的上涨月，2026-07～10 连续为负，是 regime 依赖，不是跨月稳定的选股能力。与 L-224(c) 的「10 月 ≥5 策略桶 −20.7%」是同一现象的两面。
  - 中间档（同票最多买 c 份）：c=2 净 +0.59%、超额 +7.78、回撤 −17.64%，只比 B 多 0.32pp，且只在 6/14 个月高于 B；c=3 +1.67% / +8.86 / −17.71%。A 的增量集中在 ≥3 个策略同推的票上，「最多 2 份」拿不回来。
  - 资金模型敏感性：改用覆盖批数均分（`portfolio_metrics` 的分母）A −1.97% vs B −3.12%、超额 +9.21 vs +8.08、回撤 −24.61% vs −22.88%、A>B 7/14，方向不变。旧函数 2026-11-27 已删除，旧口径副本在 `output/overlap-portfolio-20261127/legacy_portfolio_metrics.py`。
  - 样本局限：live 只有 8 笔（A＝B −1.66%）、late 3 笔，结论基本全部来自 replay；近 90 天 A −17.55%（超额 −6.33）vs B −16.51%（−5.30）。
  - 顺带发现：`return_quality.portfolio_metrics`（中线 `/metrics` stats 的 `portfolio_*` 字段）以信号日为 tick，时间轴止于最后一个信号日，最后约 20 批的持有期被截掉。同一批已平仓交易（0.3% 成本）它报 +7.2%、回撤 −12.5%；按交易日历的固定 20 槽口径截到最后信号日 2026-10-28 是 +8.06%，走完到 2026-11-26 是 −0.28%。这些字段没有前端消费者，2026-11-27 已从 stats 删除（L-203 修订）。
- 永久规则：
  - **(a) 中线账户层面的收益、回撤和敞口用交易日历的固定槽位模型计量，走完全部持有期（`overlap_portfolio`）；不用逐笔平均代替账户收益，也不引用 2026-11-27 之前留下的 `portfolio_*` 数字（以信号日为时间轴、止于最后信号日）。**
  - **(b) 同一信号日同一只票被多个策略推荐时，组合层面默认按「每票一份」（B）计量（L-224(c) 落地）；「跟全部策略买」（A）的增量要逐月一致才算，本轮只有 6/14 个月，不算。这是计量约定，不是出票规则：出票不去重，也不限制同一只票被多个策略同日推荐（用户 2026-11-27 决定）；B 口径与用户的实际买法（每只票一份）一致。因此单个策略的新增贡献看它的独有信号，同日已被其他现役策略推荐的票不算它的贡献（L-224(b)、L-229）。**
  - **(c) 「被几个策略同推」是高 beta、regime 依赖的特征，不作为加权、加分或加仓依据，除非它在扣 beta 后逐月一致为正。**
- 复现：`output/overlap-portfolio-20261127/`：`snapshot.py`（只读库，存 `snapshot.json`）、`report.py`（全期/逐月/敞口）、`cap2.py`（最多 c 份）、`beta.py`（同推分桶）、`models.py`（资金模型敏感性），这四个只读快照；`gap2.py`（`portfolio_metrics` 截断，只读库；生产函数已删，脚本改从同目录的旧口径副本 `legacy_portfolio_metrics.py` 导入）；`output/portfolio-fix-20261127/compare_mid.py`（同一批交易新旧模型对照，只读库）。
- 吸收位置：`backend/app/services/overlap_portfolio.py`（`horizon_analytics.metrics` 的 `overlap_portfolios`，仅中线）、中线诊断页「组合视图」`frontend-v2/src/pages/HorizonOverlap.tsx`、`backend/tests/test_overlap_portfolio.py`、`frontend-v2/tests/overlapPortfolio.test.ts`。
- 相关：L-203（槽位滚动口径）、L-224（同推是最大集中度来源、高 beta 桶）、L-219（扣费净收益 + 市场基准双口径）、L-096（replay 与 live 不混算）、L-229（按独有信号退役嵌套变体）。

## L-229 中线嵌套变体去留按全期独有信号判断：mid-ea-cas-vol 全期独有票扣费合计为负退役，mid-forecast-preincrease-underreact-vol 全期为正留在现役

- 状态：active（2026-11-27 夜按全期证据定稿：`mid-ea-cas-vol` 在 `RETIRED_STRATEGIES`；`mid-forecast-preincrease-underreact-vol` 在现役，列为观察项）。
- 适用：中线策略去留评估，尤其是「母集再加一条过滤」的嵌套变体；回答「逐笔绩效还可以，为什么要退役」或「为什么不退」。
- 证据（`output/research/fullhist-retire-20261127/audit.txt`、`joint.txt`、`final.txt`；信号日 2022-04 起，研究回测逐笔 + 生产选股文件；净收益扣 0.07% 往返税费；基准是同信号日同持有期 EWALL.A，同样扣 0.07%；独有信号 = 当天这只票没有其他现役策略推荐；区间是按信号日聚类的自助法 95% 区间）：
  - `mid-ea-cas-vol`（业绩加速∩流动资产占比上升∩放量）：全部 384 笔，独有 84 笔（22%），净合计 −26.7%（每笔 −0.32% [−2.87,+2.32]），超额合计 −264.1%（每笔 −3.14% [−5.20,−1.07]），超额正月 3/16。研究段 68 笔净 +24.4%，生产段（replay）14 笔净 −64.5%。去掉不少赚，退役。
  - `mid-forecast-preincrease-underreact-vol`（预增弱反应∩放量）：相对最终 29 条其余策略独有 142 笔，净合计 +173.6%（每笔 +1.22% [−0.71,+3.20]），超额合计 −331.2%（每笔 −2.33% [−4.08,−0.39]），超额正月 2/16，正年 3/5。研究段 115 笔净 +194.1%，生产段（replay）27 笔净 −20.5%。去掉会少赚，留在现役；它的净收益全部来自 beta，超额显著为负，是中线第一顺位观察对象。
- 永久规则：
  - **(a) 嵌套变体的去留看全期（2022-04 起）独有信号扣费后合计是否为正（L-224(b)）；全部笔的逐笔超额里，同日已被其他现役策略推荐的票不算该策略的贡献。**
  - **(b) 回答「为什么退 / 为什么不退」时同时给全部笔和独有信号两组数字，研究段与生产段分开，并给独有超额。**
  - **(c) 独有净为正、超额为负的策略照留，但在汇报里写明收益来自 beta，并在下次全期复核时第一个看。**
- 吸收位置：`backend/app/services/midterm_service.py`（`NON_SUE_NEAR_DUP_DEMOTE_REASONS` 中 `mid-ea-cas-vol` 的全期理由；`NON_SUE_CULL_PROTECTED` 含 `mid-forecast-preincrease-underreact-vol`）、`backend/tests/test_midterm_api_fields.py::test_non_sue_near_dup_cull_leaves_champions`、`README.md` 现役策略表。
- 相关：L-238（同批全期复核）、L-224、L-227、L-219、L-096。

## L-230 中线三问（去重口径）：8 月后转负不是 beta，是 alpha 回到历史常态（≈0）；去重后排序挑票无一稳定胜随机；持有期与止盈/止损/回撤离场无三窗同向改善

- 状态：active（研究 FINDING，无代码与名单变更；2026-11-27）。
- 适用：解读中线「最近几个月跑输」；给中线推荐加排序分、按策略历史超额/同推数/个股 beta 挑票；改中线持有期或加止盈、止损、回撤离场。
- 样本与口径：`ha.trades(mid)` 现役 23 策略（22 个有已平仓笔）快照 2026-11-27 14:45，已平仓去重（同策略同日同票）后按「每个信号日×代码一份」（L-227(b)）2013 个信号，replay 2002、live 8、late 3。净收益扣 0.07% 往返；基准 EWALL.A 同窗（T+1 收盘→离场日收盘，扣 0.07%）。区间 = 信号日整日 bootstrap 95%。历史段用各策略 `midterm_backtest_metrics.json` config 指向的研究逐笔（`trades_<label>_{W0,W00,W1,W2}.csv`，20 个策略，信号日 2022-04～2025-09，去重 3950 个；小市值周度、低价小市值周度无历史逐笔）。重放引擎复刻 `midterm_service._realize_rows`（次日开盘买、开盘涨停 skip、第 hold 根开盘卖、跌停封死顺延、pct_chg 链复权），与库内结算 2964/2964 笔一致（含 skip，0.3% 成本口径下差 0），与研究逐笔 1147/1147 一致。窗口：W1 2025-10～2026-03、W2 2026-04～07、W3 2026-08～11。
- 证据：
  - **Q1 beta 还是 alpha。** 去重口径 beta 不高：2025-11～2026-07 为 0.94，全期 1.07，2026-08 后自身 0.94，历史 2022-04～2025-09 为 0.98（L-224 的 1.1～1.2 来自逐笔口径里的多推高 beta 票）。2025-11～07 alpha（β_pre 调整）+3.17%/笔 [+1.47,+4.88]（154 个信号日）；2026-08～10 −0.87% [−4.54,+0.68]（51 个信号日），β=1 时 −0.69。逐月 β 调整 alpha：08 −0.31、09 −1.15、10 −1.87（10 月净 −11.16 对基准 −9.85，亏损的约 88% 是市场）。历史 2022-04～2025-09 同规则逐月 alpha 均值 +0.06、为正 19/42 个月（β=1 超额 −0.01），最长连续负月 6 个，月度 alpha 标准差 2.64；7 个跌市月（月均基准 <−3%）alpha 为正 3/7、均值 −0.46。逐策略历史 β=1 超额 20 个里 15 个为负，业绩/财报事件类集中在 −1.3～−1.9（cas-vol −1.75、sales-exp-vol −1.90），为正的是分红上调 +1.09、期权激励 +1.00、激励放量 +0.72、小盘反转 +0.62、小盘低市销率 +0.19。结论：8～10 月既不是高 beta 的正常表现，也不能定为衰减出局，它落在历史常态范围内；**真正偏离历史的是 2025-11～2026-07 的 +3%/笔**，历史同规则对 EWALL.A 几乎没有 alpha。
  - **Q2 每票一份时挑哪几只。** 230 个出票信号日去重后每日均 9.2 只（中位 4，P25 2，P75 13，最多 56；去重前 13.5），>3 只的日子 121/215，>5 只 100。全部去重等权超额 +1.76 [+0.40,+3.22]、净 +1.29、正月 8/13。每天取前 3 只，随机 300 次超额 +1.74 [+1.06,+2.48]。12 种排序前 3：个股 60 日 beta 高 +2.99（W3 −2.38、正月 8/13）、近 20 日涨幅高 +2.77、同推数多 +2.48（W3 −2.85）、策略内名次 +2.44、beta 低 +1.89、同推数少 +1.62（10/13 月但均值低于随机）、策略历史超额高 +1.18（低于随机）、信号日涨幅低 +0.87。前 1 只、前 5 只排名形态相同。观察项：每天前 1 只按「策略内名次靠前」三窗都为正（W1/W2/W3 +2.13/+4.72/+0.78，超额 +2.71 [+0.58,+4.94]，正月 10/13），但与随机前 1 只（+2.09 [+0.05,+4.28]）区间重叠，前 3/前 5 只时 W3 转负（−0.53/−1.05），不作为规则。没有一种排序在三窗都胜随机、且超出随机区间；高于随机的几种都是 W2 牛段的高 beta 收益，W3 反向。
  - **Q3 持有期与离场。** 可比 2698 笔（全部 replay，30 日变体需走完，信号日截到 2026-10-14）。配对 Δ超额 vs 20 日（W1/W2/W3）：持 10 日 −1.07（−1.69/−0.90/+1.65）、15 日 +0.12（−0.38/+0.76/+0.64）、30 日 +0.37（+0.06/+0.58/+0.45，区间 [−0.70,+1.50]，正月 7/13）；固定止盈 +6/+8/+10/+12/+15%（盘中最高触发、按止盈价，跳空按开盘）Δ −2.25/−2.03/−1.81/−1.48/−1.14，牛段两窗全负、只 W3 转正，持有日缩到 10～15 日后每持有日净收益仍低于 20 日（tp15 0.185 vs 0.196%/日），提前离场的钱转持 EWALL.A 到第 20 日，Δ 几乎不变（−2.22～−1.13）；止损 −8/−10/−12/−15% Δ −0.25/−0.14/−0.17/−0.19；止盈+止损 6 组全部 −1.3～−2.2；回撤离场 8/10/15/20% Δ −0.61/−0.31/−0.18/−0.10，W3 都为正、W1 都为负。分类：业绩事件类（1825 笔）与其他（873 笔）形态相同，其他类的止盈三窗全负。逐策略 456 个「策略×规则」中三窗同向为正 20 个，低于三窗独立随机期望约 57 个；命中最多的 mid-fina-exp-vol 在 2022-04～2025-09 历史逐笔（327 笔）复核：持 15 日 Δ +0.86 [+0.15,+1.72]、16/21 月为正，但 2024 年 −0.77；它的回撤离场 trail10 历史 −0.02、trail15 +0.01，没复现。其余三窗命中在历史上全部未复现（smallcap-lowps sl8 −0.38、incentive-option trail20 −0.12、qn-sue-vol trail15 −0.94）。
  - live：去重后已平仓只有 8 笔（10-19～10-23 信号，净 −6.05、超额 +2.34，late 3 笔另计），持有中 101 只（浮动均 −8.97%），不足以下任何结论。
- 永久规则：
  - **(a) 解读中线近期超额时，同时给去重口径的 beta（≈1）与历史 2022-04～2025-09 同规则逐月 alpha（均值≈0、标准差约 2.6、最长连续 6 个负月）作参照；连续 3～4 个负月在历史常态范围内，不据此改选股公式，也不据此宣布衰减。**
  - **(b) 不给中线推荐加跨策略排序分或「优先买」标记：策略历史超额、同推数、个股 beta、动量、信号日涨幅、策略内名次都没有三窗稳定胜随机；王奥每天在去重后的票里挑几只时，等权随机挑与任何排序在统计上无差别。**「策略内名次靠前取前 1 只」三窗为正但与随机重叠，列观察项，后续月份继续看 W3 之后是否保持。
  - **(c) 中线持有期与止盈、止损、回撤离场方向关闭（L-201、L-221 再证）：固定止盈在全部窗口和两类策略上都砍收益，按持有日折算或转持 EWALL.A 后仍更差；止损和回撤离场只在跌市窗改善、牛市窗变差，是 regime 混杂。单策略三窗命中少于随机期望，历史复核只 mid-fina-exp-vol 持 15 日有一项部分复现（2024 年为负），作观察项，不改。**
  - **(d) 中线出场研究必须用与 `_realize_rows` 逐笔对齐的重放（本条引擎与库内 2964/2964、与研究逐笔 1147/1147 一致），并用研究逐笔做 2022～2025 样本外复核；只在回放窗口三窗同向不够（L-226(b) 同理）。**
- 复现：`output/research/mid-opt-20261127/`：`snapshot.py`、`fetch_bars.py`（只读库）、`engine.py`（结算重放）、`align.py`（对齐断言）、`q1.py`/`q1.txt`、`q2.py`/`q2.txt`/`q2_sorts.csv`、`q3.py`/`q3.txt`、`q3_hist.py`/`q3_hist.txt`。
- 吸收位置：`CLAUDE.md` 已证伪方向（中线持有期/止盈止损/回撤离场、中线跨策略排序挑票）。
- 相关：L-229（独有信号退役）、L-201（右尾驱动，止盈止损只改路径）、L-221（持有期调整已证伪）、L-224（beta 归因、逐月观察项）、L-226（出场须走生产结算路径）、L-227（每票一份计量）、L-096（replay 与 live 分开）。

## L-228 中线事件当晚可见性、开盘价滑点、成本口径、worker 版本钉死、短线未成交机会成本：五项体检结论

- 状态：encoded（2026-11-27；D2/D3/D4 已落地，D1/D5 为 FINDING）。
- 适用：解读中线实盘与回放的差距、评估 alpha 数字要不要打折、改短线入场方式、维护 Prefect worker。
- **D1 中线事件当晚可见性**（`output/healthcheck-20261126/mid_live_vs_recompute.py`，用当前库重算 10-19～11-26 共 28 个交易日 25 条策略的出票并与实盘落盘逐票比对）：实盘 346 票，重算 374 票；去掉周度策略非信号日后实盘漏 15 票、多 7 票，其中 10-20/10-29/11-02 三个三季报集中日漏 9 票（`fina_indicator_vip` 当晚未入全）、回购预案漏 3 票（上游 11-24/11-25 事后补了 40/1223 条公告）、大宗溢价多 3 票（上游后来修正了成交数据）。**实盘与现行代码重算 96% 一致，入场晚一天的只占约 4%**，不是中线实盘 17 笔 −11.3% 的来源（那是 10 月熊市段的样本，L-224）。
- **D2 入场价真实性**（`entry_slippage.py`，5min 数据）：中线次日开盘价对首 5 分钟 VWAP 的滑点均值 −0.02%（n=1629，中位 −0.04%，p95 +2.4%），各市值桶 −0.10%～+0.14%，信号日涨 3～6% 的票 +0.27%，出场 −0.05%；首 5 分钟成交额占全天中位 11%。短线执行价对 VWAP +0.13%，`sector-relative-strength-leader` +0.96%（目标价触碰买在盘中拉升里）。**开盘价结算是诚实的，alpha 不需要再打折。**
- **D3 成本口径**：短线 = 成交价含双边 10bps 滑点 + 0.07% 税费；中线 = 平扣 0.3%。两边实际总成本只差 0.03pp，但页面并排看像两套标准。现在 `trading_costs.TOTAL_ROUND_TRIP_COST_PCT`（0.07 + 0.20 = 0.27）从同一个 `DEFAULT_EXECUTION_POLICY` 推导，中线结算、EWALL.A 基准、组合视图、前端说明全部同源。
- **D4 worker 版本钉死**：Prefect worker 启动时钉住 `ASHARE_APPLICATION_REVISION`，白天合进 main 的提交不会改变它声明的身份，当晚所有重建 run 都以「reconstruction worker revision does not match its batch manifest」失败（11-27 三条策略各 1 个 failed run）。落地：worker 启动写 `data/runtime/prefect_worker_identity.json`；`replay_all_days` 确认有待跑日期后先比对，不一致直接退出并给出修法；launchd `ashare-sync-revision` 工作日 15:10 若 worker revision 落后 HEAD 且无任务在跑，重启 worker 与后端。
- **D5 短线未成交机会成本**（`short_missed_counterfactual.py`、`sector_entry_mode_cf.py`）：库里 `missed` 标签只在 `sector-relative-strength-leader`（39/127）和 `chen-xiaoqun-skill`（20/248）有量；粗算「开盘直买」这些票 5 日收益 +6.6% / +5.4%。但用生产 `_simulate_outcome` 对 sector 全部 132 笔推荐分别按 `target_touch` 与 `next_open` 重算，两者逐月逐笔完全相同（成交 130 笔，净均 +1.16%）：现行结算规则 r20261027 下该策略的入场政策已是 `backtest_open_window_v1`（开盘窗口，不再按目标价触碰），库里的 38 笔 missed 全部来自旧规则 r20261019 的 `causal_strategy_entry_v1`，按 2026-10-27 的版本口径决定保留原版本不重算。**现行规则下不存在「触碰型入场筛掉赢家」的问题；库里 missed 是历史版本的遗留，不能当现行表现读。**
- 永久规则：
  - **(a) 「实盘不如回放」先用当前库重算实盘日的出票逐票比对（本条脚本），一致率 ≥95% 时数据可见性不是原因，去看样本所在的市场段。**
  - **(b) 开盘价是可成交价：中线以开盘价结算不需要额外滑点折扣；短线执行政策 10bps 双边滑点在实测范围内。**
  - **(c) 两个周期的成本必须从同一个 ExecutionPolicy 推导，页面上并排的数字才可比；改任何一边先改 `DEFAULT_EXECUTION_POLICY`。**
  - **(d) 读 `outcome_label=missed` 必须先看 `rule_version`/`entry_policy_id`：旧版本的 missed 不代表现行入场规则会错过这只票。**
  - **(e) 改代码后当晚要跑的重建/补跑，先确认 worker 的 revision 已对齐（`prefect_worker_identity.json`），否则等 15:10 的自动重启。15:10 之后才合进 main 的改动，在 15:05–21:00 内先跑 `active_work_check.py` 再重启，重启后跑 `backend/scripts/sync_worker_revision.py`，看到「worker 已是 HEAD」才算对齐。**
  - **(f) 回放批次（`replay_all_days`）进行中不要重启 worker，只重启后端可以。** 批次里两条 run 之间有几秒空档，`active_work_check` 会报空闲：11-27 16:35 的定时安全重启在回放进行中等到 16:42:10，就落进空档重启了后端。worker 在批次中途换版本，批次后面的 run 会全部因 manifest revision 不一致失败。后端重启不影响回放（11-27 16:38、16:42 两次后端重启，回放 run 0 失败，启动恢复按心跳保留在跑的 run）。`sync_worker_revision.py` 看到 `replay_all_days` 进程就跳过；等批次换策略或跑完再对齐。
- 吸收位置（D4）：`backend/app/core/deployment_identity.py`（`write_worker_identity` / `read_worker_identity`）、`backend/scripts/run_prefect_worker.py`（`_pin_application_revision` 启动时写身份文件）、`backend/scripts/replay_all_days.py`（`_assert_worker_revision_matches` 入队前拒绝）、`backend/scripts/sync_worker_revision.py`（`_replay_campaign_pids` 回放在跑时跳过）+ `deploy/launchd/com.wangao.ashare-sync-revision.plist`（工作日 15:10）、`backend/tests/test_worker_identity_sync.py`；证据提交 b75ca659。D3 见 `backend/app/engine/trading_costs.py`（259fcc1e）。
- 相关：L-224（中线亏损归因）、L-225（短线回放版本）、L-133（入场方式由策略声明）、L-068（跨进程 revision 一致）、L-163（辅助数据可见性按入库时刻核对）。

## L-231 负面事件回避过滤（减持/解禁/高质押）在中线选中池无稳定减亏效果；选中池 33 笔的「高质押毒区」被全市场对照否定

- 状态：active（否定性 FINDING，2026-11-27；长远目标 G1 关闭）。
- 适用：任何想给中线策略加「有减持公告就不买」「持有期内有解禁就不买」「质押比例高就不买」类回避过滤的想法。
- 口径：现役 25 条中线策略已平仓笔，同日同票去重（1784 笔，2025-11～2026-10），基准 EWALL.A 同持有期同成本；暴露用全市场 `holdertrade_de` parquet（2025-26 共 61407 条）、`share_floats.float_date`、`pledge_stats` 周频。
- 证据（`output/healthcheck-20261126/g1_negative_event_filter.py`）：
  - 减持：信号日前 30 天有任何减持公告的 329 笔超额 +2.07% vs 其余 +1.81%；前 90 天有 ≥0.5% 总股本减持的 373 笔 +3.41% vs +1.45%。命中组反而更好，逐月只有 6/11～6/12 个月更差（掷币）。剔除会让整体超额从 +1.86% 降到 +1.45%。
  - 解禁：持有窗口内有 ≥1% 解禁的只有 25 笔（1.4%），超额 +5.29%；≥5% 的 11 笔样本不足。
  - 质押：选中池里质押比例 ≥30% 的 33 笔超额 −1.5%、胜率 32%，分桶看 30-40 与 ≥40 两档都为负，逐月 4/4 更差，形态像毒区。但全市场对照（51 个周频快照、质押 ≥30 的 5079 个股票日 vs <5 的 49269 个，T+1 开盘买持 20 日）：高质押超额 −0.11% vs 低质押 −0.43%，高质押跑输低质押的月份 8/13。全市场不成立的「毒区」只在选中池 33 笔上成立，是小样本加选择效应（L-064 同一机理），不加过滤。
- 永久规则：**(a) 减持公告、解禁、质押比例三类「负面事件」对现役中线策略的票没有可用的回避价值，不要再以 30/60/90 天、0.5%/1%/5%、30%/50% 等阈值换参重测。(b) 选中池分桶出现「毒区」时，必须先做同一特征的全市场对照（同持有期、同基准）；全市场不成立的，一律判选择效应，不得落地为过滤器。**
- 相关：L-064（选中池 vs 全市场口径反转）、L-224（中线亏损是 beta）、L-230（去重后排序挑票不胜随机）、L-091（小样本 veto 翻案）。

## L-232 财报披露时点早晚（比去年同季提前/推迟）在选中池与全市场都不是可用信号；长远目标 G2 关闭

- 状态：active（否定性 FINDING，2026-11-27）。
- 适用：任何想用「披露比去年早 = 好消息、推迟 = 坏消息」给 SUE/EA/费用率等财报策略加过滤或排序的想法。
- 口径：11 条财报类中线策略已平仓笔去重 932 笔（pick 的 end_date/ann_date 配对去年同季 `stock_fina_indicator.ann_date`）；全市场对照 2025Q1～2026Q3 共 33371 个公告事件，T+1 开盘买持 20 日，基准 EWALL.A 同持有期同成本。
- 证据（`output/healthcheck-20261126/g2_disclosure_timing.py`）：
  - 选中池五档超额 +1.65 / +1.67 / +0.79 / +1.19 / +1.53，无单调性，逐月为正都在 3/5～3/6（掷币）。
  - 全市场五档超额 +0.25 / −0.30 / −0.21 / −0.42 / −0.19：只有「提前 ≥7 天」略正，但逐月为正 5/14，不稳定；其余四档几乎无差。
- 永久规则：**披露时点早晚在 A 股 20 日持有期内没有可交易的信息含量，不要再换窗口（5/7/10 天）或改成「比预约披露日提前」重测；财报策略的信息全部在数字本身（SUE/G/放量），时点维度已关闭。**
- 相关：L-224（中线 alpha 现状）、L-230（排序挑票不胜随机）、L-231（负面事件回避无效）。

## L-233 机构调研热度作为中线叠加分层无信号：全市场被调研越多的股票 20 日超额越差，选中池四档无单调；长远目标 G3 关闭

- 状态：active（否定性 FINDING，2026-11-27；与 §105 「调研激增」独立事件否决一致，本条补齐叠加/过滤口径）。
- 适用：任何想用「近 30 天接待机构家数」给现役中线策略加分、过滤，或作为独立中线信号的想法。
- 数据：`output/research/sprint4/stk_surv/*.parquet`（经网关缓存的全市场 stk_surv，2025-01～2026-10 共 422 个日历日、287557 条去重机构次数；2023-10 起基本完整，2022 缺）。`institutional_surveys` 库表 2026 年前只有十几只股票，是入库范围问题，不是上游缺数——研究用缓存即可，不必回填库表。
- 证据（`output/healthcheck-20261126/g3_survey_overlay.py`，基准 EWALL.A 同持有期同成本）：
  - 选中池去重 1784 笔，按信号日前 30 天机构家数分四档：0 家 超额 +2.00（10/12 月为正）、1-9 家 +2.65、10-29 家 −1.63（1/6）、≥30 家 +1.21（3/4）。无单调，中间档最差而顶档回正，是噪声形态。
  - 全市场对照（25 个快照日、136902 个股票日，T+1 开盘买持 20 日）：0 家 −0.61、1-9 家 −1.21、10-29 家 −1.07、≥30 家 −0.65。被调研的股票一律跑输没被调研的，逐月为正 3～5/12。机构关注是已反应信息，20 日持有期内只剩反转。
- 永久规则：**(a) 机构调研（家数、激增、基金/券商占比）在 20 日中线口径下没有正向信息，作为加分/过滤/独立信号三种用法都已否决，不再换阈值重测。(b) 「上游有全历史、库表只有一点」的数据先用研究缓存验证，有信号再回填库表；没信号就不要为它做回填工程。**
- 相关：§105（2026-10-19 独立事件三版否决）、L-230（中线排序挑票不胜随机）、L-231（负面事件回避无效）、L-232（披露时点无信号）。

## L-234 多策略同推票的敞口上限（1/k 降权、剔除 k≥3/≥5）不能改善中线逐月为正的月份数；负超额月份是全体信号的共同下跌，不是集中度

- 状态：active（否定性 FINDING，2026-11-27；长远目标队列第 3 条关闭）。
- 适用：任何想在中线出票层对「同日被多个策略推荐的票」限仓、降权或剔除以求稳定超额的想法。
- 口径：现役 25 条中线策略近 12 个月已平仓笔，同日同票去重 1754 笔，按同推策略数 k 分布 1:1293、2:316、≥3:145；信号日等权组合，基准 EWALL.A 同持有期同成本。
- 证据（`output/healthcheck-20261126/g4_overlap_cap.py`）：基线逐月为正 7/12；1/k 降权 6/12；1/√k、k≥3 降为 1/k、剔除 k≥3、剔除 k≥5、只留 k=1 全部仍是 7/12，负的五个月（25-11、26-02、26-08、26-09、26-10）在每种权重下都为负，10 月只从 −2.2 收到 −1.2～−1.5。滚动超额从 +1.86 降到 +1.34～+1.75，没有一种方案同时不降超额又多一个正月。多推票本身超额更高（k=3 +8.96、k=5 +4.81），L-227 已记其在 10 月是高 beta 票，但剔掉它们换不来逐月稳定。
- 永久规则：**(a) 同推策略数不是中线组合的风险开关，不要再在出票层按 k 设上限或降权；账户层面按去重「每票一份」计量即可（L-227）。(b) 目标第二项「逐月为正 ≥8/12」目前差的一个月不能靠调权重补，只能靠策略去留（独有信号为负的三条，队列第 4 条）或等样本累积。**
- 相关：L-224（10 月亏损是 beta）、L-227（去重口径）、L-230（去重后排序挑票不胜随机）。

## L-235 SUE 质量轴五条变体：全期去重口径下只有它们推的票 86 笔、扣费净合计 +238%，去掉会少赚，五条与基线一起留在现役

- 状态：active（DECISION，2026-11-27 夜按全期证据定稿；SUE 家族日频 6 条）。
- 适用：中线 SUE∩放量家族质量轴变体（mid-sexp-sue-vol、mid-ocfs-sue-vol、mid-qn-sue-vol、mid-curr-sue-vol、mid-sue-td-vol）的去留；家族内变体单条独有样本很小时怎么判。
- 口径（`output/research/fullhist-retire-20261127/`，`build.py` → `all.pkl`，`audit.py`、`joint.py`、`yearly.py` 及同名 .txt；交叉核对 `output/fullhist-20261127/sue_variants_long.py`）：信号日 2022-04 起；2022-04～2025-09 用研究回测逐笔，2025-10 起用生产选股文件（全部为 replay）。净收益扣 0.07% 往返税费，基准 EWALL.A 同信号日同持有期扣 0.07%。用户每只票只买一份（L-227），五条的贡献 = 同日同票不在其余现役策略里的票。区间按信号日聚类自助 95%。
- 证据：
  - 去重总账：现役 18 条 6113 笔，扣费净合计 +10543%、超额合计 +2024%；加上五条 6199 笔，+10781%、+2099%。去掉五条少 86 笔、净 −238pp、超额 −75pp。
  - 五条合起来相对 18 条的独有票：86 笔，净合计 +237.7%（每笔 +2.76% [−0.69,+6.42]），超额合计 +75.2%（每笔 +0.87% [−1.95,+3.85]），超额正月 7/14，信号日 34，最大单日占 10%。研究段 69 笔净 +172.8%、超额 −16.6%；生产段（replay）17 笔净 +65.0%、超额 +91.8%，其中一天占 53%。分年超额 2022 −0.96%/笔（34 笔）、2023 −1.42（12）、2024 +4.58（14）、2025 −3.26（10）、2026 +5.84（16）。
  - 单条相对其余全部现役的独有票只有 1～12 笔（sue-td 2、sexp 2、ocfs 2、qn 1、curr 12），逐条不可判；相对最终 29 条留一法合起来 84 笔、净 +254.5%、超额 +94.9%。
- 永久规则：
  - **(a) SUE 家族日频保留基线 mid-sue-accel-vol 与五条质量轴冠军（`SUE_LADDER_CHAMPIONS` 6 条），其余 35 条在 `SUE_LADDER_DEMOTE_REASONS`。**
  - **(b) 去留看全期（2022-04 起）独有信号扣费后合计是否为正，单看近 12 个月不算数。**
  - **(c) 家族内变体单条独有票只有个位数时，按家族合起来算它们相对其余现役的独有票，不逐条判；超额正负与集中度一并报。**
- 吸收位置：`backend/app/services/midterm_service.py`（`SUE_LADDER_CHAMPIONS`、`sue_ladder_rejected_rows` 标题 41→6）、`backend/tests/test_midterm_api_fields.py::test_sue_ladder_daily_pool_is_baseline_only`、`CLAUDE.md` 策略治理。
- 相关：L-238（同批全期复核）、L-197、L-227、L-229、L-234。

## L-236 主线相对强度龙头按现行规则重建回放：全期扣费超额 +0.98%/笔、三窗中两窗为正，W3 转负且超额靠少数大涨日，保留观察

- 状态：active（DECISION，2026-11-27；保留，不改 yaml）。
- 适用：`sector-relative-strength-leader` 的去留判断；任何引用 10-19 旧批次（指纹 336ab4dc）数字评估该策略的说法。
- 口径（L-225(a)）：现行代码 cc84d6df 重建的 historical_replay 批次 `recon-v1-d1c23849…`（attempt-tag `rebuild-sector-relative-strength-leader-v20261127c`，cohort 4d8b22c4d6a7），信号日 2025-10-20～2026-11-26 共 270 个交易日全部 completed。已买入已结算、同日同票去重 94 笔，出票的信号日 51 天（其余日子被弱市停出等硬门挡掉）。净收益 = `executed_return`（已含引擎滑点）− 0.07% 税费；基准 EWALL.A 信号日 T+1 起同持有日数、同扣 0.07%（`market_benchmark.holding_benchmark_return`）。三窗按日历预先划定（同 L-226）。区间是按信号日整日重采样的 95% bootstrap。
- 证据（`output/research/short-replay-rebuild-20261127/eval.py`，结果 `eval.txt`、`top_days.txt`）：
  - 全期：净均 +1.41%、中位 +1.57%、胜率 66%，合计 +132.6pp；超额均 +0.98%（区间 −0.52～+2.72），合计 +92.0pp；均持有 2.4 日，每持有日净 +0.58%。
  - 三窗超额：W1（25-10～26-03，39 笔）+0.58、W2（26-04～07，33 笔）+2.32、W3（26-08～11，22 笔）−0.31（区间 −2.22～+1.04）。三窗区间都跨 0。
  - 逐月：n≥3 的 10 个月里超额为正 6 个；26-07、26-09、26-11 为负。
  - 集中度：笔数最多的 5 天只占 16%，但超额最高的 3 天（26-06-23 +63.3pp，其中 603061 一笔 +43.2%；25-12-05；25-11-04）去掉后超额合计变成 −11.0pp。
  - 实盘段（live_forward 12 笔，横跨多个指纹）超额 −0.16%，不能代表现行规则（L-225）。
- 判断：全期扣费净收益与超额都为正，去掉会减少利润，保留。证据强度弱：超额来自少数大涨票，W3 已转负。
- 永久规则：
  - **(a) 短线动量类策略的超额常由少数右尾票决定；汇报时必须同时给「去掉超额最高 3 个信号日后的合计」，这一项为负时结论写成「靠右尾、证据弱」，不写成「稳定跑赢」。**
  - **(b) 该策略后续复核只看现行指纹的回放 + 同指纹实盘；W3 之后再累积一个窗口（约 4 个月）仍为负时，再评估退役。**
- 吸收位置：最新已验证短线回放 cohort（`rolling_r12.short_replay_coverage_end_by_strategy`、巡检 `formal:short_replay_version`）；重建脚本 `output/healthcheck-20261126/rebuild_v2.sh`。
- 相关：L-225（回放须随改版重建）、L-226（出场参数不再调）、L-221（相对强度因子已证伪，本条只评估现役策略整体，不重开因子挖掘）。

## L-237 炒股养家按现行规则重建回放：全期扣费超额 +1.15%/笔，但 W3 显著为负（区间不跨 0），超额靠 3 个大涨日，保留并列为退役候选

- 状态：active（DECISION，2026-11-27；保留，不改 yaml；列入退役候选，下次复核见规则 (b)）。
- 适用：`chao-gu-yang-jia-skill` 的去留判断；L-131 三窗全达标的旧结论（已 retired）不再代表现行规则。
- 口径：同 L-236。现行代码 32ebdd01 重建（与 cc84d6df 只差中线改动，短线指纹相同）的批次 `recon-v1-a94383cb…`（attempt-tag `rebuild-chao-gu-yang-jia-skill-v20261127c`，cohort 68564d1bc7b6），270 个交易日全部 completed。去重 75 笔，出票的信号日 40 天。
- 证据（`output/research/short-replay-rebuild-20261127/eval.txt`、`top_days.txt`）：
  - 全期：净均 +1.51%、中位 +0.49%、胜率 56%，合计 +113.0pp；超额均 +1.15%（区间 −1.00～+3.45），合计 +85.3pp；均持有 2.9 日，每持有日净 +0.53%。
  - 三窗超额：W1（32 笔）+2.77、W2（23 笔）+1.47、W3（20 笔）−1.96（区间 −3.91～−0.14，唯一不跨 0 的窗）；W3 净均 −2.12%、胜率 40%。
  - 逐月：n≥3 的 12 个月里超额为正 5 个；26-07 起 26-07、26-08、26-09、26-10 连续四个月为负。
  - 集中度：笔数最多的 5 天占 20%；超额最高 3 天（26-05-15 的 002169 +34.5%、25-11-27 的 603327 +36.8%、26-02-05 两笔 +26.4%/+12.3%）去掉后超额合计 −35.6pp。
  - 实盘段 6 笔超额 −3.94%，跨指纹，只作旁证。
- 判断：按全期扣费净收益和超额为正保留；但近 4 个月连续为负且 W3 区间不跨 0，是现役短线里最弱的一条。
- 永久规则：
  - **(a) 「全期为正」与「近窗显著为负」同时出现时，保留并列为退役候选，不立即退役，也不靠调参救（出场方向已按 L-226 关闭）。**
  - **(b) 2027-01 底按现行指纹回放 + 同指纹实盘复核：26-08 之后的超额合计仍为负且区间不跨 0，即退役。**
- 吸收位置：同 L-236。
- 相关：L-236（同批重建）、L-225、L-226、L-131（旧三窗结论，已 retired）。

## L-238 中线退役全期复核：11-26/11-27 退役的 11 条里 6 条独有信号全期扣费合计为正，连同 SUE 五条恢复现役（18→29）；去留看全期，不看近 12 个月

- 状态：active（DECISION，2026-11-27 夜执行；中线现役 18→29）。
- 适用：任何中线策略的退役或恢复判断；复核以往只用近 12 个月或 LIVE 窗口做出的退役。
- 口径（`output/research/fullhist-retire-20261127/`：`build.py` 生成 `all.pkl`，`audit.py`、`joint.py`、`final.py`、`yearly.py`、`live.py` 及同名 .txt）：信号日 2022-04 起。2022-04～2025-09 用研究回测逐笔（W0/W00/W1/W2），2025-10 起用生产选股文件结算（replay 与 live 分开；三条深跌策略用 rolling_r12 现行代码重放的选股文件）。净收益扣 0.07% 往返税费；基准 EWALL.A 同信号日同持有期扣 0.07%。用户每只票只买一份（L-227），策略的贡献 = 独有票（同日同票没有其他现役策略推荐）。区间按信号日聚类自助 95%。
- 证据（独有票相对最终 29 条中其余策略，留一法）：
  - SUE 五条合起来 84 笔，净合计 +254.5%，超额合计 +94.9%（详见 L-235）。
  - `mid-repurchase-incentive-dip`：182 笔，净合计 +921%（每笔 +5.06% [+3.19,+6.85]），超额合计 +424%（每笔 +2.33% [+1.01,+3.75]），正年 5/5；研究段 115 笔 +599%，rolling 67 笔 +322%。11-26 退役理由「LIVE 仅 4 笔」是样本不足，不是负证据。
  - `mid-earnings-accel-dip`：196 笔，净 +264%，超额 −41%；研究段 135 笔 +490%，rolling 61 笔 −226%（2026 年 −207）。全期为正、生产段为负，是恢复里最弱的一条。
  - `mid-forecast-beat`：666 笔，净 +998%，超额 −132%（每笔 −0.20% [−1.86,+1.45]）；研究段 304 笔 +318%，replay 354 笔 +775%，live 8 笔 −96%。
  - `mid-sales-exp-drop`：483 笔，净 +413%，超额 +21%；研究段 +308%，replay +105%。
  - `mid-dividend-increase-vol`：191 笔，净 +520%，超额 +15%，正年 5/5；研究段 +512%，replay 48 笔 +8%（超额 −91%）。
  - `mid-forecast-preincrease-underreact-vol`：142 笔，净 +174%，超额 −331%（每笔 −2.33% [−4.08,−0.39]）；详见 L-229。
  - 维持退役（独有票全期扣费合计为负，相对 23 条）：`mid-earnings-accel` 361 笔 −712%（live 35 笔 −609%）、`mid-fina-exp-drop` 412 笔 −220%（replay 178 笔 −544%）、`mid-turn-days-vol` 254 笔 −193%、`mid-ea-cas-vol` 84 笔 −27%、`mid-sector-dip-stabilize` 27 笔 −4%（超额 +29%，样本不足）。
  - 去重总账（每票一份）：18 条 6113 笔，净 +10543%，超额 +2024%；29 条 8071 笔，净 +13842%，超额 +1941%。按生产结算的 0.27% 成本：29 条 +12227%，18 条 +9320%。分段：研究段 18 条净 +7352%、29 条 +9762%；生产段 18 条 +3191%、29 条 +4080%。代价是每笔超额从 +0.33% 降到 +0.24%（生产段 +1.43% → +0.88%），多出的净收益有相当部分是市场 beta，熊市回撤会更深。
- 永久规则：
  - **(a) 中线策略去留看全期（2022-04 起，研究逐笔 + 生产选股文件）独有信号扣费后净收益合计是否为正；单看近 12 个月或 LIVE 窗口不算数。合计为正即去掉会少赚，不退役。**
  - **(b) 同时报独有超额、研究段/生产段、分年；净为正、超额为负的策略照留，但列为观察项，并在汇报里写明收益主要来自 beta。**
  - **(c) 单条独有票只有个位数时按家族合起来判断，不逐条判。**
  - **(d) 恢复只需移出 `*_DEMOTE_REASONS`：定义、回测指标与历史选股一直保留，replay 历史已在。**
- 吸收位置：`backend/app/services/midterm_service.py`（`SUE_LADDER_CHAMPIONS` 6 条；`NON_SUE_CULL_PROTECTED` 加入恢复的 6 条；`NON_SUE_NEAR_DUP_DEMOTE_REASONS` 里 `mid-turn-days-vol`、`mid-ea-cas-vol` 改为全期理由）、`backend/tests/test_midterm_api_fields.py`、`test_midterm_event_dip.py`、`test_midterm_forecast.py`、`test_earnings_accel_sort.py`、`README.md`、`CLAUDE.md`。
- 相关：L-224（规则 (b) 按本条改写）、L-229、L-235、L-227、L-096、L-240（更早退役的 57 条按同一口径复核）。

## L-239 QVIX 上游 optbbs 2026-11-19 起停止更新；QVIX50/QVIX300 改用 teajoin 期权日行情按 CBOE VIX 方法计算，断档期间恐慌出清没有漏掉或错出推荐

- 状态：active（FIX，2026-11-28 凌晨）。
- 适用：`index_daily` 的 QVIX* 序列、`market_trend.mkt_qvix50_chg5`、`rsi6-capitulation` 的 QVIX 尖峰门。
- 证据（`output/qvix_probe/`）：
  - AkShare `index_option_*_qvix` 全部读 `http://1.optbbs.com/d/csv/d/k.csv`。该文件 Last-Modified 停在 2026-11-19 00:50（北京时间 08:50），最后一行 2026-11-19 全空；分钟文件 `vix50.csv` 等停在 11-19 15:00（北京时间），只有 9:30 一个值。optbbs 网页自己读的也是这些文件，没有新地址或新接口。
  - 计算口径对照 optbbs 原值（2025-09-15 至 2026-11-18，teajoin `opt_daily` 结算价、含分红调整合约、剩余 ≥1 天的两个到期月插值到 30 天、SHIBOR 1 个月）：QVIX50 近半年平均绝对误差 0.36 点、相关系数 0.965、五日涨幅相关系数 0.87；QVIX300 误差 0.53 点、相关系数 0.92。全期最大误差在到期周（2026-03-23 原值 42.16、计算 23.15），原值的到期周尖峰日频结算价算不出来。五日涨幅 >25% 的尖峰日：原值 8 天，计算 7 天，重合 4 天。
  - 补数后 QVIX50 五日涨幅：11-19 +5.3%、11-20 +21.0%、11-23 +13.2%、11-24 +5.9%、11-25 +8.9%、11-26 +2.7%、11-27 +15.0%，没有一天超过 25%。
  - 断档期间（11-19～11-27）当天 QVIX 不在库里，`qvix_chg5_by_dates` 不返回该日，`mkt_qvix50_chg5` 记 0，尖峰门不触发，策略只按价格门出票（与代码注释一致，不用旧值）。7 个交易日的 formal run 只有 11-19 出票 5 只，全部来自价格门（RSI6=19.50，「RSI6超卖+跌停家数占优」），用补后的值重算结论不变。没有漏掉或错出的推荐。
- 永久规则：
  - **(a) QVIX50.SH / QVIX300.SH 每天先取 optbbs，optbbs 没有的交易日由 `qvix_calc.py` 计算补上（`ensure_qvix_daily` 内完成，21:10 日更不用改）。计算值和原值不是同一序列，研究 QVIX 尖峰阈值时要知道 2026-11-19 起换了来源。**
  - **(b) QVIX300IDX.SH（中金所股指期权）没有计算来源，停在 2026-05-29，不要用于生产。**
  - **(c) 21:10 时 teajoin 当日 `opt_daily` 还没出的话当天不写，次日补上；这种情况下当天尖峰门不触发。**
- 吸收位置：`backend/app/services/datasource/qvix_calc.py`、`backend/app/services/datasource/qvix.py`（`_fill_from_option_chain`）、`backend/tests/test_qvix_calc.py`、`backend/tests/test_qvix_datasource.py`、`README.md`。
- 相关：L-205（QVIX 尖峰门的研究依据）。

## L-240 更早退役的 57 条中线按全期独有信号复核：14 条去掉会少赚，恢复现役（29→43）；候选之间互相重叠，要迭代判断

- 状态：active（DECISION，2026-11-28 凌晨执行；中线现役 29→43）。
- 适用：任何「一批退役策略按独有信号复核、批量恢复」的判断；中线现役集合扩大后复核独有贡献。
- 口径（`output/research/fullhist-retire-20261127/`：`build_ext.py` 生成 `all_ext.pkl`，`audit2.py`/`audit2.txt`/`audit2.json`、`retired57_table.md`、`audit3.py`/`audit3.txt`）：同 L-238，信号日 2022-04 起，研究逐笔 + 生产选股文件，扣 0.07% 往返税费，基准 EWALL.A 同持有期。另报按生产结算 0.27% 总成本的净收益（每笔再减 0.20%）。范围是 `RETIRED_STRATEGIES` 里全部 57 条中线（SUE∩质量 35 条 + 非 SUE 近重复/弱尾 22 条）。
- 退役原因核对：57 条当初都是收益或近重复比较（近 12 个月 R12、PF、Jaccard、LIVE 均值），没有数据源不可用或未来数据原因。`mid-incentive-underreact` 独有 0 笔，按「与现役信号完全重复」不恢复。
- 恢复规则：收益原因退役，独有净合计 >0，且 0.27% 费用下仍 >0。候选之间互相重叠（略增三兄弟、资产负债表三兄弟、SUE 质量轴几十条几乎同票），逐条相对现役 29 条算会重复计入同一批票。做法是先把全部合格候选放进去，每轮去掉「相对其余现役+候选」0.27% 下独有合计最差且 ≤0 的一条，直到剩下的每条都为正。剔除顺序：tad-vol、etd-vol、itc-sue、forecast-preincrease，之后是 24 条独有 0～1 笔的 SUE 变体。
- 证据（单独相对 29 条的独有票 → 迭代后相对 43 条其余的独有票）：
  - 恢复：`mid-forecast-slight` 290 笔 +803%（超额 −319%）→ 119 笔 +240%；`mid-forecast-turnaround` 222 笔 +623%（超额 −199%，生产段 23 笔 −5%）；`mid-forecast-slight-vol` 221 笔 +557% → 89 笔 +232%；`mid-forecast-slight-underreact` 205 笔 +433% → 107 笔 +46%（超额 −372%，0.27% 下 +24%，最弱）；`mid-forecast-preincrease-vol` 200 笔 +421%（超额 −81%）；`mid-ncs-td-vol` 122 笔 +272% → 111 笔 +255%；`mid-repurchase-underreact` 55 笔 +244%（超额 +56%）；`mid-tad-etd-vol` 325 笔 +134% → 315 笔 +121%（研究段 +210%、生产段 139 笔 −76%，0.27% 下 +58%）；`mid-smallcap-dividend-weekly` 68 笔 +63%（超额 +48%，全在生产段）；SUE 五条 `mid-udp-sue-vol`、`mid-ocf-sue-vol`、`mid-ocsd-sue-vol`、`mid-roa-sue-vol`、`mid-trps-sue-vol` 各 1～4 笔，合起来相对其余 38 条 18 笔 +161%、超额 +48%，全在研究段（按 L-238 (c) 家族合起来判断为正）。
  - 不恢复：`mid-repurchase-plan` 153 笔 +24%，0.27% 下 −6%；`mid-forecast-preincrease` 89 笔 +111%，与预增放量版重叠后 36 笔、0.27% 下 −0.3%；`mid-tad-vol`、`mid-etd-vol` 单独 +103%/+132%（生产段都为负），与 tad-etd-vol 重叠后 −64%/−10%；其余 25 条 SUE 变体重叠后独有 0～1 笔；独有合计本来就为负的有 `mid-fina-exp-drop` −488%、`mid-earnings-accel` −410%、`mid-fa-turn-vol` −394%、`mid-fa-td-vol` −188%、`mid-turn-days-vol` −176%、`mid-etd-fa-vol` −118%、`mid-sue-accel` −90%、`mid-ea-cas-vol` −40% 等。仍退役的 43 条合起来相对现役 43 条：1903 笔，净 −1826%。
  - 去重总账（每票一份，0.07% / 0.27%）：29 条 8071 笔，净 +14182% / +12567%，超额 +2070%；43 条 9578 笔，净 +17220% / +15305%，超额 +1030%。分段（笔数、净、超额）：2022-23 年 29 条 2623 笔 −106%、−2404%，43 条 3164 笔 +426%、−3099%；2024-25 年 2922 笔 +10149%、+1656% → 3521 笔 +12465%、+1433%；2026 年 2526 笔 +4138%、+2818% → 2893 笔 +4330%、+2696%。
  - 代价：净收益合计多 +3038%，超额合计少 1040%，每笔超额从 +0.26% 降到 +0.11%。多出来的票主要是 beta，2022-23 年熊市的超额更差。新恢复的大头（略增、扭亏、预增放量）收益集中在研究段，生产段每条只有 1～67 笔、合计接近 0。
  - 恢复后现役 43 条里，有 10 条相对其余 42 条的独有合计 ≤0 或为 0 笔（如 `mid-sue-accel-vol` 19 笔 −80%、`mid-forecast-beat-underreact` 14 笔 −60%、`mid-fina-exp-vol` 0.27% 下 −24%、`mid-sexp-sue-vol`/`mid-incentive-vol`/`mid-repurchase-plan-underreact` 0 笔）。这是同簇互相覆盖，不是这些策略本身亏；按「去掉会不会少赚」本轮不据此退役，见规则 (c)。
- 永久规则：
  - **(a) 批量复核退役策略时，候选之间的重叠必须迭代处理：所有恢复项都要满足「相对其余现役 + 其他恢复项」独有合计在 0.27% 费用下为正，不能只相对旧现役集合逐条判。**
  - **(b) 恢复门槛同时看 0.07% 和 0.27% 两种成本；扣真实成本后不赚的（如 `mid-repurchase-plan`）不恢复。**
  - **(c) 现役集合扩大后，老现役的留一法独有贡献会因同簇覆盖变成 ≤0，这只说明它与新成员重叠，不是退役依据。同簇要缩减时，比较的是「留哪一条」的组合总账，不能对每条单独做留一法后一起删。**
  - **(d) 汇报必须同时给去重总账的净收益和超额，以及 2022-23 熊市段；净收益涨、超额跌时写明多出的是 beta。**
- 吸收位置：`backend/app/services/midterm_service.py`（`SUE_LADDER_CHAMPIONS` 11 条；`NON_SUE_CULL_PROTECTED` 加 9 条；仍退役的 `mid-repurchase-plan`、`mid-forecast-preincrease`、`mid-incentive-underreact`、`mid-tad-vol`、`mid-etd-vol`、`mid-fa-td-vol`、`mid-etd-fa-vol`、`mid-fa-turn-vol` 改为全期理由）、`backend/app/services/strategy_data_readiness.py`（7 个恢复 kind 声明数据依赖）、`backend/tests/test_midterm_api_fields.py`、`backend/tests/test_forecast_slight_pick_flow.py`、`README.md`、`CLAUDE.md`。
- 相关：L-238、L-235、L-224、L-227。

## L-241 新中线 mid-unlock-dip：大比例解禁落地且解禁前已跌，独有信号全期扣费为正，上线（43→44）

- 状态：encoded（DECISION，2026-11-28 上线）。
- 适用：中线新增独有信号；任何读 `share_floats` 出信号的策略。
- 定义（预注册，参数未调）：解禁日落在（上一交易日, 信号日] 的票，同一解禁日全部股东合计占总股本 ≥5%（按代码、解禁日、股东、解禁股数去重后合计），且信号日收盘前 20 日复权跌幅 ≥10%；流动性同 `_liq_ok`，剔除北交所；按解禁比例降序，每日前 5，次日开盘买，持 20 日。
- 证据（`output/mid-newsignal-20261127/`：`cands4.py`、`n1_sens.py`、`n1_detail.py`、`ev2.py`、`summary_newbase.csv`、`报告v2_新基线复算与新方向.md`；基线为中线研究员的 `output/research/fullhist-retire-20261127/all_ext.pkl`，现役 29 条）：
  - 全期 511 笔，相对现役独有 504 笔；独有部分扣 0.07% 净合计 +1503%，0.27% 下 +1402%；每笔超额（EWALL.A）+1.16%，区间 [+0.01, +2.29]；三段 2022-23 +0.65、2024-25 +1.84、2026 +1.18。扣同日同跌幅（r20 ±5 个百分点）对照后剩 +1.13% [+0.08, +2.15]，三段 +0.74/+1.74/+0.98。
  - 对照：同样解禁但不要求先跌 −0.03；解禁前上涨 −0.67。12 组敏感性（比例 3/5/10% × 跌幅 5/10/15/20%）超额与剩余超额全为正，跌得越深越强。
  - 风险：胜率约 46%，中位超额 −0.89%，去掉最好的 5 个信号日每笔超额降到 +0.51%；最差一笔 −46.8%；2026 段绝对净合计 −43%。§282 绝对收益卡不达标（近 12 个月 PF 1.15，且 2022-04 前无数据只有 5 段），卡片如实写 `pass: false`。
- 可见性核对（生产库 `share_floats.created_at`，2026-10-18 起至 11-27 每个解禁日）：已过解禁日的 254 行解禁记录全部在解禁日 21:30 前入库；其中合计 ≥5% 的 84 个事件最短提前 35 小时、中位 464 小时入库。历史段公告日中位早于解禁日 12 天，只保留「公告严格早于解禁日」的 491 笔结果不变（超额 +1.28、剩余 +1.18）。
- 生产段回放（`origin=replay`，2025-10-20～2026-11-27，271 个交易日 0 失败，`output/mid-newsignal-20261127/deploy/prod_seg.py`）：出票 113 笔，已平仓 99 笔，生产 0.27% 费用下净合计 +78.7%、每笔 +0.79%、胜率 43%，每笔超额（EWALL.A）+1.39%；相对生产 picks 目录其他中线策略独有 98 笔，净合计 +90.6%、每笔超额 +1.44%。与研究逐笔对比：研究同期 103 笔，回放平仓 99 笔全部在研究名单内（差的 4 笔里 600961、300547 是同一只票前一次推荐仍在持有、被生产「已持有剔除」去掉；002309、002217 两笔原因未查），同票收益差中位 −0.2 个百分点。月度波动大：2026-09 −94%、2026-10 −153%（合计）。
- 永久规则：
  - **(a) 解禁日历是未来日期表，数据就绪不能按 MAX(日期) 判（有排到 2035 年的长期限售）。改看信号日后 30 天内的解禁条数（平常 165～340 条，少于 30 条视为停更）。**
  - **(b) `share_floats` 同一笔解禁会因公告日不同重复入库，也会被东财/小石各写一行（`holder_name` 带 `eastmoney:` / `xiaoshi:`，同一限售类型、同一股数、同一比例）。合计前必须按（代码、解禁日、去掉来源前缀的股东或限售类型、解禁股数）去重；两个来源只要代码、解禁日、股数和比例相同就只计一次。不同股东（无来源前缀）同一天的解禁仍然相加。**
  - **(c) 本策略收益靠少数大涨票，不能因为近期几笔亏损或胜率低单独退役；去留按 L-238 全期独有口径。**
- 吸收位置：`backend/app/services/share_float_ratio.py`、`backend/app/services/midterm_service.py`（`STRATEGIES["mid-unlock-dip"]`、`unlock_dip_candidates`、`generate_picks` 分支、`annotate_pick`、`NON_SUE_CULL_PROTECTED`）、`backend/app/services/unlock_filter.py`、`backend/app/services/feature_builder.py`（`_sum_float_ratio`）、`backend/app/services/strategy_data_readiness.py`（`share_float_calendar`）、`backend/scripts/midterm/unlock_dip_onboard_metrics.py`、`backend/app/services/midterm_backtest_metrics.json`、`backend/tests/test_midterm_unlock_dip.py`、`backend/tests/test_share_float_ratio.py`、`README.md`、`CLAUDE.md`。
- 相关：L-238、L-240、L-231、L-228、L-242。

## L-242 「已知的供给压力」事件只在事件前已被打下来时有超额，必须按「事件 × 前 20 日涨跌」两维评估并报同跌幅对照

- 状态：active（研究规则，2026-11-28）。
- 适用：解禁、减持、坏消息预告这类提前可知的利空事件做买入信号的研究。
- 证据（`output/mid-newsignal-20261127/summary_newbase.csv`、`cands4.py`、`cands5.py`、`n3_sens.py`，独有笔、0.07% 费用、EWALL.A 超额）：解禁 ≥5%：不先跌 −0.03，先跌 ≥10% +1.16，同跌幅对照后剩 +1.13；减持 ≥1%：先跌 ≥10% +0.71，剩 +0.54（2001 笔，区间下沿贴 0）；坏消息预告：不先跌 −2.12，先跌 ≥15% +2.31，剩 +1.23（区间跨 0）。
- 永久规则：**这类事件不单看事件本身；必须同时给「不先跌」「先跌」两组以及同日同跌幅对照后的剩余超额，剩余超额区间跨 0 的只做观察。L-231 的「减持/解禁/质押回避过滤」结论不变，这里是买入方向，二者不矛盾。**
- 吸收位置：本条；`mid-unlock-dip`（L-241）。减持先跌、坏消息预告先跌两条仍为观察项。
- 相关：L-231、L-241、L-222。

## L-243 回购预案叠加内部人增持没有增量超额，三段全负

- 状态：active（已证伪方向，2026-11-28）。
- 适用：回购、增持类「内部人双重确认」组合信号。
- 证据（`output/mid-newsignal-20261127/cands4.py` N2，`summary_newbase.csv`）：回购预案公告且前 60 天内重要股东/高管增持，独有 230 笔，每笔超额 −1.53% [−2.80, −0.34]，三段全负，同跌幅对照后 −1.15。
- 永久规则：**不再挖「回购 + 增持」双重确认；回购相关的独有信号只剩回购上限 ≥2 倍市值一档在观察。**
- 吸收位置：`CLAUDE.md` 已证伪方向。
- 相关：L-222、L-223。

## L-244 独有信号判定必须用生产逐笔基线，不能用研究脚本重建的现役名单

- 状态：active（研究规则，2026-11-28）。
- 适用：任何「相对现役独有」的新策略或退役复核。
- 证据：研究脚本重建的中线现役推荐与生产推荐重合度很低（分红增长一条约 1%）。换成 `output/research/fullhist-retire-20261127/all_ext.pkl`（研究逐笔 2022-04～2025-09 + 生产结算 2025-10 起）后，回购上限 ≥2 倍档独有笔数从 114 降到 92，2026 段从 18 笔降到 7 笔。
- 永久规则：**独有判定的基线一律用现役策略的生产逐笔（生产段）加中线研究员维护的研究逐笔（研究段），并写明基线文件和现役条数；自己重建现役名单的结果不能用于去留。**
- 吸收位置：本条。
- 相关：L-238、L-240、L-241。

## L-245 恐慌出清（RSI6+QVIX）按现行规则重建回放：全期扣费超额 +0.63%/笔，但只有 7 个信号日、超额全部来自 2 天，保留并列为样本不足观察项

- 状态：active（DECISION，2026-11-28；保留，不改 yaml）。
- 适用：`rsi6-capitulation` 的去留判断；任何用它 2026-11-19 起 5 笔实盘下结论的说法。
- 口径（L-225(a)，同 L-236）：现行代码 08b06a98 重建的 historical_replay 批次（attempt-tag `rebuild-rsi6-capitulation-v20261127`，cohort 875ed077ddd8），信号日 2025-10-20～2026-11-26 共 270 个交易日全部 completed；加 2026-11-19 起 live_forward。已买入已结算、同日同票去重 35 笔（回放 30 + 实盘 5）。净收益 = `executed_return` − 0.27%；基准 EWALL.A 信号日 T+1 起同持有日数、同成本。
- 证据（`output/healthcheck-20261126/g6_short_current_version.py --tag v20261127`，结果 `g6_rsi6.txt`）：
  - 全期：净均 +1.10%、中位 +4.52%、胜率 60%；超额均 +0.63%，合计 +22.0pp。回放段 30 笔超额 +1.10%，实盘段 5 笔 −2.22%。
  - 逐月（n≥3）超额为正 3/5：26-03 +0.4、26-05 +6.3、26-07 +3.4 为正；25-11 −1.9、26-11 −2.2 为负。
  - 集中度：全部 35 笔只落在 7 个信号日（恐慌日本来就稀），超额最高两天 26-05-12（5 笔 +31.5pp）与 26-07-20（5 笔 +16.9pp）合计 +48.4pp，去掉后全期超额合计 −29.9pp。
  - 出场分布：止盈 19（gap 10 / hit 9）、止损 12（hit 8 / gap 4）、到期 4。
- 判断：全期扣费净收益与超额为正，保留；但 7 个信号日里 2 天决定全部超额，样本量远不足以判定规则有效，与 L-236(a) 的「靠右尾、证据弱」同类。
- 永久规则：
  - **(a) 恐慌日策略的样本按信号日数计，不按笔数计；信号日 < 20 天时不下「有效/无效」结论，只报保留观察。**
  - **(b) 复核只用现行指纹回放 + 同指纹实盘；累积到 20 个信号日（按近一年频率约需再等 12～18 个月）后再评估去留。**
- 吸收位置：`rolling_r12.short_replay_coverage_end_by_strategy`（巡检 `formal:short_replay_version` 对 rsi6 应转绿）；`output/healthcheck-20261126/goal_loop_state.md` 队列 2。
- 相关：L-236、L-237（同批重建）、L-225、L-226。

## L-246 中线推票覆盖去重：推的票 ≥95% 已被其余现役推过的 9 条按重复退役（44→35），账户净收益不变、超额略升

- 状态：active（DECISION，2026-11-28；王奥要求「推票基本重复的策略不要留」）。
- 适用：中线现役名单的重复判断；以后新上线或恢复中线策略时的重复检查。
- 口径：`output/research/fullhist-retire-20261127/all_ext.pkl`（2022-04 起研究逐笔 + 2025-10 起生产结算），同信号日同代码算同一只票。账户按每票一份，同一票多策略同推时取各策略收益的平均；净收益 = `executed_return` − 0.07%，另报 0.27%；超额对同信号日同持有期 EWALL.A。mid-unlock-dip 不在该数据里，账户数字是 43→34 条。
- 做法（`output/research/dedup-20261128/greedy.py`，复核 `dedup-20261128/mine/verify.py`）：每轮算每条现役「推的票被其余现役推过的比例」，去掉比例最高且 ≥95% 的一条，重算，直到没有 ≥95% 的。
- 证据：
  - 退役 9 条：mid-incentive-vol（覆盖 100%，被 mid-incentive-option 覆盖 99%）、mid-forecast-beat-underreact（97.4%）、mid-sexp-sue-vol、mid-ocfs-sue-vol、mid-qn-sue-vol、mid-sue-td-vol、mid-ocsd-sue-vol、mid-roa-sue-vol、mid-trps-sue-vol（SUE 质量轴，95.4%～98.2%，主要被 mid-sue-accel-vol、mid-curr-sue-vol、mid-ocf-sue-vol 覆盖）。每条覆盖来源和独有笔数写在 `midterm_service.py` 的退役理由里。
  - 9 条合计独有（相对去重后的现役）只有 31 笔：扣 0.07% 净 +12.7%、超额 −72.1%、0.27% 下 +6.5%，其中 14 笔在生产段。
  - 账户合计（0.07%）：43 条 9578 笔，净 +16641%、超额 +834%、0.27% 下 +14726%；34 条 9547 笔，净 +16639%、超额 +913%、0.27% 下 +14729%。
  - 三段净收益/超额：2022-23 +307/−3083 → +245/−3065；2024-25 +12233/+1491 → +12244/+1508；2026 +4102/+2426 → +4149/+2471。
  - 同票的收益改取「先到的一条」而不是平均时，结论不变：净 +16919 → +16907，超额 +859 → +931。
- 例外：mid-repurchase-plan-underreact（持 20 日）推的票 100% 被 mid-repurchase-underreact（持 5 日）推过，但卖出时间不同，共同的 460 笔持 20 日净 +1417%、持 5 日 +530%，两条都保留。
- 永久规则：
  - **(a) 推的票 ≥95% 已被其余现役推过、且独有部分很小（笔数个位到十几、合计接近 0）的策略，按重复退役；逐轮去掉覆盖率最高的一条再重算，不一次性按两两重合删。**
  - **(b) 同一批票但持有期或卖出规则不同的两条，比较共同票在两种卖法下的收益，不按重复处理。**
  - **(c) 这条规则和 L-240「独有扣费合计为正就保留」一起用：独有部分小到对账户合计没有影响时按重复退役，否则仍按 L-240 判断。**
- 吸收位置：`midterm_service.py` 的 `SUE_LADDER_CHAMPIONS`、`_SUE_DEDUP_REASONS`、`NON_SUE_NEAR_DUP_CHAMPIONS` / `NON_SUE_NEAR_DUP_DEMOTE_REASONS`；`tests/test_midterm_api_fields.py`；README 中线数量；CLAUDE.md 策略治理。
- 相关：L-227（每票一份）、L-235、L-238、L-240、L-244。

## L-247 中线推票覆盖去重第二轮：SUE 基线 mid-sue-accel-vol 与回购持 5 日版 mid-repurchase-underreact 按重复退役（35→33），账户净收益与超额都不降

- 状态：active（DECISION，2026-11-28；王奥要求「推出的票类似的、相同的策略不要留」）。
- 适用：中线现役名单的重复判断，尤其是 L-246 的 95% 门槛之下、覆盖 85%～95% 的策略，以及「同一批票、卖法不同」的两条。
- 口径：同 L-246（`output/research/fullhist-retire-20261127/all_ext.pkl`，2022-04 起研究逐笔 + 2025-10 起生产结算；同信号日同代码算同一只票；账户每票一份、同票多策略取平均；净收益 = `executed_return` − 0.07%，另报 0.27%；超额对同信号日同持有期 EWALL.A）。mid-unlock-dip 不在数据里，账户数字是 34→32 条。
- 证据（`output/research/dedup-20261128/qr/residual.py`、`scenarios.py`，结果同目录 .txt）：
  - L-246 后被其余现役覆盖 ≥85% 的只有 6 条：mid-repurchase-plan-underreact 100%、mid-ocf-sue-vol 91.7%、mid-udp-sue-vol 91.2%、mid-curr-sue-vol 90.6%、mid-sue-accel-vol 90.3%、mid-repurchase-underreact 89.5%；下一档是 mid-forecast-slight 73%。
  - SUE 四条互相覆盖，同票收益相同（同一卖法）。逐条去掉看账户（基线 9547 笔，净 +16639%、0.27% 下 +14729%、超额 +913%）：去掉基线 sue-accel-vol 净 +16656、超额 +938；去掉 curr −155/−131、ocf −106/−90、udp −44/+1。只有基线去掉不少赚，它的独有 36 笔扣费合计 −18.5%、超额 −24.1%。
  - 回购两条：共同 460 笔，持 20 日净合计 +1417%、超额 +472%；持 5 日 +530%、+262%。去掉持 5 日版：净 +16753（+114）、0.27% 下 +14855（+126）、超额 +927；去掉持 20 日版：净 +16275（−364）。持 5 日版的独有 55 笔 +244% 抵不过共同票换成更好卖法的收益。
  - 两条一起去掉：9456 笔，净 +16771%、0.27% 下 +14880%、超额 +952%；超额为正的月份 28/56 → 27/56。分年净/超额：2022 +652/−1515 → +746/−1515，2023 −407/−1550 → −451/−1560，2024 +5843/+1346 → +5703/+1265，2025 +6401/+162 → +6487/+154，2026 +4149/+2471 → +4286/+2608。改善只有 +0.8%，分年有正有负，属于「去掉不少赚」，不是「去掉多赚」。
  - 去掉后剩下三条 SUE 变体覆盖率降到 76%～85%，独有 65/32/19 笔，扣费合计 +214/+92/+140，不再是重复。
- 永久规则：
  - **(a) L-246 门槛（≥95%）之下，覆盖 ≥85% 的策略逐条做「去掉后账户合计」：去掉后净收益和超额都不降的按重复退役，降的保留。**
  - **(b) 修订 L-246(b)：同一批票、卖法不同的两条，用户每票只买一份时只能按一种卖法卖；比较共同票上两种卖法的收益，去掉卖法差的一条后账户净收益不降，就退掉它。**
  - **(c) 家族里「基线」和「变体」谁去谁留看去掉后的账户合计，不看名义上谁是母集。**
- 吸收位置：`midterm_service.py` 的 `SUE_LADDER_CHAMPIONS`、`_SUE_DEDUP_REASONS`、`NON_SUE_CULL_PROTECTED`、`NON_SUE_NEAR_DUP_DEMOTE_REASONS`；`tests/test_midterm_api_fields.py`、`tests/test_safety_net.py`；README 中线数量；CLAUDE.md 策略治理。
- 未验证：「同票多策略取平均」假设用户在两条回购策略同推时一半按 5 日卖、一半按 20 日卖；实际买法不同时，回购那条的改善幅度会变。
- 相关：L-227（每票一份）、L-235、L-240、L-246。

## L-248 超跌资金反包按现行规则重建回放：全期扣费超额 +1.95%/笔，但 46 笔里 29 笔在 2026-04～07，超额全部来自 3 个信号日，保留并列为退役候选

- 状态：active（DECISION，2026-11-28；保留，不改 yaml；列入退役候选，复核见规则 (b)）。
- 适用：`oversold-capital-reversal` 的去留判断；任何用 10-19 旧批次（指纹 ded82db5）或 2026-10-14 起跨指纹实盘下结论的说法。
- 口径：同 L-236。现行代码 7babe9de 重建的批次（attempt-tag `rebuild-oversold-capital-reversal-v20261128a`，cohort fef15810a50d），270 个交易日全部 completed。第一次重建（attempt-tag `…-v20261127c`，code f18a52f2）在 2026-04-29 心跳超时 interrupted、批次锁定，没有因 code_revision 不一致失败的 run，弃用。去重 46 笔，出票的信号日 32 天。
- 证据（`output/research/short-replay-rebuild-20261127/eval.py oversold-capital-reversal`，结果 `eval_oversold.txt`、`top_days_oversold.txt`）：
  - 全期：净均 +2.05%、中位 +0.90%、胜率 57%，合计 +94.5pp；超额均 +1.95%（区间 −1.32～+5.67），合计 +89.5pp；均持有 3.4 日，每持有日净 +0.60%。
  - 三窗超额：W1（25-10～26-03）只有 3 笔 −1.68；W2（26-04～07，29 笔）+3.85（区间 −1.09～+9.19）；W3（26-08～11，14 笔）−1.23（区间 −4.46～+1.71）。2026-03 以前 5 个月没有出票。
  - 逐月：n≥3 的 6 个月里超额为正 2 个（26-06 +5.5、26-07 +2.7）；26-03、26-04、26-10、26-11 为负。
  - 集中度：超额最高 3 天 26-06-10（300401 +42.4%、300435 +15.9%、300581 +12.2%）、26-06-29（300580 +32.1%、000876 +14.6%）、26-07-22（300951 +29.9%）合计 +129.5pp，去掉后超额合计 −40.0pp。右尾票全部是持满 5 日到期离场。
  - 实盘段（2026-10-14 起 17 笔，跨指纹）超额 −1.77%，与 W3 同向，只作旁证（L-225）。
- 判断：全期扣费净收益与超额为正，去掉会少赚，保留；但样本几乎只在 2026 年 6～7 月一段行情里成立，其余月份多数为负，是四条现役短线里集中度最高的一条。
- 永久规则：
  - **(a) 一条策略的全期超额几乎全部落在单一连续行情段（这里是 2026-06～07）时，按「单段行情产物」对待：保留但不加权、不作为扩展同类策略的依据。**
  - **(b) 2027-01 底与炒股养家（L-237(b)）一起复核：26-08 之后现行指纹回放 + 同指纹实盘的超额合计仍为负，即退役。**
- 吸收位置：同 L-236；重建脚本 `output/healthcheck-20261126/rebuild_oversold_v2.sh`。
- 相关：L-236、L-237、L-245（同批短线重建）、L-225、L-226。

## L-249 中线每日 5 只上限挡掉的票事后整体亏损，放宽上限不会提高收益

- 状态：active（否定性 FINDING，2026-11-28）。
- 适用：任何想放宽或取消中线每日新推荐上限（`max_daily_picks_per_strategy`）以多赚的提议。
- 口径（`output/healthcheck-20261126/m1_cap_truncation.py`，结果同名 .txt）：2025-10 起生产选股文件（live + replay），现役 33 条中线；被上限截掉的 `daily_cap.truncated_codes` 用与入选票完全相同的 `_realize` 结算（同持有日数、开盘涨停不买、跌停顺延，净收益含生产 0.27% 成本）；基准 EWALL.A 同信号日同持有日数同成本。只算已平仓，同日同票已被任一现役入选的不算新增。
- 证据：
  - 截掉票 10464 张，已平仓 10010 张：净均 −0.39%、中位 −3.09%、胜率 39%，净合计 −3941pp。
  - 未被其他现役同日入选的新增 8303 张：净均 −0.64%，净合计 −5297pp。
  - 按放宽档：上限 6 → 新增 289 张净均 −0.56%（超额 −0.66%）；7 → 555 张 −0.59%；8 → 809 张 −0.68%；10 → 1253 张 −0.79%（净合计 −995pp）；15 → 2106 张 −0.82%。每一档都是负。
  - 分策略（名次 ≤5 的新增）：为正的只有小盘周度四条（small-cap +6.72%/27 张、smallcap-lowps +6.71%/28、lowprice-smallcap +6.66%/13、smallcap-reversal +0.46%/71）与少数事件策略（forecast-slight +14.5%/8、unlock-dip +9.1%/4、ea-td-vol +4.1%/14），样本都很小；亏损主体是 sales-exp-drop（174 张 −2.42%）、forecast-beat（79 张 −3.79%）、tad-etd-vol（111 张 −2.61%）、earnings-accel-vol（64 张 −2.97%）。
  - 逐月（名次 ≤5 新增）超额 12 个月里只有 4 个月为正。
- 永久规则：**(a) 中线每日上限保留 5 只，不放宽，也不按策略单独放宽；各策略自己的排序前 5 名之后的票平均是亏的。(b) 小盘周度类截掉票为正但样本 < 75 张，不足以单独开口子。**
- 相关：L-230（跨策略排序挑票不胜随机）、L-234（降权/上限不改逐月）、L-227（去重每票一份）。

## L-250 中线去留改为「全期独有信号扣费超额合计为正才留」：迭代退出 16 条，现役 33→17，近 12 个月去重滚动超额 +1.07%→+2.18%

- 状态：active（DECISION，2026-11-28；用户定规则，覆盖 L-238(a)(b) 与 L-240 的「净收益为正即留、超额为负列观察」）。
- 适用：中线与短线所有现役策略的去留，以及新策略上线门槛。
- 口径（`output/healthcheck-20261126/m3_excess_cull.py`，结果 `m3_excess_cull.txt` / `.json`）：与 `goal_metrics` 第三项相同。研究段 `backend/data/midterm/fullhist_research_trades.parquet`（2022-04～2025-09，由 `output/research/fullhist-retire-20261127/all_ext.pkl` 导出）+ 生产结算（2025-10 起，去掉 historical_replay）；净收益扣费，基准 EWALL.A 同信号日同持有期同成本。独有 = 同日同票不在其余现役里。每轮去掉独有 ≥30 笔、超额合计最负的一条，再按剩余名单重算，直到没有为负的。
- 证据：
  - 起点 33 条：去重 9401 笔，净合计 +16307pp，超额合计 +1451pp。
  - 依次退出（独有笔数，净合计 / 超额合计）：forecast-preincrease-underreact（211，+147 / −385）、forecast-preincrease-underreact-vol（211，+374 / −474）、forecast-slight-underreact（109，+38 / −383）、forecast-beat（365，+272 / −304）、block-trade-premium（266，+301 / −241）、fina-exp-vol（293，+6 / −182）、forecast-turnaround（396，+925 / −180）、ncs-td-vol（117，+181 / −134）、forecast-slight-vol（112，+298 / −98）、forecast-slight（439，+879 / −316）、cas-vol（377，+188 / −9）、sales-exp-vol（284，+53 / −44）、sales-exp-drop（635，+420 / −88）、tad-etd-vol（486，+227 / −73）、earnings-accel-vol（278，−90 / −23）、ea-td-vol（267，+374 / −118）。
  - 终点 17 条：去重 4555 笔，净合计 +11668pp（−4639），超额合计 +4494pp（+3042）。少赚的 4639pp 全部是市场 beta；超额翻了三倍。
  - `goal_metrics` 读数：近 12 个月去重滚动超额 +1.07% → +2.18%，逐月为正 9/13 不变，超额为负的策略 0 条。
  - 下跌月对照（`m2_watch_drawdown.txt`）：退出的这批在 24 个基准为负的月份里独有 897 笔超额 −793pp；留下的在同样月份超额 +648pp。
- 永久规则：
  - **(a) 中线与短线的去留、上线一律看全期独有信号扣费超额合计（不是净收益）是否为正；净收益为正但超额为负的不留。**
  - **(b) 批量复核要迭代：每轮只去掉最负的一条，按剩余名单重算其余策略的独有票。**
  - **(c) 独有 < 30 笔的按家族合并判（L-235(c)）；本轮只剩 mid-udp-sue-vol（29 笔，超额 +40.6），未动。**
  - **(d) 退出只移进 `NON_SUE_NEAR_DUP_DEMOTE_REASONS`，定义、回测指标、历史选股保留；晚间大宗钩子在策略不在 STRATEGIES 时空跑。**
- 吸收位置：`backend/app/services/midterm_service.py`（`NON_SUE_NEAR_DUP_CHAMPIONS`、`NON_SUE_CULL_PROTECTED`、`NON_SUE_NEAR_DUP_DEMOTE_REASONS`、`generate_block_trade_picks`）、`backend/app/services/goal_metrics.py`（第三项与短线判定改为超额）、`backend/app/services/data_quality_monitor.py`、相关测试、`CLAUDE.md` 策略治理。
- 相关：L-238、L-240（本条覆盖其「净正即留」部分）、L-244、L-246、L-247、L-249。

## L-251 短线 8 条研究原型按超额门槛复核：只有放量突破平台全期超额为正，龙头首阴近 12 个月为正、拼全期后为负

- 状态：active（DECISION，2026-11-29）。
- 适用：`backend/research_skills/` 下短线原型的上线判断；以后再提首板、连板接力、龙头首阴这几类短线原型时先看本条。
- 口径：`research_strategy_ablation_fast.py --solo-arms` 真单策略回放（其余 8 条短线全部排除，等权，每日最多 6 张），逐笔扣费净收益减 EWALL.A 同信号日、同实际持有日数、同成本的基准；独有 = 同日同票不在现役短线 `short_trade_rows` 里。先跑近 12 个月 2025-11-03～2026-11-26，为正的再补 2024-01-02～2025-10-31。评估脚本 `output/healthcheck-20261126/s1_eval.py` / `s1_combine.py`，结果 `backend/output/research/short_candidates_20261128/s1_eval*.json`。
- 证据：
  - 近 12 个月超额合计为负，直接淘汰：research-first-board（178 笔，−17.0）、research-first-board-b（10 笔，−49.4）、research-ladder-relay（19 笔，−16.2）、-b（20 笔，−9.9）、-c（7 笔，−13.9）；research-first-board-c 全年 0 笔。
  - research-leader-first-yin：近 12 个月 84 笔 +55.2，2024-01～2025-10 54 笔 −114.2；全期 138 笔超额 −59.0，按年 2024 −72.4 / 2025 −31.1 / 2026 +44.3，逐月为正 14/32。淘汰。
  - research-platform-breakout：近 12 个月 33 笔 +62.9，前段 47 笔 +56.9；全期 80 笔、66 个信号日，净合计 +66.9，超额合计 +119.8（每笔 +1.50），按年 2024 +10.6 / 2025 +34.1 / 2026 +75.4，逐月为正 15/28；去掉超额最高 3 个信号日后 +21.7，去掉最高 5 天后 −15.2。与现役短线零重叠。生产每日 3 张上限只影响 2025-02-25 一天（5 张截到 3 张，截掉的两张合计 −5.6），不降低超额。
- 永久规则：
  - **(a) 短线原型只看近 12 个月不够：龙头首阴近 12 个月超额 +55，拼上前 22 个月变成 −59。近 12 个月为正只是补跑全期的入场券。**
  - **(b) 首板（含封板质量变体）与连板接力在真单策略口径下超额为负，不再换参数重挖。**
  - **(c) 放量突破平台过门槛，但超额集中在少数信号日（去掉前 5 天转负），上线后按 live_forward 单独跟踪，实盘超额连续 3 个月为负就复核去留。**
- 吸收位置：`backend/research_skills/research-platform-breakout/`（上线时移入 `backend/skills/`）、`output/healthcheck-20261126/goal_loop_state.md`。
- 相关：L-225（短线回放与实盘分段口径）、L-236(a)（去掉超额最高 3 个信号日）、L-250（超额门槛）。

## L-252 新中线 mid-reduce-dip「大比例减持公告 × 公告前已跌」：全期独有扣费超额为正，但最近 3 个月连续大亏，用户决定暂停日频，2027-01 底复核；退役策略加先跌条件、预增放量剔除信号日大跌两个方向不成立

- 状态：encoded（DECISION，2026-11-29 上线后同日暂停日频，现役仍为 17 条）。
- 用户 2026-11-29 决定暂停日频：生产回补扩到 2025-10-20 后，全期独有 1842 笔（研究段 1276、生产段 566），超额合计 +1378.8，仍过 L-250 门槛；但 2026-08-26 起 92 笔胜率 20%、每笔净 −10.58%、每笔超额 −3.59%（2025-10-20～2026-08-25 的 478 笔胜率 54%、每笔净 +2.80%、每笔超额 +1.63%）。最近一段亏得太深，先不出票。做法同 L-250(d)：移进 `NON_SUE_NEAR_DUP_DEMOTE_REASONS`，不进现役、每日出票和 `goal_metrics`；定义、指标卡、研究段逐笔与历史批次保留（按策略 id 仍能查），晚间减持事件增量拉取照常。是否恢复按规则 (e) 在 2027-01 底判断。
- 适用：中线新增独有信号；退役策略能否只改入场条件转正；现役事件策略的负超额子集剔除。
- 口径（`output/mid-gain-20261129/`）：`build.py` 生成 `all.parquet`，研究段 `backend/data/midterm/fullhist_research_trades.parquet`（2022-04～2025-09）+ 生产结算（2025-10 起，去掉 historical_replay），与 `goal_metrics` 第三项相同；现役 17 条复算与 L-250 终点逐条一致（账户去重 4555 笔，超额合计 +4494）。候选结算用 `output/mid-newsignal-20261127/ev.py`（复刻 `_realize_rows`，0.07% 费），基准 EWALL.A 同信号日同持有期同成本。独有 = 同日同票不在现役 17 条生产逐笔里（L-244）。剩余超额 = 每笔减去同信号日、前 20 日涨跌 ±5pp 内全部流动股的平均超额（L-242）。区间按信号日聚类自助 95%。
- 证据：
  - 候选定义（11-28 预注册的 N3，参数未调）：`holdertrade_de` 中 in_de=DE、holder_type∈{G,P,C}，同代码同公告日 change_ratio 合计 ≥1% 总股本；公告日当天或之后第一个交易日为信号日；信号日收盘前 20 日复权跌幅 ≥10%；流动性同 `_liq_ok`，剔除北交所；先剔除前 20 个交易日内已推过的代码，再按减持比例降序取前 5；次日开盘买，持 20 日。
  - 按生产规则重建（`s6_n3_prod.py`）独有 1857 笔、719 个信号日：净合计 +4019（0.27% 下 +3648），超额合计 +1350（每笔 +0.73 [+0.05,+1.40]），三段 2022-23 / 2024-25 / 2026 为 +440/+684/+226，分年 +22/+419/+477/+207/+226，逐月为正 29/54，去掉超额最高 3 个信号日 +936，剩余超额 +0.54 [−0.01,+1.11]。与现役同票重叠 0.9%，信号日与现役重叠 87.5%。
  - 对照与敏感性（`s4_n3.py`）：不要求先跌的同类减持 5270 笔超额合计 −3207，三段全负；先跌 5/10/15/20% 四档超额合计 +948/+1515/+2086/+1577，跌得越深每笔越高。持有人类型拆开：公司股东 +1059、个人/高管 +846（`s10_n3_robust.py`）。
  - 风险：胜率 44%，超额中位 −1.41，最差一笔净 −51%；2026 段绝对净合计 −255（超额 +226，只是跌得比市场少）。§282 绝对收益卡不达标（2a_pf、2b_mdd、3a_phases），如实保留。
  - 数据时效风险：信号推后 1 个交易日（假设减持公告次日才入库）超额合计 +1078、剩余超额 +0.35 [−0.20,+0.96] 区间跨 0，比当晚可见时弱三成。
  - 上线后生产回补（replay，2026-08-26～11-27，45 个批次 118 只，已平仓 92 只）与重建逐笔完全是同一批票，净收益逐笔差 <0.5pp（合计差 18.4 = 92 笔 × 0.20 费用口径），超额合计都是 −330.5（每笔 −3.59）。重建里 2026 年独有超额 +226 = 1 月～8 月 25 日 +557 加 8 月 26 日以后 −331；回补正好只覆盖最差的一段（`output/mid-gain-20261129/deploy/cmp_replay.py`）。
  - 研究段补数（2026-11-29）：`backend/data/midterm/fullhist_research_trades.parquet` 原来没有这条策略，`goal_metrics` 第三项只用 3 个月回补判它 fail。追加 `output/mid-gain-20261129/n3_prod_held1.parquet` 的 2022-04-01～2025-09-30 段 1288 行（列与现有行相同：strategy_id、signal_date、code、net 已扣 0.07%、bench 为 EWALL.A 同持有期扣 0.07%；19216 → 20504 行，原文件备份为同目录 `.bak_20261129`，脚本 `deploy/append_research.py`）。补后独有 1368 笔（研究段 1276、生产段 92），净合计 +2573，超额合计 +643（每笔 +0.47），判 pass。2025-10-20～2026-08-25 的生产段由 replay 回补补齐，不用研究重建代替。
  - 账户（每票一份，`s11_n3_account.py`）：超额合计 +4494 → +5844，净合计 +11668 → +15687，每笔超额 +0.99 → +0.91，逐月为正 31/56 → 30/56；其余现役独有变化都在 ±15 以内，mid-unlock-dip +165 → +123。
  - 退役策略只加「信号日前 20 日已跌 ≥10%」（`s3_retired_dip.py`，既有逐笔子集）：没有一条同时满足超额合计为正、三段全正、剩余超额区间不跨 0。预告类（beat/slight/preincrease/turnaround）先跌子集超额为正但剩余 −0.40～+1.26 且区间都跨 0，收益来自深跌反弹本身；财报类（fina-exp、fa-turn、earnings-accel、turn-days）先跌子集更差。mid-repurchase-plan 先跌子集 83 笔 +298，但只有生产段、研究段 0 笔，无法判全期。
  - 现役 mid-forecast-preincrease-vol 独有笔中信号日收跌 ≤−3% 的 80 笔超额 −221（`s7_dropday.py`）；全市场对照（`s8_drop_ctrl.py`）里放量且收跌 ≤−3% 的票反而比其余放量票好（−0.93 vs −1.43，同月更差 29/55），只在预增事件池内更差（23/28 个月）。按生产规则重建该策略再加阈值（`s9_fzgvol_rebuild.py`），重建 1034 笔与真实 557 笔只共同 540 笔，基线对不上，结论不可用。
- 永久规则：
  - **(a) 「已知供给压力 × 事件前已跌」家族第二个过门槛的是大比例减持（L-241 解禁之后）。它依赖当天减持公告当晚入库：21:00 晚间补数经数据网关增量拉 `stk_holdertrade(DE)` 写 `holdertrade_de_<年>.parquet`，拉取失败或交易日拉回当天 0 行都告警；当天没入库时数据就绪闸门让它当天不出票，不拿旧数据出。**
  - **(b) 退役策略「只加先跌条件」不能转正：先跌子集的超额是深跌反弹，扣同跌幅对照后区间跨 0；不再对其余退役事件策略逐条加先跌条件重测。**
  - **(c) 现役策略剔除负子集前，必须先用生产规则重建该策略并与真实逐笔对齐（共同笔 ≥95%）；对不上时只记观察项。**
  - **(d) L-221(a) 的「重叠 <20%」按同日同票计。它要防的是新策略只是现役的并集或子集，看同票重叠就够了；按信号日计时现役日频事件策略之间普遍 >85%，不能用作门槛。**
  - **(e) 2027-01 底复核 mid-reduce-dip（暂停期间按 replay 回补现行规则的出票）：2026-08 之后的独有超额合计仍为负、且按信号日聚类的 95% 区间不跨 0，即正式退役；转正才恢复日频。**
  - **(f) 新策略上线时，研究段逐笔必须同时并入 `fullhist_research_trades.parquet`，否则 `goal_metrics` 只按上线回补的几个月判全期。**
- 吸收位置：`backend/app/services/midterm_service.py`（`STRATEGIES["mid-reduce-dip"]`、`reduce_dip_candidates`、`generate_picks` 分支、`annotate_pick`、`NON_SUE_CULL_PROTECTED`）、`backend/app/services/holdertrade_de_refresh.py` + `scheduler_service._refresh_holdertrade_de`（21:00 晚间补数后、补跑出票前）、`backend/app/services/strategy_data_readiness.py`（`holdertrade_de` 依赖）、`backend/app/services/data_quality_monitor.py`（减持事件 parquet 改为线上日频巡检）、`backend/scripts/midterm/reduce_dip_onboard_metrics.py`、`backend/app/services/midterm_backtest_metrics.json`、`backend/tests/test_midterm_reduce_dip.py`、`README.md`、`CLAUDE.md`。
- 相关：L-241、L-242、L-244、L-250、L-231（回避过滤方向不变）、L-220。

## L-253 上线与去留门槛改为「按策略自己出手的行情评估」：不要求全期每段都赚，要求出手的那些天合计跑赢、近期仍有效、不靠几天撑起

- 状态：active（DECISION，2026-11-29；用户把门槛交给 team-lead 定，覆盖 L-250(a) 的「全期独有超额合计为正」单一条件）。
- 适用：中线、短线所有新策略上线与现役去留。
- 背景：用户指出有的策略本来就只在熊市或牛市有效，要求全期每段都赚不合理；同时只看近 12 个月也不行（龙头首阴近 12 个月超额 +55、全期 −59；mid-reduce-dip 2022～2025 每年为正、最近 3 个月每笔 −10.58%）。
- 永久规则：
  - **(a) 评估对象是策略实际会出手的票。** 熊市或牛市专用的策略，必须在规则里写明可在信号日收盘前判断的行情闸门（例如 rsi6-capitulation 只在恐慌日出手，或用 mkt_eqw_ma60_ratio 判断多空），只有这样它在不适合的行情里才不出票。没有闸门的策略在所有行情里都出票，评估就按所有行情算，不能事后挑「它擅长的那段」。
  - **(b) 条件 1，有效性：** 策略出手的全部历史（中线 2022-04 起，短线 2024-01 起；数据不够长的从可得起点算）独有信号扣费超额合计为正，且独有 ≥30 笔。
  - **(c) 条件 2，不靠几天：** 去掉超额最高的 3 个信号日后合计仍 ≥0。只用于新策略上线和已退出策略恢复；现役策略不按它退出，现役去留只看 (e)。理由：按 L-254 复判，现役 23 条里有 16 条过不了这一条，低频事件策略的超额天然集中在少数信号日，用它清理现役会把有生产证据的策略大面积停掉；新策略没有生产证据，必须先证明不靠几天撑起。
  - **(d) 条件 3，现在仍有效：** 近 12 个月内，策略出手过的信号日超额合计 ≥0。近 12 个月它的行情没出现、出手不足 10 笔的，这一条不判，只看 (b)(c)，并标为「近期无样本」。
  - **(e) 退出与暂停：** 现役策略近 6 个月出手的超额合计为负，且按信号日聚类的 95% 区间不跨 0，暂停日频出票并复核；实盘超额连续 3 个月为负，同样暂停复核。
  - **(f) 报告必须同时给：** 全期与近 12 个月的笔数、胜率、每笔净收益、每笔超额、按年超额、去掉最高 3/5 天后的合计、信号日数，以及策略的行情闸门（没有就写「全行情」）。
- 按本规则重判（2026-11-29）：放量突破平台全期 +119.8、去前 3 日 +21.7、近 12 个月 +62.9，通过；龙头首阴全期 −59，不过；陈小群近 12 个月为正但近 4 个月回放与实盘都为负，按 (e) 不恢复（用户亦定不恢复）；mid-reduce-dip 近 6 个月（05-29 起）独有超额 +231，95% 区间 [−325, +817] 跨 0，不满足 (e)；它的暂停是用户 11-29 按 08-26 起三个月（92 笔，每笔净 −10.58%）的决定，不是本规则的结论。
- 吸收位置：`CLAUDE.md` 策略治理「上线与去留门槛」一条；`backend/app/services/goal_metrics.py` 的判定后续按本条改。
- 相关：L-219、L-225、L-236(a)、L-250（被本条覆盖的部分是「只看全期合计」）、L-251(a)、L-252。

## L-254 近半年（2026-05-29～11-28）复盘：赚钱的中线集中在「事件或小盘 × 已跌」抄底类，收益只在 6～8 月；这一族在全市场等权指数低于 60 日均线（mkt_eqw_ma60_ratio < 1）的信号日逐年更强

- 状态：active（FINDING，2026-11-29；闸门未写进任何 strategy.yaml 或 `midterm_service`，是否采用由用户决定）。
- 适用：用户说「最近半年很差」时的归因；L-253(a) 的行情闸门选择；退出的回购预案类策略能否恢复。
- 口径（`output/halfyear_20261129/`）：中线逐笔 = 研究段 `fullhist_research_trades.parquet`（2022-04～2025-09，0.07%）+ 生产结算（2025-10 起，live + replay，0.27%，去掉 historical_replay），基准 EWALL.A 同信号日同持有期同成本；短线 = 现役 `short_trade_rows`（L-225 分段）+ 退役与研究原型的真单策略回放 `ablate*.json`。独有 = 同日同票不在其余现役里（L-244、L-252(d)）。`mid_all.py`（全部中线、长线近半年）、`short_all.py`（全部短线）、`l253_eval.py`（L-253 三条件与 ma60 分档）、`gate_eval.py`（加闸门后复判）、`gate_years.py`（分档逐年一致性）、`rp_rebuild.py` / `rp_unique.py`（mid-repurchase-plan 研究段重建）。
- 证据：
  - 近半年市场：EWALL.A 持 20 日按信号月平均 5 月 −5.5、6 月 −7.0、7 月 +4.4、8 月 +0.9、9 月 −7.1、10 月 −8.0。中线 53 条有近半年逐笔的策略里，9 月起每笔净收益为正的只有 mid-forecast-slight-vol（2 笔 +0.63），最接近 0 的是 mid-repurchase-underreact（18 笔 −0.29），其余每笔 −2%～−27%。近半年净收益合计为正的中线全部来自 6～8 月。
  - 近半年净收益与超额都为正的中线：mid-repurchase-plan（退出，206 笔，每笔净 +3.79、超额 +4.45）、mid-repurchase-plan-underreact（74 笔，+7.08 / +7.67）、mid-repurchase-underreact（退出，78 笔，+2.39 / +2.34）、mid-smallcap-reversal-weekly、mid-smallcap-lowps-weekly、mid-smallcap-dividend-weekly、mid-lowprice-smallcap-weekly、long-dividend-lowvol（12 笔，只有 3 个信号日）；预告略增三条（退出）近半年为正但全期独有超额 −320～−465。
  - ma60 分档逐年一致性（独有笔，两档都 ≥5 笔的年份里 ma60<1 档每笔超额更高的年数）：mid-repurchase-plan 5/5、mid-reduce-dip 4/5、mid-smallcap-reversal-weekly 4/5、mid-dividend-increase 4/5、mid-unlock-dip 2/2（只有生产段）；财报和预告类没有这个规律：mid-forecast-beat 0/5、mid-forecast-turnaround 1/5、mid-fina-exp-drop 1/5、mid-forecast-preincrease-vol 1/5。
  - 加 ma60<1 闸门后按 L-253 复判（独有，全期合计 / 去前 3 日 / 近 12 个月）：mid-repurchase-plan +72 / −215 / +391 → +446 / +160 / +394（不加闸门条件 2 不过，加了三条都过）；mid-unlock-dip +165 / −19 / +113 → +257 / +85 / +209（条件 2 由不过变为过）；mid-reduce-dip +1379 / +965 / +156 → +1833 / +1419 / +521；mid-repurchase-plan-underreact +348 / +93 / +487 → +382 / +189 / +359；mid-smallcap-reversal-weekly +484 / +18 → +523 / +141（笔数 547 → 152）。mid-forecast-preincrease-vol 加闸门后仍不过（去前 3 日 −130）。
  - 闸门挡不住 2026-10 的亏损：10 月 88% 的交易日 ma60<1，9 月 95% 的交易日 ma60≥1。加闸门后 9 月起每笔净收益仍为 −5%～−13%（reduce-dip 44 笔 −9.33、unlock-dip 12 笔 −12.57）。闸门去掉的是 ma60≥1 时的出手：mid-reduce-dip 2026 年 ma60≥1 档独有超额 −405，ma60<1 档 +576。
  - mid-repurchase-plan 研究段原来缺失（L-240 的「独有 153 笔」只用了生产段）。按生产规则重建 2022-04 起逐笔（回购预案、365 天内首次、金额上限/总市值 ≥0.5%、liq、持有中剔除、每日前 5，`rp_rebuild.py`），生产段与真实 picks 共同 346/348 笔。研究段重建 878 笔并上生产结算后，相对现役独有 668 笔超额 +72、去前 3 日 −215，分年 −146 / −77 / −57 / −19 / +372，只有 2026 年为正。重建的局限：回购事件取自当前 `repurchase_*.parquet` 快照，上游事后修订的公告日或金额会混进历史；研究段 2022-04～2025-09 没有真实 picks 可以对照，只能用生产段的 99% 共同推断规则一致。
  - 短线：近半年净收益与超额都为正的是 oversold-capital-reversal（37 笔，+2.35 / +2.63，9 月起 13 笔 −2.07）、sector-relative-strength-leader（30 笔，+1.89 / +2.01，9 月起 12 笔 −0.10、超额 +0.56）、rsi6-capitulation（5 笔，1 个信号日）、research-shrink-pullback-ma10（8 笔，全期独有超额 −43）。短线动量类原型方向相反：research-platform-breakout 与 research-holder-concentration-breakout 在 ma60≥1 档更好（0/2 年 ma60<1 更高），样本每年不到 40 笔，不下结论。
- 永久规则：
  - **(a) 「事件或小盘 × 已跌」抄底类（回购预案、减持先跌、解禁先跌、小盘反转）和 mid-dividend-increase 有逐年一致的行情依赖：独有超额主要来自全市场等权指数低于 60 日均线的信号日。以后评估这一族新策略，必须同时报 mkt_eqw_ma60_ratio < 1 与 ≥ 1 两档的逐年独有超额。**
  - **(b) 闸门阈值固定为 1（不在 0.95～1.05 之间挑），是 L-253(a) 规定的信号日收盘前可判条件；它改善的是全期超额和「不靠几天」，不改善 2026-09～11 的绝对亏损。不能把它当作「修好了最近三个月」报告。**
  - **(c) 财报、预告类策略没有这个行情依赖，不加这个闸门；它们去留仍按 L-253 全行情判。**
  - **(d) 退出策略复核前先查研究段是否齐全；只有生产段的（mid-repurchase-plan 原来如此）必须按生产规则重建全期并与真实 picks 对齐（共同 ≥95%）后再判（同 L-252(c)）。**
- 未验证：闸门分档是事后在既有逐笔上做的，阈值虽未调，但「哪一族适用」是看了逐年结果后定的；采用前要按 L-253 用现行规则 + 闸门重建 replay 回放，并用 2027 年起的实盘单独跟踪。
- 吸收位置：本条；`output/halfyear_20261129/`。
- 相关：L-224（10 月亏损七成是市场）、L-242（已知供给压力 × 先跌）、L-250、L-252、L-253。

## L-255 短线 17 条新原型全部淘汰；股东人数下降突破的回放超额来自未来数据，按信号日截断后不过 L-253

- 状态：active（DECISION + FIX，2026-11-29；截断修复 7df16fe4）。
- 适用：短线新原型的设计与评估；任何在回放里读按期披露数据（股东人数、质押、财报指标、解禁等）的策略。
- 口径：`research_strategy_ablation_fast.py --solo-arms` 真单策略回放（现役与退役短线全部排除，等权，每日最多 6 张），逐笔扣 0.27% 净收益减 EWALL.A 同信号日、同实际持有日数、同成本的基准；独有 = 同日同票不在现役短线 `short_trade_rows` 里（13 条与现役重叠 0～1 笔）。近 12 个月 2025-11-03～2026-11-26；为正的补跑 2024-01-02～2025-10-31。脚本与结果 `backend/output/research/short_candidates_20261129/`（`s1_eval.py`、`s1_combine.py`、`l253_eval.py`、`hn_pit_check.py` 及同名 .json）；原型在 `backend/research_skills/`（enabled false）。
- 证据（超额合计，单位 pp）：
  - 近 12 个月为负或无样本，直接淘汰：高增长跳空 36 笔 −60.8；跳空缺口未补 37 笔 −26.4；站上筹码成本线 19 笔 −48.2；低开高走收复 56 笔 −40.5；高获利盘缩量整理 7 笔 −4.4；深套筹码放量反转 1 笔 −4.3；强势股急跌至二十日线 0 笔。
  - 近 12 个月接近 0、去掉最高 3 天明显为负，按 L-253(c) 不补跑：放量站上六十日线 44 笔 +0.8（去前 3 日 −37.3）；窄幅整理突破二十日高点 8 笔 +3.8（−5.7）。
  - 近 12 个月为正、拼全期为负：低位倍量阳线近 12 个月 22 笔 +39.2，全期 39 笔 −14.0；均线粘合放量启动 145 笔 +10.2 → 314 笔 −52.6；强势缩量回踩十日线 37 笔 +8.9 → 98 笔 −42.8。
  - 第三批带行情闸门（自然切点 1，未扫阈值），近 12 个月独有笔：空头行情大盘股放量反弹（mkt_eqw_ma60_ratio <1、流通市值 ≥200 亿、涨 ≥3%、量比 ≥1.3）19 笔 +50.2，去前 3 日 −27.9、去前 5 日 −36.1，2025 +52.9 / 2026 −2.7；空头行情优质股超卖企稳（ma60 比 <1、RSI6 ≤30、ROE ≥8、净利增速 ≥15）8 笔 +23.8，去前 3 日 −25.1；多头行情获利盘突破（ma60 比与 ma20 比 ≥1、获利盘 ≥70%）3 笔 +16.5；低估值高增长放量走强（全行情，PE ≤25、净利增速 ≥30）6 笔 −23.1。全部按 L-253(c) 淘汰，不补 2024 段。
  - 股东人数下降突破（20 日新高、涨幅 ≥3%、5/20 日量比 ≥1.2、股东人数较上期降 ≥8%）：首轮全期 110 笔超额 +86.3，但用了未来数据（见下）。按信号日截断后（2025-03-03～2026-11-26，库里股东人数最早只有 2025-02-28 期末）：独有 52 笔，胜率 48%，每笔超额 +0.30%，合计 +15.4，2025 −29.6 / 2026 +45.0，逐月正 8/13，信号日 39；去掉最高 3 天 −52.7、去掉最高 5 天 −64.6；近 12 个月 49 笔 +19.8。条件 1、3 通过，条件 2 不过，淘汰。超额来自 300745（2026-04-28，+29.5）、000417（2026-05-14，+26.4）两笔，其余 50 笔合计约 −40。
- 未来数据问题：
  - 现象：首轮回放中，2024-01-05 的 605020、2024-01-09 的 000921 拿到的都是 2026-09-30 期末的股东人数（变化 −31.02%、−30.51%）；2025-12-09 的 002925 拿到 −19.54%（2026-09-30 期），按当日已公告数据应为 +69.27%，本来进不了池。逐笔核对：2024 段 63 笔 0 笔正确，近 12 个月段 47 笔 6 笔正确。
  - 根因：`feature_builder._enrich_with_auxiliary_data` 调 `load_auxiliary_feature_views` 时没有传 `as_of_date`，`_StateViews.holder_number` 和 `pledge_stat` 在回放里不做截断，直接取库里最新一期。`fina_indicator` 本来就按 `ann_date <= trade_date` 截断，不受影响。实盘的信号日就是当天，不受影响。
  - 影响范围：所有研究回放与历史重建里的 `holder_num_change_pct`、`holder_num_decreasing`、`pledge_ratio`。现役短线只有超跌资金反包用 `pledge_ratio`（≥40 扣 10 分），2007 笔里 6 笔的判定因此不同。
  - 修法（7df16fe4）：`load_auxiliary_feature_views` 把信号日作为 `as_of_date` 传下去，股东人数按期末日与公告日都 ≤ 信号日截断，质押按期末日截断；缓存版与 SQL 版都有测试（`tests/test_replay_day_memo.py`）。截断后重跑，52 笔全部与按公告日重算的值一致。
- 永久规则：
  - **(a) 回放用到按期披露的数据（股东人数、质押、财报、预告、解禁、分红）时，上线前必须抽查选中的票：用信号日当时已公告的记录重算该字段，逐笔与回放值比对（`hn_pit_check.py` 的做法）；不一致的不能用于去留。**
  - **(b) 某个字段的回放超额远好于其他同类时，先核对该字段在库里的历史起点（股东人数库里最早只有 2025-02-28 期末，2024 段不可能有真实值）。**
  - **(c) 本条 17 条原型的方向（跳空、缺口、成本线、获利盘/套牢盘、均线粘合、缩量回踩、60 日线、窄幅突破、低位倍量、高增长跳空、股东人数集中突破，以及等权指数 60 日线闸门下的大盘股反弹、优质股超卖、获利盘突破和低估值高增长）不再换参数重挖。**
- 吸收位置：`backend/app/services/auxiliary/application.py`（`load_auxiliary_feature_views` 传 `as_of_date`）、`backend/tests/test_replay_day_memo.py`；本条。
- 相关：L-160（低频数据按公告日判可见）、L-163（辅助数据可见性按入库时刻核对）、L-251、L-253。

## L-256 中线 4 条抄底类加行情闸门 ma60_below_1，恢复 mid-repurchase-plan，按 L-253(e) 暂停 mid-dividend-increase-vol；闸门适用哪一族是看了逐年结果后定的

- 状态：encoded（DECISION，2026-11-29；用户把决定交给 team-lead，目标只看能不能赚钱）。现役中线仍为 17 条。
- 适用：中线策略加行情闸门；带闸门策略的回放、研究段与指标卡口径；mid-repurchase-plan、mid-dividend-increase-vol 的去留。
- 决定：
  - mid-dividend-increase-vol 暂停日频：近 6 个月（2026-05-29 起）19 笔，胜率 21%，每笔净 −4.31%、每笔超额 −4.57%，独有超额合计 −86.8，按信号日聚类 95% 区间 [−130.8, −42.2] 不跨 0，触发 L-253(e)。全期独有 205 笔超额 +132.3。
  - 新增行情闸门 `ma60_below_1`：信号日全市场等权指数收盘 / MA60 < 1 才出票，切点固定为 1。写在 `STRATEGIES` 的 `market_gate`，`generate_picks` 选股前统一判断，关着记 `skipped: market_gate`（日状态 no_signal），比值取不到（≤0）记 `error: market_gate_unavailable`（data_error，安全网会补跑），不当成闸门关。数值取 `market_trend.trend_by_dates` 的 T 收盘值，回放与实盘同一份计算。
  - 加闸门的 4 条（`output/halfyear_20261129/gate_eval.txt`，独有，全期合计 / 去掉最高 3 天 / 近 12 个月，不加 → 加）：mid-repurchase-plan +72 / −215 / +391 → +446 / +160 / +394（从退出名单恢复）；mid-repurchase-plan-underreact +348 / +93 / +487 → +382 / +189 / +359（近 12 个月少，但去前 3 天与每笔超额 +0.86 → +1.75 都更好）；mid-unlock-dip +165 / −19 / +113 → +257 / +85 / +209；mid-smallcap-reversal-weekly +484 / +18 / +222 → +523 / +141 / +222。不加：mid-dividend-increase、mid-incentive-option、预告类加了以后变差或没有这个规律（mid-incentive-option 全期 +793 → +431，mid-dividend-increase +891 → +840）。
- 落地与核对（`output/mid-gate-20261129/`）：
  - 回放：`replay4.py` 用 `rebuild_replay_picks.replay_midlong` 对 4 条按现行规则重做 2025-10-20～2026-11-27，271 天 0 错误 0 缺数，闸门关着的日子出票 0 张。与旧 replay（不带闸门）在闸门开着日子的票比对（`verify.py`）：旧 replay 闸门内的票新 replay 全部都有（208/208、79/79、80/80、18/20）；新 replay 多出来的票，回购两条是旧 replay 在实盘日（live/late）和 11-04 以后没有生成的日子（mid-repurchase-plan 31 + 66、mid-repurchase-plan-underreact 27），解禁先跌 2 只、小盘反转 4 只是闸门关着的日子不再占「已持有」名额后多选出来的。已平仓超额：mid-repurchase-plan-underreact 79 笔 +353.4（与旧 replay 闸门内完全相同）、mid-unlock-dip 68 笔 +255.2（旧 66 笔 +257.2）、mid-smallcap-reversal-weekly 20 笔 +263.0（旧 +221.7）、mid-repurchase-plan 228 笔 +706.7（旧 207 笔 +690.5）。
  - 生产 picks（`swap_picks.py`）：4 条的旧 replay 批次 336 个移到 `backend/output/replay_archive/gate_ma60_20261129/`（不再计入 /mid、`ha.trades`、`goal_metrics`；要查旧版直接读该目录），换上新 replay 206 个；实盘批次 20 个（mid-repurchase-plan 11、mid-repurchase-plan-underreact 9，都落在 ma60<1 的日子）保留。mid-repurchase-plan-underreact 2025-10-20 的 late 批次落在 ma60=1.009 的日子，按现行规则不出票，一并移走。
  - 研究段 `fullhist_research_trades.parquet`：`research_gate.py` 先备份为 `.bak_20261129_gate`，删去 4 条在闸门关着日子的行（mid-repurchase-plan-underreact 331 → 187、mid-smallcap-reversal-weekly 444 → 135），追加 mid-repurchase-plan 研究段（`rp_rebuild.parquet` 2022-04～2025-09 按闸门过滤，527 行）；`research_unlock.py` 备份为 `.bak_20261129_unlock`，追加原来缺失的 mid-unlock-dip 研究段（L-241 的 `cand_N1_unlock_after_drop.parquet` 2022-04～2025-09，406 行按闸门过滤后 270 行）。总行数 20504 → 20848。闸门值与生产 `trend_by_dates` 在 6 个抽查日逐日相等。
  - `goal_metrics` 读数（17 条，新数据）：没有 fail；去重滚动超额 +2.57%，逐月为正 8/12。mid-repurchase-plan 独有 421 笔超额 +435.5；mid-unlock-dip 335 笔 +684.2；mid-smallcap-reversal-weekly 152 笔 +564.2；mid-repurchase-plan-underreact 恢复 mid-repurchase-plan 后独有只剩 25 笔（−2.1，样本不足未判）。它 266 笔里 89.8% 同日同票也被 mid-repurchase-plan 推，同票两种卖法几乎相同（净 +1132 对 +1132），账户（每票一份）去掉它净 −282、超额 +8，按 L-247(a)「净收益和超额都不降才退」保留。
  - 指标卡：`scripts/midterm/market_gate_onboard_metrics.py` 按闸门后的全部逐笔重写 4 条的 `midterm_backtest_metrics.json`（研究段 0.07%；生产段每笔加回 0.20 换成 0.07% 口径），从 2022-04 起 5 段 + N3。近 12 个月：mid-repurchase-plan 228 笔每笔 +3.96%、超额 +3.10；mid-repurchase-plan-underreact 79 笔 +5.01 / +4.47；mid-unlock-dip 68 笔 +3.44 / +3.75；mid-smallcap-reversal-weekly 20 笔 +18.46 / +13.15。§282 卡都不达标（只有 5 段，`3a_phases` 要 6 段为正；小盘反转近 12 个月只有 20 笔），如实保留。
- 事后选择的风险：
  - 切点没有扫（固定为 1），但「哪一族加闸门」是看了 2022～2026 逐年两档结果后定的（L-254(a)(c)）：抄底类（回购预案、减持/解禁先跌、小盘反转）与 mid-dividend-increase 两档逐年一致，财报和预告类不一致。mid-dividend-increase 两档逐年一致却不加，是因为加了以后全期合计和近 12 个月都变少；这一步同样是看结果定的。
  - 4 条的全期改善里，2022～2025 研究段是对不加闸门逐笔的过滤，闸门开着日子少占「已持有」名额而多选出的票没有补进来（生产段的新 replay 显示这部分只多 2～4 只，研究段同类偏差应当很小，没有逐笔验证）。
  - 闸门不改善 2026-09～11 的绝对亏损（L-254(b)）：10 月 88% 的交易日闸门开着，加闸门的 4 条 9 月起仍为负。
- 永久规则：
  - **(a) 中线行情闸门只能写成 `STRATEGIES` 的 `market_gate` 参数，由 `generate_picks` 统一判断，数值与回放同用 `market_trend.trend_by_dates`；不在各候选函数里各写一份。比值取不到时记数据异常，不放行也不当成闸门关。**
  - **(b) 策略加或改闸门后，必须同时做三件事：按现行规则重做 2025-10-20 起的 replay 并替换生产目录里的旧 replay（实盘批次只保留落在闸门开着日子的）；研究段逐笔按同一闸门过滤；重写指标卡。三者缺一，/mid、`goal_metrics` 与研究段的口径就不一致。**
  - **(c) 2027 年起带闸门的 4 条实盘单独跟踪；2027-06 底按 L-253 用 2027 年实盘复核闸门是否有效（闸门开着日子的独有超额合计为负且区间不跨 0，就去掉闸门或退出）。**
- 吸收位置：`backend/app/services/midterm_service.py`（`MARKET_GATES`、`market_gate_state`、`_generate_picks_loop` 闸门判断、`classify_daily_status`、4 条的 `market_gate` 与 summary、`NON_SUE_CULL_PROTECTED` 加 mid-repurchase-plan、`NON_SUE_NEAR_DUP_DEMOTE_REASONS` 加 mid-dividend-increase-vol）、`backend/scripts/midterm/market_gate_onboard_metrics.py`、`backend/app/services/midterm_backtest_metrics.json`、`backend/tests/test_midterm_market_gate.py`、`backend/tests/test_midterm_api_fields.py`、`README.md`、`CLAUDE.md`。
- 相关：L-224、L-247、L-250、L-252(f)、L-253、L-254。

## L-257 纯内部人增持（非回购叠加）作独立中线信号无独有超额；短线现役 4 条按市场趋势分段都为正，加趋势闸门无收益空间

- 状态：已关闭这两个方向。
- 适用：中线事件类新策略探索；短线现役策略加市场级闸门的尝试。
- 证据（`output/mid-newsignal-20261127/cands_insider.py`，`cands_insider.csv`；短线 `output/launch_20261130/short_gate.py`、`short_gate2.py`）：
  - 纯增持：`holdertrade_in` 里 holder_type∈{C,G}（公司/高管，排除个人小额 P）的增持公告，信号日=公告后首个交易日，每日按增持比例取前 5，持 20 日，2022-04～2026-10。全部 3584 笔每笔超额 −0.84 [−1.26,−0.41]；增持≥0.5% 总股本 1270 笔 −1.43 [−2.07,−0.75]，2022-23 −1.99、2024-25 −1.64、2026 −0.10，三段全负。按 L-242 两维拆：增持≥0.5% 且前 20 日跌≥8% 233 笔 −0.86 [−2.46,+0.83]（区间跨 0，观察级都不给）；未跌组 767 笔 −1.75 [−2.52,−0.88]。同日同跌幅对照后的剩余超额 three 段也全负。与 L-243（回购+增持叠加 −1.53）方向一致：增持本身没有增量超额。
  - 短线趋势闸门：现役 4 条（oversold-capital-reversal、rsi6-capitulation、sector-relative-strength-leader、volume-platform-breakout）逐笔按信号日 `mkt_eqw_ma60_ratio`（<1 弱市 / ≥1 强市）与 `mkt_eqw_ma20_ratio`（深弱/弱/强/深强四档）分组，每个现役策略在各段每笔超额都为正或接近 0，没有「样本足够（≥30 笔）且稳定为负」的分段可砍。唯一负段是 sector 在 ma20 深弱 11 笔 −0.35、volume-breakout 在 ma20 强 5 笔 −0.53，样本都不足。
- 永久规则：**（a）不要再用「纯内部人增持」做独立买入信号，也不要用「增持 × 先跌」两维救它（§105 独立事件否决、L-243 回购+增持否决、本条纯增持否决，三次都负）。（b）短线现役 4 条不再尝试市场趋势闸门（ma60/ma20 分档）：各段都赚，没有可被闸门挡掉的亏损段。中线加闸门成立是因为抄底类只在弱市赚（L-254、L-256），短线四条的收益来源不依赖单一趋势档。**
- 吸收位置：本文件；CLAUDE.md「已被大样本证伪」清单加增持方向。
- 相关：L-238、L-242、L-243、L-254、L-256。

## L-258 北向沪深港通十大活跃股净买入数据 2024-08 后已死，2024 年内的正超额无法复现

- 状态：关闭（数据不可用，不是信号本身被否决）。
- 适用：想用北向资金净买入做信号时。
- 证据（`output/mid-newsignal-20261127/cands_hsgt.py`）：`hsgt_top10.net_amount` 非零值只覆盖 2023-11-14～2024-08-16（与 `hk_hold` 停披露同一时点），2025、2026 全部为 0。2024 年内信号（净买入>0 按额排序每日前 5，持 20 日）每笔超额 +2.89、按净买入/20日均额 +3.24，但这段只有 2024 一年、无 2025/2026 样本，按 L-253 判不了近期有效性，且无法复现。
- 永久规则：**不要把 `hsgt_top10.net_amount` 或 `hsgt_flows` 当可用信号；北向个股级净买入 2024-08 后上游已停止提供，与 `hk_hold` 一起视为不可恢复。**
- 吸收位置：本文件；CLAUDE.md「数据源策略」已记 hk_hold 停披露，本条补 hsgt_top10 同期失效。
- 相关：L-064、L-078、L-257。

## L-259 板块/概念层面轮动与行业内选股（中线持 20 日）全期为负，把相对强度否证从个股延伸到行业内部

- 状态：已关闭，不上线。
- 适用：想用「板块动量」「行业内相对强度」「板块广度」做中线选股时。
- 证据（`output/research/sector-20261130/`，`RESULT.md`、`results_industry.json`、`sector_research.py`、`sanity_and_concept.py`、`residual_control.py`）：
  - 行业层（111 个行业，0 只股票历史换过行业，覆盖 2022-04 全期），13 个变体每笔超额全部为负、95% 区间全在 0 以下：(a) 行业 20 日动量前 N 成分 −2.03～−2.04%/笔；(b) 行业动量 × 个股回调 −0.98～−1.50；(c) 行业内相对强度分位 ≥0.9 −3.69（最差，等于把 L-221 对个股相对强度的否证延伸到行业内部）；(d) 行业上涨家数占比前 N −0.78～−1.01（最好一组也 −0.78，去前 3 日 −4838，三段 −0.65/−1.24/+0.06）。
  - 同跌幅对照剩余超额仍为负（−0.36～−0.48），不是成分偏差导致。
  - 概念层成分只有 2026-03-23～2026-11-27 约 5 个月，作旁证同为负（动量 −4.26、广度 −1.12），无法按 L-253(b) 全期判。
  - 正控：同一结算重算现役 mid-smallcap-reversal-weekly 生产逐笔，每笔超额 +13.15%、正比例 60%，结算与基准符号无误，负结果真实。
- 永久规则：**（a）不要再用板块动量、行业内相对强度、板块广度做中线选股，L-221「相对强度无效」在板块层与行业内部同样成立。（b）判断新方向时先看同框架正控（现役策略能否复现正超额），正控不过说明口径有问题、负结果不可信；正控通过才认负结果。**
- 吸收位置：本文件；CLAUDE.md「已被大样本证伪」清单加板块轮动与行业内相对强度。
- 相关：L-221、L-238、L-253、L-257。

## L-260 执行可行性不是收益瓶颈；中线真约束是资金容量（20 份槽位模型逐笔 −0.63pp）；goal_metrics 研究段与生产段成本口径混合待统一

- 状态：执行审计结论已采纳；成本口径混合记为待修（不影响当前 17 条去留结论，见下）。
- 适用：判断「账面每笔收益」在真实账户能兑现多少；对外展示与策略去留的口径选择。
- 证据（`output/research/exec-audit-20261130/report.md` + 7 个实算脚本，全部生产库实算、无 mock）：
  - 短线 4 条（L-225 口径）：一字涨停买不进 0 笔；唯一成规模买不进是跳空>10% 放弃 3 笔；跌停顺延 0 笔；入场偏离 vs 信号收盘均值 −0.32%（低开买入反而多）。真实成交每笔 +1.3~1.6%（净 +1.2~1.5%），比账面 +2.0~2.9% 折损 0.4~0.7pp，大头是滑点与高开溢价、且已被生产结算计提。**现行口径下无任何现役短线策略买不进率 >15%**；表面 9.5% 来自 2026-09-30 前旧碰买点口径残留。
  - 中线 17 条：买不进 0.22%（3 笔 limit_up_open）、顺延 2 笔、入场偏离 +0.04%，执行近乎零折损；生产已实现 1378 笔 +3.12% vs 账面 R12 +3.63%，差 −0.5pp 主因窗口差异与小样本策略。
  - **中线真约束是资金容量**：每天平均 6.4 笔新开仓、持有 20 天，同时在场均值 ~104 笔、峰值 266 笔。按 20 份槽位滚动模型，逐笔 +2.27% → +1.64%（−0.63pp）；备足 ~100+ 份资金则折损≈0 只是占资金大。
  - 架构：`goal_metrics.py` 研究段扣 0.07%、生产段扣 0.27%，拼进同一个 full 列表求和判独有超额 pass/fail；研究段约 2 万笔每笔虚高 0.20pp。**已量化：按 0.20pp/笔把研究段补扣后，当前 17 条现役没有一条由正翻负**（最小 mid-ocf-sue-vol +40.6→+31.4），去留结论不变。
- 永久规则：
  - **(a) 对用户讲收益时，中线要同时说「每股平均收益」和「20 份槽位口径」，资金不足时按比例缩水；不要只报每股平均让人以为满仓可得。**
  - **(b) 判断策略去留时，账面收益与真实账户差约：短线 0.4~0.7pp/笔、中线执行约 0、但中线资金容量另算。执行摩擦不是研究要优化的方向。**
  - **(c) goal_metrics 判独有超额 pass/fail 应统一成本口径（研究段补扣到 0.27%，或分两列只认 0.27%）。当前混合口径偏乐观但未翻转任何现役结论，改时须重算全部历史并核对教训里的数字。**
- 吸收位置：本文件；`backend/app/services/goal_metrics.py`（待修，见 (c)）。
- 相关：L-225、L-227、L-250、L-253。

## L-261 小盘超跌反转周度把出票日从周五放宽到每日：机制上可行但不增加超额，只稀释每笔并加深回撤，维持周五

- 状态：已复核，不改生产（维持 `mid-smallcap-reversal-weekly` 仅周五出票）。
- 适用：想给现役小盘周度策略「提高出票频率 / 改成每日 / 换周几」时；也适用于判断「闸门很严导致很少出票、要不要放开日频」。
- 证据（`backend/output/research/s1070/`：`res.json`、`summary.csv`、`l253.json`、`day_dist.json`；`backend/scripts/midterm/weekday_trigger_gated_s1070.py`、`weekday_gated_l253_s1070.py`；结论写 `docs/strategy-research.md §1070`）：
  - 现役同时要 周五 + 小盘指数>MA20 + 全市场等权指数<MA60（L-256）才出票。闸门同时开启的交易日：全样本 182 天（周五 39 / 周一~四 143），近 12 个月 20 天（周五 4 / 周一~四 16）。周五只用了约 1/5 的合格日，最近 12 个月 4 个批次都落在周五。
  - 复现现役选股 + realistic 引擎（0.3% 成本、K=20、max_new=10、持20日），只换触发日：每日方案仍过 §282 全部条款（R12 +10.26%/笔、N3 +9.62%/笔、PF 5.2/5.9、8 段 7/8 正），但相对周五：R12 每笔 +17.34→+10.26、N3 +11.57→+9.62，每持有日收益与每笔超额同步下降，最大回撤 N3 −4.5→−9.6（约翻倍），R12 /day 0.867→0.513。
  - 多出来的周一~四超额近似为零：每日−周五 的总超额 N3 +18、R12 −54；按信号日整簇 bootstrap，每日−周五 每笔平均收益差 R12 [−16.9,+3.5]、N3 [−7.4,+3.5] 均跨 0，不能证明每日更优或更差，点估计偏向周五。
  - 「后半周(四五)」看似 8/8 段为正，但 L-253 条件 2（去掉超额最高 3 个信号日）R12 −52.6、N3 −156.4，是把同一批大反弹日重复计入的假稳健；单日看周五、周一最好、周二最差，但每个方案只有 3–16 个信号日，差异在噪声内。
- 永久规则：**小盘超跌反转周度维持「仅周五」。不要为了多出票把它改成每个交易日：多出的周一~四在扣费超额上近似为零，代价是每笔收益、每持有日效率明显下降、回撤翻倍，实盘不设仓位上限时同时持仓只数还会成倍抬高。利润来自同一批「小盘急跌后反弹」窗口，周五已覆盖。**
- 吸收位置：本文件；`docs/strategy-research.md §1070`。
- 相关：L-253、L-256、L-259（同为该策略的正控复核）、§338（非闸门版周几对比）。

## L-262 回购用途（注销/激励）无区分度、期限越短每笔超额越高，但按账户口径缩窄不增收：两个方向都不改现役

- 状态：已关闭这两个方向，不新增策略、不改现役 `mid-repurchase-plan` 的过滤或排序。
- 适用：想给回购预案事件按「用途」「回购执行期限」细分时；也适用于判断「某事件属性看起来有区分度，值不值得做成新策略或排序键」。
- 证据（`output/research/repurchase-20261201/`：`RESULT.md`、`fetch_em.py`、`prep_events.py`、`study.py`、`judge.py`、`rank_test.py`）：
  - 数据：Tushare `repurchase` 预案全集（2022 起 9129 条）+ 东财 `RPTA_WEB_GETHGLIST_NEW` 的 `REPUROBJECTIVE`/`REPURSTARTDATE`/`REPURENDDATE`，按同股票 30 天内匹配覆盖 47.3%；东财 2018-2021 收录不全。
  - 正控：现役同规则在本框架全期 773 笔 +1.58%/笔、三段 +0.48/+1.44/+2.91，与现役 `mid-repurchase-plan` 研究段 432 笔高度重合（独有 18 笔），口径正确。
  - 均值差异：期限≤3月 112 笔 +5.42%/笔，6-12月 558 笔 +0.93；用途注销 321 笔 +1.83 vs 激励 294 笔 +1.03 vs 其他 138 笔 +2.47。区分度来自「短期限」，多数短期限方案本身就是「其他/市值管理」用途，不是注销。
  - L-253 判定：按用途/期限过滤后的候选，与 17 条现役中线同日同票相比独有笔数全部不足 30（注销 12、≤3月 3、注销&≤3月 1、≤6月 6、注销≤6月 2），独有超额合计 +7~+19，去掉超额最高 3 个信号日后为 0 或负。原因：闸门 + 金额≥0.5% 后平均每个闸门开日不到 3 只合格票，现役每日前 5 几乎不截断，已经买进全部合格票。
  - 排序实验：保持候选池与前 5 不变，把排序键换成注销优先 / 短期限优先 / 注销且≤3月优先 / 激励优先，每笔超额 +1.49~+1.56，全部低于现役金额/市值排序的 +1.58，差异在噪声内。
  - 同日同跌幅（±5pp r20）对照剩余超额方向一致（注销 +1.91、≤3月 +4.83），但独有样本仍不足。
  - 标签打法：现役 17 条中线 5152 笔逐笔按「信号日前 30 天内有回购预案」标注，非回购的 13 条策略上带标签 238 笔 +1.54 vs 不带 3779 笔 +1.00，差 +0.54、bootstrap 95% 区间 [−1.14,+2.25] 跨 0，且按策略方向不一致（`mid-divplan-dip`、`mid-earnings-accel-dip`、`mid-unlock-dip` 带标签反而更差），短期限样本只有 7 笔。回购标签不能作为普适加分项。
  - 替换过滤（生产口径：365 天首次 + 金额≥0.5% + 闸门 + 每日前 5，与其余 16 条现役比独有）：全部 773 笔 +1.58%/笔、总超额 +1222、独有 404 笔；≤6月 191 笔 +3.95、总超额 +755、独有 98 笔/+339、去前3日 +225、近12月独有 42/+189，五年 +3.25/+0.07/+3.81/+2.71/+6.12；≤3月 112 笔 +5.42、独有 55 笔/+265，但 2023 −0.31。真正超过一年期限的只有 9 笔。
  - 账户实测（`money_test.py`：N 份资金各自周转、票不够时资金空闲，五年年化）：现役同时在场约 14 只；20 份资金 现役 +15.8% / ≤6月 +15.0% / ≤3月 +12.1%；10 份 17.6/17.5/16.2；5 份 21.7/23.7/18.4。**缩窄到≤6月/≤3月在 10 份以上资金时账户收益下降（票太少钱闲置），只在资金极少（约 5 份）时≤6月略好。** 「剔除确认>12月」只剔 9 笔，每笔净由 5.65% 变 5.69%，提升 0.04pp，等于没有。
- 永久规则：**（a）回购用途（注销 vs 激励）不能做独立策略、排序键，也不能当作其他策略的加分标签：区分度不在用途（注销 +1.58 与全部持平，激励 +1.42 略低），非回购策略上带标签差异跨 0 且方向不一致。（b）回购期限越短每笔超额越高是横截面事实，但不能据此改现役：新增独立策略会被原池完全覆盖（重复退役），缩窄现役过滤在资金≥10 份时账户收益反而下降（票少、钱闲置），剔除长期限只影响 9 笔。现役 `mid-repurchase-plan` 维持不动；不要为了 0.04pp 或少量笔数去接一条东财回购报表数据管线。**
- 吸收位置：本文件；CLAUDE.md「已被大样本证伪」清单加回购用途维度与「期限做独立策略」。
- 相关：L-242（事件×前20日涨跌两维）、L-243、L-246（重复退役）、L-250、L-253、L-256、L-259（正控要求）、L-260（资金容量口径）。

## L-263 Tushare 路由上 HTTP 成功但无行不是终态成功，要继续问下一家

- 状态：encoded
- 适用：`TushareProviderRouter.request` 的多源选路；新增 Tushare 兼容上游、改路由表顺序时。
- 证据：2026-12-02 王澳确认，主源（常见是 teajoin）对部分接口返回 HTTP 成功且 `items` 为空时，路由器把 `valid_empty` 当成终态成功立刻返回，promax / quantdata 以及更后面的源根本不会被问到。数据网关 `DatasetGateway._fetch_first_live` 早已把空结果当成「这一家没有数据」并继续问下一家。同一晚的主指数日线缺口就是这个语义的外层症状：空的指数日线会挡住东财 / baostock，但根子在 Tushare 链内部先停了。
- 永久规则：一家源 HTTP 成功但没有数据行时，只要链上还有下一家，就继续问；超时、限流、熔断打开、配额跳过、不可回退的参数/客户端错误仍按原来的失败或跳过处理，不要把它们改成空结果。全部源都试完仍然没有行，必须返回空结果，不能升级成 `TushareProviderError`。只钉死一家的 `request_pinned`、翻页的空页、以及外层「接口不可用才启用」的财报逐股兜底，不是这条规则的对象。传输层和共享限流器不因这条规则改行为。
- 吸收位置：`TushareProviderRouter.request`；`backend/tests/test_data_source_trace.py`。
- 相关：L-200（退役源不要留在链首空耗）、数据网关 `fetch_first` 的空结果语义。

## L-264 42901 不等于当日额度耗尽：带 invalid token 语义时是凭据失效被上游封禁，按额度耗尽处理会把凭据问题显示成额度用完

- 状态：encoded
- 适用：`tushare_transport._business_failure` 的 `QUOTA_EXHAUSTED` 判定；新增 Tushare 兼容上游、调整额度相关分类时。
- 证据：2026-12-12 实测，quantdata 的 token 失效后先回 `2002 invalid token`，随后回 `42901: invalid token attempts temporarily blocked`（上游对失效 token 的临时封禁答复）。当时的判定只要文本里出现 `42901` 就归为当日额度耗尽，于是每周六的能力探测那几十次请求全部被打上「今日额度耗尽」标记，该源整天的真实流量被 `quota_skip` 跳过，告警面板把「凭据失效」显示成「额度用完」。同一天还发现探测脚本绕过 `data_source_config` 的 `enabled` 覆盖去探测已停用的源，`enabled=0` 的 quantdata 每次都打 37 次请求。
- 永久规则：判定当日额度耗尽要看原文语义。消息带 `daily limit`（或同时出现「每日/今日/当日」与「上限/限额/额度/次数」）才算；`42901` 且消息含 `invalid token` / `token invalid` / `token not found` / `unauthorized` 时一律不算，它属于凭据问题，按普通失败处理并让告警如实显示凭据失效。裸 `42901` 无消息时按额度耗尽处理。探测类脚本遍历上游时必须先过 `data_source_config` 的 `enabled`，显式点名才探测停用的源。
- 吸收位置：`backend/app/services/tushare_transport.py` 的 `_is_daily_limit_text` 与 `_is_quota_exhausted_code`；`backend/scripts/probe_datasource_capabilities.py` 的 `probe()`；`backend/tests/test_quota_exhausted_skip.py`。
- 相关：L-263（同为 Tushare 路由语义的判定）、L-200（退役源不要留在链首空耗）。

## L-265 每条告警都要有解除方：只有 emit 没有 resolve 的告警会一直挂到 TTL 过期，把巡检的 stale_active 项长期染黄

- 状态：encoded
- 适用：`app/core/alerts` 的任何 `emit_alert` 新增点；审计长期未解除的告警时。
- 证据：2026-12-12 体检，`datasource_all_failed|rt_k`（12-07 09:31 起）与 `datasource_all_failed|stk_mins`（12-07 22:14 起）没有任何解除方；`data_health|self_heal_unrepaired` 在 12-11 20:43 报「stock_quotes 缺 2026-12-11」，22:47 复扫已归零，告警仍挂着。三条告警连续 5 天把数据质量巡检的 `alerts:stale_active` 与 `alerts:datasource_all_failed` 两项染黄。
- 永久规则：新增告警时同时写解除条件，并在告警语义成立的那一刻解除。「某个接口当前全部上游都拿不到数据」在任一上游重新取到数据时解除；「自愈后仍有缺口」在复扫归零时解除。解除失败只记日志，不影响主流程。
- 吸收位置：`backend/app/services/tushare_transport.py` 的 `_resolve_all_providers_failed`（由 `TushareProviderRouter.request` 成功路径调用）；`backend/app/services/startup_self_heal.py` 的 `_resolve_unrepaired_alert`（由 `run_self_heal` 在 `remaining_gaps` 为空时调用）；`backend/tests/test_tushare_dual_sources.py`、`backend/tests/test_startup_self_heal.py`。
- 相关：数据质量巡检 `alerts:stale_active` 项的判定。

## L-266 上游未全量发布的覆盖不足记 pending_upstream，不计失败；周六 cron 的任务按自身日历取日期时豁免休市闸门

- 状态：encoded
- 适用：调度任务的辅助数据补数状态归类；新增按固定星期触发、又按自身日历取日期的任务时。
- 证据：2026-12-11 两融明细：teajoin 与东财都只发沪市 2020 行，深交所原始报表当日 0 行（12-09 与 12-10 各 2118 行）。补缺流程正确地留待补清单并重试，但调度把 `coverage_insufficient` 归成失败，整条 `postclose_late_data_repair` 连续记 `partial_failed` 并挂 `task_status` 告警，掩盖了「其它数据集都正常」。同一天发现 `midterm_basic_snapshot_weekly` 的 cron 是 `0 10 * * sat`，周六恒为非交易日，任务被休市闸门跳过，自注册以来从未执行，`basic_2026.parquet` 停在 2026-11-27。
- 永久规则：辅助数据补数里，错误码全是 `coverage_insufficient` 且该数据集自带待补清单、该日最近一次补缺记录为 `incomplete`（问遍启用源与备份源仍只拿到一部分）时，状态记 `pending_upstream`，摘要里单列「上游未发全、待补不计失败」，不计失败。取数报错、写入失败、备份源报错仍记失败。按固定星期触发的任务，如果它自己按日历决定取哪些日期（如周末交易日），任务类型要进休市闸门豁免名单，否则永远不会执行。
- 吸收位置：`backend/app/services/scheduler_pure.py` 的 `_batch_sync_item_status` 与 `_sync_step_summary`、`SCHEDULE_GATE_EXEMPT_TASK_TYPES`；`backend/app/services/margin_detail_fill.py` 的 `upstream_pending`；`backend/app/services/scheduler_service.py` 的 `_aux_upstream_pending`；`backend/tests/test_scheduler_known_aux_gaps.py`、`backend/tests/test_margin_detail_fill.py`、`backend/tests/test_sync_step_summary_honest.py`、`backend/tests/test_schedule_gate.py`。
- 相关：L-249（中线每日上限截断）、`margin_detail_fill` 的待补清单机制。

## L-267 现役策略半年复核须核对批次覆盖和同日同票归属

- 状态：encoded，2026-12-13 按 L-253(e) 暂停 `mid-earnings-accel-dip`、`mid-udp-sue-vol` 的日频新推荐。
- 适用：中线策略恢复后、正式 picks 缺历史批次时的收益复核，以及同一轮多个策略触发暂停时的独有信号归属。
- 证据：[§1075](../strategy-research.md) 与 `output/research/review-20261213/{audit,iterations,history}.json`。这两条策略在正式目录各无批次，月初滚动重放可复现其同期出手记录。先移出第一条后，第二条增加一笔独有交易，复核仍触发。
- 永久规则：先核对同版本状态和出票覆盖，分清无信号与缺回放。用滚动重放补证时，逐策略复现存档平仓数和均值，按信号日划清回放与后续实盘边界。批量复核每次移出一条后重算同日同票归属。小样本另报信号日、亏损月份和资金约束下的结果。恢复按 L-253(b)～(d) 复核。
- 吸收位置：`backend/app/services/midterm_service.py` 的 `SUE_LADDER_DEMOTE_REASONS` 和 `NON_SUE_NEAR_DUP_DEMOTE_REASONS`，以及 `backend/tests/test_midterm_api_fields.py` 的日频与历史查询检查。
