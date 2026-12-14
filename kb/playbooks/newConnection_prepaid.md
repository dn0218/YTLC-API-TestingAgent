---
id: playbook.newconnection
domain: playbook
access_mode: read
source_files:
  - shared_brain.md#TC-01✅已解决节(L185-261, 去重后单份)
  - _tools/runbooks/TC01_prepaid.py#docstring
  - v26_postrollback/TC-01_2report.md
keywords: [newConnection, 开户, TC-01, 六偏差, 黄金payload, dummy分配, 100044]
freshness: stable (随营业目录/合约政策复验)
updated: 2026-12-11
---

# 处方：Prepaid 新开户（POST /newConnection）

**Lineage (proven winner)**：v26 回归 custOrderNo=1220992，DB 闭环复核 PASS（runbooks/TC01_prepaid.py 血统注释）。

## 六项强制偏差（缺一即失败，勿"修复"）

1. **env token**：Authorization = env `{{token}}`（OpenAPI 字面量 401）。
2. **省略 dealerBranchCode**：传任何值 → 1003（见 conflict_register C1）。
3. **不传 msisdn+simICCID**：走系统 dummy 分配（复核 CC.ACC_NBR 的 dummy 号 + SIM_CARD dummy ICCID）。
4. `agreementPlanCode=100044`（实测锚点，49.00 RM）。
5. **item 级 `newBillingAcctInfo`**：accountName + billingAddressInfo 完整地址（address1/city/postCode/state/country/email/emailVerificationFlag）。
6. `paymentTxnDtoList[].amount` = queryEstimateETC/qryFeeTotal 实时值（勿硬编码）。

## 执行链

```
CRM/env token → POST /newConnection → kit.errwin.extract_err(50字窗)
  → DB 复核: CRM.CUST_ORDER(cust_order_nbr) + CC.SUBS + CC.ACCT + CC.ACC_NBR(dummy)
  → GET /queryOrderHis 终态轮询（settle 4~5s + 1s 退避；G→C）
  → 报告落盘 + kit.brain.append_brain
```

## 已知失败模式

- 1012/1079：重复执行 documented-failed（`_tools/archive` a5_tc01_run.py 记录，勿复用其参数）。
- 1001：缺必填（参数链校验先于业务校验）。
