# SPEC_VERIFY_R3.md — 研发期望规格验证报告（2026-12-09 R3 轮）

> 输入：研发提供的官方期望规格（场景 1/2/3 + 新增配置开关语义）
> 执行：`_tools/probe_spec_r3_verify.py`（9 项判定）+ `_tools/probe_1007_msg.py`（1007 定性）
> 环境替代表示：规格样例 channelId=2（MBSC）在本环境无 bfm_org.org_code 映射组织，渠道腿用 channelId=4（YESS→org 41668）执行；网点统一用 A77820002MN（→叶节点 org 63656）。ch2 样例另单独记录。
> 库存基线：每次调用前 org 41668×3 + org 63656×3（三 schema 镜像划拨，服务侧可见已确认）。

## 一、判定总表

| # | 规格条目 | 实测 | 判定 |
|---|---|---|---|
| 1 | S1 配置开启：[渠道org]+[org_id为空] | 纯池 5 条，渠道划拨库存 0/3 消费，SQL=POOL_ONLY | ❌ **FAIL（DEF-1 复确认）** |
| 2 | S1 配置关闭：仅 org_id 为空 | 纯池 5 条 | ✅ PASS |
| 3 | S2 配置开启：[dealer]+[渠道org]+[NULL] | **dealer 腿生效**（63656×3 置于返回前缀）+ 池补足，但渠道腿缺失（41668 0/3）；SQL=UNION（bind 仅单 org 63656） | ⚠️ **部分满足**（渠道腿缺 = DEF-1；段序 dealer-先-池-后与规格列举顺序一致） |
| 4 | S2 配置关闭：仅 org_id 为空 | **dealer 库存仍 3/3 被消费**，SQL=UNION —— 开关关闭连 dealer 腿也未关掉 | ❌ **FAIL（DEF-2 范围扩大：开关未网住任何 org 腿，不止渠道腿）** |
| 5 | S1 样例 ch2（仅渠道） | 纯池（本环境无 MBSC 组织的必然结果） | ✅ 环境限制 PASS（业务环境 Enterprise-OPS 需现场验） |
| 6 | S2 样例 ch2+dealer | `resultCode=1007 The channel and dealer do not match`，未到选号逻辑 | ⛔ **环境阻塞**（渠道-网点归属校验，见 §三；业务环境样例组合应一致可通） |
| 7 | S3 pool=N n=3（库存=3 足够） | 恰好返回 3×63656，SQL=ORG_ONLY | ✅ PASS |
| 8 | S3 pool=N n=5（库存 3 不足） | **部分返回 3**（非空） | ⚠️ **规格歧义待确认**：字面"查询不到返回空"未区分"部分可得"。当前实现=有多少返多少；若产品预期"不足即空"则为缺陷 |
| 9 | S3 配置关闭对照 | 与开启完全一致（count=3） | ✅ 一致性 OK（开关对本场景的作用规格未定义，与 DEF-2 同源） |

**总结论：规格 9 项 → 4 PASS / 2 FAIL（均指向既有 DEF-1/DEF-2）/ 1 部分满足 / 1 环境阻塞 / 1 歧义待确认。**
核心缺口与 R2 轮结论完全一致且被规格口径再次钉死：**渠道腿（S1/S2）缺失 + 配置开关不生效（且范围扩大到 dealer 腿）**。

## 二、研发修复清单（按规格逐条）

1. **S1/S2 渠道腿**：将 `channelId → contact_channel_code → bfm_org.org_code(Root 第二层)` 解析出的 org_id 加入 UNION 集合（当前 UNION 仅绑定 dealer 单 org，bind capture `:1=63656` 为证）。修复后判定 #1/#3 应翻转：S1 前缀 3×41668、S2 组织段含 41668+63656 双段。
2. **配置开关**：`QUERY_BY_CHANNEL_ID` 关闭时须**同时禁用渠道腿与 dealer 腿**（规格："否则都是直接查询 org_id 为空的号码"——当前 N 下 dealer 腿仍在 UNION 中）。判定 #4 修复标准：N 下 dealer 消费=0 且 SQL=POOL_ONLY。
3. **S3 不足语义确认**：请明确"查询不到返回空"是（a）仅当 0 条可得才返空（当前实现，部分返回），还是（b）不足 n 即返空。若（b）需改 ORG_ONLY 分支返回逻辑。
4. **S3 与开关的关系**：规格未定义配置关闭对 S3（pool=N）的作用，请补充定义（当前两态一致）。

## 三、新发现：1007 渠道-网点归属校验（非缺陷，供规格补充）

| channelId | dealerBranchCode | 结果 |
|---|---|---|
| 4（YESS）/ 24（USSP） | A77820002MN | 200 正常出号 |
| 2（MBSC）/ 1（POS） | A77820002MN | **1007 The channel and dealer do not match** |
| 999（不存在） | A77820002MN | 1002 The channel id does not exist |
| 2 | A01050001CC（他网点） | 1007 |

→ 服务端存在**渠道与网点的归属一致性校验**，校验失败短路返回（无 SQL 执行）。行为合理，但研发规格样例"channelId=2 + A77820002MN"在本环境会命中 1007——规格文档建议补充说明该前置约束（样例需用归属一致的渠道-网点组合）。

## 四、清理确认

配置还原 `Y`+evict ✓；org 41668/63656 三 schema 划拨残留 0 ✓；本轮全部 T 锁按号码清单定点释放 0 残留 ✓。

## 五、现场（业务环境）复测口径

1. ch2=Enterprise-OPS 环境直接执行判定 #1/#3/#6 的原样组合（样例参数无需替换）。
2. 重点核对 #4（配置关闭后 dealer 腿是否被禁用）与 #8（S3 不足语义产品预期）。
3. 验收入口沿用 `pytest apis/queryMsisdnList/test_scenarios.py -v` + `Retest_Guide.md`（判定值口径已含本次规格更新项）。
