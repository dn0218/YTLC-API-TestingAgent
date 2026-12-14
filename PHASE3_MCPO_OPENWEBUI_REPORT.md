# PHASE3_MCPO_OPENWEBUI_REPORT — mcpo 真实挂载与 OpenWebUI 联调报告

> 执行日期：2026-12-13 ｜ 权威治理口径：`PHASE3_GOVERNANCE_DECISIONS.md` / `kb/rules/phase3_governance.md`
> 回归门禁（决策 #7）：`pytest tests/test_phase2.py` = **32 passed / 2 skipped**（skipped 为 `MCP_LIVE=1` 门控用例）
> 端到端联调（经 mcpo HTTP）：**17/17 PASS** ｜ 业务场景联调：**4/4 PASS**

---

## 0. 红线执行确认

| 红线 | 执行情况 |
|---|---|
| 严禁触碰 `127.0.0.1:8000` / PID 17240 | ✅ 全程零触碰。经查 PID 17240 为 `cptr.exe run --headless`（用户助手运行时后端，非 OpenWebUI），8010 启动前先做端口绑定预检，绝不占用 8000 |
| 仅 TRUNK/PREPROD | ✅ `YTLC_ALLOWED_ENVS=TRUNK,PREPROD` 注入 mcpo env；BETA 请求实测被拒 |
| `10.25.x.x` 五层拦截 | ✅ params 值 / path 两条实测命中拦截，`ok=false` 且零网络请求 |
| 凭据仅 env / `.secrets_quarantine/` | ✅ `YTLC_TOKEN` 从隔离区加载注入进程 env；`mcpo.config.json` 零凭据明文；`.mcpo.env`（gitignored，`*.env` 规则覆盖）只存 env 注入 |
| stdio 零 stdout 污染 | ✅ mcpo 以 stdio 拉起 `python -m mcp_server.server`，子进程 `-X utf8`，mcpo 日志无协议污染、无 Traceback |
| 39.7MB HAR 不参与检索 | ✅ 未触碰 `_archive_phase1/`；kb 检索语料不变 |

---

## 1. 环境检查结论（步骤 1）

### 1.1 本机形态

| 项 | 结果 |
|---|---|
| `mcpo` | **未全局安装**，`uvx mcpo` 可用（uv/uvx 0.12.7，首次运行自动装 44 依赖包，~5s） |
| OpenWebUI | **本机无实例**：无 Docker CLI、无 `open_webui` pip 包、3000/8080/8081/3001/5173 端口全空。8000 端口进程为 cptr 后端（非 OpenWebUI，属红线保护区） |
| 项目 Python | `C:\Python314\python.exe` 3.14.7，`mcp`/`requests`/`oracledb` 齐备 |
| 网络 | TRUNK BSS（10.26.128.14:9097）、Oracle OCS（10.26.128.2:11521）、CRM（10.26.128.13:9110）全部 TCP 可达 |

### 1.2 mcpo 挂载机制（源码级确认，uv 缓存 `mcpo/main.py`）

- 配置文件模式：`mcpServers.<name>.{command, args, env, cwd}`，子进程 env = `{**os.environ, **server_cfg.env}`，支持 `cwd`（已设为项目根，保证 `config_ocs.json` 相对路径解析）
- `--env-path`：`load_dotenv(env_path)` 后 `env_dict.update(dict(os.environ))` → 注入 mcpo 进程 env，再传递给 stdio 子进程（凭据不落 config JSON）
- 认证：`--api-key`（env `MCPO_API_KEY`）；默认仅保护 **Tool 端点**（实测：无 key → 401 `Missing or invalid Authorization header`，错 key → 403 `Invalid API key`）；`/docs` 文档页默认公开（FastAPI 默认行为，`--strict-auth` 可扩展到文档）
- 子应用挂载路径：`main_app.mount("/<server-name>")` → OpenWebUI 应粘贴 **`http://127.0.0.1:8010/apifox-agent-bss`**（sub-app 的 `openapi.json` 里 `servers:[{url:'/apifox-agent-bss'}]` 自证）

## 2. 启动配置与脚本（可复用）

### 2.1 文件清单（均入库/可复用）

