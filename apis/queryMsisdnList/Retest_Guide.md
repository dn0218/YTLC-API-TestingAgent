# Retest_Guide.md — queryMsisdnList 修复验收手册（DEF-1 / DEF-2 / DEF-3）

> 用途：开发修复后，按本手册直接验收。全部口径来自 2026-12-09 R2 轮重测实证（证据编号 RETEST_REPORT_R2.md）。
> 环境：BSS transferRest `10.26.128.7:9097` / DB `10.26.128.2:11521` / evictNode `10.26.128.13:9110`
> 执行入口：`pytest apis/queryMsisdnList/test_scenarios.py -v`
> 凭据：`set CRM_BASE_URL=<crm-host> && set CRM_USERNAME=<user> && set CRM_PASSWORD=<password>`（口令仅环境变量，从不落盘）
> ⚠ 执行前提：DB 账号对 CRM.ACC_NBR 有写权限（三 schema 镜像划拨/释放依赖此权限，见 common/db_helper.py 关键教训）。

---

## 0. 验收总口径

| 缺陷 | 验收标准 |
|---|---|
| **DEF-1** | SCN-A1 组织库存消费数从 **0/3 → 3/3**（或按产品最终定义给出新预期值） |
| **DEF-2** | SCN-B1/B2 在配置 N 下组织库存消费数 = **0**，且 SQL 归因切换为 POOL_ONLY / 无 org 分支 |
| **DEF-3** | 产品确认"channelId 必传"结论，并同步：若放开必传 → SCN-A3/B3 解除 BLOCKED 并补断言 |

自动化判定入口已内置：`test_scenarios.py` 各场景的 `expect_org_hit` 即为上表目标值，修复后 PASS/FAIL 自动翻转。

---

## 1. DEF-1 渠道组织分支缺失（高）

**缺陷回顾**：config=Y、仅传 channelId=4 时，渠道映射 org 41668（YESS）的划拨库存 0/3 被消费，实走 POOL_ONLY SQL；UNION 分支仅绑定单一 org（dealer 的 63656）。

**验收步骤（按序执行，每步截图/存 history）**：
1. 从 CRM 公共池选 3 个 `011x` A 状态未绑定号码，**三 schema（CC/CC2/CRM）镜像划拨** `ORG_ID=41668`（套件自动完成）。
2. 配置置 `Y` + evictNode（套件自动完成）。
3. 执行 **SCN-A1**（ch4 only, n=5）：
   - ✅ 预期（修复后）：返回 5 条 = **3 条 ORG_ID=41668**（组织段在前）+ 2 条 NULL（池补足）；V$SQL 归因出现 `UNION_ORG_POOL(1m0f0qtpsz7xm)`。
   - ❌ 仍失败（未修复）：纯池 5 条，归因 `POOL_ONLY(16gtg8h6s5wm1)`。
4. 执行 **SCN-A2**（ch4 + dealer）：
   - ✅ 预期：若 UNION 同时绑定 channel org 与 dealer org，n=5 时应出现 41668×3 + 63656×3 中的 5 条且组织段在前（段内顺序随机）；bind capture `:1`/`:2` 应出现双 org 绑定。
   - 记录实际段序（渠道段/网点段谁在前），供产品确认优先级口径。
5. 附加验证：用 `channelId=24`（USSP→org 41670）重复步骤 3，确认分支对任意渠道生效而非 ch4 硬编码。

## 2. DEF-2 配置开关 QUERY_BY_CHANNEL_ID 未接线（高）

**缺陷回顾**：Y/N 两种配置下 SCN-A1↔B1、SCN-A2↔B2 的 SQL 归因、组织消费、返回结构完全一致——开关读取链路存在（V$SQL `1c6p60s7mj2pb`）但不影响分支。

**验收步骤**：
1. 配置 `Y` + evict → 跑 SCN-A2，记录：SQL 归因 / org 消费数。
2. 配置 `N` + evict → 跑 SCN-B2，记录同项。
3. 判定：
   - ✅ 修复后：B 组（N）下 dealer/channel 组织库存**均不被消费**（expect_org_hit=0），归因 POOL_ONLY；A 组（Y）行为保持。
   - ✅ 若产品定义"N = 仅关渠道腿、保留 dealer 腿"：则 B1 org 消费=0 且 B2 保留 dealer 消费——需在 params_template.json 调整 `expect_org_hit` 后再验收（口径变更须书面同步）。
   - ❌ 未修复：A/B 两组结果逐字段一致（本轮实测状态）。
4. 边界补验：配置值大小写（`y`/`n`）与空值时服务行为是否按默认值处理（本轮未覆盖，验收时顺带确认）。

## 3. DEF-3 channelId 必传校验（中）

**缺陷回顾**：不传 channelId（仅 dealerBranchCode）→ 1001 Insufficient parameters，业务矩阵 A3/B3 无法执行。

**验收步骤**：
1. 向产品/研发取得书面结论：
   - **结论 A（合理约束）**：接口定位必须带渠道入口。→ 本缺陷关闭，params_template.json 中 SCN-A3/B3 标注"按设计阻塞"，Retest 报告引用该结论归档。
   - **结论 B（应放开）**：→ 放开后执行 SCN-A3（Y）/SCN-B3（N）：✅ 预期仅返回 dealer org（63656）库存；`poolFlag=N` 时不足即空/部分返回；套件将 `blocked=True` 改为常规断言（`allowed={63656}`）。
2. 若放开必传，同步回归：完全不带渠道与网点的裸请求（仅 noOfMsisdn+commonPoolFlag）行为是否仍 1001 或改为纯池——以产品口径为准。

## 4. 验收后收尾（自动化已内置，人工复核两项）

1. 复查零残留：`python _tools/check_residue.py` → 配置=Y、三 schema org 41668/63656 残留 0、T 残留 0。
2. `apis/queryMsisdnList/history.json` 应新增全 PASS 记录（DEF-3 视产品结论）。
3. 更新 `index.md` 状态行：`[已测-存在严重缺陷]` → `[已修复-验收通过 YYYY-MM-DD]`。

## 5. 现场环境复测差异项（业务环境，非本 TRUNK）

| # | 差异点 | 本环境事实 | 现场动作 |
|---|---|---|---|
| 1 | ch2 映射 | MBSC 在 BFM_ORG.org_code 无对应组织（业务环境=Enterprise-OPS/CC2 org 113359） | 现场跑 SCN-A1（把 channelId 换 2、alloc org 换 113359）验证渠道分支是否在现场同样缺失 |
| 2 | config 开关 | Y/N 行为全同 | 现场 Y/N 各跑一次 SCN-A2，验证 DEF-2 是否环境特有 |
| 3 | 数据基线 | org 66590(CC)/113359(CC2) 名下 0 库存；业务引用 01870069320 状态 I 非在库 | 现场按其真实库存号段执行，勿套用本环境划拨号段 |
