# TC-09 测试报告 — Postpaid转Postpaid + ETC 预估（Post-Rollback 回归轮）

- **执行时间**: 2026-10-26（Agent-5，回滚后回归轮）
- **Runbook**: `python _tools/runbooks/TC0809_conversion_etc.py`（只读查询套件）
- **结果**: ❌ **BLOCKED — 同 TC-08 的服务端订阅数据层故障，queryEstimateETC 本身亦不可用**

## 执行记录

Runbook TC-09 段第 1 步（fresh 列表选目标套餐）即失败：

```
fresh list ERR: resultCode=9999 | errorCode=[S-DAT-00020] errorDesc=[Query error]
```

### 爆炸半径确认（历史已验证目标直打 ETC）

为区分「上游列表挂导致选不到目标」vs「ETC 接口本身挂」，用档案中回滚前已验证成功的目标协议码直打 `queryEstimateETC`（msisdn=011748498010, collectionDate=01-12-2026）：

| 请求 | 结果 |
|---|---|
| targetAgreementPlanCode=102631（Infinite Ultra 178，docx 原始用例值） | rc=9999 S-DAT-00020 |
| targetAgreementPlanCode=101475（Infinite Ultra 128，回滚前 CONFIRMED-WORKING） | rc=9999 S-DAT-00020 |
| 无目标变体（转换后 ETC 状态查询） | rc=9999 S-DAT-00020 |

**结论**: `queryEstimateETC` 接口本身在故障面内，非上游选择问题。请求形态（含历史成功形态）均被服务端数据层拒绝。

## 与 TC-08 的关系

同一事故、同一爆炸半径（订阅数据访问层：querySubsPlanForConversion / querySubsInfo / queryEstimateETC）。诊断证据与时间线分析见 `TC-08_report.md`，此处不重复。

## 转换执行（subsPlanConversion）说明

本轮**未执行** `POST /subsPlanConversion`：TC-09 的前提（Y-probe 报价 + ETC 校验）全部依赖故障中的查询接口，且 historical 规则要求金额必须取自实时 Y-probe（`priceInfo.withBalance.totalPriceInclTax`），无法用硬编码金额绕过（硬编码会引入错误扣费风险与脏订单）。止损守则优先，避免向故障中的服务提交写请求。

## 复跑指引

服务端恢复后直接重放（只读部分）：

```
python _tools/runbooks/TC0809_conversion_etc.py
```

成功判据：fresh list count≥1，自动选中无 goodsDetailDtoList 绑定的协议包（唯一被 queryEstimateETC 接受的形态），ETC 查询返回 `estimatedETC/netEstimatedETC/discountAmount` 数值。基线（回滚前）：ETC=0.00/0.00/0.00（011748498010，order 1220937=conversion PASS）。
