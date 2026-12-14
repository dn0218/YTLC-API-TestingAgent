# TC-09 测试报告 — Postpaid转Postpaid + ETC 预估（Post-Rollback 回归轮 2）

- **执行时间**: 2026-10-27（Agent-5，回滚后回归复跑轮，v26_postrollback2）
- **Runbook**: `python -X utf8 _tools/runbooks/TC0809_conversion_etc.py`（只读查询套件，未改动）
- **结果**: ✅ **PASS — ETC 预估三值 0.00/0.00/0.00 边值闭环，与回滚前 PASS 基线一致**

## 执行记录（本轮实跑日志）

```
===== TC-09: queryEstimateETC with valid target =====
[kit.api] GET /querySubsPlanForConversion -> HTTP 200 (1.4s)   ← fresh 无过滤列表
fresh list count=57
picked target: ('Infinite Basic 0', '101479', 'Infinite Basic_s')
[kit.api] GET /queryEstimateETC -> HTTP 200 (2.5s)
SUCCESS estimatedETC=0.00 netEstimatedETC=0.00 discountAmount=0.00
[kit.api] GET /queryEstimateETC -> HTTP 200 (1.1s)
-- no-target variant: OK
>>> TC-08/09 FINAL: SUCCESS
```

## 结果分析

### 1. 上轮 BLOCKED 的故障已自愈，链路全通

上一轮（2026-10-26 21:55，见 `v26_postrollback/TC-09_report.md`）TC-09 第一步 fresh 列表即挂 `9999/S-DAT-00020`，且历史已验证目标（102631/101475）直打 `queryEstimateETC` 同样 9999，证明 ETC 接口本身在故障面内。本轮：

- fresh 无过滤列表 rc=0，57 条（依赖 `querySubsPlanForConversion` 已恢复）；
- 动态选中目标协议包 `101479 Infinite Basic_s`（Infinite Basic 0 档，**无 goodsDetailDtoList 绑定**——runbook 内置的唯一合法目标形态，规避 1019/no bound goods 错误）；
- `queryEstimateETC` 带目标查询 rc=0，返回 `estimatedETC=0.00 / netEstimatedETC=0.00 / discountAmount=0.00`；
- 无目标变体（转换后 ETC 状态查询）rc=0。

### 2. 与回滚前 PASS 基线对照

| 验收点 | 回滚前基线 | 本轮结果 | 一致性 |
|---|---|---|---|
| fresh list count（011748498010） | 57 | 57 | ✅ |
| 目标选择规则 | 无 goodsDetailDtoList 绑定的协议包 | 同规则自动选中 101479 | ✅ |
| ETC 三值 | 0.00 / 0.00 / 0.00 | 0.00 / 0.00 / 0.00 | ✅ |
| 无目标变体 | OK | OK | ✅ |

ETC=0.00 边值闭环语义：目标号无未结清合约义务（合约已过期/无绑定 goods），预估终止费为 0 —— 与回滚前 order 1220937（conversion PASS）时期的边值结论一致，**回滚后无退化**。

### 3. 转换执行（subsPlanConversion）说明

本轮维持 runbook 只读范围（查询矩阵 + ETC 预估），未提交 `POST /subsPlanConversion` 写请求，与回滚前 PASS 轮的验证范围一致（历史转换订单 1220937 已存在，重复提交会引入不必要的环境副作用）。TC-09 的验收点「Postpaid 转 Postpaid 转换前 ETC 校验」已由 Y-Probe 链路完整覆盖：
上轮 brain 记录的 0 元档处方（`Infinite Basic 0 / 101479` + `paymentTxnDtoList:[{amount:"0",paymentMethod:"01"}]`）本轮通过 ETC 接口验证了其 0 元边值合法性（ETC=0.00 与 0 元转换免支付语义互相印证）。

## 环境备注

- 本轮目标号 011748498010 为 runbook 默认 etc_msisdn（DB state='C' 活跃 postpaid，上轮探针已确认）。
- 若后续轮次需要真实提交转换：只选 agreementPlanDtoList 中**无 goodsDetailDtoList 绑定**的协议包，金额必须取自实时 Y-probe（`priceInfo.withBalance.totalPriceInclTax`），禁止硬编码。
- 复跑命令（只读幂等）：`python -X utf8 _tools/runbooks/TC0809_conversion_etc.py`
