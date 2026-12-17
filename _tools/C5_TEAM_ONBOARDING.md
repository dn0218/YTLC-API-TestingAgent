# C5 · 团队接入指南（Trae + apifox-agent-bss MCP）

> **目标**：同事只装 Trae 本地 Agent，粘贴全局 MCP 配置即可使用；项目级配置不放 key；项目规则文件统一 Agent 行为。
> **幂等键**：`C5.onboarding.v1`｜**版本**：v1.0｜**日期**：2026-12-18
> **权威蓝本**：`docs/DEPLOY_TRAE_TEAM.md`（部署架构）｜**项目规则**：`.trae/rules/project_rules.md`

---

## 0. 接入前须知（30 秒读完）

| 问题 | 答案 |
|---|---|
| 我要装什么？ | **只有 Trae**。不用装 Python、不用 clone 仓库、不接触任何业务凭据。 |
| 怎么接入？ | Trae 设置 → MCP → 手动添加 → 粘贴 [§2 模板](#2-trac-全局-mcp-配置模板一次性粘贴)。 |
| key 从哪来？ | 向管理员索取 Bearer key（`<MCP_PROXY_AUTH_TOKEN>` 占位符替换）。**绝不写入仓库/项目文件/聊天记录**。 |
| 能用云任务吗？ | **不能。必须用本地 Agent 模式**。云任务跑在 Trae 云端够不到公司内网（BSS TRUNK/Oracle 均为内网资产）。 |
| 项目规则生效吗？ | 打开本项目后自动生效（`.trae/rules/project_rules.md`，alwaysApply 始终生效）。 |

---

## 1. 网络与前置条件

- 网关地址：`http://<网关IP>:8081/mcp`（Streamable HTTP，Trae HTTP 型原生支持；本机暂代服务器阶段为 `127.0.0.1:8081`，真服务器部署后替换 IP）。
- Bearer 鉴权：所有请求必须带 `Authorization: Bearer <key>`，无 key/错 key → 401。
- 可达的 9 个工具面：`kb_search` / `db_query` / `db_schema_discover` / `openapi_lookup` / `crm_auth` / `bss_api_read` / `config_toggle_evict` / `stock_mirror_ops` / `baseline_restore`。

## 2. Trae 全局 MCP 配置模板（一次性粘贴）

模板文件：`_tools/trae_global_mcp_template.json`（去掉 `_comment` 字段后粘贴）。

```json
{
  "mcpServers": {
    "apifox-agent-bss": {
      "url": "http://127.0.0.1:8081/mcp",
      "headers": {
        "Authorization": "Bearer <MCP_PROXY_AUTH_TOKEN>",
        "START_MCP_TIMEOUT_MS": "30000",
        "RUN_MCP_TIMEOUT_MS": "120000"
      }
    }
  }
}
```

粘贴后把 `<MCP_PROXY_AUTH_TOKEN>`（连同尖括号）替换为管理员发的 key。真服务器部署时把 `127.0.0.1` 换成服务器 IP。

### 2b. 超时说明

- `START_MCP_TIMEOUT_MS=30000`：启动握手超时 30s（网关冷启动含 stdio 子进程拉起，留足余量）。
- `RUN_MCP_TIMEOUT_MS=120000`：工具调用超时 120s（`db_query` 可能数秒，`kb_search` 含索引重建时 1~2s，大查询留余量）。
- 超时头按 Trae 官方文档（HTTP 型经 `headers` 字段设置，字段名与值均为字符串）。

### 2c. SSE 兜底

老版 Trae 客户端只认 SSE 时：`url` 换 `http://<网关IP>:8081/sse`（mcp-proxy 同端口双端点 `/mcp` + `/sse` 天然兜底，其余 headers 不变）。

## 3. 本地 Agent 模式（强制）

- Trae Agent 窗口 → 设置 → MCP → **运行环境选「本地」**。
- 云任务（云端运行环境）不可用：Trae 云端够不到公司内网网关（BSS TRUNK 10.26.128.14:9097 / Oracle 10.26.128.2:11521 / CRM 10.26.128.13:9110 均内网资产）。
- **绝不为此把网关暴露公网**（映射公网端口/公网 IP/Trae 云任务接入都属红线，见 §6）。

## 4. Token 分发与轮换说明（管理员视角）

### 4.1 分发

- key 存放：服务器 `.mcp_proxy.env` 文件（gitignored，ACL 600 等价）的 `MCP_PROXY_AUTH_TOKEN` 键——同事只拿 key 值，不接触 env 文件。
- 分发方式：点对点私信发送（IM 单聊/加密邮件），**不走群聊/仓库/文档/项目级 mcp.json**。
- 分发登记：`_tools/c5_token_registry.json`（gitignored，记录"已分发/未分发"状态，不记录 key 本体）。
- 当前状态：**共享 key 起步**（=MCPO_API_KEY，C2/C3 已定），按人发 key 待 nginx 就位（账本 C7/C5 旧编号，详见 DEPLOY_STATUS_LEDGER.md）。

### 4.2 轮换

- 触发条件：key 疑似泄漏（如出现在仓库/聊天记录/公网）→ 立即轮换。
- 轮换操作：改 `.mcp_proxy.env` 的 `MCP_PROXY_AUTH_TOKEN` 值 → 重跑启动器（`python -X utf8 _tools\mcp_proxy_start.py`，respawn 即生效）→ 私信通知所有持 key 同事更新。
- 轮换登记：`_tools/c5_token_registry.json` 的 `rotated` 字段记时间戳。
- 零 key 入库核验：每轮 prepush 走 `_tools/prepush_scan.py` 零命中（C3 已固化的门禁）。

## 5. 行为一致性（项目规则）

同事打开本项目后，`.trae/rules/project_rules.md`（alwaysApply）自动生效，统一所有 Agent 行为：

- 任何任务**第一步先 `kb_search`**查知识库（铁律/历史/处方），不凭空猜测。
- 写工具"**预览→人工复核→confirmed=true**"协议：默认不传 confirmed，工具只回 before/after 快照；用户在对话中显式确认后才能带 confirmed 重调。
- 环境白名单仅 TRUNK（+PREPROD 须配置）；**绝不碰 10.25.x.x**。
- 不在对话回显完整 token/密码（只报后4位或脱敏形式）。
- 失败不重试超过 3 次；失败即沉淀（history/brain）。
- 每轮结束扫残留（T/C 软锁），零残留交付。

规则与 kb/ 知识库（`kb_search` 可检索）配合；冲突时以 `kb/rules/` 最新口径为准。

## 6. 红线（违反即停）

1. **绝不公网暴露网关**：不映射公网端口、不给 Trae 云任务接入、不把 url 发到公网可见处。
2. **key 绝不入库**：不写入仓库/项目级 `.trae/mcp.json`/文档/群聊。项目级 mcp.json 随仓库分发，key 进去 = 入库。
3. **绝不碰 10.25.x.x**（商用/生产网段）。
4. **不用云任务**（本地 Agent 模式强制）。
5. 8000 端口 = cptr.exe 后端，绝禁触碰（本机暂代服务器阶段）。

## 7. 常见问题

| 症状 | 处置 |
|---|--- |
| 401 Unauthorized | key 错/未轮换同步：核对占位符是否替换、找管理员确认 key 时效。 |
| 连接超时 | 检查 Trae 是否在本地 Agent 模式（云任务够不到内网）；检查网关 IP 是否可达（ping/浏览器访问 `http://<ip>:8081/healthz` 应返回无鉴权 401 或带 key 204）。 |
| 工具调用超时 | 确认模板里 RUN_MCP_TIMEOUT_MS=120000 已带上；仍超时上报管理员。 |
| 工具列表为空 | 网关未起/自愈中：等 30s 重试（探针 1min 自愈）；持续失败上报。 |
| 规则不生效 | 检查项目根 `.trae/rules/project_rules.md` 存在；新开对话再试（官方建议：新建/修改规则后开新对话，避免历史上下文冲突）。 |
| `kb_search` 结果空 | 查询词换关键词；中文短词（如"号码池"）靠字重叠匹配，试英文标识符（表名/接口名）。 |

## 8. 验收自查（接入后 2 分钟）

1. Trae MCP 面板 `apifox-agent-bss` 显示已连接（9 Tool 可见）。
2. 对话里让 Agent 调 `kb_search`（如"用 kb_search 查 dealerBranchCode 冲突"）→ 返回带 `kb/rules/...#L行号` 引用。
3. 让 Agent 调 `db_query`（如"db_query 查 SELECT 1 FROM dual"）→ 返回 ok:true。
4. 让 Agent 调写工具不带 confirmed（如"预览 config_toggle_evict"）→ 只回 before/after 快照，不落写。
5. 规则生效确认：新开对话问"本项目写操作流程是什么"→ Agent 应按 §5 协议回答（预览→人工复核→确认）。
