---
id: api.queryEstimateETC
domain: api
access_mode: read
auth_type: env_token_header
method: GET
path: /queryEstimateETC
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [queryEstimateETC, queryEstimateETC]
freshness: stable
updated: 2026-12-11
---

# GET /queryEstimateETC — queryEstimateETC

- access_mode: **read**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-08/09 前置

## Parameters

| name | in | required |
|---|---|---|
| requestId | query | True |
| channelId | query | True |
| dealerBranchCode | query | False |
| collectionDate | query | True |
| msisdn | query | True |
| targetAgreementPlanCode | query | False |
| Authorization | header | False |

## 关联表

`CC.PROD, CC.AGREEMENT`
