# 运维 Runbook v1.0（`C6.final.v1` / `LEDGER-C6-RUNBOOK-TRAERULES`）

> **定位**：本机（Windows 开发机）与未来真服务器的**可复跑运维手册**——每一步都是可复制执行的命令，不依赖口头知识。
> **权威口径**：`PHASE3_GOVERNANCE_DECISIONS.md`（治理 7 条）＋ `DEPLOY_STATUS_LEDGER.md`（状态账本）＋ `docs/DEPLOY_TRAE_TEAM.md`（部署蓝本）。
> **更新纪律**：版本号递增（v1.0→v1.1），不重复生成同名文件；每次更新 kb/契约后走 §3 流程。

---

## 0. 服务拓扑与端口红线（30 秒前知）

```
同事 Trae (本地Agent) ──HTTP+Bearer──▶ mcp-proxy :8081 (127.0.0.1)
                                          │ stdio: python -X utf8 -m mcp_server.server
                                          ▼
                                     9 Tool (5只读+kb_search只读 / 3写)
                                     ├─ kb/ (RAG, BM25, 进程内缓存 _KB_INDEX_CACHE)
                                     ├─ Oracle CC/CC2/CRM (10.26.128.2:11521, thin)
                                     └─ BSS TRUNK :9097 / CRM Portal :9110 (10.26.128.13)
```

| 端口 | 用途 | 红线 |
|---|---|---|
| **8000** | cptr.exe 后端 | **绝禁触碰**（所有 kill 脚本已设白名单校验） |
| **8010** | mcpo 网关（OpenWebUI/OpenAPI 场景保留） | 不动，并存 |
| **8081** | mcp-proxy 网关（Trae 主入口，Streamable HTTP + /sse 兜底 + /healthz） | 唯一对外服务面 |
| 10.25.x.x | 商用网段 | **绝不访问**（guard 五层拦截是底线） |

凭据位置：`.mcp_proxy.env`（16 键，600 ACL，gitignored）＋ `.mcpo.env`（既有）＋ `.secrets_quarantine/`（enc:v1）——均**不入 git**。

---

## 1. 健康检查（每分钟自动 + 手工）

```bash
# 1) 网关存活（带 Bearer，token 在 .mcp_proxy.env 的 MCP_PROXY_AUTH_TOKEN）
curl -s -o NUL -w "%{http_code}\n" -H "Authorization: Bearer <KEY>" http://127.0.0.1:8081/healthz
# 预期 204；不带 key 预期 401（= 鉴权生效）

# 2) 自动探针状态（C4 注册的 schtasks，每 1 分钟心跳）
schtasks /query /tn "ApifoxMCP_HealthProbe" /fo list | findstr "Status LastRun NextRun"
type _tools\c4_task_probe.log     # 连续 healthy 即正常

# 3) 日检（cptr automation 每天 09:30，异常才告警）
#    automation 列表见 cptr；事件流: type _tools\c4_ops_events.jsonl

# 4) 9 Tool 全可见 + 治理探针一键复验（22 项，纯读非破坏）
python -X utf8 _tools/mcp_proxy_e2e.py     # 预期 22/22 PASS
```

**判读**：healthz 401（无 key）= 正常鉴权；healthz 拒带 key 请求 = token 轮换后 env 未生效 → 走 §4 重启。

---

## 2. 服务重启（使 env / kb / 代码变更生效）

**唯一正确姿势**（自动探针也是这条链路）：走安全重启器，绝不 taskkill /PID 手杀：

```bash
python -X utf8 _tools/c3_gateway_restart.py
```

它做四件事（每件有留痕 `_tools/c3_gateway_restart.log`）：
1. **只杀 mcp-proxy 自己的进程树**——PID 双口径（marker + netstat 8081 监听者），且命令行必须含 `mcp-proxy` 特征，**绝不匹配 8000 (cptr) / 8010 (mcpo)**；
2. 等端口释放；
3. 复用幂等启动器 `_tools/mcp_proxy_start.py` 重拉（env 只补缺失键，**既有值一律保留、token 不轮换**）；
4. 验证 healthz 204。

