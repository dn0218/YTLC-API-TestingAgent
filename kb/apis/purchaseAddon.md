---
id: api.purchaseAddon
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /purchaseAddon
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [purchaseAddon, purchaseAddon(订购资费)]
freshness: stable
updated: 2026-12-11
---

# POST /purchaseAddon — purchaseAddon(订购资费)

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-07

## 前置条件

- channelId=34 (XPORTAL) + Accept-Language 头实测可用
- 付费包必须带 paymentTxnDtoList（01=cash），金额= queryAvailableAddon withBalance.totalPriceInclTax
- enableAutoRenew 只在 autoRenewal=Y 的 offer 上传

## Body required 字段

`requestId, msisdn, offerOrderDtoList, channelId`

## Body properties

`requestId, channelId, dealerBranchCode, msisdn, sourceSubsId, offerOrderDtoList, effectiveDate, paymentTxnDtoList, orderComments, orderReasonCode, eligibleCheck, externalOrderNo, priceInfo`

## Parameters

| name | in | required |
|---|---|---|
| Accept-Language | header | True |
| Authorization | header | False |

## 关联表

`CRM.CUST_ORDER, CRM.ORDER_ITEM, CC.PROD`
