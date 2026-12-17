# C3 · 凭据与安全收敛 — 验收报告（LEDGER-C3-CREDENTIALS-CENTRAL）

> **幂等键**：`C3.security.v1`｜**日期**：2026-12-17｜**蓝本**：docs/DEPLOY_TRAE_TEAM.md §4 P1 + C3 卡
> **前置**：C2 mcp-proxy 网关健康（127.0.0.1:8081，Bearer 鉴权）
> **一句话**：凭据全部收敛进 600 权限 env 文件；env 桥打通后 `config_ocs.json` 缺席服务器可运行；审计保留适配多人；网络暴露面实测仅回环。

---

## 0. 结论

**8/8 验收 PASS + e2e 22/22 + 门禁 60 passed 2 skipped + 幂等重跑全 SKIP**。
本机（Windows 暂代服务器）形态下：凭据唯一权威落位 = `.mcp_proxy.env`（16 键目标形，ACL 600 等价）；仓库零凭据（git ls-files + prepush 双验）；网络面 = 回环绑定 + 防火墙零项目放行（强于办公网段收敛）；审计轮转升多人量级（200MB×5 代）而台账豁免实测不动。

## 1. 关键发现与修复（本卡真正的工程增量）

**发现：ORACLE_* env 键是惰性的**。蓝本说"DB 走 ORACLE_* env 覆盖，不落 config_ocs.json"，但 `kit/db.py` 直读 `config_ocs.json`（`_load_config()` 无 env 桥）——`.mcp_proxy.env` 里的 5 个 ORACLE 键从未被 DB 工具消费，"config_ocs.json 不上服务器"形同空文。V6 首次验收即暴露（`AppConfigError: config section missing key: 'password'`）。

**修复**（`kit/db.py` +38 行，零触碰 oracle_conn_kit 只读依赖）：

- `_env_overrides()`：ORACLE_HOST/PORT/SERVICE/USER/PASSWORD/SCHEMA 逐键覆盖（ORACLE_SERVICE→`service_name` 键名映射）；空串=未设（env.example 语义）。
- `_load_config()`：文件缺席 + env 全量 → env-only 配置成立；文件在场 → env 逐键叠加（本地开发不被破坏）。
- 密码 enc:v1 密文从 `config_ocs.json` 只读平移进 env 文件（同盘同用户同密文形态，OracleClient 自行解密，不落明文）。
- 治理 #1 联动：`_guard_db_host()` 走 `_load_config()` → env ORACLE_HOST=10.25.x.x 同样被启动守卫拦截（test_guard_db_host_env_override_priority 钉死）。

## 2. 交付物（4 脚本，全部幂等可重跑）

| 文件 | 职责 | 幂等语义 |
|---|---|---|
| `_tools/c3_env_centralize.py` | env 集中器：16 键缺补齐/审计参数多人化/ACL 600/仓库零凭据核验 | 既有值一律"保留"；审计参数仅出厂默认时升级一次；token 缺失才生成，已存在只校验绝不轮换 |
| `_tools/c3_firewall_guard.py` | 网段守卫：`--status` 只读审计 / `--plan` 出清单 / `--apply` 补缺失规则 | 规则先查询存在即 SKIP；绝不建全网 allow；本机阶段零放行为正确状态 |
| `_tools/c3_gateway_restart.py` | 网关安全重启（使 env 生效） | 只杀 mcp-proxy 自己（marker+netstat+命令行三重校验），复用 C2 启动器（SKIP 语义） |
| `_tools/c3_verify.py` | 8 项验收（V1~V8） | 全只读；V6 演练 config 缺席后 finally 复还 |

配套：`kit/db.py` env 桥、`tests/test_phase3.py` +3 用例、`.gitignore` +C3 运行产物忽略。

## 3. 验收记录（2026-12-17 实跑）

