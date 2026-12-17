# 服务器部署 · 供同事经 Trae 使用 — 架构解析与优化方案

> 目标读者：要把本 MCP + RAG 项目从"单人本机 stdio"升级为"一台服务器多人共用"的部署/运维人员
> 权威口径：`PHASE3_GOVERNANCE_DECISIONS.md`（7 条拍板，全部代码级强制，本文方案**不改任何治理代码**）
> 客户端事实核验：docs.trae.cn「添加 MCP Server」官方文档（2026-12 棘手点已逐条验证）

---

## 1. 现状技术框架全解

### 1.1 总体形态（三层咬合）

```
MCP Host(Claude/Cline/OpenWebUI/mcpo)  ──stdio(JSON-RPC, mcp 2.2.0)──▶  mcp_server/server.py
                                                                          │ 8 原子 Tool
                                                                          │ 横切面: audit→redact→信封
        ┌───────────────────────────────────────────────────────────────┼──────────────┐
        ▼                                                               ▼              ▼
   kb/ (RAG 知识库)                                              Oracle OCS        BSS transferRest
   BM25-lite 检索                                                 CC/CC2/CRM        TRUNK :9097
   (静态规范)                                                     (oracledb thin)   CRM Portal :9110
```

**设计哲学**（Phase 2 落地、Phase 3 固化）：
- **原子工具 + 零平行实现**：DB 复用 `kit.db`→`oracle_conn_kit`，HTTP 复用 `kit.api`，CRM 复用 `crm_auth`，划拨收编 `test_scenarios.py`。MCP 层只是薄封装。
- **知识与数据分流**：稳定规范进 `kb/` 静态索引；号码池/余额等高时效状态**绝不入索引**，走 `db_query` 实时查（R1 误判教训的制度化）。
- **写操作三保险**：预览制（confirmed≠true 只回 before/after 快照）+ 台账制（`stock_ledger.jsonl` 永不清理）+ 分级制（仅 `config_toggle_evict` 可 env 免确认）。
- **固定 stdio**（治理 #6）：服务端形态唯一；HTTP 形态由外层网关代理实现。

### 1.2 MCP 层拆解（`mcp_server/server.py`，688 行）

| 组件 | 实现 | 要点 |
|---|---|---|
| 服务框架 | `mcp.server.mcpserver.MCPServer`（mcp **2.2.0**，FastMCP 更名后） | `functools.wraps` 必须保留——SDK 从被包装函数签名推导 pydantic 入参 schema |
| 传输 | `server.run(transport="stdio")`，SDK 自管 fd0/1 UTF-8 | **import 期绝不能重包装 sys.stdout**（实测踩坑：I/O on closed file） |
| 只读 5 Tool | `db_schema_discover` / `db_query` / `openapi_lookup` / `crm_auth` / `bss_api_read` | `ToolAnnotations(readOnlyHint=True)` |
| 写 3 Tool | `config_toggle_evict` / `stock_mirror_ops` / `baseline_restore` | `destructiveHint=True`；未确认一律 `stage=preview_only` |
| 审计横切 | `audit_wrap` 装饰器 → `mcp_audit.jsonl`（30 天/50MB/留 3 代，可配） | args/result 落盘前过 `redact_obj` |
| 脱敏横切 | `redact_obj`：敏感键/裸 base64 token/内嵌 Authorization kv | 每次出口强制 |
| 环境白名单 | `YTLC_ALLOWED_ENVS`（默认 TRUNK,PREPROD）；PREPROD 无地址显式拒绝 | `_check_env` 四关 |
| 商用网段拦截 | `guard_commercial_target()`：10.25.0.0/16，base_url/参数值/path/CRM 主机/DB 主机**五层** | 命中即 ValueError，零网络请求 |
| SQL 防呆 | 单条 SELECT/WITH 强制、DML/DDL/多语句/函数伪装正则拦截、`FETCH FIRST n` 限流 | `MCP_DB_MAX_ROWS=100` |

依赖（实测本机版本）：`mcp 2.2.0 / oracledb 1.4.2（thin，无需 Oracle Client）/ requests / pytest`。

### 1.3 RAG 层拆解（`kb/` + `kb/search.py`）

