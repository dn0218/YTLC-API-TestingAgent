---
id: api.queryOrderHis
domain: api
access_mode: read
auth_type: env_token_header
method: GET
path: /queryOrderHis
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [queryOrderHis, queryOrderHis]
freshness: stable
updated: 2026-12-11
---

# GET /queryOrderHis — queryOrderHis

- access_mode: **read**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: 终态轮询

## 前置条件

- 异步终态轮询：settle 4~5s + 1s 退避；orderState G=受理中 C=完成

## Parameters

| name | in | required |
|---|---|---|
| requestId | query | True |
| channelId | query | True |
| dealerBranchCode | query | False |
| msisdn | query | False |
| accountNumber | query | False |
| custCode | query | False |
| sourceMsisdn | query | False |
| fromDate | query | False |
| toDate | query | False |
| pageIndex | query | False |
| pageSize | query | False |
| subsEventId | query | False |
| custOrderNo | query | False |
| externalOrderNo | query | False |
| orderStatus | query | False |
| Authorization | header | False |

## 关联表

`CRM.CUST_ORDER`
