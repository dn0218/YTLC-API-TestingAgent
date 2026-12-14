---
id: schema.acc-nbr
domain: db-schema
schema: [CC, CC2, CRM]
table: ACC_NBR
access_mode: read-write-by-tool-only
source_files:
  - _archive_phase1/80_db_discover_snapshots/db_discover3.txt#L1-25
  - _archive_phase1/80_db_discover_snapshots/db_discover2.txt#L45-100
  - common/db_helper.py#L100-144
  - INDEX.md#queryMsisdnList
keywords: [ACC_NBR, 号码池, ACC_NBR_STATE, IS_BINDING_FLAG, ORG_ID, 软锁, 划拨]
freshness: stable
updated: 2026-12-11
---

# ACC_NBR — 号码资源主表（三 schema 镜像）

**业务用途**：号码池主表。queryMsisdnList 的数据源；组织库存划拨与软锁释放的操作对象。

## 核心字段（24 列中与本测试相关的）

| 列 | 类型 | 用途 |
|---|---|---|
| `ACC_NBR_ID` | NUMBER | 主键 |
| `ACC_NBR` | VARCHAR2 | 号码本体（如 011480007902） |
| `ORG_ID` | NUMBER | 归属组织；NULL=公共池 |
| `ACC_NBR_STATE` | CHAR(1) | 状态机，见 `schema/state-dicts` |
| `IS_BINDING_FLAG` | CHAR(1) | N=未绑定可分配；Y=已绑定 |
| `ACC_NBR_CLASS_ID` / `ACC_NBR_TYPE_ID` | NUMBER | 号段分类/类型 |
| `STATE_DATE` / `CREATED_DATE` / `UPDATE_DATE` | DATE | 状态与审计时间 |
| `PPS_PWD` | VARCHAR2 | 预付费密码（**敏感，断言输出需掩码**） |

## 关键谓词组合

- 可被 queryMsisdnList 返回：`ORG_ID = :org AND ACC_NBR_STATE='A' AND IS_BINDING_FLAG='N'`
- 公共池：`ORG_ID IS NULL AND ACC_NBR_STATE='A' AND IS_BINDING_FLAG='N'`
- 软锁痕迹：返回后号码在 CC/CC2 出现 `ACC_NBR_STATE='T'`（CRM 侧可能未见——见三 schema 铁律）

## 行数参考（2026-12 快照）

- CRM.ACC_NBR ≈ 762 万行（服务端读取侧）
- CRM 存量 T 状态 ≈ 580 万（业务既有状态，**禁止批量释放**）

## 关联链

`ACC_NBR.ACC_NBR_ID ← SIM_NBR.ACC_NBR_ID → SIM_NBR.SIM_CARD_ID → SIM_CARD.ICCID`
（换卡类接口的旧 ICCID 考古路径；见 `schema/core-join-chain`）

## 工具入口

- 只读探针：MCP `db_query` / `common.db_helper.get_msisdn_db_state`
- 受控写（划拨/释放）：MCP `stock_mirror_ops`（强制三 schema + 台账 + 定点，禁裸 UPDATE）