**语料边界**（剥离纪律）：仅 `kb/**.md` + `INDEX.md` + `agent_sop.md`；HAR（39.7MB 含凭据）与 `_archive_phase1/` 绝不进索引。

| 维度 | 实现 |
|---|---|
| 四层语料 | `schema/`（6 篇：三 schema 铁律/ACC_NBR/状态字典/关联链/配置/套餐）· `apis/`（179 op 清洗索引 index.json + 16 富档案）· `rules/`（黄金规则 v2.0 + 冲突登记 C1~C7 + 治理规则）· `playbooks/`（8 篇排障处方） |
| 检索算法 | **BM25-lite**（k1=1.5, b=0.75），零外部依赖；分词 = ASCII 词 + **单汉字**，中英停用词表 |
| 分块 | 8 行窗口或标题边界；块 id=(文件, 起始行) |
| 元数据 | YAML front matter → `--domain/--schema/--access-mode/--source-file` 过滤 |
| 后处理 | 同 md5 片段去重（C4 双份历史）· 幽灵路径改写（C2：v27_retest_7193→Test_7193）· snippet≤1200 字符 |
| 结果格式 | 一律带 `文件#L起-止` 行号溯源引用 |
| 向量扩展 | 可选：numpy + `kb/vectors.npz` 存在时叠加余弦相似度（默认纯 BM25） |
| MCP 消费点 | `openapi_lookup` 直读 index.json；`db_schema_discover(knowledgebase=true)` 附 kb/schema 清单 |
| 冲突裁决 | `kb/rules/conflict_register.md`（治理 #5：以最新回归断言/实证为准，续记 C8+） |

**已知边界**（部署视角）：
1. **`kb_search` 不在 MCP 工具面上**——8 个 Tool 里没有通用知识检索工具；检索目前只靠 CLI（`python kb/search.py`）和场景脚本。本机同事可以跑脚本，**远程同事只有 8 个 Tool，RAG 通道等于断开**。这是多人部署的第一缺口。
2. 检索每次调用都重新 `load_corpus()` + 现建 BM25 索引（无持久化/无进程缓存），小语料（38 篇 md）下 1~2s 可接受，做 Tool 时应进程内缓存。
3. 单汉字分词对中文短语匹配偏弱（"号码池"命中靠字重叠），BM25 无语义泛化——小语料下够用，扩语料前不必动。

### 1.4 现有 HTTP 形态：mcpo（已联调 17/17 PASS）

`uvx mcpo` 把 stdio 子进程包装成 **OpenAPI/REST 端点**（每个 Tool 一个 REST path），面向 OpenWebUI「Tools 连接」这类 OpenAPI 消费方。**它不是 MCP 协议的 HTTP 传输**——这一点决定了它不适合 Trae（见 §2.1）。

---

## 2. 面向 Trae 的部署差距分析

### 2.1 传输选型：为什么是 mcp-proxy 而不是 mcpo

Trae 手动配置只认两种 MCP（官方文档核验）：

| Trae 类型 | 配置字段 | 协议 |
|---|---|---|
| stdio | `command/args/env` | MCP over stdin/stdout（本地起子进程） |
| HTTP | `url/headers` | **MCP Streamable HTTP**（远程端点） |

三个候选方案对比：

| 方案 | Trae 兼容 | 改动量 | 治理 #6（固定 stdio） | 评价 |
|---|---|---|---|---|
| **A. mcp-proxy（sparfenyuk，server mode）** | ✅ 原生 `/mcp`（Streamable HTTP）+ `/sse`（兜底老客户端） | 零代码改动 | ✅ 保持——与 mcpo 同理"网关只是协议代理，服务端形态唯一" | **推荐** |
| B. mcpo 现有网关 | ❌ Trae 不认 OpenAPI REST 当 MCP server | 零 | ✅ | 保留给 OpenWebUI 场景，不用于 Trae |
| C. `server.run(transport="streamable-http")` | ✅ | 一行传输参数（mcp 2.2.0 已支持） | ⚠️ 需修订治理 #6 | 团队规模上来后的终局形态，暂不动 |

