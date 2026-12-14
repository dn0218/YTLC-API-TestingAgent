---
id: rules.conflict-register
domain: rules
access_mode: read
source_files:
  - agent_sop.md#第3步/约束提醒
  - INDEX.md#全局黄金规则+缺陷索引
  - shared_brain.md#L185-261(重复段)/L359-404(重复段)/L719-723(幽灵引用)
  - Test_7193/summary.json
keywords: [冲突, 勘误, 幽灵路径, v27_retest_7193, 口径冲突, SOP冲突, 权威口径]
freshness: stable
updated: 2026-12-11
---

# 冲突登记表（Conflict Register）

> Phase 2 知识收敛原则：同类知识只留一个权威出处。下表逐条裁决"谁对谁错、以哪个文件为准"。

## C1 — dealerBranchCode 规则冲突（SOP vs INDEX）⚠ 高频踩坑

| 侧 | 主张 | 出处 |
|---|---|---|
| agent_sop.md 红线#2 | "dealerBranchCode 一律省略" | `agent_sop.md` §约束提醒 |
| INDEX.md 黄金规则#2 | 原文已加删除线标注"已废止"（R2 实证叶节点网点码必要） | `INDEX.md` L81 |

**裁决**：**按接口域分流**——
- write 业务接口（newConnection/changeMsisdn/termination 等）：**省略**（v26 TC-01/10 实证：传任何值→1003 "The dealer branch code does not exist."）。
- queryMsisdnList：**传叶节点 ORG_CODE**（如 A77820002MN→org 63656，V$SQL_BIND_CAPTURE 实证；非叶节点→空列表；缺失+config=Y 踢 DEF-1 渠道分支缺失）。
权威出处：`kb/rules/global_golden_rules.md` 规则#2 + `kb/apis/queryMsisdnList.md`。

## C2 — 幽灵路径 `v27_retest_7193/`

- `shared_brain.md` L719-723 引用 `v27_retest_7193/`（evidence_scn.json 等）——**该目录不存在**（os.path.exists=False）。
- 实际位置：`Test_7193/`（evidence_scn.json 62KB + evidence_sweep.json 124KB + summary.json + TA_BZ6395_7193.docx）。
**裁决**：凡需 7193 证据，一律引用 `Test_7193/`；检索命中 `v27_retest_7193` 时自动改写（kb/search.py 已内置映射）。

## C3 — 7193 间隔扫描口径冲突（summary.json vs brain）

| 侧 | 主张 |
|---|---|
| `Test_7193/summary.json` | 1500/2000ms 间隔判 **DEFECT**；`max_repro_interval_ms=2000` |
| `shared_brain.md` L721-722 | 1500/2000ms 判"灰区"（切换成功但改额被 2034 拒）；"最长复现间隔=700ms" |

**裁决**：**以 `Test_7193/summary.json`（结构化证据）为准**：1500/2000ms=DEFECT，max_repro=2000ms；brain 的 700ms 是最早复现观测、灰区说法未固化进证据——两者并存时引用结构化证据，并把 700ms 标注为"最早复现观测值（非上限）"。安全间隔建议维持 3s。
**待人工确认项**：产品侧对 1500/2000ms 灰区的最终定性（关联 Phase 1 §6-Q5）。

## C4 — shared_brain.md 整段重复

- `[TC-01✅已解决] newConnection 完整打通路径`（订单 1220992）：L185-222 与 L224-261 **逐字双份**。
- `[STAGE-4] runbooks 提取与 kit 重构`：L359-380 与 L383-404 双份（95% 同）。
**裁决**：原文件冻结为审计底稿（append-only 铁律不破坏）；结构化派生只收录一份，出处标注 `shared_brain.md#L185-261`（另注明"内容在 L224-261 重复出现"）。检索层对同 hash 片段去重。

## C5 — task_progress.md 双位置

- `kit/brain.py:15` 写根目录 `task_progress.md`（**不存在**）；活文件在 `v26_postrollback2/task_progress.md`。
**裁决**：不改 kit.brain（冻结原则）；新增进度经 MCP/kit.brain 写根目录（首次写入会自动创建，路径即生效）；历史进度读取仍指向 v26_postrollback2/。

## C6 — INDEX.md 大小写双态

- SOP 引 `index.md`（4 处）、实际文件 `INDEX.md`——Windows 同文件，git/Linux 断链。
**裁决**：新知识统一引用 `INDEX.md`；SOP 原文不改（冻结），以本登记表 C6 覆盖。

## C7 — 口径：评测集权威环境

- TRUNK（10.26.128.14）经 R4 金丝雀确认**未部署修复版本**（未见 00643 报错路径）。
**裁决**：缺陷复现=TRUNK（当前行为=开发报告 N 口径：网点腿常开/渠道腿缺席）；修复验收=部署确认后先用 ch2 金丝雀 30s 验证再跑全套（Retest_Guide.md §5）。

## C8 — 环境白名单演进（Phase 2 报告 vs Phase 3 拍板）

- Phase 2 报告/代码默认白名单为 `BETA,TRUNK`；Phase 3 技术经理拍板**仅 `TRUNK,PREPROD`**，且 `10.25.x.x` 商用网段服务端硬拦截。
**裁决**：以 `PHASE3_GOVERNANCE_DECISIONS.md` #1 为准（已代码落地 + kb/rules 黄金规则 #9 同步）；Phase 2 报告 §6.2 配置示例中的 BETA 基址仅作历史参考。冲突总原则见决策 #5：以最新通过的回归断言/实证为准。

## C9 — MCP 传输形态（Phase 2 双形态 vs Phase 3 固定 stdio）

- Phase 2 报告给出 stdio 与 `--http` 双形态；Phase 3 拍板**固定 stdio**（stdout 零非协议输出），`--http` 参数仅为兼容保留（静默接受、仍跑 stdio）。
**裁决**：以 `PHASE3_GOVERNANCE_DECISIONS.md` #6 为准；OpenWebUI 等多客户端接入统一经 MCPO/OpenAPI 代理桥（不得再启用进程内 HTTP 模式）。
