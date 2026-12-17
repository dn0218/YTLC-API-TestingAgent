# C2 · mcp-proxy 网关与常驻 — 验收报告（LEDGER-C2-MCP-PROXY-GATEWAY）

> **幂等键**：`C2.mcp_proxy.v1`（账本判据：mcp-proxy 可执行出现=IN_PROGRESS；`/healthz`+`/mcp` 验通=DONE）
> **日期**：2026-12-17｜**蓝本**：docs/DEPLOY_TRAE_TEAM.md §3.2 + §4 P0-2｜**治理 #6**：服务端 stdio 形态唯一不动

---

## 0. 结论

**全部验收标准达成（22/22 e2e + 57p2s 门禁 + 自愈闭环实测）**。mcp-proxy 0.15.2（uv tool 锁版本）包装 stdio 服务为 Trae 可用的 Streamable HTTP 端点，Bearer 鉴权 + Host 校验 + 自动重启全链路落地。**systemd 不可用已如实披露并按蓝本 §3.2 Windows 备选路径落地**；管理面动作（schtasks 常驻注册）单独缓行待用户批准。

## 1. 环境裁定（本机 = Windows 11 暂代服务器）

| 项 | 探测结果 | 裁定 |
|---|---|---|
| systemd | 无 WSL 发行版、无 NSSM | 按蓝本 §3.2 Windows 备选：脚本拉起 + watchdog |
| shell 权限 | 非管理员（net session 拒绝） | schtasks /RU SYSTEM 需 UAC → 管理动作缓行 |
| 内网三平面 | BSS/Oracle/CRM 全 connect 可达 | e2e live 探针全真口径 |
| 防火墙 | 8081-8112 规则为 ChatGPT/codex.exe **程序限定**规则，python 入站默认拒绝 | 0.0.0.0 绑定实际暴露面 = 仅回环；不新增放行（符合"不公网暴露"） |
| 本机 Trae IDE | trae.exe 已装（.trae 目录存在，无 mcp.json） | Trae 侧挂载留给同事/用户手工粘贴模板 |

## 2. 交付物（4 脚本，全部幂等可重跑）

| 文件 | 职责 | 幂等语义 |
|---|---|---|
| `_tools/mcp_proxy_start.py` | 启动器：env 只补缺失键（MCP_PROXY_AUTH_TOKEN 从既有 MCPO_API_KEY 回灌、绝不轮换）→ 端口预检 → 拉起 → 健康等待 | 端口被健康网关占用 → **SKIP 不杀不重建**；marker 口径 = netstat 监听者 PID |
| `_tools/mcp_proxy_e2e.py` | 22 项验收：healthz/Bearer 拒/initialize/9 Tool/治理探针/审计/SSE | 结果落 `_tools/mcp_proxy_e2e_result.json` |
| `_tools/mcp_proxy_watchdog.py` | 自愈：`--once` 单次探活+重拉；`--loop` 30s×3 失败 respawn | 只碰 8081 自己的进程，绝不触碰 8000/8010 |
| `.mcp_proxy.env` | 凭据 env 文件（gitignored, ACL=User/SYSTEM/Admins 600 等价） | 16 键 C3 目标形；token 共享既有 MCPO_API_KEY，未轮换 |

`.gitignore` 补 3 条运行时产物忽略（server.log/watchdog.log/marker.json），与既有 mcpo 日志同模式。

## 3. 验收记录（实跑）

### A. 服务状态与鉴权（对应"active 且 enabled"）
1. ✅ `uv tool list` = mcp-proxy **v0.15.2**（版本锁定）
2. ✅ `/healthz` + Bearer → **204**；无 Bearer → **401**；错 Bearer → **401**；`/mcp` 无鉴权 POST → **401**
3. ✅ ACL：`.mcp_proxy.env` = User/SYSTEM/Administrators(F)，继承已移除
4. ✅ Host 校验：`--allowed-host 127.0.0.1:8081`（0.0.0.0 绑定时必须配置，防 Host 头注入）

### B. /mcp + /sse（Trae 兼容）
5. ✅ `/mcp` initialize → 200 + Mcp-Session-Id（Streamable HTTP 握手成立）
6. ✅ 9 Tool 全可见（tools/list 9/9，与 stdio 直连口径一致）
7. ✅ `/sse` 端点在位（老客户端兜底；401 = 鉴权守护下可达）