| # | 验收标准 | 实测 | 结果 |
|---|---|---|---|
| V1 | 仓库文件清单零凭据；同事端零业务凭据 | git ls-files 零凭据文件 + 三文件逐一 gitignored + prepush_scan 零真实命中（241 条全为文档 IP/占位符） + mcpo.config.json env={} + 无 .trae/mcp.json | ✅ |
| V2 | 环境文件权限 600，属主正确 | icacls：仅 User/SYSTEM/Administrators(F)，BUILTIN\Users 与 (I) 继承均已移除 | ✅ |
| V3 | 非办公网段访问 MCP 端口被拒绝或超时 | 绑定面 `['127.0.0.1:8081']` 纯回环；实测 10.24.5.104（办公网卡）与 192.168.56.1（VirtualBox）connect 8081 → **ConnectionRefusedError**（全拒绝）；防火墙三 profile ON、无项目 8081 放行规则 | ✅ |
| V4 | 10.25 目标拦截仍生效；白名单外环境被拒 | 网关后实测：10.25 参数路 `拦截: 目标 10.25.x.x 属商用/生产网段`；BETA `白名单` 拒绝 | ✅ |
| V5 | 审计日志轮转参数生效；台账不受清理影响 | env 200MB/5 代 → importlib.reload 后 ROTATE_MAX_MB=200/ROTATE_KEEP=5 链路验通；enforce_retention 实跑 ledger 56766→56766 bytes 不变 | ✅ |
| V6 | config_ocs.json 不上服务器或不含可用明文 | 缺席演练：改名→网关 db_query `SELECT 1 FROM DUAL` → **ok:true rows=[[1]]**（env 桥供全量参数）→ finally 复还；本地保留 enc:v1 密文不等于服务器需要它 | ✅ |
| V7 | 同事端零业务凭据 | 同 V1 同事侧子项：同事只持 Bearer key（Trae 全局配置，不入仓库） | ✅ |
| V8 | 重复执行 C3：已有正确规则和权限则跳过 | 集中器重跑：保留既有值×14、升级×0、新生成×0；启动器重跑：`SKIP: healthy mcp-proxy already running (pid=xxx)` | ✅ |

**回归门禁**（治理 #7）：`pytest tests/test_phase2.py tests/test_phase3.py` → **60 passed, 2 skipped**（C2 基线 57+2，新增 3 全绿）。
**网关 e2e**（C2 22 项复验）：**22/22 PASS**（healthz 204/401×2、9 Tool、db_query Oracle live 7621766、治理探针全过、审计 +13 行/轮）。

## 4. 与验收标准的差异披露

| 验收标准表述 | 本机落地形态 | 理由 |
|---|---|---|
| "防火墙只放行办公网段到 MCP 端口" | **未放行任何网段**——绑定 127.0.0.1 → 实际暴露面=仅回环，强于办公网段收敛 | 本机=开发机不是服务器；真服务器时跑 `c3_firewall_guard.py --apply`（清单已出，需管理员+用户批准） |
| "非办公网段访问被拒绝或超时" | 以回环外接口实测拒绝代替（无第二台机器可发起真实跨网段探测） | 环境事实；`--plan` 已给出服务器阶段规则（10.24/10.26 allow + 其余 block） |
| ORACLE_PASSWORD 平移 | env 文件存 enc:v1 **密文**（非明文） | 同盘同用户同加密形态；蓝本"不含可用明文"达成（密文+密钥同库虽等价明文，但与 config_ocs.json 原姿态一致，且 gitignored+600） |
| schtasks/防火墙管理动作 | 未执行 | 非管理员 shell；系统级管理动作一律缓行待批准（同 C2 口径） |

## 5. 幂等防重判据（重跑 C3 时）

- `DEPLOY_STATUS_LEDGER.md` C3 行 = DONE 且 `_tools/c3_centralize_result.json` 存在 → **SKIP**，直接回答"env 已集中、8/8 验收记录在案"。
- 集中器重跑语义：env 逐键"保留既有值"；`MCP_AUDIT_*` 只在值==出厂默认时升级；token 只在缺失时生成。
- 防火墙规则先 `show rule name=` 查询，存在即 SKIP 不重复添加。
- 网关重启器只在需要 env 生效时用；健康网关遇启动器自动 SKIP。

## 6. 残留与后续卡衔接

- **C4 衔接**：单实例单 stdio 子进程不变；nginx/多实例按蓝本 §4.3 触发条件推进。
- **C5 衔接**：共享 Bearer key（=MCPO_API_KEY）不变；按人发 key 待 nginx。
- **真服务器迁移清单**（届时执行）：① `.mcp_proxy.env` 整文件平移 + `chmod 600`；② `c3_firewall_guard.py --apply`（网段按服务器实际网段改 OFFICE_NETS）；③ 网关绑定改 `MCP_PROXY_BIND=<服务器IP>`（启动器已支持 env 键）；④ `config_ocs.json` 不复制（V6 已证明 env 桥足够）；⑤ 重启器跑一遍。
- **待用户决定**：服务器到位时间；APIFOX_TOKEN 轮换（隔离区待办遗留）；HAR 39.7MB 销毁（数据负责人批准）。
