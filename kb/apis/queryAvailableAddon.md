---
id: api.queryAvailableAddon
domain: api
access_mode: read
auth_type: env_token_header
method: GET
path: /queryAvailableAddon
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [queryAvailableAddon, queryAvailableAddon]
freshness: stable
updated: 2026-12-11
---

# GET /queryAvailableAddon — queryAvailableAddon

- access_mode: **read**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-07 前置

## Parameters

| name | in | required |
|---|---|---|
| requestId | query | True |
| channelId | query | True |
| dealerBranchCode | query | False |
| msisdn | query | True |
| addonType | query | False |
| offerType | query | False |
| categoryCode | query | False |
| Authorization | header | False |

## 关联表

`CC.OFFER, CC.AGREEMENT`
