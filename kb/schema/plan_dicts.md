---
id: schema.plan-dicts
domain: db-schema
schema: [CC]
access_mode: read
source_files:
  - _archive_phase1/80_db_discover_snapshots/db_discover5.txt
  - _archive_phase1/80_db_discover_snapshots/db_final.txt
  - v26_postrollback/TC-01_2report.md
keywords: [套餐, agreement_plan, 100044, InfinitePlus, FT5G, 转化矩阵, 档位]
freshness: stable (随营业目录更新需复验)
updated: 2026-12-11
---

# 套餐/计划字典（测试常用锚点）

## 实测可用锚点

| 场景 | 锚点 | 出处 |
|---|---|---|
| newConnection 开户 | `agreementPlanCode=100044`（49.00 RM） | v26 TC-01 proven winner |
| TC-04 账务 | USSP 渠道 + billPayment 档位 | v26_prerollback/TC-04 |
| 付费包加装 | channelId=34 (XPORTAL) + `paymentTxnDtoList`(01=cash) | TC-07 brain 处方 |
| 自动充值 | setAutoReload type2 reloadDayofMonth 1-28 | 任务单 7193 |

## 4G→FT5G 预付费转化矩阵样例（MD_PLAN_CONVERSION_MBSC_0731）

源 `Yes 4G LTE Prepaid Plan` / `Prepaid Kasi Up LTE Plan` 等 15+ → 目标统一 `YES Prepaid FT5G Plan`（33 条 Prepaid↔Prepaid + 1319 条 Prepaid→Postpaid 组合，见 db_discover5.txt）。

## Post→Post 升档矩阵样例

`Infinite Basic/Standard/Premium/Ultra` → `Yes Infinite Plus Ultra U 24M`（10 行，db_final.txt#L28-38）；
目标计划代码样例：MD 2190~2199（Infinite Cashback 系列）。

## 5G Postpaid 常见在用套餐（候选源号）

InfinitePlus Basic iPhone 14/15 系列 36M（合约期至 2026-11~12）；TC-10 源号 011614820300 = InfinitePlus Basic iPhone 15 Pro Max 256GB 36M_06Nov，合约至 2026-12-06。

## 充值档位（RECHARGE_DENOMINATION）

16 档：20000→2RM? 注意口径为**分**：20000(=2RM×10000? 源快照第二列为 4/8/10/20...RM 实付参考)。
**以 MCP `db_query` 实时查询为准**；金额边界用例 D 组由此取 min/max±1。

## 一次性资源池（高时效，禁止静态索引）

干净客户、prepaid/postpaid 候选号、未用 MSISDN（state A 且不在 SUBS，如 0184310387 等）属**每轮变动状态**——一律通过 MCP `db_query` 动态查，不进知识索引（Phase 1 §5 Q3 剥离原则）。