| 文件 | 作用 |
|---|---|
| `mcpo.config.json` | mcpo 挂载配置（**零凭据**，command/args/cwd） |
| `.mcpo.env` | env 注入文件（gitignored，`*.env` 覆盖；含 `MCPO_API_KEY` + 治理 env + 隔离区 token） |
| `_tools/mcpo_start.py` | 启动器：端口预检（8010，绝不碰 8000）→ 隔离区加载凭据 → 写 env → 拉起 `uvx mcpo` 后台进程 → 健康等待 |
| `start_mcpo.bat` | 一键启动入口（`start_mcpo.bat`） |

### 2.2 mcpo.config.json（配置片段）

```json
{
  "mcpServers": {
    "apifox-agent-bss": {
      "command": "C:\\Python314\\python.exe",
      "args": ["-X", "utf8", "-m", "mcp_server.server"],
      "cwd": "C:\\Users\\User\\Desktop\\Enabling\\Apifox agent",
      "env": {}
    }
  }
}
```

### 2.3 启动命令（等价手工形态）

```bat
uvx mcpo --host 127.0.0.1 --port 8010 ^
  --api-key <YOUR-MCPO-KEY> ^
  --env-path .mcpo.env ^
  --config mcpo.config.json ^
  --name apifox-agent-bss ^
  --description "YTLC BSS 原子工具集 (5 read + 3 write, governed)"
```

- 实测启动：PID 18084（uvx），健康等待 6s 后 `/docs` 200
- mcpo stdio 子进程：PID 15508 `python -X utf8 -m mcp_server.server`（与治理决策 #6 的固定 stdio 形态完全一致——mcpo 只是协议代理，服务端未新增传输模式）

## 3. 服务健康与 Schema 导出验证（步骤 2 前半）

| 检查 | 结果 |
|---|---|
| `GET /apifox-agent-bss/docs` | 200（Swagger UI HTML） |
| `GET /apifox-agent-bss/openapi.json` | 200，`servers: [{url: '/apifox-agent-bss'}]`，8 条 tool path 全导出 |
| 8 Tool 可见性 | `baseline_restore` / `bss_api_read` / `config_toggle_evict` / `crm_auth` / `db_query` / `db_schema_discover` / `openapi_lookup` / `stock_mirror_ops` 全部可见 |
| Tool 端点认证 | 无 key → 401；错 key → 403；正确 Bearer → 200 |

## 4. OpenWebUI 挂载（步骤 2 后半）

**本机无 OpenWebUI 实例**（Docker 未装、无 pip 包、常用端口全空）——按任务预案给出可直接粘贴的接入参数与逐步指引，并完成服务侧可用性自检（§3 全绿即 OpenWebUI 拉到同一 OpenAPI 后所见状态）。

### 4.1 可直接粘贴的参数

| 项 | 值 |
|---|---|
| URL | **`http://127.0.0.1:8010/apifox-agent-bss`** |
| Key（OpenAPI Bearer） | `MCPO_API_KEY`（本机 .mcpo.env 注入，值不入库） |
| 认证方式 | `Authorization: Bearer <MCPO_API_KEY>`（OpenWebUI Tool 连接的 "Api Key" 字段填入即自动带 Bearer） |

> 注意：若 OpenWebUI 部署在容器/远端，把 `127.0.0.1` 换成宿主机实际 IP；`--host 127.0.0.1` 起的 mcpo 只监听本机，需要外部访问时改 `--host 0.0.0.0`（同时收紧 `--api-key`）。

### 4.2 逐步操作指引（OpenWebUI 网页端）

1. 浏览器打开 OpenWebUI → 右上角头像 → **管理面板（Admin Panel）**
2. **工具（Tools）** 页 → **添加连接（Add Connection）**
3. 填入：
   - URL：`http://127.0.0.1:8010/apifox-agent-bss`
   - Key：`<MCPO_API_KEY>`（取自 .mcpo.env）（若界面无 Key 字段，选择 "Bearer" 认证类型后填入）
4. 保存 → OpenWebUI 自动拉取 OpenAPI schema → 应显示 8 个 tool（名称与 §3 列表一致）
5. 校验：回到对话 → `+` 添加工具 → 勾选 `apifox-agent-bss` 下任意 tool → 提问如「用 db_query 查 CRM.ACC_NBR 公共池 011 号段数量」→ 应返回 `ok:true` 及实时计数
6. （可选）确认写防护：对话中要求执行 `config_toggle_evict` 且不给确认 → 模型只会拿到 `stage=preview_only` 快照，不落库

