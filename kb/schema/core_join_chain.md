---
id: schema.core-join-chain
domain: db-schema
schema: [CC, CRM]
access_mode: read
source_files:
  - _archive_phase1/80_db_discover_snapshots/db_discover3.txt
  - _archive_phase1/80_db_discover_snapshots/db_discover6.txt#L7-40
  - shared_brain.md#DB表关系勘误节
  - apis/queryMsisdnList/history.json
keywords: [SUBS, PROD, ACCT, CUST, CUST_ORDER, ORDER_ITEM, SIM_CARD, SIM_NBR, USED_RES, join, 关联链, EVENT_PAYMENT]
freshness: stable
updated: 2026-12-11
---

# 核心表关联链（订单/用户/资源考古路径）

## 主链（订户画像）

```
SUBS (SUBS_ID, ACC_NBR, CUST_ID, ACCT_ID, ORG_ID, CREATED_DATE...)
  ├── ACC_NBR  ON ACC_NBR = SUBS.ACC_NBR            → 号码状态 ACC_NBR_STATE
  ├── USED_RES ON RES_ID = ACC_NBR.ACC_NBR_ID AND RES_TYPE='A'
  │     └── PROD   ON PROD_ID = USED_RES.PROD_ID    → 套餐 PROD_STATE/AGREEMENT_NAME
  │           ├── OFFER      ON OFFER_ID            → Offer 状态（加装包/换代矩阵）
  │           └── AGREEMENT  ON AGREEMENT_ID        → 合约码/合约期 AGREEMENT_EXP_DATE
  ├── ACCT    ON ACCT_ID = SUBS.ACCT_ID             → POSTPAID(Y/N)、欠费 DUE
  └── CUST    ON CUST_ID = SUBS.CUST_ID             → CUST_CODE（如 104302958）
```

## 订单链（写操作落库复核——均在 CRM schema！）

```
CRM.CUST_ORDER   主键 cust_order_nbr（⚠ 不是 nbr）   ← 接口返回的 custOrderNo
CRM.ORDER_ITEM   order_item_id（如 2026102601221594）← orderItemDtoList[].orderItemNo
CRM.EVENT_PAYMENT  金额单位 1 RM = 10000（分）        ← 支付复核
```

## SIM 链（换卡考古）

```
SIM_NBR (ACC_NBR_ID ↔ SIM_CARD_ID, STATE='A' 为当前绑定)
  └── SIM_CARD (ICCID, SIM_STATE, KI/PUK 等敏感列断言时禁全量回显)
```

## 号码库存链（queryMsisdnList）

```
CONTACT_CHANNEL (CONTACT_CHANNEL_ID, CONTACT_CHANNEL_CODE, CONTACT_CHANNEL_NAME, CHANNEL_TYPE)
  └── BFM_ORG (ORG_CODE 顶层+叶节点) ← channelId/dealerBranchCode 映射 ORG_ID
        └── ACC_NBR.ORG_ID
```

## 渠道字典（37 渠道，常用）

| ID | CODE | NAME | 测试意义 |
|---|---|---|---|
| 2 | MBSC | MOBILESELFCARE | ch2；本环境无 org_code 映射组织（业务环境=Enterprise-OPS/CC2 org 113359） |
| 4 | YESS | YESSHOP | **验证可用主渠道**；→ org 41668 |
| 24 | USSP | USSP | ch24 → org 41670；账务类用例（billPayment）常用 |
| 34 | XPORTAL | Xpress Portal | 付费包 purchaseAddon 实测可用 |

完整 37 渠道见 `_archive_phase1/80_db_discover_snapshots/db_discover2.txt#L1-38`（一次快照）或 MCP `db_query` 实时查 CONTACT_CHANNEL。

## 充值档位字典（RECHARGE_DENOMINATION，16 档，分）

20000(200), 40000(400), 50000(500), 100000(1000), 150000, 200000, 250000, 300000,
350000, 400000, 500000(=50RM×10000? 注意 530000→106RM 等映射见源快照),
600000, 700000, 740000, 1000000 — **单位为分（1RM=10000）**，recharge amount 边界值组 D 的数据源。
