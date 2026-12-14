---
id: api.changeSimCard
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /changeSimCard
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [changeSimCard, changeSimCard]
freshness: stable
updated: 2026-12-11
---

# POST /changeSimCard — changeSimCard

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-05

## 前置条件

- oldICCID 从 SIM_NBR↔SIM_CARD 链考古（kb/schema/core_join_chain）
- 目标 ICCID 需未绑定（SIM_CARD.IS_BINDING_FLAG='N'）

## Body required 字段

`requestId, msisdn, simType, activateImmediately, channelId, oldICCID`

## Body properties

`requestId, channelId, dealerBranchCode, msisdn, simType, newICCID, oldICCID, orderReasonCode, orderComments, activateImmediately, paymentTxnDtoList, eligibleCheck, externalOrderNo, priceInfo`

## Parameters

| name | in | required |
|---|---|---|
| Authorization | header | False |

## 关联表

`CC.SIM_CARD, CC.SIM_NBR, CC.ACC_NBR, CRM.CUST_ORDER`
