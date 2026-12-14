# -*- coding: utf-8 -*-
"""Agent-4 恢复轮落盘: v26_postrollback2/TC-07 + TC-10 报告 + brain + progress + 复验"""
import os
import sys
import datetime

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, _ROOT)

from kit.brain import append_brain, update_progress

OUT = os.path.join(_ROOT, "v26_postrollback2")
os.makedirs(OUT, exist_ok=True)
TS = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

TC07 = """# TC-07 测试报告 — 增值业务订购 purchaseAddon（恢复轮 · post-rollback2）

- **执行人**: Agent-4
- **日期**: {ts}
- **Runbook**: `_tools/runbooks/TC07_addon.py`（上轮 PASS 原版，**零修改**重放）
- **执行命令**: `python -X utf8 _tools/runbooks/TC07_addon.py 01493766270`
- **前置状态**: 前两轮（21:5x / 22:2x）因服务端 S-DAT-00020 数据层故障 BLOCKED（见 `v26_postrollback/TC-07_report.md` 两段追加）

## 一、结论

| 项目 | 结果 |
|---|---|
| 本轮状态 | ✅ **PASS（S-DAT-00020 已恢复，一次通过）** |
| 订单号 | **custOrderNo = 1221024**（终态 C=Completed，queryOrderHis 复核确认） |
| 订购包 | "5g adv RM20 50GB"（动态选中：付费 + autoRenewal=Y） |
| 实扣价 | **20.00**（Y-probe `priceInfo.withBalance.totalPriceInclTax`；列表展示价 21.20 ≠ 实扣，规则复确认） |
| 订购项 | orderItemNo=2026102701221665（尾段 1221665 = CRM.order_item.order_item_id） |
| 环境副作用 | 正常业务落单（付费 20.00 现金 01），号码 01493766270 订购项+1 |

## 二、执行日志（本轮实跑）

```
===== STEP 1: queryAvailableAddon =====
Step1 resultCode=0 addons=16   （对照组持续健康）
  - offerCode=5g adv RM20 50GB | priceInclTax=21.20 | autoRenewal=Y
  - offerCode=5g adv RM1 1GB   | priceInclTax=1.06  | autoRenewal=Y
  （其余 14 包略）
CHOSEN offerCode=5g adv RM20 50GB paid=True autoRenewal=True
===== STEP 2a: purchaseAddon Y-probe =====
Yprobe core: {{'resultCode': '0', 'isEligible': 'Y', 'custOrderNo': None}}
Y-probe price withBalance.totalPriceInclTax=20.00
===== STEP 2b: purchaseAddon N submit =====
N-submit resultCode=0
>>> TC-07 FINAL: SUCCESS
custOrderNo=1221024 orderItems=[{{'orderItemNo': '2026102701221665', 'msisdn': '601493766270'}}]
```

## 三、复核（只读）

`GET /queryOrderHis`（01493766270）rc=0，订单链 1220944 → 1220952 → 1220961 → 1220990 → **1221024 全部 status=C**：
本轮订单已到终态 Completed，与前两轮 BLOCKED 期间"零落单"形成完整对照。

## 四、故障恢复判定

- 同一 runbook 未改一字，前轮 `9999/S-DAT-00020` 本轮全部消失（Y-probe 3.7s 正常返回报价）→ 判定为**服务端数据层故障自愈**，非请求形态问题。
- 恢复时间窗：22:2x（上轮复跑仍 BLOCKED）→ {ts}（本轮 PASS）之间。
- 历史基线保持：TC-07 在本环境第三次 PASS（1220961 → 1220990 → 1221024），处方（Y-probe 两步法 + 元字符串 + 1RM=10000）持续有效。

---
*Agent-4 恢复轮自动落盘 {ts}*
"""