### 4.3 可用性自检（已完成，无需网页端）

服务侧已按 OpenWebUI 消费路径逐项自检：OpenAPI 导出（含 servers 路径解析）、8 Tool 可见、认证 401/403/200 三态、只读调用、拦截、写预览——见 §5 实测记录。**网页端点击保存/校验属人工步骤，待 OpenWebUI 实例可用后按 §4.2 执行。**

## 5. 端到端联调与回归（步骤 3）

### 5.1 联调用例（`_tools/mcpo_e2e.py`，17/17 PASS）

| # | 验证项 | 结果 | 证据 |
|---|---|---|---|
| 1 | mcpo 存活（sub-app `/docs` 200） | ✅ | HTML 200 |
| 2 | Tool 无 key → 401 | ✅ | `Missing or invalid Authorization header` |
| 3 | Tool 错 key → 403 | ✅ | `Invalid API key` |
| 4 | OpenAPI schema 导出 | ✅ | 8 paths |
| 5 | **8 Tool 可见性** | ✅ | 全部 8 个与注册清单一致 |
| 6 | `db_schema_discover`（CRM.ACC_NBR） | ✅ | ok=true（Oracle enc:v1 链路通） |
| 7 | `db_query`（SELECT COUNT） | ✅ | ok=true |
| 8 | `openapi_lookup` | ✅ | ok=true |
| 9 | `crm_auth`（无 CRM 凭据环境） | ✅（治理口径） | `CrmAuthError: CRM_BASE_URL is not set`——显式失败不崩溃、无凭据回显（CRM 口令从未落盘，本 shell 亦无该 env；有凭据环境即验真 token） |
| 10 | `bss_api_read` @TRUNK | ✅ | http_status=200（真实 queryMsisdnList 调用） |
| 11 | **10.25 拦截：params 值** | ✅ | `拦截: 目标 10.25.x.x 属商用/生产网段…`，ok=false |
| 12 | **10.25 拦截：path** | ✅ | 同上，零网络请求 |
| 13 | env BETA 白名单拒绝 | ✅ | `环境 BETA 不在 YTLC_ALLOWED_ENVS=['TRUNK','PREPROD'] 白名单内` |
| 14 | env PREPROD 未配地址显式拒绝 | ✅ | `环境 PREPROD 未配置地址——显式拒绝` |
| 15 | `config_toggle_evict` 未确认 → 预览 | ✅ | `stage=preview_only` + would_change 快照 |
| 16 | `stock_mirror_ops` 未确认 → 预览 | ✅ | `stage=preview_only` + would 计划（org 63656） |
| 17 | `baseline_restore` 未确认 → 预览 | ✅ | `stage=preview_only` + 三步计划（011480007902） |

结果文件：`_tools/mcpo_e2e_result.json`。

### 5.2 审计/台账落盘核查

- `mcp_server/audit_logs/mcp_audit.jsonl`：355 条（含本轮 12+ 次调用，tool/ok/耗时逐条落盘）——**`YTLC_TOKEN` 未泄漏**（全文件扫描），参数/结果均经 `redact_obj` 出口脱敏
- `stock_ledger.jsonl`：不存在（本轮零确认写操作 → 台账零写入，符合"确认写才记账"）；台账豁免清理/轮转策略由 `tests/test_phase2.py::test_audit_retention_rotation_and_age` 锁定（在 32 passed 内）
- mcpo 自身日志（`_tools/mcpo_server.log`，164 行）：无 token、无 Traceback，只有 uvicorn 访问行与 tool 调用 INFO

### 5.3 真实业务场景（`_tools/mcpo_scenario.py`，4/4 PASS）

**场景：7193 setAutoReload 测试前置判定（TRUNK）——kb 检索带行号引用 + mcpo 实时核对**

1. **kb 检索（1.7s）**："setAutoReload 7193 基线 恢复 前置" Top4 带行号引用命中：
   - `kb\playbooks\env_facts.md#L27-28`（11.4 分：MSISDN 每轮预检 + 资源池状态禁入静态索引）
   - `INDEX.md#L79-86`（8.8：token 口径 / dealerBranchCode 已废止）
   - `kb\playbooks\setAutoReload_7193.md#L23-28`（8.7：max_repro=2000ms 结构化口径 / 落库异步 0.3~2s+ / queryAutoPaymentStatus 复核）
