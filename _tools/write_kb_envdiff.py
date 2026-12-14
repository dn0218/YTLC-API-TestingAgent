# -*- coding: utf-8 -*-
"""写 KB 知识块: TRUNK vs BETA 环境差异 (本次 R5 轮核心发现)。"""
import os

KB = r"C:\Users\User\Desktop\Enabling\Apifox agent\kb\playbooks\qms_env_diff.md"
content = """---
id: playbooks.qms-env-diff
domain: playbooks
access_mode: read
source_files:
  - MCP_VERIFICATION_AND_MSISDN_REPORT.md
  - apis/queryMsisdnList/test_scenarios.py
keywords: [queryMsisdnList, TRUNK, BETA, 环境差异, dealer, DEF-5, 9999, C状态, V9m.2.28]
freshness: verified-2026-12-13
updated: 2026-12-13
---

# queryMsisdnList 环境差异铁律（R5-MCP 轮实证 2026-12-13）

> 同一 DB（10.26.128.2:11521 cc）同一入参，TRUNK 与 BSS BETA 行为结构性不同。
> 历轮 R2~R4 的"dealer 维度生效"结论**仅对 BETA 成立**。

## 一句话结论

| 行为 | TRUNK 10.26.128.14:9097 | BETA 10.26.128.7:9097 |
|---|---|---|
| dealer 腿（ORG_CODE→org 查询） | ❌ 缺失（划拨 0/3 消费） | ✅ 生效（org 段前缀出号） |
| 池返回状态 | ⚠️ 含 C（在用）号 + 0008323x 13 位异常段 | ✅ 仅 A 号码 |
| 三已知 SQL（16gtg8h6s5wm1 等） | 不触发（V$SQL delta=0） | UNION_ORG_POOL 照常触发 |
| ch2（无映射渠道） | rc=9999（池分支异常） | rc=0 纯池 |
| poolFlag=N 不足 | 返回空 | 返回 n（部分返回语义） |

## 与 R4 报告的衔接

R4 轮金丝雀（ch2 应报 00643）判定"TRUNK 未部署 V9m.2.28"。本轮 TRUNK
的 dealer 腿缺失 + 池含 C 状态 + 9999 异常进一步佐证：**TRUNK 运行的
是更旧/另一分支的版本，任何 queryMsisdnList 功能验收都不应在 TRUNK 做**。

## 对测试套件的影响

`apis/queryMsisdnList/test_scenarios.py`（R5-MCP 版）按 env 参数化双环境
期望值；BETA 仅只读直连对照（治理白名单外的唯一例外：只做 GET 查询，
零写操作）。划拨/配置/释放等写动作两环境共用同一 DB，全走 MCP。

## 残留缺陷索引（BETA 口径）

- DEF-1 渠道组织分支缺失（A1/B1 纯池）
- DEF-2 开关 Y/N 行为一致（未接线）
- DEF-3 channelId 必传（1001 拦截 A3/B3）
- DEF-4 不足返回空未实现（X3 部分返回）
- DEF-5（TRUNK 特有）池返回含 C 状态在用号 + 13 位异常号段
- DEF-6（TRUNK 特有）无映射渠道 ch2 -> rc=9999（应为纯池或 00643）
"""
with open(KB, "w", encoding="utf-8") as f:
    f.write(content)
print("written:", KB, os.path.getsize(KB), "bytes")
