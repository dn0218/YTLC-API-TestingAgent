# TC-08 测试报告 — 查询3种套餐可转换列表（Post-Rollback 回归轮 2）

- **执行时间**: 2026-10-27（Agent-5，回滚后回归复跑轮，v26_postrollback2）
- **Runbook**: `python -X utf8 _tools/runbooks/TC0809_conversion_etc.py`（只读查询套件，未改动）
- **结果**: ✅ **PASS — 7/7 过滤器子检查全 OK，与回滚前 PASS 基线完全一致**

## 执行记录（本轮实跑日志）

```
===== TC-08: conversionType / paidFlag filters =====
-- conversionType=1 Brand Shift:          OK count=3   conversionTypes-in-list=['1', '5']
-- conversionType=2 Shift to Postpaid:    OK count=57  conversionTypes-in-list=['2']
-- conversionType=3 Shift to Prepaid:     OK count=0   conversionTypes-in-list=[]
-- conversionType=4 Change Main Product:  OK count=0   conversionTypes-in-list=[]
-- conversionType=5 Change Agreement:     OK count=1   conversionTypes-in-list=['5']
-- paidFlag=Y:                            OK count=57  conversionTypes-in-list=['2']
-- paidFlag=N:                            OK count=3   conversionTypes-in-list=['1', '5']
```

全部请求 HTTP 200，响应 0.2~1.5s，无 9999 / S-DAT-00020。

## 结果分析

### 1. 上轮 BLOCKED 的服务端故障已自愈

上一轮（2026-10-26 21:55，见 `v26_postrollback/TC-08_report.md`）`querySubsPlanForConversion` 全形态返回 `resultCode=9999 / S-DAT-00020 [Query error]`（订阅数据访问层事故，波及 querySubsPlanForConversion / querySubsInfo / queryEstimateETC / purchaseAddon / changeMsisdn / termination）。本轮同 runbook 原版重放，**7 个子检查全部 rc=0**，验证了 brain 中的判断：该故障有"发作-自愈-再发作"波动性，属环境事故而非回滚退化。**回滚后环境行为与回滚前 PASS 基线一致，无退化。**

### 2. 与回滚前 PASS 基线逐项对照（msisdn=011309484370）

| 过滤器 | 回滚前基线 | 本轮结果 | 一致性 |
|---|---|---|---|
| conversionType=1 | 3 | 3，列表内类型 {1,5} | ✅ |
| conversionType=2 | 57 | 57，列表内类型 {2} | ✅ |
| conversionType=3 | 0 | 0 | ✅ |
| conversionType=4 | 0 | 0 | ✅ |
| conversionType=5 | 1 | 1，列表内类型 {5} | ✅ |
| paidFlag=Y | 57 | 57 | ✅ |
| paidFlag=N | 3 | 3 | ✅ |

- 过滤语义正确：返回列表的 conversionType 集合与过滤器相符（ct=1 返回含 ct=1/5 混合集、ct=2 纯集、ct=5 单条）。
- 注：回滚后曾出现 `conversionType=2` 静默返 null 的退化点（brain 记录），本轮 ct=2 返回 57 条正常，该退化亦未复现。

### 3. 结论

TC-08 验收点（3 种套餐可转换列表查询 + conversionType/paidFlag 过滤合法性）在回滚后环境**行为与数据均与回滚前一致**，PASS。

## 环境备注

- 本轮执行时服务端已从 S-DAT-00020 故障中恢复（21:5x~22:2x 波次的多 TC BLOCKED 均可重放解锁）。
- 复跑命令（只读幂等）：`python -X utf8 _tools/runbooks/TC0809_conversion_etc.py`
