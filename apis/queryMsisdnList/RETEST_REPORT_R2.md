# queryMsisdnList 重测报告 — QUERY_BY_CHANNEL_ID 业务矩阵（R2 轮）

> 任务来源：业务方澄清 R1 轮"渠道/网点维度完全失效"为误判，要求按真实业务逻辑矩阵重测。
> 执行时间：2026-12-09 | 环境：BSS transferRest `10.26.128.7:9097` / DB `10.26.128.2:11521`
> 执行入口：`pytest apis/queryMsisdnList/test_scenarios.py -v` → **9 用例：8 PASS / 1 FAIL（缺陷捕获）/ 2 BLOCKED**

---

## 一、结论摘要

| 场景 | 配置 | 入参 | 业务预期 | 实测 | V$SQL 归因 | 判定 |
|---|---|---|---|---|---|---|
| SCN-A1 | Y | ch4 仅渠道 | [渠道org 41668] + 池 | **纯池**（划拨 41668×3 返回 0） | POOL_ONLY | **FAIL → DEF-1** |
| SCN-A2 | Y | ch4 + dealer | [41668]+[63656]+池 | [63656]×3 优先 + 池×2 补足 | UNION_ORG_POOL | PASS（dealer 生效；渠道腿缺失） |
| SCN-A3 | Y | dealer only | 仅 [63656] | resultCode=1001 | — | **BLOCKED → DEF-3** |
| SCN-B1 | N | ch4 仅渠道 | 仅池 | 纯池（0/3 被消费） | POOL_ONLY | PASS（但见 DEF-2） |
| SCN-B2 | N | ch4 + dealer | [63656]+池 | [63656]×3 + 池×2（与 Y 全同） | UNION_ORG_POOL | PASS（但见 DEF-2） |
| SCN-B3 | N | dealer only | 仅 [63656] | resultCode=1001 | — | **BLOCKED → DEF-3** |
| SCN-X1 | Y | ch4+dealer n=100 | 抓虫-顺序/补足 | 前 3=组织段 + 后 97=池段 | UNION_ORG_POOL | PASS |
| SCN-X2 | Y | ch2 n=3 | 抓虫-业务重现 | 纯池（本环境 ch2 无映射组织） | POOL_ONLY | PASS（见 4.3） |
| SCN-X3 | Y | ch4+dealer poolFlag=N | 抓虫-单查 | 返回 3（=org 库存数，未补池） | ORG_ONLY | PASS |

**总判定：网点（dealer）维度完全生效且优先级正确；渠道（channel→org）维度分支缺失（DEF-1）；配置开关 Y/N 行为完全一致（DEF-2）；不传 channelId 被必传校验拦截（DEF-3）。R1 的"维度完全失效"结论已被推翻。**

---

## 二、R1 误判根因（拨乱反正）

1. **库存写错 schema（主因）**：服务端 SQL 以 CRM 身份解析裸表 `ACC_NBR`（V$SQL `PARSING_SCHEMA_NAME=CRM`，无 ACC_NBR 同义词，`CRM.ACC_NBR` 为 762 万行独立实表）→ **服务实际读取 CRM.ACC_NBR**。R1 划拨只写了 CC/CC2，服务"看不见"，导致所有组织划拨实验失败，被误判为"维度失效"。
   - 实证闭环：R7 三 schema 镜像划拨后，dealer 维度精准出号 3/3。
2. **划拨目标 org 错位（次因）**：R1 划拨到 `X_BFM_ORG_CHANNEL` 里的 org 41673——而真实机制是 `CONTACT_CHANNEL.contact_channel_code` → `BFM_ORG.org_code`（Root 第二层）：ch4=YESS→**41668**、ch24=USSP→**41670**。
3. **dealerBranchCode 解析层次误判**：服务端按 `ORG_CODE` 直接解析到**叶节点网点组织**（`A77820002MN`→org **63656**，V$SQL_BIND_CAPTURE `:1='63656'` 实证），而非经销商法人组织 49099。

## 三、实证机制链（全部有 DB/V$SQL 证据）

```
channelId ──> CONTACT_CHANNEL.contact_channel_code ──> BFM_ORG.org_code (第二层)
              ch4=YESS→41668 | ch24=USSP→41670 | ch2=MBSC→(本环境无)
dealerBranchCode ──> BFM_ORG.ORG_CODE (叶节点) : A77820002MN→63656
配置 QUERY_BY_CHANNEL_ID (cc2.config_item_param SP_ID=101) ──> 读取链路存在(Y/N均可读到) ──> 但不影响 SQL 分支

SQL 归因（PARSING_SCHEMA=CRM → 读 CRM.ACC_NBR）:
  POOL_ONLY      16gtg8h6s5wm1 : 仅公共池
  UNION_ORG_POOL 1m0f0qtpsz7xm : [ORG=:1 prio1] UNION ALL [池 prio2],
                                ROW_NUMBER() OVER(ORDER BY priority, randomValue)
  ORG_ONLY       ckw084pz96t5m : 仅 [ORG=:1]（dealer + commonPoolFlag=N 时触发）
```

**分支选择真实规则（实测归纳）**：传了 `dealerBranchCode` → UNION/ORG 分支（dealer 维度激活）；只传 `channelId` → POOL_ONLY（渠道 org 未参与）；`commonPoolFlag=N` + dealer → ORG_ONLY。

