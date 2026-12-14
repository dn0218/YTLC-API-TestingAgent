# TC-07 测试报告 — 增值业务订购 purchaseAddon（恢复轮 · post-rollback2）

- **执行人**: Agent-4
- **日期**: 2026-10-27 16:43:47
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
Yprobe core: {'resultCode': '0', 'isEligible': 'Y', 'custOrderNo': None}
Y-probe price withBalance.totalPriceInclTax=20.00
===== STEP 2b: purchaseAddon N submit =====
N-submit resultCode=0
>>> TC-07 FINAL: SUCCESS
custOrderNo=1221024 orderItems=[{'orderItemNo': '2026102701221665', 'msisdn': '601493766270'}]
```

## 三、复核（只读）

`GET /queryOrderHis`（01493766270）rc=0，订单链 1220944 → 1220952 → 1220961 → 1220990 → **1221024 全部 status=C**：
本轮订单已到终态 Completed，与前两轮 BLOCKED 期间"零落单"形成完整对照。

## 四、故障恢复判定

- 同一 runbook 未改一字，前轮 `9999/S-DAT-00020` 本轮全部消失（Y-probe 3.7s 正常返回报价）→ 判定为**服务端数据层故障自愈**，非请求形态问题。
- 恢复时间窗：22:2x（上轮复跑仍 BLOCKED）→ 2026-10-27 16:43:47（本轮 PASS）之间。
- 历史基线保持：TC-07 在本环境第三次 PASS（1220961 → 1220990 → 1221024），处方（Y-probe 两步法 + 元字符串 + 1RM=10000）持续有效。

---
*Agent-4 恢复轮自动落盘 2026-10-27 16:43:47*
