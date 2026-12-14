---
id: playbook.termination
domain: playbook
access_mode: read
source_files:
  - shared_brain.md#TC-11 节
  - v26_prerollback/TC-10-11_测试报告.md
keywords: [termination, 销户, postpaid, eligibleCheck, TC-11, 2035, 9999]
freshness: stable
updated: 2026-12-11
---

# 处方：销户（POST /termination）

**Lineage**：custOrderNo=1220955（受理成功，状态 G，销户异步处理中）。

## 前置

- **仅 postpaid**：prepaid 号 → 9999 (CC-S-SALES-00007)，无订单无状态变更。
- 号码画像：ACC_NBR_STATE='C' + PROD.PROD_STATE='A' + ACCT.POSTPAID 判定（见 kb/schema/core_join_chain 主链 SQL）。

## eligibleCheck 双向语义（本处方核心验证点）

| 值 | 行为 |
|---|---|
| `Y` | 仅校验资格：回 `isEligible:"Y"`，**custOrderNo=null**，无订单 |
| `N` / 缺省 | 实际受理：custOrderNo 可追溯，订单初始 G |

## 错误码速查

| 码 | 触发 |
|---|---|
| 1001 | 缺 msisdn / terminationType（枚举校验生效，非法值 9 → 1001） |
| 2035 | 号不存在或已销户（CC-S-SALES-00001） |
| 9999 | prepaid 号销户（平台异常 CC-S-SALES-00007） |
