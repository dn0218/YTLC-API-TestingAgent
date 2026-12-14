---
id: api.newConnection
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /newConnection
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [newConnection, newConnection]
freshness: stable
updated: 2026-12-11
---

# POST /newConnection — newConnection

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-01

## 前置条件

- dealerBranchCode 必须省略（传任意值 1003 'The dealer branch code does not exist.'）
- agreementPlanCode 用实测锚点 100044（49.00 RM）
- newConnectionDtoList[].newBillingAcctInfo 为 item 级必填（accountName+billingAddressInfo 完整地址）
- paymentTxnDtoList 金额 = queryEstimateETC/qryFeeTotal 实时计算值
- 不传 msisdn+simICCID 时系统走 dummy 分配（订单复核看 CC.ACC_NBR dummy 号）

## Body required 字段

`custCode, newConnectionDtoList, billingAcctInfo, requestId, channelId`

## Body properties

`requestId, channelId, dealerBranchCode, custCode, eligibleCheck, billingAcctInfo, newConnectionDtoList, paymentTxnDtoList`

## Parameters

| name | in | required |
|---|---|---|
| Authorization | header | False |

## 关联表

`CRM.CUST_ORDER, CRM.ORDER_ITEM, CC.SUBS, CC.ACC_NBR, CC.SIM_CARD, CC.ACCT`

## 实测备注

v26 proven winner custOrderNo=1220992；异步终态 queryOrderHis C=完成（settle 4~5s）。
