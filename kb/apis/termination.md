---
id: api.termination
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /termination
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [termination, termination]
freshness: stable
updated: 2026-12-11
---

# POST /termination — termination

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-11

## 前置条件

- 仅 postpaid（prepaid 号 9999 CC-S-SALES-00007，无订单无状态变更）
- eligibleCheck=Y 仅校验（custOrderNo=null，isEligible 回显）；=N 或缺省才实际受理
- terminationType 枚举校验生效（非法 1001）；号不存在 2035

## Body required 字段

`requestId, terminationType, channelId, msisdn`

## Body properties

`requestId, channelId, dealerBranchCode, msisdn, terminationType, subSimICCID, orderReasonCode, orderComments, refundBankInfo, paymentAmount, paymentTxnDtoList, eligibleCheck, externalOrderNo, generateHotbill`

## Parameters

| name | in | required |
|---|---|---|
| Authorization | header | False |

## 关联表

`CRM.CUST_ORDER, CC.SUBS, CC.PROD`

## 实测备注

proven winner custOrderNo=1220955（受理后 G=处理中，销户异步）。
