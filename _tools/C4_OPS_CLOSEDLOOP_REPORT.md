# C4 · 24/7 运维闭环 — 验收报告

> **幂等键**：`C4.ops.v1`（账本行 `LEDGER-C4-OPS-CLOSEDLOOP`）
> **日期**：2026-12-17｜**验收**：19/19 PASS（`_tools/c4_ops_verify.py`）｜**门禁**：77 passed 2 skipped
> **上游依赖**：C2 网关（watchdog/启动器）、C3 凭据（`.mcp_proxy.env` 16 键 600 ACL）

---

## 1. 卡片要求 → 落地形态总表

| 卡片要求 | 落地物 | 实测证据 |
|---|---|---|
| 健康探针定时任务，失败自动重启 | `ApifoxMCP_HealthProbe` schtasks（每分钟）→ `c4_probe.py --once`：探活失败**即刻** respawn（复用 C2 启动器） | 杀进程树实测：13:48:07 探针检出 → respawn 6.3s → 全程 **68.7s 恢复**（含探针周期等待）≤ SLA 300s |
| 每日备份：知识库/写台账/依赖锁/环境文件加密 | `ApifoxMCP_DailyBackup` schtasks（每日 03:30）→ `c4_backup.py --run` | 当日份 234KB zip：kb/ 38 文件 + **stock_ledger.jsonl** + 冻结快照×2 + pip freeze 快照 + 当期审计；`.env.dpapi`（DPAPI CurrentUser，回验 16 键可解） |
| 日志走系统日志，应用审计按配置轮转 | eventcreate 需管理员不可用 → **结构化事件流** `c4_ops_events.jsonl`（JSONL+轮转 20MB×5 代）；应用审计轮转 env 生效 | audit 实载 200MB/5 代/30 天（C3 铺设，C4 复核）；事件流已记录 gateway_rescue |
| 磁盘与日志上限明确 | `c4_ops_config.json`：disk_cap_mb=512、ops events 20MB×5、audit 200MB×5 | 备份目录 0.22MB/512MB；enforce 双重上限（keep_days=14 + cap，当日份豁免） |
| 告警 | cptr 原生日检自动化（每天 09:30）：网关/备份当日性/unhealthy 事件/磁盘水位/任务在位 五项 | automation `f7f16cc5` 已激活，异常时 notify |

## 2. 产物清单（8 件，全部幂等可重跑）

| 产物 | 职责 | 幂等语义 |
|---|---|---|
| `_tools/c4_ops_config.json` | 权威配置（探针周期/SLA/备份集/轮转/磁盘/任务名） | 参数唯一事实源，改配置不改代码 |
| `_tools/c4_probe.py` | 健康探针 + 即刻自愈 + 事件记录（`--once`/`--check-quiet`） | 健康=只探不动；respawn 走 C2 启动器（健康即 SKIP） |
| `_tools/c4_backup.py` | 每日备份（`--run`/`--status`） | 当日份存在 → SKIP 不重做 |
| `_tools/c4_register_tasks.py` | schtasks 幂等注册器（`--status`） | 同名任务 TR 一致 → SKIP；不一致默认不动（`--force` 才覆盖） |
| `_tools/c4_logs.py` | 统一日志查询（8 源 + grep + tail + manifest） | 纯只读 |
| `_tools/c4_selfheal_test.py` | 一次性破坏性自愈验证 | 结果留痕后重跑 SKIP（`--force` 才重做） |
| `_tools/c4_ops_verify.py` | 19 项验收总检 | 只读复核 |
| `tests/test_phase4_ops.py` | 17 项单测（配置/备份内容/TR 解析/事件轮转/env 链路） | 门禁组成 |

运行时产物（gitignored）：`_backup/`（zip+dpapi+manifest）、`c4_ops_events.jsonl`、`c4_task_{probe,backup}.log`、`c4_selfheal_result.json`。

## 3. 验收实测记录（2026-12-17）

1. **A/B 自动恢复**：`taskkill /F /T`（整树=proxy+stdio 子进程）→ 探针任务 53s 后检出（分钟周期）→ respawn 6.3s → healthz 204 → `gateway_rescue` 事件入流 → **68.7s ≤ 300s SLA** ✅
2. **C 备份**：当日 zip 234032 bytes，**台账在 zip 内**（首版遗漏已修复重验）；DPAPI 回验 16 键 ✅
3. **D 日志/轮转/磁盘**：`c4_logs.py` 8 源可查（gateway/watchdog/probe/backup/events/audit/ledger/server）；audit 实载 200/5/30；disk_cap=512 明确入配置 ✅
4. **E 幂等防重三重实测**：
   - 注册器重跑：`SKIP: task ApifoxMCP_HealthProbe already registered with identical TR`（×2 任务）
   - 备份重跑：`SKIP: backup for 20261217 already exists — not recreated`
   - 自愈重跑：`SKIP: destructive self-heal test already PASSED ... Pass --force to redo`
