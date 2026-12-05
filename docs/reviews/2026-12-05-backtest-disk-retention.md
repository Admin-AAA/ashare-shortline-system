# 回测文件清理与磁盘空间

## 回测输入文件

默认清理预演会移除 16,875 条回测逐笔记录，其中 9,370 条为 `success`。使用 `--artifacts-only` 后，脚本保留全部回测候选、逐笔和失败归因。清理范围是超过 30 天且未被引用的回测输入文件。计划保留实验、活跃回测及受保护回测使用的快照，实际删除时再次检查候选引用和活跃回测。

已执行 `backend/scripts/prune_backtest_artifacts.py --artifacts-only --apply --optimize`。删除了 1,570 个输入文件，`OPTIMIZE TABLE backtest_input_artifacts` 返回 `OK`。表分配空间约从 6.195 GiB 降到 4.344 GiB。数据卷可用空间从 69.498 GiB 升到 72.261 GiB，增加 2.763 GiB。日志保存于 `output/launch-readiness-20261205/prune-artifacts-only-apply.log`。

`scheduler_pure.py` 定义每月清理任务的触发时间，`scheduler_service.py` 注册并执行任务。每晚 03:20 检查本月运行记录，本月首次成功后跳过后续夜间触发。任务沿用 `--artifacts-only` 和 30 天保留期。

已核实 Prefect 中的任务已启用。经管理接口手动触发复验，Prefect flow 和 `scheduled_task_runs` 都记录为 `completed`，再次处理的输入文件数为 0，MySQL 重建返回 `OK`。后端定向回归 16 通过，全量回归 4,520 通过、25 跳过。

## 分钟线归档前置检查

`temporal_consistency.py` 的交易时态检查和批量日期完整性检查会查询 15 分钟记录。管理接口和回测入口调用该服务。库内有 276 条推荐的股票和信号日能找到 15 分钟记录。`research_runner.py` 的历史分钟线覆盖检查按股票和信号日查询，接受任何分钟频率。清理这些记录前，需要验证历史读取路径能从归档取到等价数据。

`minute_bar_history.py` 让时态检查、回测覆盖检查及分钟线补数范围查询同时读取 MySQL 与历史 Parquet，按记录键或股票代码合并。归档按交易日放在 `backend/data/archive/minute_kbars`。`archive_minute_kbars.py` 导出表内完整记录，回读 Parquet 并逐行核验。删除命令每批重新锁定和比较 MySQL 记录，之后按已核验的主键删除。当前 1 分钟更新仍走 MySQL。

2026-08-04 的试导出包含 256,488 条记录。四种频率的抽样时间戳与 MySQL 一致。迁移后的本机管理接口时态检查仍为 888 条推荐、3,552 项通过。定向回归 45 通过、1 跳过，全量回归 4,520 通过、25 跳过。

实测 `minute_kbars` 全表分配空间为 10.631 GiB。即使全部释放且归档不占空间，当前可用空间也只会达到约 82.89 GiB。达到 140 GB 至少还需另找约 51 GB 可清理的数据。目标 3 的分钟线迁移和磁盘阈值仍待验收。
