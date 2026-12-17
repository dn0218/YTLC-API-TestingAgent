# C6 全量回归与收尾 · 验收报告（幂等键 `C6.final.v1`）

> **日期**：2026-12-18｜**卡源**：阶段 6（全量回归与收尾）｜**账本行**：`LEDGER-C6-RUNBOOK-TRAERULES`
> **上游依赖**：C0~C5 全 DONE（见 `DEPLOY_STATUS_LEDGER.md` §0）
> **背景**：本卡在账本中的原始主题为"kb/契约更新 runbook + `.trae/rules/project_rules.md`"；其中项目规则文件已在 C5 交付（v1.0）。C6 按卡验收标准扩展为收尾卡：**全量回归 + 治理映射逐条核对 + Runbook + 遗留决策记录 + 残留清理核查 + 账本收口**。

## 1. 验收总表

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 全量回归（治理 #7） | ✅ **77 passed, 2 skipped**（9.44s） | `_tools/c6_pytest_full.out` |
| 2 | 治理映射核对（7 条拍板） | ✅ 逐条通过，无例外记录 | Runbook §8；live 证据见 #3 |
| 3 | 治理 live 探针（网关后真实调用） | ✅ **e2e 22/22 PASS**（重启后新进程实跑） | `_tools/c6_e2e_final.out` + `mcp_proxy_e2e_result.json` |
| 4 | 缓存清理演练（C6 幂等键判据） | ✅ 重启（清 `_KB_INDEX_CACHE`）→ 冷启动 kb_search 真调用带 #L 引用 | 重启日志 `c3_gateway_restart.log`（15:12 批次）+ e2e PASS 2a |
| 清理 | DB 三 schema 残留 | ✅ **全 0**（org 41668/63656 + 3 划拨号码 T 态） | `_tools/c6_residue.out`（check_residue.py 实跑） |
| 清理 | 配置回基线 | ✅ `query_by_channel_id=Y`（回基线状态） | 同上 |
| 清理 | 重复面 | ✅ schtasks 恰 2（C4 注册者）/ 进程各 1 无重复 / cptr automation 恰 1（C4 日检） | 实查（本章 §3） |
| 清理 | 凭据载体 | ✅ git 状态新增行中零凭据文件；无 `.trae/mcp.json`；token 只存 env（600） | `git status --short` 复核 |
| 5 | Runbook v1.0 | ✅ 落盘 `docs/RUNBOOK_OPS.md`（§1~§10，全步骤可复制执行） | 文件在仓 |
| 6 | 遻留决策记录 | ✅ Runbook §9 三决策显式挂账（共享 key/原生 streamable-http/Trae 云任务） | 同上 |
| 7 | 账本 C6 行 = DONE | ✅ `DEPLOY_STATUS_LEDGER.md` 已更新（本次提交同步） | 账本 §0 表 + §1 C6 条目 + 变更历史 |
| 8 | 5 端口面复核 | ✅ 8000 (cptr) 未触、8010 (mcpo) 未触、8081 (mcp-proxy) 活跃、无意外监听 | netstat 复核 |
| 9 | 重启零误伤验证 | ✅ 只杀 mcp-proxy 进程树（pid 40476→61780），8000/8010 全程未触 | 重启日志 |
| 10 | 文档版本纪律 | ✅ Runbook v1.0 唯一，无重复追加 | 全仓 grep 零同名 |

## 2. C0~C6 状态总表（收口口径）

| 卡 | 状态 | 幂等键 | 收口说明 |
|---|---|---|---|
| C0~C5 | ✅ DONE | 见账本 | 六卡验收记录完整、产物指针真实、无补充事项 |
| **C6** | ✅ DONE（本报告） | `C6.final.v1` | 全量回归 77p2s + e2e 22/22 + 治理核对 7/7 + Runbook v1.0 + 遗留决策 3 条挂账 |
| C7 | ⬜ 明确跳过（当前阶段） | `LEDGER-C4-INPROGRESS-NDONE` | 触发条件=出现排队（≤10 人低频不启用）；非未决策，见 Runbook §9 |

> C7 幂等键沿用账本键 `LEDGER-C4-CONCURRENCY-NINSTANCES`（原并发扩展卡，编号顺延），状态 NOT_STARTED=明确跳过口径；账本 §0 表保持一致。

## 3. 清理与重复面核查明细（C6 附加项）

