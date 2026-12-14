# TC-03 转换（subsPlanConversion）回归报告 — post-rollback 第2轮 (Agent-2)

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
