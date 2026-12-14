---
id: api.changeMsisdn
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /changeMsisdn
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [changeMsisdn, changeMsisdn]
freshness: stable
updated: 2026-12-11
---

# POST /changeMsisdn — changeMsisdn

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-10

## 前置条件

- newMsisdn 必须先经 /reserveMsisdn 预约（否则 1011 'The status of new MSISDN is not correct.'）
- 新号来源 GET /queryMsisdnList?commonPoolFlag=Y（仅 DB 态 A 不够）
- dealerBranchCode 必须省略；channelId=4 可用，24 在存在重复待处理订单时 1019

## Body required 字段

`requestId, operationType, channelId, msisdnInfoDtoList`

## Body properties

`requestId, channelId, dealerBranchCode, operationType, msisdnInfoDtoList, orderReasonCode, orderComments, portId, paymentTxnDtoList, eligibleCheck, externalOrderNo, donorOperator, activateImmediately, portInReferenceId`

## Parameters

| name | in | required |
|---|---|---|
| Authorization | header | False |

## 关联表

`CC.ACC_NBR, CRM.CUST_ORDER`

## 实测备注

proven winner custOrderNo=1220948；DB 新旧号码状态翻转复核 PASS。