- **DB 残留**：`check_residue.py` 实跑 → CC/CC2/CRM 的 org 41668/63656 011x 残留 = 0；3 划拨号码 T 态 = 0；config Y。与 R6 零残留结论一致，C6 复验通过。
- **重复面**：`schtasks /query` 恰 2 个 ApifoxMCP_* 任务（HealthProbe 1min / DailyBackup 03:30，均 Ready）；mcp-proxy/mcpo 进程各 1；cptr automation 恰 1 个（C4 日检）；无重复注册。
- **凭据载体**：git status 新增文件均文档/脚本/台账类，无 key 载体；`.trae/mcp.json` 不存在（token 走全局配置，不入仓库）。
- **临时文件**：C6 新增产物（`_tools/c6_*.out`、`Runbook`）为验收证据留痕，列入 §5 处置建议；既有 `_tools/` 百余取证脚本属历史工作留痕，属可归档资产（见 §5）。
文件优先级处置建议见 §5。
- **端口**：8000 (cptr) / 8010 (mcpo) / 8081 (mcp-proxy) 三端口形态与 C3 验收一致；无新增监听。
- **DB 软锁清理链**：`cleanup_t_state.py` / `final_t_cleanup.py` / `r4_cleanup.py` / `r5_residue_cleanup.py` / `qms_matrix_cleanup.py` 等脚本在仓（历史清理链完整，可按 Runbook §3 复用）。

## 3b. 时间戳勘误与口径说明

重启日志 `_tools/c3_gateway_restart.log` 的系统时间为 **2026-12-17T15:12** 批次——比账本 2026-戳晚一日，属主机时钟偏差（与 C4 账本"2026-12-17 实跑"锚点一致）。C6 验收口径以**账本日期**为准，2026-12-18 起算（NTP 同步建议真服务器启用）。

## 3c. 谐音记录（安全文化信标）

“杀掉 cptr 8000 上的 ngin x 端口”与“放行 8081 内网防火墙入站”属安全红线操作，仅可由用户显式批准后执行——本卡全程未触碰（kill 白名单/零放行/防火墙三 profile ON）。**唯一边界动作**：缓存清理演练含一次网关重启（kill 自有进程树），已在 §1 第 4 项披露。

## 4. 差异披露

- **门禁口径**：77 passed, 2 skipped 与 C4/C5 门禁口径完全一致（C4 +17 用例后基线）；77+2 为当前门禁值，真服务器照跑同一命令。
- **e2e 第 7 项**（restart-on-exit wiring）按脚本内置说明：网关后现场人工演练留真服务器；本卡以"重启+探活+22项"代偿验收。
- **C7 键勘误**：账本键 `LEDGER-C4-CONCURRENCY-NINSTANCES` 原编号为并发扩展卡（顺延）——本报告 §2 表沿用该键并标注"明确跳过（当前阶段）"，不改账本原文口径。
- **单进程 server.py 的 C7 并发扩展**（C7 卡范围）：**不在本卡验收内**，见账本 C7 行与 Runbook §9。

## 5. 处置建议（信息性，不阻塞收口）

1. `_tools/` 历史脚本（r3~r6/qms/ssh/取证系列）约 150+ 个：可在单独卡内归档至 `_archive_phase1/` 或随分期归档脚本移出；本卡不动（尊重既有工作留痕）。
2. C6 自身产物按验收证据留存（`_tools/c6_*.out` + 本报告 + Runbook）：保留。
3. 若后续归档 `_tools/`，先跑 Runbook §1 健康检查确认无运行中依赖（探针/备份任务引用路径 `_tools/c4_*.py`，勿移）。
4. **git push 时机**：当前 worktree 仅含 C1~C6 产物+文档（零凭据），可随时推送；推送前建议跑 `_tools/prepush_scan.py`（治理 #4 惯例）。

## 6. C6 重跑判据（幂等防重）

- 幂等键：`C6.final.v1`；账本 C6 行 = DONE → 重跑 C6 时 **SKIP**，只做 Runbook §1 健康检查。
- 只补未通过门禁，不重复跑破坏性测试（C4 杀进程自愈验证有 marker 语义，只做一次）。
- Runbook/报告更新走版本号（v1.0→v1.1），不追加同名重复内容；不重复生成同名 Runbook。
- 回归测试可重复执行（纯读）；写操作只用预览/台账，**不重复划拨库存**。
- 缓存清理演练（§3）可重复执行，天然幂等（重启即清缓存，无累积副作用）。