**预期耗时**：≤10s（实测 6.2s respawn + 探针链路自愈 ≤300s SLA，杀整树实测 68.7s）。
**手工兜底**（重启器失效时）：

```bash
python -X utf8 _tools/mcp_proxy_start.py     # 幂等：健康即 SKIP，外部占用者则中止不抢占
python -X utf8 _tools/mcp_proxy_watchdog.py --once   # 检出异常 → respawn
```

**杀进程验证链**（事后必查）：

```bash
netstat -ano | findstr ":8081" | findstr LISTENING    # 新 PID 在听
netstat -ano | findstr ":8000"                        # cptr 仍在（未误伤）
```

---

## 3. 知识库（kb/）与契约更新 → 缓存清理

**背景**：`_OPENAPI_INDEX`（openapi_lookup）与 `_KB_INDEX_CACHE`（kb_search BM25 索引）都是**进程内缓存**——更新语料/契约后必须重启进程才生效（C1 设计：语料 mtime/size 指纹变化自动失效重建，但需新进程读到新指纹）。

```bash
# 1) 拉取最新（本机开发即 git pull；真服务器从主干拉）
git pull origin main

# 2) 契约变更时重建 kb/apis 索引（无变更可跳）
python -X utf8 _tools/phase2_build_kb_apis.py

# 3) 重启 = 清两缓存（唯一途径，见 §2）
python -X utf8 _tools/c3_gateway_restart.py

# 4) 预热验证：冷启动 kb_search 真调用（索引重建即此步完成）
python -X utf8 _tools/mcp_proxy_e2e.py    # 看 PASS 2a: kb_search ok (file#L citation)
#    Trae 侧：新开对话点一次 kb_search 刷新即可。

# 5) 离线回归门禁（治理 #7：改动后照跑）
python -X utf8 -m pytest tests/ -q        # 预期 77 passed, 2 skipped
```

**语料边界提醒**：只允许 `kb/**.md` + `INDEX.md` + `agent_sop.md` 进索引；HAR（39.7MB 含凭据）与 `_archive_phase1/` 绝不进。

---

## 4. Token 轮换（Bearer key 泄漏即换）

```bash
# 1) 生成新 key（仅此一处改值；绝不入 git/命令行）
python -c "import secrets; print(secrets.token_urlsafe(32))"

# 2) 写入 .mcp_proxy.env 的 MCP_PROXY_AUTH_TOKEN=<新key>（手工编辑，保持 600 ACL）

# 3) 重启生效
python -X utf8 _tools/c3_gateway_restart.py

# 4) 分发：新 key 私信发同事（登记表只记状态不记 key 本体）
#    _tools/c5_token_registry.json  recipients 状态更新

# 5) 验证：旧 key 访问 → 401；新 key → 204
curl -s -o NUL -w "%{http_code}\n" -H "Authorization: Bearer <旧key>" http://127.0.0.1:8081/healthz   # 401
curl -s -o NUL -w "%{http_code}\n" -H "Authorization: Bearer <新key>" http://127.0.0.1:8081/healthz   # 204
```

**纪律**：token 只存 env 文件；绝不写进 `.trae/mcp.json`（会随仓库分发）；登记表零 key 本体。
**业务凭据轮换**（YTLC_TOKEN/ORACLE_PASSWORD/CRM_PASSWORD）同理：改 env → §2 重启 → §1 验证。

---

## 5. 备份与恢复

### 5.1 每日备份（自动，schtasks 03:30）

```bash
schtasks /query /tn "ApifoxMCP_DailyBackup" /fo list | findstr "Status NextRun"
type _backup\manifest.jsonl       # 每日清单: 文件/大小/sha256
```

备份集：`kb/` + `INDEX.md` + **台账 `stock_ledger.jsonl`（永不清理）** + 冻结快照（账本/基线清单）+ pip freeze 快照 + 审计 + `.mcp_proxy.env`（DPAPI CurrentUser 加密件）。产物：`_backup/apifox_backup_YYYYMMDD.zip`（+ 同名 `.env.dpapi`）。双上限：保留 14 天 + 总量 512MB，超限先删最旧。

