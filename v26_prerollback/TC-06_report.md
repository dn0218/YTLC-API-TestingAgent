# TC-06 Prepaid Reload (MyYesApp) — Post-Rollback 测试报告

- **执行轮次**: 升级→回滚后回归 (2026-10-26 17:51)
- **接口**: `GET /queryReloadList` + `POST /recharge`
- **MSISDN**: `011308738770`（prepaid，与前轮 TC-06 PASS 同号，可直接复用配方）
- **结论**: ✅ **PASS**（余额 2.00 → 4.00，充值 RM2.00 真实入账）

---

## 1. Step 1: queryReloadList（取官方面额，拒绝手写金额）

**Request**:
```
GET /queryReloadList?requestId=1793008269815001&channelId=2&msisdn=011308738770
```
**Response (核心)**: `resultCode="0"`，12 个面额（元字符串）:
`25.00 / 60.00 / 30.00 / 5.00 / 100.00 / 15.00 / 40.00 / 10.00 / 2.00 / 35.00 / 50.00 / 20.00`
（Reload 2 → validityDays=4，Reload 100 → 200 天，面额-有效期映射回滚后完整）

## 2. Step 2: recharge

**Request**:
```json
{"requestId":"1793008270068002","channelId":"2","msisdn":"011308738770",
 "rechargeType":"1","rechargeAmount":"2.00",
 "paymentTxnInfo":{"amount":"2.00","paymentMethod":"CA"}}
```
**Response (核心)**:
```json
{"res_code":"00000","res_message":"Operation success",
 "result":{"resultCode":"0","resultMsg":"Success","paymentId":null,
  "balanceDtoList":[{"acctResName":"YES Core Balance",
   "balanceBefore":"2.00","balanceAfter":"4.00","rechargeAmount":"2.00",
   "expDateBefore":"30-10-2026 23:59:59","expDateAfter":"30-10-2026 23:59:59"}]}}
```

## 3. 断言结果（回滚验证点）

| 验证点 | 期望 | 实际 | 结果 |
|---|---|---|---|
| HTTP / resultCode | 200 / "0" | 200 / "0" | ✅ |
| 余额入账 | balanceAfter = before + 2.00 | 2.00 → 4.00 | ✅ |
| 有效期 | ≥ today+4d (26-10 → 30-10) | 30-10-2026 23:59:59 | ✅ |

## 4. 业务观察（非缺陷）

1. **上轮充值状态被升级-回滚完整保留**：balanceBefore=2.00（=前轮 Agent-4 充值的 2.00），证明充值链路数据在升级→回滚过程中未丢失/未回档。
2. **有效期计算规则**：本次 Reload 2 (+4天) 后 expDate 不变——因 expDateBefore(30-10-2026) 恰好 = today(26-10)+4d，即有效期取 `max(当前到期日, 充值日+validityDays)`，两值重合，逻辑自洽。
3. 前轮 PASS 的 0→2.00 + exp 2025→2026 大幅延长不复现属正常（号码已有余额与较长有效期），本轮以增量验证为准。

## 5. 复用要点

- channelId=2 (MyYesApp)；`rechargeAmount` 必须取 queryReloadList 的元字符串原样值（手写数字/分格式 → 1032 denomination mismatch）。
- recharge 无 eligibleCheck 字段；paymentMethod=CA（现金），现金充值不产生 EVENT_PAYMENT 流水，回滚验证以响应 balanceDtoList before/after 为准。

## 6. 证据文件

- 执行脚本: `_tools/a2_tc06_postrollback.py`
- 完整日志: `_tools/a2_tc06_postrollback_results.txt`（12 面额全量 + 充值 RAW 报文）
- 历史基线: `shared_brain.md` [TC-06] 成功案例（Agent-4, 0→2.00, exp→2026-10-30）
