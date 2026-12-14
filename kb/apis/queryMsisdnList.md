---
id: api.queryMsisdnList
domain: api
access_mode: read
auth_type: env_token_header
method: GET
path: /queryMsisdnList
source_files:
  - Default module.openapi.json
  - INDEX.md
  - shared_brain.md
keywords: [queryMsisdnList, queryMsisdnList]
freshness: stable
updated: 2026-12-11
---

# GET /queryMsisdnList — queryMsisdnList

- access_mode: **read**
- 鉴权: env {token}（OpenAPI 字面量全失效）
- v26/7193 对应: 7193-R2 矩阵

## 前置条件

- channelId 必传（缺失 1001，DEF-3）
- dealerBranchCode 传叶节点 ORG_CODE（如 A77820002MN→63656）才生效；非叶节点返回空列表
- 无二层映射渠道（如 ch2）在缺陷环境走 POOL_ONLY/报错路径需金丝雀先验证

## Parameters

| name | in | required |
|---|---|---|
| requestId | query | True |
| channelId | query | True |
| dealerBranchCode | query | False |
| noOfMsisdn | query | True |
| commonPoolFlag | query | True |
| pattern | query | False |
| numberGrade | query | False |
| msisdn | query | False |
| simICCID | query | False |
| subsPlanCode | query | False |
| Authorization | header | False |

## 关联表

`CRM.ACC_NBR, CC2.CONFIG_ITEM_PARAM, CONTACT_CHANNEL, BFM_ORG`

## 实测备注

缺陷 DEF-1/2/3 档案见 kb/playbooks/defect_7193_querymsisdnlist.md；副作用=返回号被软锁 T（teardown 定点释放）。