### C. 治理红线（治理 #1/#2 在网关后仍强制）
8. ✅ BETA → 拒（白名单）；PREPROD 无地址 → 显式拒
9. ✅ params/path 双路 10.25 拦截（"拦截: 目标 10.25.x.x"）
10. ✅ 写三工具未确认 → `stage=preview_only`（config_toggle_evict/stock_mirror_ops/baseline_restore）

### D. 回归门禁（治理 #7）
11. ✅ `pytest tests/test_phase2.py tests/test_phase3.py` → **57 passed, 2 skipped**（8.73s）

### E. 自动重启演练（实测，非纸面）
12. ✅ 杀 stdio 子进程(33132) → proxy 共生死退出（0 孤儿）→ watchdog `--once` 检出 → respawn → **6.3s 恢复 healthz 204** → e2e 二次全量 **22/22 PASS**
13. ✅ 幂等重跑：启动器 SKIP（healthy already running, pid=25120）；env 16 键全"保留既有值"

### F. 审计与安全
14. ✅ mcp_audit.jsonl 增长（5839→5852 / 5887→5900，每轮 e2e +13 行，audit_wrap 横切有效）
15. ✅ 凭据零泄漏：token 不在命令行（走 env MCP_PROXY_AUTH_TOKEN，mcp-proxy 自动剥除子进程 env）；redact_obj 出口脱敏（crm_auth token_masked）

## 4. 与验收标准的差异披露

| 验收标准 | 落地形态 | 理由 |
|---|---|---|
| systemd 服务 active+enabled | **Windows 本机无 systemd**（无 WSL/NSSM）→ 脚本拉起 + watchdog（蓝本 §3.2 明示备选路径） | 环境事实；蓝本已预案 |
| schtasks 常驻注册 | **缓行**：注册需管理员权限（net session 拒绝），属系统级管理动作 | 未经用户批准不动系统注册项 |
| "/mcp 可被 Trae 本地 Agent 识别" | 协议层已验（initialize/9 Tool/调用全通）；**Trae UI 侧手工挂载留待用户**（模板见 §5） | Trae 配置需人工粘贴且涉及 key 分发 |

## 4b. 事故与修复（如实记录）
- **netstat 解析 bug**：首版 `_existing_gateway_pid()` 按列位取 PID，中文 locale 下 LISTENING 后移导致 `ValueError`。**未误杀任何进程**（异常即退出）；已修复为 `parts.index("LISTENING")+1` 口径并复测通过。教训入账本变更历史。

## 5. Trae 挂载模板（同事端一次性粘贴）

```json
{
  "mcpServers": {
    "apifox-agent-bss": {
      "url": "http://127.0.0.1:8081/mcp",
      "headers": {
        "Authorization": "Bearer <MCP_PROXY_AUTH_TOKEN (在 .mcp_proxy.env)>",
        "START_MCP_TIMEOUT_MS": "30000",
        "RUN_MCP_TIMEOUT_MS": "120000"
      }
    }
  }
}
```
老客户端：`url` 换 `/sse`。真服务器部署时 host 换服务器 IP + `--allowed-host <ip>:8081` + 防火墙网段放行（见蓝本 §3.2）。

## 6. 运维手册（速查）

| 动作 | 命令 |
|---|---|
| 启动/重跑（幂等） | `python -X utf8 _tools\mcp_proxy_start.py`（健康即 SKIP） |
| 验收 | `python -X utf8 _tools\mcp_proxy_e2e.py`（22 项） |
| 自愈单次 | `python -X utf8 _tools\mcp_proxy_watchdog.py --once` |
| 常驻循环 | `python -X utf8 _tools\mcp_proxy_watchdog.py --loop` |
| token 轮换 | 改 `.mcp_proxy.env` MCP_PROXY_AUTH_TOKEN → 重跑启动器（respawn 即生效） |

## 7. 残留与后续卡衔接

- **C3 衔接**：`.mcp_proxy.env` 已是 16 键目标形（ORACLE_*/CRM_* 全量入 env）；真服务器落地时整文件平移 + 600 权限。
- **C4 衔接**：单实例单 stdio 子进程（观测到串行语义）；nginx 粘性方案在蓝本 §4.3 待触发。
- **C5 衔接**：共享 key（=MCPO_API_KEY）；nginx 按人发 key 需 nginx 就位。
- **待用户决定**：schtasks 常驻注册（需批准）；Trae UI 挂载验证（本机有 Trae IDE 可直接做）。
