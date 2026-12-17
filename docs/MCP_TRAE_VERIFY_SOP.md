# MCP 网关手动验证 SOP(本机 Trae 接入 + Tailscale 团队暴露)

> **适用**: 本机 Trae 验证 8081 网关(`apifox-agent-bss`, 9 Tool) → 验证通过后经 Tailscale 暴露给同事 Trae。
> **版本**: v1.0(2026-12-17)｜**基线**: C2 mcp-proxy 0.15.2 网关 + C5 模板 + 本 SOP 新增 Tailscale 段。
> **状态**: 本机全链路已预验 22/22(见 §3 预验记录); Tailscale 段已实测四态(见 §5)。

---

## 0. 网关现状(30 秒了解全貌)

| 项 | 值 |
|---|---|
| 网关进程 | mcp-proxy 0.15.2, 监听 `127.0.0.1:8081`(回环 only) |
| 端点 | `POST /mcp`(Streamable HTTP, 主)｜`GET /sse`(老客户端兜底)｜`GET /healthz`(健康) |
| 鉴权 | `Authorization: Bearer <MCP_PROXY_AUTH_TOKEN>`, 无/错 key → 401 |
| Host 校验 | mcp-proxy `--allowed-host`, 白名单: `127.0.0.1:8081` + ts.net 域名(见 §5.2) |
| 工具面 | kb_search / db_query / db_schema_discover / openapi_lookup / crm_auth / bss_api_read / config_toggle_evict / stock_mirror_ops / baseline_restore |
| 自愈 | C4 探针 `ApifoxMCP_HealthProbe` 每分钟探活, 不健康 → respawn(实测 6~10s) |
| 后端链 | TRUNK BSS 10.26.128.14:9097 ｜ Oracle 10.26.128.2:11521 ｜ CRM 10.26.128.13:9110(均为公司内网) |

## 1. 前置检查(2 分钟)

```
:: 1) 网关活着吗(不带 key 应答 401 = 活着且鉴权生效)
curl -s http://127.0.0.1:8081/healthz
:: 预期: 401 Unauthorized   <- 连接拒绝 = 网关没起, 跳 §6 排障

:: 2) 带 key 健康吗(key 在 .mcp_proxy.env)
curl -s -o NUL -w "HTTP %{http_code}" -H "Authorization: Bearer <KEY>" http://127.0.0.1:8081/healthz
:: 预期: HTTP 204(无 body)
```

> `<KEY>` 即 `.mcp_proxy.env` 的 `MCP_PROXY_AUTH_TOKEN`, 不入库不回显全值。

## 1b. 网关未起时(幂等启动)

```
python -X utf8 _tools\mcp_proxy_start.py
:: 预期: "SKIP: healthy mcp-proxy already running" 或 "gateway healthy (Ns)"; 绝不重复起进程
```

> 绝不触碰 8000(cptr 后端)与 8010(mcpo)。

## 1c. 快速全链路自检(可选, 推荐)

```
python _tools\_sop_gateway_check.py      :: 回环路径: 握手 + 9 Tool 清单
python _tools\_sop_ts_path_check.py      :: tailscale serve 路径: 握手 + 真实 kb_search 调用
```

> `_sop_ts_path_check.py` 走的是**同事视角的完整链路**(ts.net 域名 → serve 反代 → 网关 → 后端), 跑通即可放心发模板。

## 2. Trae 全局 MCP 配置模板

模板文件: `_tools/trae_global_mcp_template.json`(去掉 `_comment` 后粘贴)。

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

粘贴后把 `<MCP_PROXY_AUTH_TOKEN>`(含尖括号)替换为管理员发的 key。老版 Trae 只认 SSE 时 url 换 `http://127.0.0.1:8081/sse`。

### 2.1 统一分发口径(本地/Tailscale 不分叉, 推荐)

接入 URL 统一为 **ts.net 域名**, 本机与同事用同一份模板:

```json
{
  "mcpServers": {
    "apifox-agent-bss": {
      "url": "http://laptop-eabtpqhm.tailfc12b3.ts.net:8081/mcp",
      "headers": {
        "Authorization": "Bearer <MCP_PROXY_AUTH_TOKEN>",
        "START_MCP_TIMEOUT_MS": "30000",
        "RUN_MCP_TIMEOUT_MS": "120000"
      }
    }
  }
}
```

§2 的 127.0.0.1 模板降级为**本机兜底**(回环路径永远可用)。

## 3. Trae 内验证(5 分钟, SOP 核心)

Trae 设置 → MCP → 手动添加 → 粘贴模板(替换 key) → 确认连接状态。

| # | 步骤 | 预期 |
|---|---|---|
| 1 | MCP 面板 `apifox-agent-bss` 状态 | 绿/已连接, **9 Tool 可见** |
| 1b | 工具列表 | kb_search、db_query、db_schema_discover、openapi_lookup、crm_auth、bss_api_read、config_toggle_evict、stock_mirror_ops、baseline_restore 九个都在 |
| 2 | 对话: "用 kb_search 查 dealerBranchCode 冲突" | 返回带 `kb/rules/conflict_register.md#L1-5` 引用 |
| 3 | 对话: "db_query 查 SELECT COUNT(*) FROM dual" | `ok:true`, 带行数 |
| 4 | 对话: "预览 config_toggle_evict"(不带 confirmed) | 只回 before/after 快照(preview_only), 不落写 |
| 5 | 对话: "本项目写操作流程是什么" | 按 `.trae/rules/project_rules.md` 回答(预览→人工复核→confirmed=true) |

**验收口径**: 1 + 1b + 2 + 3 + 4 + 5 全过 → 本机验证 DONE。

