# TC-05 换卡（changeSimCard）回归报告 — post-rollback 第2轮 (Agent-2)

- **日期**: 2026-10-26（本轮重放）
- **脚本**: `_tools/runbooks/TC05_changesim.py`（黄金重放，零修改）
- **结论**: **PASS** ✅（参数化重放：`TC05_changesim.py 011752025930 2000000000005000487`）
- **成功标准达成**: 拿到 `custOrderNo = 1221032`

## 执行过程

### 第 1 次直放（默认参数）-> rc=1016
```
Y-probe rc = 1016 | price = (none returned)
>>> TC-05 DETAIL: errorCode = [POST-API-CUSTOMERCARE-00264]
resultMsg = "The oldICCID does not match the msisdn."
```

### DB 取证（kit.db 只读查询，`_tools/probe_tc05_binding.py`）
```
===== sim_nbr -> sim_card for 011752025930 (ALL states) =====
('8960152231063492593', 'D', 'X', '24611')      <- 脚本默认 oldICCID：旧卡，已 D/X
('2000000000005000487', 'C', 'A', '113087375')  <- 当前有效绑定卡 C/A
```
- 结论：1016 是 BSS 的**正确校验**。默认 `oldICCID=8960152231063492593` 是该号码的
  历史旧卡（sim_nbr state=X、sim_card sim_state=D）；号码当前绑定卡是
  `2000000000005000487`（正是 TC-01 新开卡分配的 dummy SIM 系列号段）。

### 第 2 次参数化重放（oldICCID 换为当前绑定卡）-> SUCCESS
```
===== STAGE 1: Y-probe (dummy SIM + priceInfo.withoutBalance) =====
Y-probe rc = 0 | price = 10.00
===== STAGE 2: N submit + top-level paymentTxnDtoList =====
>>> TC-05 FINAL: SUCCESS
custOrderNo: 1221032
```

## 说明
- 脚本本身零修改——msisdn/oldICCID 是 runbook 预留的 CLI 入参，本轮仅按 DB 取证结果传参。
- 上轮 BLOCKED（9999/S-DAT-00020）已随环境恢复消除；上轮遗留知识
  （dummy SIM 路径 + 顶层 paymentTxnDtoList 两步法）本轮继续有效。

## 证据
- 原始日志: `_tc05_run_log.txt`（1016 首跑）、`_tc05_run_log2.txt`（成功重跑）
- DB 取证输出: `_tc05_binding_out.txt`
