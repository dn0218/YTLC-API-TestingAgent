---
id: schema.config-item-param
domain: db-schema
schema: [CC2]
table: CONFIG_ITEM_PARAM
access_mode: read-write-by-tool-only
source_files:
  - common/db_helper.py#SQL_SELECT_CONFIG
  - common/cache_refresher.py
  - INDEX.md#queryMsisdnList
keywords: [config_item_param, QUERY_BY_CHANNEL_ID, evictNode, 缓存刷新, SQL归因, V$SQL]
freshness: stable
updated: 2026-12-11
---

# CC2.CONFIG_ITEM_PARAM — 配置开关表（缓存敏感）

**业务用途**：BSS 配置项中心。修改后**必须** evictNode 刷缓存才生效（SOP 绝对关键路径）。

## 本项目唯一受控开关

```sql
SELECT PARAM_VALUE FROM cc2.config_item_param
 WHERE PARAM_CODE = 'QUERY_BY_CHANNEL_ID' AND SP_ID = 101;
-- UPDATE 仅允许经 MCP config_toggle_evict（值约束 Y/N，期望影响行数=1）
```

| PARAM_VALUE | 期望行为 | 实测（R2/R4） |
|---|---|---|
| `N` | POOL_ONLY（`16gtg8h6s5wm1`）——公共池取号 | 生效 |
| `Y` | 应启用渠道组织分支 | **DEF-2：开关未接线**，Y/N 行为一致（UNION_ORG_POOL 仅 dealer 腿生效） |

## 缓存刷新链（改配置后必做）

1. `common.db_helper.set_query_by_channel_id('Y'|'N')`（UPDATE+commit，行数校验）
2. `common.cache_refresher.evict_config_node(value)` —— 经 CRM Portal `evictNode`
   （节点路径 `/CONFIG_ITEM_101/CUSTOMER_CARE/ACC_NBR_CHOOSE/QUERY_BY_CHANNEL_ID`，
   唯一合法通道 `crm_auth.manager.authed_post`）

## V$SQL 归因速查（SQL_ID ↔ 语义）

| SQL_ID | 语义 |
|---|---|
| `16gtg8h6s5wm1` | POOL_ONLY（纯公共池） |
| `1m0f0qtpsz7xm` | UNION_ORG_POOL（组织段优先 + 池补足，ORDER BY priority,randomValue） |
| `ckw084pz96t5m` | ORG_ONLY（dealer + commonPoolFlag=N，不补池） |
| `1c6p60s7mj2pb` | 配置读取链路（存在但 Y/N 不影响分支 → DEF-2 证据） |

判定服务读取侧：`SELECT PARSING_SCHEMA_NAME FROM V$SQL WHERE SQL_ID=:1`；
当前解析身份=CRM（裸表 ACC_NBR），见 `schema/ownership-model` 铁律。