**方案 A 实测核验**（mcp-proxy 0.15.2 源码级）：
- server mode 拉起一个 stdio 子进程，同时暴露 `Route /healthz`（GET/HEAD→204）、`Route+Mount /mcp`（Streamable HTTP，含 `/mcp`→`/mcp/` 无重定向归一化）、`/sse` + `/messages/`（SSE 兼容）；
- 入站鉴权：`MCP_PROXY_AUTH_TOKEN` 环境变量（优先于 `--auth-bearer-token`，且**自动从子进程 env 剥除**），开启后每个请求都要 `Authorization: Bearer`；
- `0.0.0.0` 绑定必须配 `--allowed-host <host:port>`（Host 校验，防 Host 头注入）；`--pass-environment` 透传宿主 env 给 stdio 子进程（凭据注入通道）；`--cwd` 指定子进程工作目录。

### 2.2 单机→多人的六项差距

| # | 差距 | 影响 | 对策 |
|---|---|---|---|
| 1 | RAG 工具面断裂（无 `kb_search` Tool） | 同事查不到排障处方/铁律，Agent 只能瞎猜 | **P0：新增第 9 个只读 Tool**（§4.1） |
| 2 | 传输：stdio 只能本地起进程 | 同事每人装 Python+clone 仓库+配凭据=灾难 | **P0：mcp-proxy 网关**（§3） |
| 3 | 凭据分发：现在凭据在本机 env/隔离区 | 发 token 给每个同事=泄漏面×N | **P1：凭据只留服务器进程 env，同事只拿一个 Bearer key** |
| 4 | 并发：mcp-proxy 每 实例=1 个 stdio 子进程，工具是同步函数→调用串行 | 大 `db_query`（数秒）会阻塞他人 | **P1：N 实例 + nginx 粘性分发**（§4.3） |
| 5 | 审计无用户身份：mcp-proxy 单一共享 token | 出了写操作无法归因到人 | **P2：nginx 按人发 key** 或先接受共享 key（§4.5） |
| 6 | kb/契约更新：`_OPENAPI_INDEX` 进程缓存、BM25 每次现建 | 更新知识要重启才生效 | **P2：更新 runbook + 重启窗口**（§4.4） |

### 2.3 Trae 侧的两个关键事实

1. **本地/云端任务二分**（Agent 窗口选 MCP 运行环境）：本地任务可连内网 HTTP MCP；**云任务跑在 Trae 云端，够不到公司内网**。BSS TRUNK/Oracle 都是内网资产 → 同事**必须用本地 Agent 模式**；绝不为此把网关暴露公网。
2. **项目级 `.trae/mcp.json` 会随仓库分发**：Trae 不支持 env 变量引用（仅 `${workspaceFolder}`），key 写进文件=入库存凭据 → **token 走每人全局配置，mcp.json 不放 key**。

---

## 3. 推荐部署拓扑与落地步骤

### 3.1 拓扑

```
同事 Trae (本地Agent) ×N ──HTTP+Bearer──▶ nginx(TLS可选/按人key可选) ──▶ mcp-proxy ×1..N :8081..808N
                                                                            │ stdio (python -X utf8 -m mcp_server.server)
                                                                            ▼
                                                              apifox-agent-bss 8(+1) Tool
                                                                            │
                                              ┌──────────────┬───────────────┴─────────┐
                                              ▼              ▼                         ▼
                                        kb/ (RAG)      Oracle OCS :11521       BSS TRUNK :9097
                                                       (oracledb thin)         CRM :9110
```

服务器前置条件：与 10.26.128.x 三平面（DB/BSS/CRM）网络可达；Python 3.10+；`pip install mcp requests oracledb pytest mcp-proxy`（或 `uv tool install mcp-proxy`）。

### 3.2 服务器侧（Linux + systemd 示例）