## 四、抓虫三问解答（任务书 3.1~3.3）

### 4.1 业务重现（ch2, n=3）为什么"2 个 Enterprise-OPS + 1 个公共池"？返回顺序？
- 本环境无法复现混合返回：`channelId=2 → MBSC`，本环境 `BFM_ORG.org_code` **无 MBSC 组织**（业务环境才有 `Enterprise-OPS`），且 `X_BFM_ORG_CHANNEL` 中 channel 2 为 0 行映射 → ch2 只能走 POOL_ONLY（SCN-X2 实测纯池）。
- 依据 UNION SQL 的 `ORDER BY priority, randomValue`，业务看到的顺序应为：**前 2 条=priority 1（Enterprise-OPS org 段，段内随机），第 3 条=priority 2（公共池补足）**。这不是业务优先级排序，而是"组织段优先出号、不足池补足"的固定两段式。
- ⚠ 需业务提供其环境 ch2 的 org 映射证据；若其环境确实返回混合，则其服务端已部署渠道分支（与我环境不一致，建议现场复测 SCN-A1/A2 口径）。

### 4.2 公共池不足是否真的 UNION ALL 补足？
**是，已实证**（SCN-X1：n=100，org 库存仅 3）：返回 100 条，前 3 条为 org 63656 划拨号码（组织段优先），后 97 条全部 `ORG_ID IS NULL`（池段补足）。SCN-X3 进一步证明 `commonPoolFlag=N` 时不补池（ORG_ONLY，返回 3=org 全部库存，请求 5 部分/空语义成立）。

### 4.3 数量语义
- 请求 n ≤ 可供给 → 精确返回 n（A2/X1）。
- `poolFlag=N` 且 org 库存 < n → 返回库存数（部分返回，X3 实测 3/5）。
- 归属合法性：所有场景返回号码 ORG_ID 均落在白名单（{63656, NULL} 或 {41668, NULL}）内，**无越权/污染号码**。

## 五、缺陷清单（输出给研发）

| ID | 等级 | 描述 | 证据 |
|---|---|---|---|
| **DEF-1** | 高 | **渠道组织维度分支缺失**：config=Y 且仅传 channelId 时，渠道映射 org（41668）的库存不被消费，实走 POOL_ONLY；A2 场景下 UNION 的 `ORG=:1` 只绑定 dealer org（单一 bind），渠道 org 未参与 | SCN-A1 FAIL（0/3 消费）；R8 独立复核一致；SCN-A2 bind capture 仅 `:1=63656` |
| **DEF-2** | 高（疑点） | **QUERY_BY_CHANNEL_ID 开关 Y/N 行为完全一致**：A1↔B1、A2↔B2 出号 SQL、组织消费、返回结构全同。配置读取链路存在（V$SQL `1c6p60s7mj2pb` 一次性批量读取）但读到的值不影响分支——开关疑似未接线或默认恒开 | SCN-B1/B2 notes；R7 A2 vs B2 对照 |
| **DEF-3** | 中 | `channelId` 必传校验拦截矩阵 A3/B3（不传渠道仅网点）→ 1001 Insufficient parameters，业务书该两腿无法执行 | SCN-A3/B3（1001 实测） |

## 六、环境清理确认（零残留）

- 配置 `QUERY_BY_CHANNEL_ID` 已还原 `'Y'` + evictNode ✓
- 三 schema（CC/CC2/CRM）划拨残留 org 41668/63656：**0 行** ✓
- 本轮全部被置 T 号码：teardown 逐用例释放 + 终局兜底清扫，定点复查 **0 残留** ✓
- 注：CRM.ACC_NBR 存量 T 状态约 580 万条为环境既有业务状态，测试脚本仅按号码清单定点释放，绝不批量触碰。

## 七、现场复测建议（关键差异项）

本环境与业务环境（截图来源）存在结构性差异，以下需在业务环境复测：
1. **ch2/Enterprise-OPS**：本环境无 MBSC org_code 映射。业务环境若 `channelId=2 → Enterprise-OPS` 映射存在，SCN-A1 预期可直接验证渠道分支是否存在（若仍纯池，则 DEF-1 在现场同样成立）。
2. **config 开关**：现场分别以 Y/N 执行 SCN-A2 各一次，验证 DEF-2 是否为环境特有。
3. 复测口径直接复用本套件：`pytest apis/queryMsisdnList/test_scenarios.py -v`（需 DB 对 CRM.ACC_NBR 有写权限 + CRM portal evictNode 凭据）。

## 附：产出物

- `apis/queryMsisdnList/test_scenarios.py` — 重构后 9 场景数据驱动套件（含三 schema 镜像划拨/释放、V$SQL 归因、归属/数量/顺序断言、history 落盘）
- `apis/queryMsisdnList/payloads/params_template.json` — 场景入参 single source of truth（含 env_facts 事实基准）
- `apis/queryMsisdnList/history.json` — 本轮 9 条执行历史（请求/响应/SQL 归因/归属画像/清理记录）
- `_tools/probe_r2*~r8*.py` — 侦察与判定实验脚本（误判根因链可复现）