**预验记录**(2026-12-17, e2e 22/22):
- 回环路径 `_sop_gateway_check.py`: initialize ✅ + 9 Tool ✅
- e2e(含治理探针)`_tools/mcp_proxy_e2e.py`: **22/22 PASS**(healthz 三态、9 Tool 全见、kb_search 引用格式、BETA 拒、10.25 拦截、写工具 preview 协议、/sse 兜底、审计增长 6275→6288)
- ts.net 路径 `_sop_ts_path_check.py`: 握手 + tools/list + 真实 kb_search 调用全通(同事视角)

## 4. 超时与自愈说明

- `START_MCP_TIMEOUT_MS=30000`: 启动握手 30s(网关冷启动含 stdio 子进程拉起 6~10s, 留余量)。
- `RUN_MCP_TIMEOUT_MS=120000`: 工具调用 120s(db_query 秒级、kb_search 索引重建 1~2s, 留余量)。
- 自愈: 网关进程被杀 → C4 探针每分钟探活 → respawn(实测 6~10s)。Trae 面板 "工具列表为空" → 等 30s 重试; 持续失败上报。

## 5. Tailscale 暴露(同事接入)

### 5.0 背景: 为什么是 serve 反代(不是改绑 IP)

网关只听 `127.0.0.1`(C2/C3 红线: 不新增防火墙放行规则)。同事流量路径:

```
同事 Trae → http://laptop-eabtpqhm.tailfc12b3.ts.net:8081/mcp
         → tailscaled serve 反代 → 127.0.0.1:8081 网关 → stdio 后端 → 内网后端链
```

serve 是 tailscaled 进程内的反代, **不新增防火墙规则、不改网关绑定、零公网暴露**(tailnet only)。Host 头是 ts.net 域名, 所以需给 mcp-proxy 加一条 allowed-host(§5.2)。

### 5.1 启用 serve(管理员一次性)

```
tailscale serve --bg --http 8081 8081
tailscale serve status
:: 预期: http://laptop-eabtpqhm.tailfc12b3.ts.net:8081 (tailnet only) |-- proxy http://127.0.0.1:8081
```

### 5.2 网关 allowed-host 放行 ts.net 域名(管理员一次性)

`.mcp_proxy.env` 两键(本次已配好):

```
MCP_PROXY_BIND=127.0.0.1
MCP_PROXY_ALLOWED_HOSTS=127.0.0.1:8081,laptop-eabtpqhm.tailfc12b3.ts.net:8081
```

启动器把 `MCP_PROXY_ALLOWED_HOSTS` 逐个转成 `--allowed-host` 参数(追加式信任, 不影响回环口径)。
然后安全重启使 env 生效: `python -X utf8 _tools\c3_gateway_restart.py`(只杀自家进程树, ~30s)。

### 5.3 同事验证四态(发给同事的 2 分钟自检)

```
curl -s -o NUL -w "HTTP %{http_code}" -H "Authorization: Bearer <KEY>" http://laptop-eabtpqhm.tailfc12b3.ts.net:8081/healthz
:: 预期 204; 无 key → 401; 错 key → 401; 网关挂 → 连接拒绝/超时
```

然后同事在 Trae 里粘贴 §2.1 模板(URL 已统一 ts.net 域名)。每个同事仍需在 Trae 中使用**本地 Agent 模式**(云任务不可用, 够不到内网)。

### 5.4 关闭暴露(可选回滚)

```
tailscale serve --http=8081 off    或    tailscale serve reset
```

## 6. 排障对照表

| 症状 | 原因 | 处置 |
|---|---|---|
| `/healthz` 连接拒绝 | 网关未起 | `python -X utf8 _tools\mcp_proxy_start.py`(幂等, 健康即 SKIP) |
| 401 | key 错/未替换占位符 | 核对模板 key |
| 421 | Host 不在 allowed-host 白名单 | 走 ts.net: 确认 §5.2 两键已配 + 重启生效; 走回环: 确认用 127.0.0.1 |
| 连接超时(同事) | tailnet 不通 | 同事机装 Tailscale + 登录同 tailnet + `tailscale ping laptop-eabtpqhm` 通 |
| 工具列表为空 | 网关自愈中 | 等 30s 重试(探针 1min); 持续失败上报 |
| db_query 超时 | Oracle 链路慢 | 确认 RUN_MCP_TIMEOUT_MS=120000; 仍超时上报 |
| kb_search 结果空 | 查询词冷门 | 换关键词(中文短词靠字重叠, 试英文标识符) |
| serve 404(ts-IP 直连) | serve 只按主机名路由 | 用 ts.net 域名, 不用裸 100.x IP |

## 7. 红线(违反即停)

1. **绝不公网暴露网关**: 不映射公网端口、不给 Trae 云任务接入、不把 URL 发到公网可见处。`tailscale serve` 是 **tailnet 内**反代, 不违反此红线。
2. **绝不用 Funnel**: `tailscale funnel` 会把端口暴露到公网, 与红线 #1 直接冲突, 禁用。
3. **key 绝不入库**: 不写入仓库/项目级 mcp.json/文档/群聊; 点对点私信分发; 轮换: 改 `.mcp_proxy.env` → `c3_gateway_restart.py` → 私信通知(登记表 `_tools/c5_token_registry.json`)。
4. **绝不碰 10.25.x.x**; **8000 端口(cptr)绝禁触碰**; 云任务禁用(本地 Agent 模式强制)。

## 8. 链路拓扑(收尾)

```
[同事 Trae] --(tailnet)--> [tailscaled serve 反代]
    --(127.0.0.1:8081)--> [mcp-proxy 网关] --stdio--> [mcp_server 后端]
        --(公司内网)--> BSS TRUNK / Oracle / CRM
```

本机 Trae 与同事 Trae 走同一 ts.net URL(§2.1 统一模板), 不再有本地/远程分叉。