```bash
# 1) 代码与依赖
sudo mkdir -p /opt/apifox-agent && cd /opt/apifox-agent   # git clone <repo> 到此
pip install mcp requests oracledb pytest mcp-proxy

# 2) 凭据/治理 env（600 权限；DB 走 ORACLE_* env 覆盖，不落 config_ocs.json）
sudo tee /etc/apifox-agent/mcp.env >/dev/null <<'EOF'
YTLC_TOKEN=<内网token>
YTLC_ALLOWED_ENVS=TRUNK,PREPROD
YTLC_TRUNK_BASE_URL=http://10.26.128.14:9097/api/transferRest
ORACLE_HOST=10.26.128.2
ORACLE_PORT=11521
ORACLE_SERVICE=cc
ORACLE_USER=cc
ORACLE_PASSWORD=<密码>
CRM_BASE_URL=http://10.26.128.13:9110
CRM_USERNAME=admin
CRM_PASSWORD=<密码>
MCP_AUDIT_RETENTION_DAYS=30
MCP_AUDIT_MAX_MB=200        # 多人量级调大
MCP_AUDIT_ROTATE_KEEP=5
MCP_DB_MAX_ROWS=100
MCP_PROXY_AUTH_TOKEN=<长随机key>   # mcp-proxy 会自动从子进程剥除
EOF
sudo chmod 600 /etc/apifox-agent/mcp.env

# 3) systemd 常驻
sudo tee /etc/systemd/system/apifox-mcp.service >/dev/null <<'EOF'
[Unit]
Description=apifox-agent-bss MCP gateway (mcp-proxy)
After=network-online.target

[Service]
WorkingDirectory=/opt/apifox-agent
EnvironmentFile=/etc/apifox-agent/mcp.env
ExecStart=mcp-proxy --host 0.0.0.0 --port 8081 --pass-environment \
  --allowed-host 10.26.x.x:8081 --allowed-host mcp.internal:8081 \
  -- python3 -X utf8 -m mcp_server.server
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl enable --now apifox-mcp

# 4) 验证
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8081/healthz   # 204（需带 key 时先 -H "Authorization: Bearer ..."）
python -m pytest tests/test_phase2.py -q                                 # 离线回归门禁（治理 #7）
```

Windows 服务器备选：NSSM 注册同一命令为服务，或仿 `_tools/mcpo_start.py` 写 `_tools/mcp_proxy_start.py`（端口预检→加载凭据→拉起→健康等待，`/healthz` 代替 `/docs`）。

### 3.3 同事 Trae 端配置（每人一次性粘贴）

设置 → MCP → 手动添加（**HTTP 类型**，V1.4.1+ 原生支持 Streamable HTTP）：

```json
{
  "mcpServers": {
    "apifox-agent-bss": {
      "url": "http://10.26.x.x:8081/mcp",
      "headers": {
        "Authorization": "Bearer <MCP_PROXY_AUTH_TOKEN>",
        "START_MCP_TIMEOUT_MS": "30000",
        "RUN_MCP_TIMEOUT_MS": "120000"
      }
    }
  }
}
```

- 超时头按 Trae 官方文档（HTTP 型经 `headers` 设置）；`db_query` 可能数秒，RUN 给 120s。
- 老 Trae 只认 SSE 时：`url` 换 `http://10.26.x.x:8081/sse`（mcp-proxy 双端点天然兜底）。
- 同事**本机零依赖**：不用装 Python、不用 clone 仓库、不接触任何业务凭据。

---

## 4. 优化清单（按优先级）

### P0-1 新增第 9 个只读 Tool `kb_search`（RAG 通道接通）

当前 8 工具无通用检索，远程同事 RAG 断链。加法（不动现有任何工具）：

```python
_KB_INDEX_CACHE = None   # 进程内缓存：BM25 索引 + docs（修 CLI 每次现建的性能账）

@server.tool(name="kb_search",
    description="检索 kb/ 知识库（schema铁律/接口契约/黄金规则/排障处方），返回带文件#行号引用的片段。",
    annotations=ToolAnnotations(readOnlyHint=True))
@audit_wrap("kb_search")
def kb_search(query: str, domain: str = "", schema: str = "",
              top: int = 5) -> dict:
    # 复用 kb/search.py 的 load_corpus/BM25/过滤/去重/幽灵改写——零平行实现
    ...
```

配套：`tests/test_phase2.py` 加 3 条（引用格式/过滤/去重改写即复用现有 A 组断言思路）。收益：Trae Agent 能按 SOP 第 3 步"查历史/查铁律"真实执行，而不是靠模型幻觉。

### P0-2 传输网关换 mcp-proxy（§3 已给全套配置）

mcpo 保留给 OpenWebUI 接入（两网关可并存，各占端口）。

### P1 凭据集中 + 出口收敛

