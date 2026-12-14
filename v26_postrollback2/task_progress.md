# YTLC-BSS Rollback Sanity — 进度看板

- Env: YTLC-BETA http://10.26.128.7:9097/api/transferRest
- Auth: 环境变量 `{{token}}`（OpenAPI 字面量已失效）
- 全局规则: dealerBranchCode 必须省略；一次性资源（MSISDN/ICCID）每轮执行前需重新验证

| 用例 | 状态 | 报告 / 证据位置 |
|---|---|---|
| TC-01/TC-02 完成, TC-03 ✓ PASS (2026-10-26) | `v26_prerollback/TC-03-05_测试报告.md` | `_tools/tc123_results*.md`（最新为 results3） |
| TC-04 Bill Payment (USSP) | ✅ PASS | `v26_prerollback/TC-04测试报告.md` |
| TC-05 changeSimCard | ⛔ BLOCKED-环境数据双缺陷 | `_tools/a2_*.py` 系列脚本会话 |
| TC-07/08/09 | ✅ PASS | `v26_prerollback/TC-07-08-09_测试报告.md` |
| TC-10 MSISDN Change | ✅ PASS（本轮 2026-10-26） | `v26_prerollback/TC-10-11_测试报告.md`；订单 1220948=C，DB 已验证 |
| TC-11 Postpaid Termination | ✅ PASS（本轮 2026-10-26，异步处理中） | 同上；订单 1220955=G 待终态复查 |
| TC-06 | ⚠️ 工作区未见本地产物，待确认 | — |

## 本轮（TC-10/11）执行要点
1. OpenAPI 字面量 token 全量 401 → 改用 env {{token}} 后恢复。
2. TC-10 新号码必须先 POST /reserveMsisdn 预约；号码从 GET /queryMsisdnList?commonPoolFlag=Y 获取（DB acc_nbr_state='A' 直接选号会报 1011）。
3. TC-11 eligibleCheck=Y 仅校验（custOrderNo=null），=N 才实际受理（custOrderNo=1220955）。
4. 订单异步：/queryOrderHis 状态 C=完成、G=处理中。

## Agent-1 回归轮更新（2026-10-26 18:20 post-rollback — TC-01/TC-02 双 PASS）

| 用例 | 状态 | 报告 |
|---|---|---|
| TC-01 Prepaid New Registration | ✅ PASS（custOrderNo=1220992，DB 五点闭环） | `v26_postrollback/TC-01_report.md` |
| TC-02 Postpaid New Registration | ✅ PASS（custOrderNo=1220995，DB 八点闭环） | `v26_postrollback/TC-02_report.md` |

- 🔑 **newConnection 全套避坑**（详见 shared_brain.md [TC-01✅][TC-02✅] 节）：accountNumber/newBillingAcctInfo 必须 item 级；文档套餐 100080/101487 已 D 态（换 100044 prepaid / 102664 postpaid，判据 OFFER.state='A'）；msisdn/simICCID/dealerBranchCode 全不传；州名用 POST_STATE 字典原值；amount=paidTotal（**prepaid 49.00=面值，postpaid 37.10=qryFeeTotal 含税，1065 会回显真实值**）。
- ⚠️ 环境副作用：newConnection 失败尝试（如 1065）也会遗留孤儿 BA，DB 复核按 subs.acct_id 关联判定。

## ⚠️ Agent-2 交接提示 (2026-10-26 晚)
- **011752025930 已转为 postpaid** (TC-03 custOrderNo=1220982, C 态, Infinite Basic 58)，需要 prepaid 测试号的请改用 011308738770 / 01493766270 / 01148000977
- TC-05 解锁需服务端: virgin ICCID / reserveSimCard 部署 / 换卡产品价格计划

## Agent-2 回归轮更新（2026-10-26 17:45 post-rollback）

| 用例 | 状态 | 报告 |
|---|---|---|
| TC-05 changeSimCard | ❌ FAILED（本轮已熔断，报告由前序 Agent 完成） | `v26_postrollback/TC-05_report.md` |
| TC-03 Plan Conversion Prepaid->Postpaid | ✅ PASS（custOrderNo=1220986） | `v26_postrollback/TC-03_report.md` |

- ⚠️ 新退化点：`querySubsPlanForConversion` 带 `conversionType` 回滚后静默返回空列表（详见 shared_brain.md [TC-03] 节）。后续脚本一律省略该参数。
- 共享 MSISDN 011752025930 已完成 Prepaid->Infinite Basic 0 转换（异步），后续用例如需该号的 prepaid 状态请勿复用。

## Agent-2 回归轮更新 II（2026-10-26 17:56 post-rollback — 全部完成）

| 用例 | 状态 | 报告 |
|---|---|---|
| TC-06 Prepaid Reload | ✅ PASS（余额 2.00→4.00） | `v26_postrollback/TC-06_report.md` |
| TC-07 purchaseAddon | ✅ PASS（custOrderNo=1220990，5g adv RM20 50GB @20.00） | `v26_postrollback/TC-07_report.md` |

