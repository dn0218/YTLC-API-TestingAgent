# -*- coding: utf-8 -*-
"""Agent-2 round-2: write TC-03/TC-05 reports into v26_postrollback2/ + brain + progress.

Per shared_brain ops note: reports MUST be written via python open().write
(a previous write_file tool round produced files that later vanished).
"""
import io
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, _ROOT)
if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from kit.brain import append_brain, update_progress

OUT_DIR = os.path.join(_ROOT, "v26_postrollback2")
os.makedirs(OUT_DIR, exist_ok=True)

TC03 = """# TC-03 转换（subsPlanConversion）回归报告 — post-rollback 第2轮 (Agent-2)

- **日期**: 2026-10-26（本轮重放）
- **脚本**: `_tools/runbooks/TC03_conversion.py`（黄金重放，零修改，根目录运行）
- **结论**: **PASS** ✅
- **成功标准达成**: 拿到 `custOrderNo = 1221020`，`isEligible = Y`

## 执行日志（摘要）
```
===== STEP 1: querySubsPlanForConversion =====
GET /querySubsPlanForConversion -> HTTP 200 (1.9s)
Step1 resultCode=0 plans=57
TARGET: subsPlanCode=Infinite Basic 0 agreementPlanCode=101479 convType=5
===== STEP 2a: subsPlanConversion Y-probe =====
Y-probe resultCode=0
Y-probe priceInfo.withBalance.totalPriceInclTax=0
===== STEP 2b: subsPlanConversion N submit =====
N-submit resultCode=0
>>> TC-03 FINAL: SUCCESS
custOrderNo=1221020 isEligible=Y
```

## 说明
- 上轮（v26_postrollback）TC-03 因服务端数据层故障 9999 / S-DAT-00020 BLOCKED；
  本轮环境已恢复，runbook 直放一次通过，无需任何参数或代码改动。
- Y-probe 价格为 0，故 N submit 未附带 paymentTxnDtoList（脚本逻辑按价格>0 才附加）。

## 证据
- 原始日志: `_tc03_run_log.txt`（工作区根目录）
"""

TC05 = """# TC-05 换卡（changeSimCard）回归报告 — post-rollback 第2轮 (Agent-2)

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
"""

p1 = os.path.join(OUT_DIR, "TC-03_report.md")
with open(p1, "w", encoding="utf-8") as f:
    f.write(TC03)
print("wrote", p1, os.path.getsize(p1), "bytes")

p2 = os.path.join(OUT_DIR, "TC-05_report.md")
with open(p2, "w", encoding="utf-8") as f:
    f.write(TC05)
print("wrote", p2, os.path.getsize(p2), "bytes")

# ---- brain: TC-05 oldICCID pitfall (params changed vs. last round -> must record) ----
sz = append_brain(
    "[TC-05] ✅ changeSimCard 复跑处方更新：oldICCID 必须用当前 C 态绑定卡 (Agent-2)",
    """- **现象**: runbook 直放（默认 oldICCID=8960152231063492593）报 rc=1016
  CUSTOMERCARE-00264 "The oldICCID does not match the msisdn."
- **根因**: 该默认值是 011752025930 的历史旧卡（sim_nbr state=X / sim_card sim_state=D）。
  号码当前绑定卡已变为 **2000000000005000487**（C/A，TC-01 dummy SIM 号段）。
  1016 是 BSS 正确校验，非环境故障。
- **处方**: 换卡前先查 DB 取当前绑定：
  `sim_nbr sn JOIN sim_card sc ON sc.sim_card_id=sn.sim_card_id WHERE sn.acc_nbr_id=(acc_nbr 号码的 id)`，
  取 sim_nbr.state='A' 的 ICCID 作 oldICCID；再以
  `python _tools/runbooks/TC05_changesim.py <msisdn> <currentICCID>` 参数化重放。
- **本轮结果**: Y-probe rc=0 price=10.00 -> N submit rc=0, **custOrderNo=1221032**。
  dummy SIM + 顶层 paymentTxnDtoList 两步法处方继续有效。
- 同轮 TC-03 runbook 直放一次通过：custOrderNo=**1221020**（9999/S-DAT-00020 已恢复）。""")
print("brain appended, size:", sz)

sz2 = update_progress("TC-03", "PASS",
                      "post-rollback 第2轮 custOrderNo=1221020 (Infinite Basic 0, 一次直放); S-DAT-00020 已恢复; 报告 v26_postrollback2/TC-03_report.md")
print("progress TC-03, size:", sz2)

sz3 = update_progress("TC-05", "PASS",
                      "post-rollback 第2轮 custOrderNo=1221032; 首跑1016=旧卡oldICCID, DB取当前绑定卡2000000000005000487参数化重放通关; 报告 v26_postrollback2/TC-05_report.md")
print("progress TC-05, size:", sz3)
