# 数据源能力矩阵

实测时间：2026-12-13T01:51:38+0800，最近交易日 20261211。 由 `scripts/probe_datasource_capabilities.py` 生成（每 provider×api 1 次小调用），勿手改。

图例：✅有数据 ⚪调用成功但空 ⛔无权限 ❌错误；格内为 行数/最新日期/字段完整度/延迟。

| api | promax | teajoin |
|---|---|---|
| adj_factor | ❌ unverified:non_json | ✅ 21/20261211/100%/237ms |
| anns_d | ❌ unverified:non_json |  |
| block_trade | ❌ unverified:non_json | ✅ 1018/20261211/100%/149ms |
| broker_recommend | ❌ unverified:non_json | ✅ 86/202612/100%/148ms |
| cyq_perf | ❌ unverified:non_json | ✅ 21/20261211/100%/129ms |
| daily | ❌ unverified:non_json | ✅ 21/20261211/100%/356ms |
| daily_basic | ❌ unverified:non_json | ✅ 21/20261211/100%/560ms |
| fina_indicator | ❌ unverified:non_json | ✅ 236/20261024/100%/1169ms |
| fina_indicator_vip | ❌ unverified:non_json | ✅ 8047/20260325/100%/992ms |
| hk_hold | ❌ unverified:non_json | ⚪ 0/-/100%/226ms |
| hsgt_top10 | ❌ unverified:non_json | ❌ unverified:invalid_request |
| index_daily | ❌ unverified:non_json | ✅ 21/20261211/100%/150ms |
| limit_list_d | ❌ unverified:non_json | ✅ 78/20261211/100%/130ms |
| margin | ❌ unverified:non_json | ✅ 19/20261211/100%/132ms |
| margin_detail | ❌ unverified:non_json | ✅ 20/20261210/100%/166ms |
| moneyflow | ❌ unverified:non_json | ✅ 21/20261211/100%/180ms |
| moneyflow_hsgt | ❌ unverified:non_json | ✅ 21/20261211/100%/131ms |
| namechange | ❌ unverified:non_json | ✅ 4/20120802/100%/213ms |
| pledge_stat | ❌ unverified:non_json | ✅ 656/20261204/100%/157ms |
| repurchase | ❌ unverified:non_json | ✅ 1345/20261211/100%/417ms |
| rt_k | ❌ unverified:non_json |  |
| rt_min | ❌ unverified:non_json |  |
| share_float | ❌ unverified:non_json | ✅ 109/20150520/100%/181ms |
| stk_auction | ❌ unverified:non_json | ✅ 7/20261211/100%/126ms |
| stk_factor | ❌ unverified:non_json | ✅ 21/20261211/100%/324ms |
| stk_factor_pro | ❌ unverified:non_json | ✅ 21/20261211/100%/732ms |
| stk_holdernumber | ❌ unverified:non_json | ✅ 156/20260815/100%/204ms |
| stk_holdertrade | ❌ unverified:non_json | ✅ 1401/20261211/100%/198ms |
| stk_limit | ❌ unverified:non_json | ✅ 21/20261211/100%/132ms |
| stk_mins | ❌ unverified:non_json |  |
| stk_surv | ❌ unverified:non_json | ✅ 7496/-/100%/1320ms |
| stock_basic | ❌ unverified:non_json | ✅ 1/-/100%/143ms |
| suspend_d | ❌ unverified:non_json | ✅ 36/20261211/100%/130ms |
| ths_index | ❌ unverified:non_json | ✅ 412/-/100%/141ms |
| ths_member | ❌ unverified:non_json | ✅ 284/-/100%/154ms |
| top_inst | ❌ unverified:non_json | ✅ 770/20261211/100%/262ms |
| top_list | ❌ unverified:non_json | ✅ 77/20261211/100%/225ms |
| trade_cal | ❌ transient:circuit_open | ✅ 30/20261212/100%/129ms |

## 限速（配置值，次/分钟）

- promax: 180
- teajoin: 480
