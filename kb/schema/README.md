---
id: schema.ownership-model
domain: db-schema
schemas: [CC, CC2, CRM]
access_mode: read
source_files:
  - common/db_helper.py#L20-38
  - INDEX.md#queryMsisdnList-映射机制
  - PHASE1_AUDIT_REPORT.md#§5-Q1
keywords: [schema, 镜像, CRM.ACC_NBR, ORA-00942, CURRENT_SCHEMA, 三schema铁律]
freshness: stable
updated: 2026-12-11
---

# Schema 归属模型（三 schema 镜像铁律）

本库单实例（OCS `host:port/service` 由 env/config 提供）内存在三个业务 schema：

| Schema | 角色 | 关键表 | 备注 |
|---|---|---|---|
| `CC` | 测试/连接默认 schema（登录 user=cc，CURRENT_SCHEMA=CC） | SUBS, PROD, ACCT, SIM_CARD, ACC_NBR | R1 遗留划拨器只写这里（common/data_builder.py 已标记过时） |
| `CC2` | 镜像副本 | ACC_NBR, CONFIG_ITEM_PARAM | 配置表 `cc2.config_item_param` 的读写走这里 |
| `CRM` | **服务端实际读取侧** | ACC_NBR(762 万行), CUST_ORDER, ORDER_ITEM | 裸表 `ACC_NBR` 以 CRM 身份解析（V$SQL PARSING_SCHEMA='CRM'，无同义词） |

## 铁律（违反即复现 R1"维度失效"误判）

1. **判定"服务能否看到数据"以服务实际读取 schema 为准**（V$SQL PARSING_SCHEMA + 同义词链验证），勿凭连接账号直觉。
2. **组织库存划拨必须三 schema 镜像**（CC + CC2 + CRM 的 ACC_NBR 同时 UPDATE ORG_ID）；只写 CC/CC2 服务端"看不见"。
3. **软锁 T 状态释放必须三 schema 轮询**（T 可能只出现在 CC/CC2，CRM 侧 0.5s 内未见 T）；CRM.ACC_NBR 存量 T≈580 万是业务既有状态，**禁止批量 UPDATE 释放**，只能按本轮返回号码清单定点释放。
4. CC/CC2 与 CRM 之间存在复制延迟，数据不保证同步——断言必须以 CRM 侧为准。

## 列名勘误（错一次白查一轮）

- `CRM.CUST_ORDER` 主键列是 **`cust_order_nbr`** 而非 `nbr`（ORA-00904 高发点）。
- 订单表在 **CRM schema** 不在 CC（`CC.CUST_ORDER` 查不到新订单时先怀疑 schema 而非数据）。
- 金额单位：1 RM = 10000（分），EVENT_PAYMENT.amount 与 RECHARGE_DENOMINATION 均此口径。

## 连接与权限

- 登录账号为授权服务账号（如 BSS_MS_AI/cc），未限定单 schema 时**必须** `ALTER SESSION SET CURRENT_SCHEMA`，否则裸表名 ORA-00942（oracle_conn_kit 已内置）。
- 查询三 schema 镜像用全限定名：`CC.ACC_NBR` / `CC2.ACC_NBR` / `CRM.ACC_NBR`。