- 本轮 4 用例终态：TC-05 ❌ FAILED（退化+环境缺陷）｜TC-03 ✅ PASS（含 conversionType 过滤参数退化点）｜TC-06 ✅ PASS｜TC-07 ✅ PASS
- 订单号流水：TC-03=1220986、TC-07=1220990（均为 C/异步，如需终态复查走 /queryOrderHis）

## Agent-5 回归轮更新（2026-10-26 post-rollback — TC-01/TC-02 闭环）

| 用例 | 状态 | 报告 |
|---|---|---|
| TC-01 Prepaid New Registration | ❌ FAILED（1012 ICCID 环境缺陷，与回滚前一致，无退化） | `v26_postrollback/TC-01_report.md` |
| TC-02 Postpaid New Registration + Billing Address | ❌ FAILED-BLOCKED（主阻塞同 TC-01；billingAddressInfo 已按 schema required [address1/city/postCode/state/country] 补齐，但 dummy-SIM+新建账户路径 1001/validateReq:2556 服务端缺陷） | `v26_postrollback/TC-02_report.md` |

- 本轮请求：prepaid msisdn=0184310387 / postpaid msisdn=0184310386（均未消耗，仍 A 态）；ICCID 991070/993320 拒单未消耗。
- 新知识（详见 shared_brain.md [TC-01/TC-02] 节）：dummy-SIM 路径 prepaid→1079 渠道销售条件、postpaid→1001 newBillingAcctInfo 不识别（嵌套/顶层均试）；订单零产生，环境无副作用。
- 订单号流水：无（两用例均未落单）。
- **全部 11 用例状态汇总**：TC-03 ✅ / TC-04 ✅ / TC-05 ❌ / TC-06 ✅ / TC-07 ✅ / TC-08 ✅ / TC-09 ✅ / TC-10 ✅ / TC-11 ✅ / **TC-01 ❌ / TC-02 ❌**（后两者均为存量环境缺陷，非回滚退化）。


## Agent-5 回归轮（2026-10-26 18:2x post-rollback — TC-01/TC-02 完成）

| 用例 | 状态 | 报告 / 证据 |
|---|---|---|
| TC-01 Prepaid New Registration | ✅ PASS（订单 1220992，plan 100044/49.00，DB 五处闭环） | `v26_postrollback/TC-01_report.md` |
| TC-02 Postpaid New Registration | ✅ PASS（订单 1220996，plan 101442/50.90，一次通过；cust_order+order_item P 态闭环） | `v26_postrollback/TC-02_report.md`（副本 `_a5.md`） |

- 本轮订单号流水：TC-01=1220992、TC-02=1220996（另有并行 Agent TC-02 独立 PASS，plan 102664/37.10）
- ⚠️ 报告落盘请用 python 写文件（write_file 工具产物曾消失，详见 shared_brain.md 运维事件节）


## [TC-05] post-rollback 回归轮 (Agent-5, 2026-10-26)
- 结果: **PASS** (custOrderNo=1220999, 状态C) — dummy SIM + 顶层 paymentTxnDtoList(10.00/01) 两步法
- 显式 newICCID 仍 1011 + reserveSimCard 404（存量缺陷未修复，已记录 BLOCKED 部分）
- 报告: v26_postrollback/TC-05_report.md ✅ 已落盘（python open().write）
- shared_brain.md 已追加根因纠正 + 两步法处方

- [2026-10-26 20:07:56] KIT-STAGE3 -> DONE | aux modules + test_kit2 all pass

- [2026-10-26 20:43:49] STAGE-4 -> DONE | DONE | 9/9 import OK; TC0809 冒烟遇后端

- [2026-10-26 21:47:25] STAGE-4 -> DONE | DONE | 9/9 import OK; TC0809 冒烟遇后端

- [2026-10-26 21:52:01] TC-03 -> BLOCKED-S-DAT-00020复发 | Step1 服务端SQL故障, 5备用号全9999, 对照queryOrderHis rc=0 | 见 TC-03_report.md

- [2026-10-26 21:52:01] TC-05 -> BLOCKED-回滚退化+服务端故障叠加 | Y/N全9999 S-DAT-00020, 未及1011校验 | 见 TC-05_report.md

- [2026-10-26 21:55:20] TC-08 -> BLOCKED-服务端订阅数据层故障(9999/S-DAT-00020) | 7过滤器组合全9999; 网关/订单/DB对照全健康; 非回滚退化(形态全新); 恢复后重放 TC0809conversion_etc.py; 报告 v26_postrollback/TC-08_report.md

- [2026-10-26 21:55:20] TC-09 -> BLOCKED-同TC-08故障(queryEstimateETC亦在爆炸半径内) | 历史验证目标102631/101475直打ETC仍9999; fresh list不可得; 未提交subsPlanConversion写请求(止损); 报告 v26_postrollback/TC-09_report.md

