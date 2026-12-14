---
id: api.subsPlanConversion
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /subsPlanConversion
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [subsPlanConversion, subsPlanConversion]
freshness: stable
updated: 2026-12-11
---

# POST /subsPlanConversion — subsPlanConversion

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-02

## 前置条件

- 转化矩阵需 MD_PLAN_CONVERSION 匹配（见 kb/schema/plan_dicts）

## Body required 字段

`requestId, msisdn, targetSubsPlanCode, channelId, targetAgreementPlanCode`

## Body properties

`requestId, channelId, dealerBranchCode, msisdn, targetSubsPlanCode, targetAgreementPlanCode, newICCID, accountNumber, goodsDetailDtoList, paymentTxnDtoList, orderComments, orderReasonCode, eligibleCheck, externalOrderNo, activateImmediately, priceInfo`

## Parameters

| name | in | required |
|---|---|---|
| Authorization | header | False |

## 关联表

`CRM.CUST_ORDER, CC.PROD, CC.AGREEMENT`
