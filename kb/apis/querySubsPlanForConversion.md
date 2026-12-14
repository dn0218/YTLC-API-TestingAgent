---
id: api.querySubsPlanForConversion
domain: api
access_mode: read
auth_type: env_token_header
method: GET
path: /querySubsPlanForConversion
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [querySubsPlanForConversion, querySubsPlanForConversion]
freshness: stable
updated: 2026-12-11
---

# GET /querySubsPlanForConversion — querySubsPlanForConversion

- access_mode: **read**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-02 前置

## Parameters

| name | in | required |
|---|---|---|
| requestId | query | True |
| channelId | query | True |
| dealerBranchCode | query | False |
| msisdn | query | True |
| paidFlag | query | False |
| conversionType | query | False |
| categoryCode | query | False |
| agreementGroupCode | query | False |
| Authorization | header | False |

## 关联表

`CC.MD_PLAN_CONVERSION_MBSC_0731, CC.PROD, CC.OFFER`
