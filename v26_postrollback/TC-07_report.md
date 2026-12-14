# TC-07 测试报告 — 增值业务订购 purchaseAddon（回滚后回归轮 · 复跑）

- **执行人**: Agent-4
- **日期**: 2026-10-26 21:4x（本轮复跑）
- **Runbook**: `_tools/runbooks/TC07_addon.py`
- **执行命令**: `python -X utf8 _tools/runbooks/TC07_addon.py`（默认号码 01493766270）

## 一、结论

| 项目 | 结果 |
|---|---|
| 本轮状态 | ❌ **BLOCKED（环境侧服务端故障）** |
| 阻塞点 | `POST /purchaseAddon` Y-probe 与 N 提交均返回 `resultCode=9999 / errorCode=S-DAT-00020 "Query error"` |
| 对照组 | Step1 `GET /queryAvailableAddon` → `rc=0`，16 个在售包正常返回（传输层/鉴权/token 健康） |
| 环境副作用 | **无落单**：Y/N 两请求均无 custOrderNo、无 orderItems，未消耗任何号码/SIM/资金 |

## 二、执行日志（本轮实跑）

```
===== STEP 1: queryAvailableAddon =====
[kit.api] GET http://10.26.128.7:9097/api/transferRest/queryAvailableAddon -> HTTP 200 (0.5s)
Step1 resultCode=0 addons=16
  - offerCode=5g adv RM20 50GB | priceInclTax=21.20 | autoRenewal=Y
  - offerCode=5g adv RM1 1GB   | priceInclTax=1.06  | autoRenewal=Y
  （其余 14 个包略）
CHOSEN offerCode=5g adv RM20 50GB paid=True autoRenewal=True
===== STEP 2a: purchaseAddon Y-probe =====
Yprobe core: {'resultCode': '9999', 'isEligible': None, 'custOrderNo': None}
Y-probe price withBalance.totalPriceInclTax=None
===== STEP 2b: purchaseAddon N submit =====
N-submit resultCode=9999
>>> TC-07 FINAL: FAIL rc=9999
>>> TC-07 DETAIL: errorCode = [S-DAT-00020] errorDesc = [Query error...
```

## 三、止损前的一次诊断（守则第 3 条，探针 `_tools/probe_tc07_diag.py`）

1. **跨号码复测**：01493766270 与 011308738770（TC-06 刚 PASS 的健康号）Y-probe 均 `9999 S-DAT-00020`，且换用历史成功包 "5g adv RM1 1GB"（上轮 PASS 的 offerCode）同样报错 → 排除单个号码/单个包的数据问题。
2. **同故障面验证**：`querySubsInfo` 两个号码也返回同错误（与 `shared_brain.md` / `_tools/runbooks/README.md` 既有记载一致：该接口自 STAGE-4 冒烟起持续 S-DAT-00020）。
3. **堆栈特征**：`com.ztesoft.zsmart.core.jdbc.sql.SqlInstance.executeQuery` → ZSmart 后端 SQL 执行层报错，请求未进入业务校验阶段。

## 四、根因分析

- 后端数据层故障（S-DAT-00020）波及面**扩大**：STAGE-4 冒烟时仅 `querySubsPlanForConversion` / `querySubsInfo` 受影响；本轮复跑波及到 `purchaseAddon` 的两阶段路径（Y-probe 与 N 提交，均为含 offer 计算的写路径前查询）。
- **非请求形态回归**：runbook 是上轮 PASS 1220990 的原版（未改动），Y-probe 动态取价、channelId=34、zh-CN 头均与成功版一致；对照组 queryAvailableAddon 同 token 同会话 rc=0 → 传输层无问题。
- Agent-2 同窗口（21:48）TC-03 复跑报告同样 BLOCKED 于 S-DAT-00020，且其对照组 `queryOrderHis` rc=0 —— 多 Agent 交叉印证是**同一波环境故障**。
- 历史同构故障曾自愈过（TC-03 曾 PASS 1220986 / TC-07 曾 PASS 1220990），本轮为再次发作。

## 五、上轮 PASS 基线（对照存档）

- custOrderNo=**1220990**（01493766270，"5g adv RM20 50GB" @20.00，订单 C，DB 三方闭环：CRM.cust_order + CC.EVENT_PAYMENT + API custOrderNo）。
- 详细处方见 `shared_brain.md` [TC-07] 两节（Y-probe 取价 1RM=10000 知识等）。

## 六、恢复条件（解除 BLOCKED）

服务端 S-DAT-00020 消失后，直接重跑：

```
python _tools/runbooks/TC07_addon.py 01493766270
```

无需改脚本——runbook 已内置：动态选包（不 hardcode offerCode）、Y-probe 取官方实价、enableAutoRenew 合法性处理、N 提交带 paymentTxnDtoList。

---

## [22:2x 复跑追加] 仍然 BLOCKED —— S-DAT-00020 未恢复（Agent-4 重试轮）

- **执行命令**: `python -X utf8 _tools/runbooks/TC07_addon.py 01493766270`（上轮 PASS 原版，未改动）
- **结果**: 仍为 `resultCode=9999 / errorCode=S-DAT-00020 "Query error"`，与 21:5x 波次完全同签名。
- **执行日志**:
  ```
  Step1 resultCode=0 addons=16   （对照组健康：queryAvailableAddon 正常返回 16 包）
  CHOSEN offerCode=5g adv RM20 50GB paid=True autoRenewal=True
  Yprobe core: {'resultCode': '9999', ...}
  N-submit resultCode=9999
  >>> TC-07 DETAIL: errorCode = [S-DAT-00020] errorDesc = [Query error...
  ```
- **守则第 3 条的一次修正尝试**（探针 `_tools/probe_tc07_canary.py`，输出 `_diag_canary.out`）:
  1. 金丝雀 `querySubsInfo`(01493766270) → 9999 S-DAT-00020（订户数据 JOIN 路径仍在故障面内）；
  2. 换用上轮成功包 `5g adv RM1 1GB` Y-probe（只查价不落单）→ 同样 9999。
  → 排除"单个包数据问题"，确认为服务端同波故障，按守则止损，不再重试。
- **环境副作用**: Y/N 均无 custOrderNo，零落单、零资金流。
- **恢复条件（不变）**: 服务端 S-DAT-00020 消失后直接重跑同一条命令即可，无需改脚本。
