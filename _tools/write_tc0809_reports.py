# -*- coding: utf-8 -*-
"""Write TC-08 / TC-09 post-rollback reports (BLOCKED) + brain + progress. Python-write per ops warning."""
import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.brain import append_brain, update_progress

RPT_DIR = os.path.join(_ROOT, "v26_postrollback")
os.makedirs(RPT_DIR, exist_ok=True)

TC08 = """# TC-08 测试报告 — 查询3种套餐可转换列表（Post-Rollback 回归轮）

- **执行时间**: 2026-10-26（Agent-5，回滚后回归轮）
- **Runbook**: `python _tools/runbooks/TC0809_conversion_etc.py`（只读查询套件）
- **结果**: ❌ **BLOCKED — 服务端数据层故障（非请求形态/非网关问题）**

## 执行记录

Runbook TC-08 段：7 个子检查（conversionType=1..5 + paidFlag=Y/N，msisdn=011309484370）**全部**返回：

```
resultCode=9999 | errorCode=[S-DAT-00020] errorDesc=[Query error] at com.z...
（HTTP 200 正常回包，0.1~0.2s，无网络层异常）
```

## 定位过程（Y-Probe 排查链）

| 探针 | 接口 | 结果 | 判定 |
|---|---|---|---|
| 1 | `GET /queryReloadList` (ch=2, 011308738770) | rc=0, 12 档面值 | ✅ 传输层/鉴权/网关健康 |
| 2 | `GET /queryOrderHis` (ch=4, 011748498010) | rc=0 | ✅ 订单数据层健康 |
| 3 | `GET /querySubsInfo` (同一号码) | rc=9999 S-DAT-00020 | ❌ 订阅数据层故障 |
| 4 | `querySubsPlanForConversion` 换 channelId=2/34/4 | 全部 9999 | ❌ 排除渠道参数因素 |
| 5 | DB: `acc_nbr` 两测试号均在（state='C'） | 19806235 / 67427209 | ✅ 订阅数据未丢失，是查询服务故障 |
| 6 | 空/缺省过滤键形态（runbook 冒烟 20:43 已试） | 同样 9999 | ❌ 排除过滤参数形态因素 |

## 根因分析

- **爆炸半径**: `querySubsPlanForConversion` + `querySubsInfo` + `queryEstimateETC`（见 TC-09 报告）全部 9999/S-DAT-00020 —— BSS **订阅数据访问层**事故。
- 健康面：余额/面值类（queryReloadList）、订单历史类（queryOrderHis）接口正常，DB 数据完好。
- **与回归结论的关系**: 时间线上 STAGE-4 冒烟（20:43）已记录该故障，Agent-2（17:45）时该接口还能返回（只是 conversionType 过滤退化）。故障在回归轮窗口内出现，**无法判定为回滚引起**（回滚前 TC-08 为 PASS，本轮故障形态是全新整体性 9999 而非数据错误），更可能是环境存量/运维事故。
- 修复动作已按止损守则封顶（1 次修改尝试 + 探针确认），无进一步动作可做，等待服务端恢复。

## 复跑指引

服务端恢复后直接重放（只读、幂等、无环境副作用）：

```
python _tools/runbooks/TC0809_conversion_etc.py
```

成功判据：7 个过滤器子检查均 `OK count=N conversionTypes-in-list=[...]`，且过滤集与列表实际 conversionType 集合一致。
基线（回滚前 PASS，详见 `v26_prerollback/TC-07-08-09_测试报告.md`）：011309484370=60 plans / 011732652080=59 / 011748498010=57；ct=1→3、ct=2→57、ct=5→1、ct=3/4→0、paidFlag=Y→57、N→3。
"""

TC09 = """# TC-09 测试报告 — Postpaid转Postpaid + ETC 预估（Post-Rollback 回归轮）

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
"""

with open(os.path.join(RPT_DIR, "TC-08_report.md"), "w", encoding="utf-8") as f:
    f.write(TC08)
print("wrote TC-08_report.md", os.path.getsize(os.path.join(RPT_DIR, "TC-08_report.md")))

with open(os.path.join(RPT_DIR, "TC-09_report.md"), "w", encoding="utf-8") as f:
    f.write(TC09)
print("wrote TC-09_report.md", os.path.getsize(os.path.join(RPT_DIR, "TC-09_report.md")))

append_brain(
    "[TC-08/TC-09] ❌ 服务端订阅数据层故障: 9999/S-DAT-00020 爆炸半径与排除证据 (Agent-5 post-rollback)",
    """- **错误特征**: querySubsPlanForConversion（全部 conversionType=1..5 / paidFlag=Y/N / 空 / 无过滤 / ch=2/34/4）、querySubsInfo、queryEstimateETC（含历史验证目标 102631/101475 直打）全部 `resultCode=9999, S-DAT-00020 [Query error]`，HTTP 200 秒回。
- **健康对照（同一时间窗）**: queryReloadList rc=0（12 档）、queryOrderHis rc=0、DB acc_nbr 两测试号均在（state='C'，19806235/011309484370、67427209/011748498010）——传输/鉴权/订单/DB 全正常，**故障锁定在订阅数据访问层**，与请求形态无关。
- **时间线**: Agent-2 17:45 时该接口可返回（仅 conversionType 过滤退化）→ STAGE-4 冒烟 20:43 记录 TC0809 遇后端 → Agent-5 复跑仍全 9999。故障在回归轮窗口内出现且为整体性新形态，**不能归因为回滚退化**（回滚前 TC-08 PASS）。
- **处置**: 按 Y-Probe 两步法定性为环境事故，BLOCKED 落盘（v26_postrollback/TC-08_report.md、TC-09_report.md）。subsPlanConversion 写请求**不要在故障期间提交**（金额必须来自实时 Y-probe，硬编码有错误扣费风险）。
- **恢复后动作**: 直接重放 `python _tools/runbooks/TC0809_conversion_etc.py`（只读幂等）。TC-09 目标选择铁律不变：只选 agreementPlanDtoList 中**无 goodsDetailDtoList 绑定**的协议包（queryEstimateETC 只接受该形态，stale/hardcode code 会报 1019/no bound goods）。""")
print("brain appended")

update_progress("TC-08", "BLOCKED-服务端订阅数据层故障(9999/S-DAT-00020)",
                "7过滤器组合全9999; 网关/订单/DB对照全健康; 非回滚退化(形态全新); 恢复后重放 TC0809conversion_etc.py; 报告 v26_postrollback/TC-08_report.md")
update_progress("TC-09", "BLOCKED-同TC-08故障(queryEstimateETC亦在爆炸半径内)",
                "历史验证目标102631/101475直打ETC仍9999; fresh list不可得; 未提交subsPlanConversion写请求(止损); 报告 v26_postrollback/TC-09_report.md")
print("progress updated")
