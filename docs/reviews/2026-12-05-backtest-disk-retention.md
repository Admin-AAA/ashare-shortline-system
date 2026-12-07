# 回测文件清理与磁盘空间

## 回测输入文件

默认清理预演会移除 16,875 条回测逐笔记录，其中 9,370 条为 `success`。使用 `--artifacts-only` 后，脚本保留全部回测候选、逐笔和失败归因。清理范围是超过 30 天且未被引用的回测输入文件。计划保留实验、活跃回测及受保护回测使用的快照，实际删除时再次检查候选引用和活跃回测。

已执行 `backend/scripts/prune_backtest_artifacts.py --artifacts-only --apply --optimize`。删除了 1,570 个输入文件，`OPTIMIZE TABLE backtest_input_artifacts` 返回 `OK`。表分配空间约从 6.195 GiB 降到 4.344 GiB。数据卷可用空间从 69.498 GiB 升到 72.261 GiB，增加 2.763 GiB。日志保存于 `output/launch-readiness-20261205/prune-artifacts-only-apply.log`。

`scheduler_pure.py` 定义每月清理任务的触发时间，`scheduler_service.py` 注册并执行任务。每晚 03:20 检查本月运行记录，本月首次成功后跳过后续夜间触发。任务沿用 `--artifacts-only` 和 30 天保留期。

已核实 Prefect 中的任务已启用。经管理接口手动触发复验，Prefect flow 和 `scheduled_task_runs` 都记录为 `completed`，再次处理的输入文件数为 0，MySQL 重建返回 `OK`。后端定向回归 16 通过，全量回归 4,520 通过、25 跳过。

## 分钟线归档

`temporal_consistency.py` 的交易时态检查和批量日期完整性检查会查询 15 分钟记录。管理接口和回测入口调用该服务。库内有 276 条推荐的股票和信号日能找到 15 分钟记录。`research_runner.py` 的历史分钟线覆盖检查按股票和信号日查询，接受任何分钟频率。清理这些记录前，需要验证历史读取路径能从归档取到等价数据。

`minute_bar_history.py` 让时态检查、回测覆盖检查及分钟线补数范围查询同时读取 MySQL 与历史 Parquet，按记录键或股票代码合并。归档按交易日放在 `backend/data/archive/minute_kbars`。`archive_minute_kbars.py` 导出表内完整记录，回读 Parquet 并逐行核验。删除命令每批重新锁定和比较 MySQL 记录，之后按已核验的主键删除。当前 1 分钟更新仍走 MySQL。

2026-08-04 的试导出包含 256,488 条记录。四种频率的抽样时间戳与 MySQL 一致。迁移后的本机管理接口时态检查仍为 888 条推荐、3,552 项通过。定向回归 45 通过、1 跳过，全量回归 4,520 通过、25 跳过。

全量清理在 2026-12-06 完成。四种频率共归档并删除 49,779,590 行。复核通过全部 1,079 份 Parquet 的 SHA-256、归档前后历史时间戳和 3,552 项时态检查。MySQL 重建后保留 7,932,254 行 `1min` 数据。`minute_kbars` 分配空间从 10.631 GiB 降至 1.472 GiB。验收时磁盘可用空间为 93.87 GB，距 140 GB 尚差 46.13 GB。核验记录见 `output/launch-readiness-20261205/minute-archive-completed.json`。

## 生成和核验归档清单

从仓库的 `backend` 目录生成清单。清单记录每份 Parquet 的字节数和 SHA-256，并汇总四种频率的行数。已有清单内容一致时，命令报告 `created=false`，内容有差异时保留原文件并退出。

```sh
ASHARE_DATABASE_URL=sqlite:// .venv/bin/python -m scripts.minute_archive_manifest create \
  --manifest ../output/minute-archive-manifest.json
```

用已有清单核验归档或归档副本。核验输出列出 `missing`、`extra` 和 `changed` 文件。文件全部匹配时，命令再核对字节和行数汇总。任意一项有差异时，命令返回非零退出状态。核验不写入清单或归档。

```sh
ASHARE_DATABASE_URL=sqlite:// .venv/bin/python -m scripts.minute_archive_manifest verify \
  --manifest ../output/minute-archive-manifest.json
```

两个子命令都支持 `--archive-dir`，默认使用 `backend/data/archive/minute_kbars`。原有归档应保留原始清单作为核验依据。新清单可直接传给 `restore_minute_archive` 的 `--manifest`。

2026-12-08 的现场核验覆盖 1,079 份归档文件、49,779,590 行和 971,446,955 字节。生成的新清单与原清单内容相同。使用新清单将 2026-08-03 的 256,512 行恢复到独立 SQLite，全部 12 个字段核对通过。运行结果保存在 `output/launch-readiness-20261205/minute-archive-manifest-cli-*.json`。清单和恢复定向测试 8 项通过，全量回归 4,532 项通过、25 项跳过。

## 恢复单日归档

使用原始归档清单中的文件名、文件大小和 SHA-256。恢复命令由 `backend/scripts/restore_minute_archive.py` 提供。它校验实际读取的 Parquet，在事务中写入独立 SQLite，再逐行比较全部字段。已有数据库与归档完全一致时，命令报告新增零行。已有数据库内容不一致时，命令报告错误并保留原记录。

从仓库的 `backend` 目录执行：

```sh
ASHARE_DATABASE_URL=sqlite:// .venv/bin/python -m scripts.restore_minute_archive \
  --trade-date 2026-08-04 \
  --manifest ../output/launch-readiness-20261205/minute-archive-manifest.json
```

结果写入仓库的 `output/minute-archive-restore/2026-08-04.sqlite`。从归档副本恢复时，通过 `--archive-dir` 提供 Parquet 目录，并继续使用保存的归档清单。

真实演练恢复了 2026-08-04 的 256,488 行，其中 `5min` 248,064 行、`15min` 4,800 行、`30min` 2,424 行、`60min` 1,200 行。全部 12 个字段与归档一致。重复执行新增零行。运行记录保存在 `output/launch-readiness-20261205/restore-minute-archive-cli-first.json` 和 `restore-minute-archive-cli-repeat.json`。4 项定向测试通过，覆盖重复恢复、归档校验失败和目标数据库内容发生差异。后端全量回归 4,528 项通过、25 项跳过。