**手工补跑**（当日份缺失时）：

```bash
python -X utf8 _tools/c4_backup.py --run     # 当日 zip 已存在则 SKIP
```

### 5.2 恢复（按需拼装）

```bash
# 1) 找回目标日: 查 manifest.jsonl 取 YYYYMMDD
# 2) 解压知识库/台账（覆盖前先手工确认目录干净）
tar -xf _backup\apifox_backup_<YYYYMMDD>.zip -C .    # Windows 10+ 自带 tar
# 3) env 恢复（DPAPI 仅本机本用户可解；跨机迁移时手工重录 env 值，不用加密件）
# 4) 重启 + 门禁: python -X utf8 _tools/c3_gateway_restart.py && python -X utf8 -m pytest tests/ -q
# 5) 验证: §1 全绿 + kb_search 命中 + db_query ok:true
```

**注意**：恢复是**写动作**——先跑 `pytest` 门禁再放流量；台账恢复后不删既有行（append-only 纪律）。

---

## 6. 端口/防火墙变更

**当前正确状态**（C3 已验收，勿动）：mcp-proxy 绑定 **127.0.0.1:8081**（回环）；防火墙三 profile ON、**零放行规则**（回环外全拒绝——实测 10.24.5.104:8081 connect refused）。

- **真服务器迁移时才放行**（需管理员 + 显式批准）：

```bash
# 出清单（先 --plan 后 --apply；规则已存在则 SKIP）
python -X utf8 _tools/c3_firewall_guard.py --status
python -X utf8 _tools/c3_firewall_guard.py --apply   # 仅服务器迁移场景，本机禁用
```

- 改绑定面：`.mcp_proxy.env` 加 `MCP_PROXY_BIND=<服务器IP>` → §2 重启（启动器自动带 `--allowed-host`）。
- **红线**：绝不公网暴露（Trae 云任务不接入——见 §9 遗留决策 3）；绝不放行 10.25.x.x；8000/8010 不入任何放行规则。

---

## 7. 故障排查（8 源日志 → 症状 → 处置）

```bash
python -X utf8 _tools/c4_logs.py --help          # 8 源日志一键查询（网关/探针/审计/备份/事件流…）
python -X utf8 _tools/c4_probe.py --once         # 即刻探针+异常自愈
```

| 症状 | 先查 | 处置 |
|---|---|---|
| 同事报 Trae 连不上 | `_tools/mcp_proxy_server.log` + healthz | 401→key 错/轮换后 env 未生效→§4；connection refused→网关死→§2 重启（探针应 ≤300s 自愈，否则手工） |
| kb_search 结果过期 | §3 缓存 | 语料更新未重启→§3 走一遍 |
| db_query 持续超时 | `_tools/c4_logs.py` Oracle 源 + `mcp_audit.jsonl` 耗时字段 | 内网 DB 抖动；thin 自动重连，恢复后自愈；持续超时联系 DBA |
| 写操作同事说"没生效" | `mcp_audit.jsonl` + 台账 | 大概率 `stage=preview_only`（未传 confirmed=true）→按 `.trae/rules/project_rules.md` 三问协议走 |
| 审计文件暴涨 | `mcp_audit_stats.json` / env 三参 | env 已是 200MB×5 代×30d；仍超则调 `MCP_AUDIT_MAX_MB` → §2 重启（台账永不清理不受影响） |
| 探针反复 respawn | `_tools/c4_ops_events.jsonl` 找 `gateway_rescue` | 看网关日志定位崩溃根因；代码级问题→修复后 pytest 门禁→§2 |
| 备份未出当日份 | `_backup\manifest.jsonl` + `schtasks /query` | 手工 `c4_backup.py --run`（幂等 SKIP 已存在的） |
| 端口 8081 被外部占用 | `netstat -ano` + `_tools/mcp_proxy_runtime.marker.json` | 启动器/重启器都会**中止不抢占**；人工确认占用者身份后处理 |