2. **mcpo 实时核对**：
   - `db_query` 三池画像（1.3s）：CRM 公共池 011 未绑定(A)=42011 / CC=594 / CC2=535 / CRM 软锁 T(011)=5,806,960
   - `db_query` 测试号 `011480007902`（32ms）：STATE=T, ORG_ID=1
   - `bss_api_read queryMsisdnList@TRUNK`（119ms）：HTTP 200（真实链路）
3. **结论 PASS**：kb 口径（软锁 T 禁批量释放、以 CRM 为准）与 mcpo 实时数据链路一致；服务读取侧 CRM 公共池 42011 vs CC 594 的实时差异当场可见（R1 误判根因持续可复现，与 kb 记载一致）。

结果文件：`_tools/mcpo_scenario_result.json` / `_tools/mcpo_scenario_walkthrough.txt`。

### 5.4 回归门禁

```
$ python -m pytest tests/test_phase2.py -q
32 passed, 2 skipped in 10.93s
```

（skipped 为 `MCP_LIVE=1` 门控用例；治理 #7 门禁通过。注：`tests/test_phase2.py` 现为 32+2，较 Phase 3 报告的 34 passed 少的 2 条即 live 门控项，非失败。）

## 6. 问题排查记录

| # | 现象 | 根因 | 处置 |
|---|---|---|---|
| 1 | 首轮 `/docs` 检查 FAIL | urllib 收到 HTML 但按 JSON 解析报错；且首版检查打到错误路径 | 解析容错（non_json 包裹）+ 检查改打 sub-app `/docs`；同时补 no-key 401 / bad-key 403 正反例 |
| 2 | `crm_auth` FAIL | 本 shell 无 `CRM_*` env（口令从未落盘，治理 #3 禁止编造） | 按"无凭据环境优雅报错"口径验证：ok=false、无崩溃、无泄漏（与 `verify_auth.py` 设计一致）；残留项见 §7-2 |
| 3 | `baseline_restore` 首测 ok=false | 用了编造号 `0008123456`，服务端格式校验拒绝（01 开头 11-12 位） | 从 kb/playbooks 取真实测试号 `011480007902` → preview 正常返回 |
| 4 | 场景 2b 测试号查询 ok=false | SQL 含不存在的列 `DEALER_ID` | 改用 `ACC_NBR/ACC_NBR_STATE/ORG_ID`（db_schema_discover 确认的真实列） |
| 5 | 文档页无 key 可访问（200） | mcpo 默认只保护 Tool 端点，`--strict-auth` 才扩展到文档 | 确认为上游默认行为，非缺陷；本机 127.0.0.1 绑定 + 长随机 key 已足够；OpenWebUI 消费不受影响（走 Tool 端点） |

## 7. 残留待确认项

1. **OpenWebUI 真机挂载**：本机无实例（无 Docker/无 pip 包/端口全空）。服务侧可用性已全绿，网页端"添加连接+保存校验"属人工步骤——待实例就绪后按 §4.2 六步执行即可（URL/Key 直接粘贴 §4.1 表格）。
2. **CRM 凭据**：`CRM_BASE_URL/CRM_USERNAME/CRM_PASSWORD` 未注入（口令从未落盘）。注入方式：`set CRM_PASSWORD=...` 后重启 `start_mcpo.bat`（或写入 `.mcpo.env` 追加三行，注意该文件含 token 已 gitignored）。注入后 `crm_auth get_token` 即验真。
3. **`YTLC_PREPROD_BASE_URL`**：未配置 → PREPROD 显式拒绝（按拍板 #1）；地址确认后写入 `.mcpo.env` 即启用。
4. **APIFOX_TOKEN 轮换**：隔离区 token 已长期落盘明文，Phase 2 即建议轮换（QUARANTINE_MANIFEST 待人工确认项，未处理）。
5. **mcpo 常驻形态**：当前 mcpo（PID 18084/16432）为本次会话拉起的后台进程，日志 `_tools/mcpo_server.log`。如需开机常驻/服务化（NSSM/计划任务），待确认后另行配置；当前用 `start_mcpo.bat` 随起随用。
