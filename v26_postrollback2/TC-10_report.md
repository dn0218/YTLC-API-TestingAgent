# TC-10 测试报告 — 号码变更 changeMsisdn（恢复轮 · post-rollback2）

- **执行人**: Agent-4
- **日期**: 2026-10-27 16:43:47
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
custOrderNo=1221025 orderItems=[{'orderItemNo': '2026102701221666', 'msisdn': '011308738770', 'isDummySim': 'N'}]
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
*Agent-4 恢复轮自动落盘 2026-10-27 16:43:47*