## Agent-4 回归轮更新（2026-10-26 21:5x post-rollback — TC-07/TC-10 复跑）

| 用例 | 状态 | 报告 |
|---|---|---|
| TC-07 purchaseAddon | ⛔ BLOCKED（S-DAT-00020，故障面扩大波及 purchaseAddon Y/N 两路） | `v26_postrollback/TC-07_report.md` |
| TC-10 changeMsisdn | ⛔ BLOCKED（同故障；reserveMsisdn 前置 rc=0，提交挂 9999） | `v26_postrollback/TC-10_report.md` |

- 预约未消费遗留：011170200620（弃用需 unreserveMsisdn 回收）。本轮零落单、无资金流。
- TC-10 源号换 011308738770（011614820300 上轮已消费不在册）；号码池 FREE 备选 0184310387/0386/0491/0274。
- 与 Agent-2 同窗口 TC-03 BLOCKED 交叉印证：同一波 S-DAT-00020 后端数据层故障（对照查询类接口均 rc=0）。
- 环境恢复后重跑命令已写入 shared_brain.md [TC-07/TC-10] 节，无需改脚本。
- ⚠️ 注意到 v26_postrollback/ 历史报告被并行进程移至 v26_prerollback/，后续 Agent 落盘后请复验文件存在。

- [2026-10-26 22:08:23] TC-11 -> BLOCKED-服务端数据层故障(9999/S-DAT-00020) | Y/N 全挂, 金丝雀 querySubsInfo 同挂/对照组健康; 上轮订单 1220955 未落地, 号 01721216780 仍活跃可复跑; 恢复后重放 runbook tc11; 报告 v26_postrollback/TC-11_report.md

- [2026-10-26 22:10:24] TC-04 -> PASS | paymentId=1182257765; Run1 auto 被 bill 污染行(1175451352, recv=-6.1e13)撑爆致 S-DAT-00021, 取健康行 10000 重发通关; 勿再对该账号用 auto

- [2026-10-26 22:10:24] TC-06 -> PASS | 011308738770 balanceAfter=10.00 (8.00+2.00), expDate 不变; 一次通过; 号码余额基线已+2

- [2026-10-26 22:14:24] TC-01 -> PASS | post-rollback 轮 custOrderNo=1221005 (cust 100028504, plan 100044/49.00); 首轮 2064 配额满已解锁, 见 v26_postrollback/TC-01_report.md

- [2026-10-26 22:17:04] TC-02 -> PASS | post-rollback 轮 custOrderNo=1221006 (cust 100028718, plan 101442/50.90, 一次通过); 见 v26_postrollback/TC-02_report.md

- [2026-10-26 22:20:30] TC-07 -> BLOCKED-S-DAT-00020未恢复 | 22:2x复跑同签名; 金丝雀+换包Y-probe均9999; 零落单; 报告已追加 v26_postrollback/TC-07_report.md

- [2026-10-26 22:20:30] TC-10 -> BLOCKED-S-DAT-00020未恢复 | 22:2x复跑同签名; reserve健康/提交9999; 一次重试仍9999; 新旧预约号均unreserve回收rc=0; 报告已追加 v26_postrollback/TC-10_report.md

- [2026-10-26 22:24:01] TC-01/02-DBCHECK -> DONE | cust_order/order_item 落库闭环 (均 G 异步); 列名 cust_order_nbr/order_state 勘误已入脑图

- [2026-10-27 16:43:47] TC-07 -> PASS | 恢复轮 custOrderNo=1221024 (C态); S-DAT-00020 已自愈; 零改脚本重放; 报告 v26_postrollback2/TC-07_report.md

- [2026-10-27 16:43:47] TC-10 -> PASS | 恢复轮 custOrderNo=1221025; 011308738770->011572912240 套餐随迁; 零预约残留; 报告 v26_postrollback2/TC-10_report.md

- [2026-10-27 16:44:18] TC-03 -> PASS | post-rollback 第2轮 custOrderNo=1221020 (Infinite Basic 0, 一次直放); S-DAT-00020 已恢复; 报告 v26_postrollback2/TC-03_report.md

- [2026-10-27 16:44:18] TC-05 -> PASS | post-rollback 第2轮 custOrderNo=1221032; 首跑1016=旧卡oldICCID, DB取当前绑定卡2000000000005000487参数化重放通关; 报告 v26_postrollback2/TC-05_report.md

- [2026-10-27 16:50:27] TC-11 -> BLOCKED | | termination 端点退化: 卡单号01721216780→9999/00109(订单1220955卡G,勘误:该单实已落地15:48), 备选0008123456→9999/00007; 零副作用; 恢复=换新号直接重放runbook; 详见 v26_postrollback2/TC-11_report.md

- [2026-10-27 17:00:46] TC-11 -> PASS | post-rollback2 恢复轮 | custOrderNo=1221042 (0008313000000, 受理即PASS) | 报告 v26_postrollback2/TC-11_report.md | 卡单1220955未消化, 01721216780续禁
