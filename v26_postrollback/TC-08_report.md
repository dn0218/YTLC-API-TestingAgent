# TC-08 测试报告 — 查询3种套餐可转换列表（Post-Rollback 回归轮）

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
