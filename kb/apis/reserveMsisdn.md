---
id: api.reserveMsisdn
domain: api
access_mode: write
auth_type: env_token_header
method: POST
path: /reserveMsisdn
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [reserveMsisdn, reserveMsisdn]
freshness: stable
updated: 2026-12-11
---

# POST /reserveMsisdn — reserveMsisdn

- access_mode: **write**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: TC-10 前置

## Body required 字段

`msisdn, requestId, channelId`

## Body properties

`requestId, channelId, dealerBranchCode, msisdn`

## Parameters

| name | in | required |
|---|---|---|
| Authorization | header | False |

## 关联表

`CC.ACC_NBR`

## 实测备注

成功后号码 ACC_NBR_STATE A→R。
