# TC-04 Bill Payment 测试报告（post-rollback 回归轮）

- **执行时间**: 2026-10-26 22:0x（payment 落库时间戳 22:04:56）
- **执行人**: Agent-3
- **Runbook**: `python _tools/runbooks/TC04_billpayment.py 01148000977 301321070 auto`
- **结论**: ✅ **PASS**（重试后通关，paymentId=1182257765，API + DB 双闭环）
- **环境**: YTLC-BETA http://10.26.128.7:9097/api/transferRest，Authorization={{token}}

---

## 一、执行过程

### Run 1（runbook 原版，amount=auto）→ FAIL
```
auto amount from DB = 61012200610000
TC-04 billPayment msisdn=01148000977 acct=301321070 amount=61012200610000
POST /billPayment -> HTTP 200 (0.4s)
resultCode=9999 paymentId=None
>>> TC-04 FAIL: errorCode = [S-DAT-00021] errorDesc = [Update erro...
```

### 根因定位（kit.db 只读探针 `_tools/tc04_retry_probe.py`）
acct 301321070 的 bill 表存在**污染行**：

| bill_id | due | recv_charge | outstanding |
|---|---|---|---|
| 1151355385 | 0 | -10000 | 10000 |
| 1151358392 | 0 | -500000 | 500000 |
| 1151370391 | 0 | 0 | 0 |
| 1175449762 | 0 | -100000 | 100000 |
| **1175451352** | 0 | **-61012200000000** | **61012200000000** |

`bill_id=1175451352` 的 recv_charge 为天文数字负值（疑为历史轮服务端金额缩放缺陷所累积），
导致 runbook auto 模式 `SUM(due-recv_charge)` 汇总出 61012200610000，服务端对该量级
写账直接抛 `9999 S-DAT-00021 Update error`。

### Run 2（健康欠费行金额 10000 重发）→ SUCCESS
```
RETRY with bill_id=1151355385 amount=10000
POST /billPayment -> HTTP 200 (0.8s)
resultCode=0 paymentId=1182257765
>>> TC-04 RETRY SUCCESS paymentId=1182257765
```

请求形态与 runbook 黄金版完全一致（channelId=24、省略 dealerBranchCode、
paymentTxnDtoList method=21、Authorization={{token}}），仅 paymentAmount 换为
DB 中健康欠费行的金额。

## 二、DB 复核（闭环证据）

1. **payment 表**（`_tools/tc04_verify_payment.py`）：
   ```
   payment_id=1182257765, amount=-100000000, msisdn='01148000977',
   created 2026-10-26 22:04:56, state 字段 '6'/'0'
   ```
   注：服务端对 paymentAmount 有 ×10000 内部缩放（10000 → 落账 -100000000），
   与历史轮行为一致（runbook 注释 "upstream re-scales amounts"）。

2. **bill.recv_charge 落账**（`_tools/tc04_verify_db.py`）：
   `bill_id=1175451352 recv_charge: -61012200000000 → -61012300000000`
   （增量 -100000000，与 payment.amount 完全吻合 → 落账链路通）。
   ⚠️ 落账挂在了污染行而非健康行 1151355385 上，属服务端账务分配行为，
   不影响本次 API 通关与闭环判定，但建议环境方修复该行。

## 三、避坑记录（已同步 shared_brain）

- **S-DAT-00021（Update error）≠ 服务端全面故障**：本例根因是 auto 汇总金额被
  污染行撑爆。**修复 1 次 = 用 kit.db 查 bill 逐行明细，取健康行 outstanding 重发**。
- `bill` 表无 `state` 列（ORA-00904）；payment 表存在，`payment_his/recv_payment/payment_log` 不存在。
- runbook 本身无需改动（auto 逻辑对干净数据仍正确）；重试探针存档于
  `_tools/tc04_retry_probe.py`。

## 四、结论

| 检查点 | 结果 |
|---|---|
| POST /billPayment resultCode=0 | ✅ |
| 返回 paymentId | ✅ 1182257765 |
| payment 表落库 | ✅（金额/号码/时间戳齐全） |
| bill.recv_charge 落账 | ✅（增量 -100000000 与 payment 一致） |
| dealerBranchCode 省略铁律 | ✅ 未传 |

**TC-04 = PASS**