**升级路径**（都不在本机做）：并发不足 → C7（N 实例+nginx 粘性）；归因到人 → nginx map 按人 key；见 §9。

---

## 8. 治理映射核对表（C6 全量终验 2026-12-18 实跑）

| 治理拍板 | 多人场景映射 | 验收方式与结果 |
|---|---|---|
| #1 白名单+10.25 拦截 | 服务进程内强制，同事无法绕过 | ✅ e2e live：BETA 拒 / PREPROD 显式拒 / 10.25 params+path 双路拦截（22/22 第 3a-3d 项） |
| #2 写分级确认 | Trae Agent 必须显式 confirmed=true | ✅ live：写三工具未确认全回 `stage=preview_only`（22/22 第 4a-4c 项） |
| #3 凭据 env/隔离区 | 凭据只在服务器 env（600），同事仅持 Bearer | ✅ C3 验收 8/8：git ls-files 零凭据、icacls 600、回环外拒绝；C6 复验 git 状态无新增凭据载体 |
| #4 brain append-only | 不受影响 | ✅ 无违反（台账/brain 全程 append 语义） |
| #5 冲突以实证为准 | kb 更新走 runbook | ✅ §3 即 runbook 化流程；`kb/rules/conflict_register.md` 续记口径不变 |
| #6 固定 stdio | mcp-proxy=外层代理，服务端形态唯一 | ✅ 进程树实证：proxy→`python -X utf8 -m mcp_server.server` stdio 子进程；`main()` 无传输分叉（tests 断言常驻） |
| #7 回归门禁 | 改动后照跑 | ✅ C6 实跑 `pytest tests/` → **77 passed, 2 skipped**（9.44s） |

**例外记录**：无例外。#4/#5 无需部署侧动作，属"明确通过"而非"未验"。

---

## 9. 遗留决策记录（显式挂账，未拍板前不实施）

| # | 决策点 | 现状口径 | 触发条件 / 升级路径 |
|---|---|---|---|
| 1 | **共享 key vs 按人 key** | 共享 key 起步（C5 口径；登记表 mode=shared，零 key 本体） | 出现审计归因需求 → 前置 nginx `map` 按人发 key（蓝本 §4 P2）；升级前共享口径已由台账+预览制兜底 |
| 2 | **是否改原生 streamable-http** | 不改（治理 #6 固定 stdio；mcp-proxy 外层代理满足现状） | 并发压力证明单代理不够且 nginx 多实例仍不敷用 → 修订治理 #6（一行改动+全量回归+拍板记录更新）；预期收益=单进程多会话 |
| 3 | **Trae 云任务不接入** | 明确不做：云任务跑 Trae 云端够不到内网资产；为此把网关暴露公网违反红线 | 若业务强需求出现 → 另立公网入口+强鉴权方案**单独评审**（不建议）；在此之前同事一律本地 Agent 模式（已写入接入文档与项目规则） |

**并发扩展（C7）顺延说明**：原"并发扩展"卡编号顺延为 C7（键 `LEDGER-C4-CONCURRENCY-NINSTANCES` 不变），触发条件 = 出现排队（≤10 人低频不启用），属"明确跳过（当前阶段）"而非"未决策"。

---

## 10. 幂等防重（重跑 C6 时读这段）

- 幂等键：`C6.final.v1`；先读 `DEPLOY_STATUS_LEDGER.md` C6 行——DONE 即 **SKIP**，只做 §1 健康检查。
- 只补未通过门禁，不重复跑破坏性测试（C4 的杀进程自愈验证有 marker 语义，只做一次）。
- 本文档更新走版本号（v1.0→v1.1），不追加同名重复内容；不重复生成 Runbook。
- 回归测试可重复执行（纯读）；写操作只用预览/台账，**不重复划拨库存**。
- 缓存清理演练（§3）可重复执行，天然幂等（重启即清缓存，无累积副作用）。
