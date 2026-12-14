# MCP Tool 参考（apifox-agent-bss v2.0.0）

> 服务实现：`mcp_server/server.py` ｜ 传输：固定 stdio（治理决策 #6）
> 横切面（全部 Tool 强制）：审计 JSONL → 出口脱敏 → 统一信封 `{"ok", "data"|"error"}`

## 只读组（readOnlyHint=True）

### db_schema_discover

发现库表结构：表清单 / 列明细 / 状态字典知识块。

| 入参 | 类型 | 说明 |
|---|---|---|
| `table` | str | 表名（如 `ACC_NBR`）；空则返回全表清单 |
| `schema` | str | 限 CC/CC2/CRM/YTLC_MIG |
| `knowledgebase` | bool | true 时附 `kb/schema/` 知识块清单 |

防呆：schema 白名单；启动时 DB 主机商用网段漂移检查。

### db_query

只读 SELECT。**强制单条 SELECT/WITH**；行数限流（`MCP_DB_MAX_ROWS`，默认 100）；datetime 自动序列化；输出过脱敏。

| 入参 | 类型 | 说明 |
|---|---|---|
| `sql` | str | ≤4000 字符；禁 DML/DDL/CALL/多语句/函数伪装 |
| `params` | list | 绑定变量 |
| `max_rows` | int | ≤100 |

拦截清单（实测用例锁定）：`UPDATE/INSERT/DELETE/MERGE/DROP/TRUNCATE/ALTER/CREATE/GRANT/REVOKE/CALL/EXEC/BEGIN/DECLARE/LOCK TABLE/NOLOGGING/FLASHBACK`、`;`后接语句、`SELECT (INSERT_LOG())` 类伪装。

### openapi_lookup

查询 OpenAPI 契约（`kb/apis/index.json`，179 op，失效 token 已清洗）。

| 入参 | 类型 | 说明 |
|---|---|---|
| `path` | str | 精确/子串路径匹配 |
| `q` | str | 关键词（path/summary/tags） |
| `access_mode` | str | read/write 过滤 |
| `list_only` | bool | 摘要模式 |
| `limit` | int | ≤50 |

返回字段：`auth_type`（统一 `env_token_header`）/ `preconditions` / `related_tables` / `access_mode`。

### crm_auth

CRM Portal 鉴权与缓存刷新通道。凭据走 env（`CRM_*`），token 只回掩码。

| 入参 | 说明 |
|---|---|
| `action=get_token` | 取当前 CSRF token（掩码回显） |
| `action=force_refresh` | 强制重登 |
| `action=evict` + `payload` | evictNode（`authed_post` 唯一合法通道） |

### bss_api_read

只读调用 BSS transferRest 查询接口。写接口（newConnection/setAutoReload/termination/recharge/…13 个前缀）一律拒绝；自动注入 Authorization/requestId；errorMsg 截断 50 字符。

| 入参 | 类型 | 说明 |
|---|---|---|
| `path` | str | 接口名（写接口正则拦截） |
| `params` | dict | 查询参数（值逐项过商用网段拦截） |
| `env` | str | 默认 TRUNK；白名单校验 |
| `timeout` | int | ≤120s |

## 写组（destructiveHint=True，未确认仅预览）

### config_toggle_evict

切换 `cc2.config_item_param` 的 `QUERY_BY_CHANNEL_ID`（Y/N）并 evictNode 刷缓存。

| 入参 | 说明 |
|---|---|
| `value` | 只允许 `Y` / `N` |
| `confirmed` | false → 仅返回 `{stage: preview_only, would_change: {current→target}}` |

低风险白名单：唯一可通过 `YTLC_AUTOCONFIRM_LOW_RISK=1` 免确认的动作（幂等可逆）。

### stock_mirror_ops

三 schema 镜像库存操作（收编 `test_scenarios.py` 原函数，零平行实现）。

| action | 说明 | 防呆 |
|---|---|---|
| `allocate` | 公共池→org 划拨（`org_id`+`count`） | count≤20；台账登记；可 `restore` |
| `release_t` | 软锁 T→A 定点释放 | **必须显式 msisdns 清单**（禁批量释放 CRM 存量 T≈580 万）；≤50 个/次 |
| `restore` | 按文件台账还原（ORG_ID→NULL，三 schema） | 以文件台账为准重装 UPDATE（内存台账不可靠——R5 轮修复的静默失效 Bug） |
| `ledger` | 查台账 | — |

### baseline_restore

测试号 setAutoReload 基线恢复（N+[] 全关 → settle → Y+基线明细）。

| 入参 | 校验 |
|---|---|
| `msisdn` | `^01\d{9,10}$` |
| `day` | 1–28（越界 1011） |
| `amount` | ≤1000000 分（高影响硬闸） |
| `env` | 白名单 |
| `confirmed` | **永不豁免**（治理决策 #2） |

执行后自动 `queryAutoPaymentStatus` 终态复核（黄金规则 #5）。

## 信封与错误

```json
{"ok": true,  "data": {...}}
{"ok": false, "error": "拦截: 目标 10.25.x.x 属商用/生产网段（治理决策 #1）…"}
```

拦截/校验失败一律 `ok=false` + 人类可读原因；服务端异常捕获为 `TypeError: …` 信封，**绝不崩溃 server 进程**。

## 审计记录（每次调用自动落盘）

```json
{"ts": "...", "tool": "db_query", "action": "...", "args": {"sql": "SELECT ..."},
 "result_summary": "ok rows=5", "ok": true, "duration_ms": 32.1}
```

`args`/`result` 均已脱敏（`redact_obj`：敏感键 / 裸 base64 / 内嵌 Authorization kv）。
