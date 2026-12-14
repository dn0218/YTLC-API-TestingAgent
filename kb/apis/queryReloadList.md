---
id: api.queryReloadList
domain: api
access_mode: read
auth_type: env_token_header
method: GET
path: /queryReloadList
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [queryReloadList, queryReloadList]
freshness: stable
updated: 2026-12-11
---

# GET /queryReloadList — queryReloadList

- access_mode: **read**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: 7193 边界源

## Parameters

| name | in | required |
|---|---|---|
| requestId | query | True |
| channelId | query | True |
| dealerBranchCode | query | False |
| msisdn | query | False |
| Authorization | header | False |

## 关联表

`CC.AUTO_PAY`