- 服务器独占 `YTLC_TOKEN/ORACLE_*/CRM_*`；同事只有一个 Bearer key。
- `config_ocs.json` 不上服务器（enc:v1 密文+同库密钥=明文，env 覆盖优先）。
- 治理护栏（白名单/10.25 五层拦截/写确认/审计/脱敏）随服务进程自动罩住**所有人**——这是本方案最大的安全收益：同事侧没有任何可绕过面。

### P1 并发扩展（按需）

单 mcp-proxy 实例=1 个 stdio 子进程=1 条 Oracle 会话，工具同步执行→串行。≤10 人低频够用；出现排队再扩：

```nginx
upstream mcp_pool { hash $http_mcp_session_id; server 127.0.0.1:8081; server 127.0.0.1:8082; server 127.0.0.1:8083; }
```
- 有状态会话按 `Mcp-Session-Id` 粘性（mcp-proxy 默认 expose 该头）；或各实例加 `--stateless` 后直接轮询。
- 每实例独立 Oracle 会话（kit.db 进程级单例、thin 自动重连，天然多进程安全）。
- 规模再大→方案 C（`streamable-http` 原生传输，单进程多会话），届时修订治理 #6 并重跑全量回归。

### P2 审计归因到人

mcp-proxy 仅单共享 key。要归因：前置 nginx 按人发 key（`map` 到统一上游 Bearer），审计侧从访问日志对时间戳关联 `mcp_audit.jsonl`；或轻改 `audit.record` 读一个透传头。先共享 key 起步、审计按"团队"记账也可接受（台账/预览制已兜底）。

### P2 kb/契约更新 runbook

```
git pull → python _tools/phase2_build_kb_apis.py（契约变更时）
→ systemctl restart apifox-mcp（清 _OPENAPI_INDEX/_KB_INDEX_CACHE 进程缓存）
```
预热验证：`curl :8081/healthz` + Trae 里点一次工具刷新。

### P2 Trae 项目规则文件（行为一致性）

仓库放 `.trae/rules/project_rules.md`（§项目级 MCP 开关开启后才生效）：浓缩 `agent_sop.md` 六步 + 写工具"预览→人工复核→confirmed=true"协议 + 黄金规则 #1/#5。所有同事的 Agent 同一 SOP 起步，减少幻觉式调用。

### P3 其他

- 监控：`/healthz` 进存活探测；`mcp_audit.jsonl` 行数/耗时做简单看板（数据已齐：tool/ok/duration_ms）。
- 审计保留随人数扩容：`MCP_AUDIT_MAX_MB=200 / ROTATE_KEEP=5`（台账永不清理，不受影响）。
- 网络收敛：防火墙只放行办公网段→8081；跨不可信网段加 nginx TLS。
- 红线不变：**绝不公网暴露**（云任务不接入）；绝不碰 10.25；Bearer key 泄漏即换（改 env 重启即生效）。

---

## 5. 治理映射核对表（部署验收用）

| 治理拍板 | 多人场景映射 | 验收 |
|---|---|---|
| #1 白名单+10.25 拦截 | 服务进程内强制，同事无法绕过 | Trae 里试 BETA/10.25 参数 → ok=false |
| #2 写分级确认 | Trae Agent 必须显式传 confirmed=true | 不带确认调写工具 → preview_only |
| #3 凭据 env/隔离区 | 凭据只在服务器 env 文件（600） | `git ls-files` 零凭据；同事端零凭据 |
| #4 brain append-only | 不受影响 | — |
| #5 冲突以实证为准 | kb 更新走 runbook | — |
| #6 固定 stdio | mcp-proxy=外层代理，服务端形态不变 | `main()` 无传输分叉 |
| #7 回归门禁 | 服务器上改动后照跑 | `pytest tests/ -q` 全绿 |

## 6. 遗留决策点

1. **Trae 云任务**：够不到内网，本文按"本地 Agent"设计；若确需云任务，须另立公网入口+强鉴权方案单独评审（不建议）。
2. **共享 key vs 按人 key**：起步共享；归因需求出现后上 nginx map。
3. **治理 #6 修订**：并发压力证明需要原生 `streamable-http` 时再动（一行改动+全量回归+拍板记录更新）。
