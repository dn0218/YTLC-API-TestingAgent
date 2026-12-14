---
id: api.queryAutoPaymentStatus
domain: api
access_mode: read
auth_type: env_token_header
method: GET
path: /queryAutoPaymentStatus
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [queryAutoPaymentStatus, queryAutoPaymentStatus]
freshness: stable
updated: 2026-12-11
---

# GET /queryAutoPaymentStatus — queryAutoPaymentStatus

- access_mode: **read**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: 7193 复核

## 前置条件

- autoType 必须数字 1/2/3（传 RELOAD 报 1011）

## Parameters

| name | in | required |
|---|---|---|
| requestId | query | True |
| channelId | query | True |
| dealerBranchCode | query | False |
| msisdn | query | False |
| accountNumber | query | False |
| autoType | query | True |
| Authorization | header | False |

## 关联表

`CC.AUTO_PAY`
