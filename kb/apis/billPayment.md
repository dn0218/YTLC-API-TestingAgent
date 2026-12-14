---
id: api.billPayment
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /billPayment
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [billPayment, billPayment]
freshness: stable
updated: 2026-12-11
---

# POST /billPayment — billPayment

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-04

## 前置条件

- channelId=24 (USSP) 实测可用
- 金额单位分（1RM=10000）

## Body required 字段

`paymentAmount, requestId, channelId`

## Body properties

`requestId, channelId, dealerBranchCode, msisdn, accountNumber, paymentAmount, paymentTxnDtoList, jomPayInfo`

## Parameters

| name | in | required |
|---|---|---|
| Authorization | header | False |

## 关联表

`CC.BILL, CC.ACCT, CRM.EVENT_PAYMENT`