TC10 = """# TC-10 测试报告 — 号码变更 changeMsisdn（恢复轮 · post-rollback2）

- **执行人**: Agent-4
- **日期**: {ts}
- **Runbook**: `_tools/runbooks/TC1011_msisdn_term.py`（tc10 子命令；TC-11 部分本轮未执行，属 Agent-4 之外的职责面）
- **执行命令**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`
- **前置状态**: 前两轮因同波 S-DAT-00020 故障 BLOCKED（见 `v26_postrollback/TC-10_report.md`）；遗留预约号已在上轮全部 unreserve 回收

## 一、结论

| 项目 | 结果 |
|---|---|
| 本轮状态 | ✅ **PASS（S-DAT-00020 已恢复，一次通过）** |
| 订单号 | **custOrderNo = 1221025** |
| 改号链路 | 源号 **011308738770** → 新号 **011572912240**（commonPoolFlag=Y 号码池实时取号） |
| 订购项 | orderItemNo=2026102701221666，isDummySim=N |
| 套餐随迁 | 新号 querySubsInfo → plan = **Yes 4G LTE Prepaid Plan**（与源号同套餐，改号不换套餐确认） |
| 环境副作用 | 新号已消费绑定（无需 unreserve）；源号改号后退订（见复核）；号码池零残留 |

## 二、执行日志（本轮实跑）

```
===== TC-10: reserve -> changeMsisdn =====
queryMsisdnList candidates: ['011572912240', '011303158780', '011572954800']   (rc=0)
[reserveMsisdn 011572912240] resultCode=0
>>> TC-10 FINAL: SUCCESS
custOrderNo=1221025 orderItems=[{{'orderItemNo': '2026102701221666', 'msisdn': '011308738770', 'isDummySim': 'N'}}]
[querySubsInfo 011572912240] plan=None status=None   (见第四节勘误)
```

## 三、处方执行确认（铁律逐条对照）

| 铁律（shared_brain / runbook 内置） | 本轮执行 |
|---|---|
| 新号必须先 `POST /reserveMsisdn`（DB A 态直选会 1011） | ✅ reserve rc=0 后才提交 |
| 新号取自 `GET /queryMsisdnList?commonPoolFlag=Y` | ✅ 011572912240 |
| `dealerBranchCode` 必须省略 | ✅ 请求体无该字段 |
| `operationType=1` | ✅ |
| channelId=4 | ✅ |

## 四、复核（只读）与一处勘误

- 新号 `querySubsInfo` rc=0，plan=Yes 4G LTE Prepaid Plan → **套餐随迁确认**（runbook 内联打印 plan=None 是其取的字段名 `agreementPlanName` 在该响应为空所致，实义字段有值，非业务异常）。
- 源号 `queryOrderHis`/订户查询返回 rc=2035（"The subscriber..."）→ 改号成功后源号退订，符合链路预期（与上轮 PASS 1220948 的旧号 T 态闭环同型）。
- 本轮号码池取到的 3 个候选均未被污染，预约号即消费号，**无 unreserve 遗留**。

## 五、故障恢复判定

- 与 TC-07 同窗判定：同脚本未改，前轮 9999/S-DAT-00020（changeMsisdn 提交路径）本轮消失 → 服务端数据层故障自愈，非请求形态问题。
- TC-10 在本环境第二次 PASS（1220948 → 1221025）。

---
*Agent-4 恢复轮自动落盘 {ts}*
"""

for name, content in (("TC-07_report.md", TC07), ("TC-10_report.md", TC10)):
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content.format(ts=TS))
    print(f"[written] {{}} ({{}} bytes)".format(p, os.path.getsize(p)))

BRAIN07 = """### [TC-07] ✅ 恢复轮 PASS: S-DAT-00020 自愈, 原版 runbook 零修改通关 (Agent-4, post-rollback2)
- **执行**: `python -X utf8 _tools/runbooks/TC07_addon.py 01493766270`（与 BLOCKED 轮完全同命令）
- **结果**: custOrderNo=**1221024**（queryOrderHis 复核 status=**C**），"5g adv RM20 50GB"，Y-probe 实价 20.00（列表 21.20 ≠ 实扣，规则再验证），orderItemNo=2026102701221665
- **恢复时间窗**: 22:2x（复跑仍 9999/S-DAT-00020）→ 本次 PASS 之间；故障为**服务端自愈**，非请求形态问题——BLOCKED 轮"无需改脚本、直接重跑"的预案成立
- **TC-07 本环境 PASS 流水**: 1220961 → 1220990 → 1221024（处方持续有效）"""

BRAIN10 = """### [TC-10] ✅ 恢复轮 PASS: changeMsisdn 复通, 预约-改号-随迁全链闭环 (Agent-4, post-rollback2)
- **执行**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`
- **结果**: custOrderNo=**1221025**，011308738770 → **011572912240**（号码池实时取号+reserveMsisdn 预约后提交），orderItemNo=2026102701221666，isDummySim=N
- **复核**: 新号 querySubsInfo rc=0 plan=Yes 4G LTE Prepaid Plan（套餐随迁）；源号订户查询 rc=2035（改号后退订，预期链路）
- **勘误**: runbook 内联 `[querySubsInfo] plan=None status=None` 打印误导——`agreementPlanName` 在该响应为空，plan 值在其他字段；后续脚本建议打印整个 result 的 plan 相关字段
- **副作用**: 预约号即消费号，零 unreserve 遗留；TC-10 PASS 流水 1220948 → 1221025"""

append_brain("[TC-07] ✅ 恢复轮 PASS (post-rollback2)", BRAIN07)
append_brain("[TC-10] ✅ 恢复轮 PASS (post-rollback2)", BRAIN10)
update_progress("TC-07", "PASS", "恢复轮 custOrderNo=1221024 (C态); S-DAT-00020 已自愈; 零改脚本重放; 报告 v26_postrollback2/TC-07_report.md")
update_progress("TC-10", "PASS", "恢复轮 custOrderNo=1221025; 011308738770->011572912240 套餐随迁; 零预约残留; 报告 v26_postrollback2/TC-10_report.md")

print("[brain/progress] appended.")
sz = os.path.getsize(os.path.join(_ROOT, "shared_brain.md"))
print("shared_brain.md size now:", sz)
print("ALL DONE")