5. **探针任务真实性**：`c4_task_probe.log` 每分钟心跳 `{"status": "healthy"}` 连续多轮 + `schtasks /Run` 手动触发 SUCCESS
6. **门禁**：`pytest tests/test_phase2.py tests/test_phase3.py tests/test_phase4_ops.py` → **77 passed, 2 skipped**

## 4. 差异披露（如实）

1. **systemd 不可用**（Windows 11 无 WSL/NSSM，C2 已定论）→ schtasks 代替。**关键解锁**：实测非管理员 shell 可注册/查询/删除普通计划任务（`/RU SYSTEM` 才需管理员）——C2 时"常驻注册需管理员"的制约实际只针对 SYSTEM 账户形态。
2. **"日志走系统日志"**：`eventcreate` 写 Windows 事件日志需管理员（实测 Access denied）→ 以结构化事件流 JSONL + 每日轮转（20MB×5 代）落地，语义等价（可查/可轮转/上限明确）。真服务器有管理员时一行命令可换。
3. **"依赖锁文件"**：本机无 uv.lock/pyproject.toml（依赖=uv tool + 系统 python site-packages）→ 以 `pip freeze` 快照入每日备份 zip 等价落地（可精确复原依赖清单）。
4. **告警通道**：cptr automation 是本机生态原生告警面（每天 09:30 巡检→notify）。卡片未指明告警接收端，此为最可达通道；真服务器迁移时换邮件/IM webhook 一行事。
5. **备份时间 03:30**：schtasks 任务已注册，明晨 03:30 首跑之前以手动 `--run` 产物验收集（当日份已存在 → 届时任务会 SKIP，属幂等设计内行为）。
6. **探针 SLA 语义**：`rescue_sla_sec=300` 覆盖"探针周期（≤60s）+ respawn（实测 6.3s）+ 裕量"。探针每分钟跑 + 失败即刻 respawn（不等连击计数）= 最快恢复路径。

## 5. 事故与修复（本卡内）

| # | 问题 | 修复 |
|---|---|---|
| 1 | 备份 zip 首版漏了台账（`ledger` 只赋值未 append 进 `included`） | 补 append + 删旧备份重做 + zipcheck 验证 `stock_ledger.jsonl` 在内 |
| 2 | schtasks `/XML` 声明 UTF-16 实际 UTF-8 字节（Windows 经典坑）→ ET 解析失败 → 幂等 SKIP 判定失效（重跑去 create） | BOM 优先判定 + 剥 XML 声明行再解析；重跑实测 SKIP 恢复 |
| 3 | `/ST 0330` 非法（schtasks 要求 `03:30`） | 修 desired_tr 时间格式 |
| 4 | f-string 隐式拼接跨行语法错误 | 显式括号拼接 |

## 6. 真服务器迁移清单（届时执行）

1. `_tools/c4_*.py` + `c4_ops_config.json` 随仓库走；备份目录改绝对路径或保持项目相对
2. systemd 双 unit 代替 schtasks（probe timer 1min + backup timer 03:30）——TR 命令行直接搬
3. `eventcreate`/Windows 事件日志在 Linux 换 syslog/journald（c4_probe 事件流保留为兼容层）
4. DPAPI 换 `openssl enc` 或 vault；告警换邮件/webhook
5. 先跑 `c4_register_tasks.py`（或 systemd enable）→ `c4_probe.py --once` → `c4_backup.py --run` → `c4_selfheal_test.py`（重做一次破坏性验证，`--force`）

## 7. 重跑判据（幂等防重）

账本 C4 行 = DONE → 重跑 C4 时 **SKIP**（直接回答"闭环在运行、验收记录见报告"）。组件级：
- 注册器：同名任务 TR 一致 SKIP / 不一致默认不动
- 备份：当日份存在 SKIP
- 自愈验证：结果留痕 SKIP（绝不重复杀进程）
- 验收：`c4_ops_verify.py` 只读复跑
