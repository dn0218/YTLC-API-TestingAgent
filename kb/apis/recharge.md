---
id: api.recharge
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /recharge
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [recharge, recharge Copy]
freshness: stable
updated: 2026-12-11
---

# POST /recharge — recharge Copy

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-06

## 前置条件

- amount 用 RECHARGE_DENOMINATION 档位（单位分，1RM=10000）

## Body required 字段

`rechargeType, msisdn, requestId, channelId`

## Body properties

`requestId, channelId, dealerBranchCode, msisdn, rechargeType, rechargeAmount, voucherPIN, paymentTxnInfo`

## Parameters

| name | in | required |
|---|---|---|
| Authorization | header | False |

## 关联表

`CRM.EVENT_PAYMENT, CC.ACCT, CC.BAL`
