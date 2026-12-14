# TC-10 测试报告 — 号码变更 changeMsisdn（回滚后回归轮 · 复跑）

- **执行人**: Agent-4
- **日期**: 2026-10-26 21:5x（本轮复跑）
- **Runbook**: `_tools/runbooks/TC1011_msisdn_term.py`（tc10 子命令；本用例与 TC-11 共用脚本，本轮仅执行 tc10）
- **执行命令**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`

## 一、结论

| 项目 | 结果 |
|---|---|
| 本轮状态 | ❌ **BLOCKED（环境侧服务端故障）** |
| 阻塞点 | Step3 `POST /changeMsisdn` 返回 `resultCode=9999 / errorCode=S-DAT-00020 "Query error"` |
| 已成功的前置步骤 | Step1 `queryMsisdnList` rc=0（3 个候选号）；Step2 `reserveMsisdn` rc=0（011170200620 预约成功） |
| 环境副作用 | 新号码 **011170200620 已预约未使用**（resolve：改号成功则自动绑定；失败则需 `POST /unreserveMsisdn` 回收）；源号码 011308738770 无状态变更 |

## 二、执行日志（本轮实跑）

```
===== TC-10: reserve -> changeMsisdn =====
[kit.api] GET  /queryMsisdnList -> HTTP 200 (0.2s)
queryMsisdnList candidates: ['011170200620', '011300469860', '011308662900']
[kit.api] POST /reserveMsisdn -> HTTP 200 (0.2s)
[reserveMsisdn 011170200620] resultCode=0
[kit.api] POST /changeMsisdn -> HTTP 200 (0.2s)
>>> TC-10 FINAL: FAIL rc=9999
custOrderNo=None orderItems=None
>>> TC-10 DETAIL: errorCode = [S-DAT-00020] errorDesc = [Query error...
```

## 三、选号依据（DB 只读预检 `_tools/probe_tc10_src.py`）

脚本默认源号码 011614820300（上轮 PASS 消费号）DB 已不在册。只读预检结果：

```
011308738770  postpaid=N  Yes 4G LTE Prepaid Plan   prod_state=A  acc_nbr_state=C   ← 选用（与上轮 PASS 同型：prepaid+无合约约束）
01148000977   postpaid=Y  Infinite Basic (2026-05-28 到期)  prod_state=A  acc_nbr_state=C  ← 备用（有活跃合约，避免）
01493766270   postpaid=N  YES Prepaid FT5G Plan     prod_state=A  acc_nbr_state=C   ← 备用（TC-07 场景号，避免交叉污染）
011614820300  —— 查无记录（上轮已 T 态消费）
```

号码池 A 态空闲样例：0184310387 / 0184310386 / 0184310491 / 0184310274（均 FREE）——供后续轮次取新号。

## 四、止损前的一次诊断尝试（守则第 3 条）

处方流程完全正确（queryMsisdnList 取号 → reserveMsisdn 预约 → changeMsisdn 提交，channelId=4、operationType=1、无 dealerBranchCode），仍报 9999 S-DAT-00020。结合 TC-07 本轮同错误（purchaseAddon Y/N 全挂）、Agent-2 同窗口 TC-03 报告（querySubsPlanForConversion 全形态挂、queryOrderHis 对照 rc=0），判定为**同一波后端数据层故障**，修改请求形态无意义，按守则止损。

## 五、根因分析

- 堆栈同 TC-07：`com.ztesoft.zsmart.core.jdbc.sql.SqlInstance.executeQuery` → ZSmart SQL 执行层报错，与请求形态无关。
- 同故障面：`querySubsPlanForConversion` / `querySubsInfo` / `purchaseAddon`（Y 与 N）/ `changeMsisdn` 全部命中；对照组 `queryAvailableAddon` / `queryMsisdnList` / `reserveMsisdn` / `queryOrderHis`（Agent-2 验证）均 rc=0。**受影响的是含订户/订购数据 JOIN 查询的路径**。
- 非 runbook 回归：TC-10 上轮以同脚本 PASS（订单 1220948，订单 C，/querySubsInfo 确认套餐随迁）。

## 六、上轮 PASS 基线（对照存档）

- custOrderNo=**1220948**（011614820300 → 011302854840，订单 C；DB 确认旧号 T 态、新号 C 态、套餐随迁）。
- 铁律（已内置脚本）：新号必须先 reserveMsisdn（仅 DB A 态直接选会 1011）；dealerBranchCode 省略；operationType=1。

## 七、恢复条件（解除 BLOCKED）与遗留事项

1. 服务端 S-DAT-00020 消失后直接重跑（无需改脚本）：
   ```
   python _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770
   ```
2. **遗留副作用**：011170200620 处于预约态。若重跑成功则自动消费；若弃用请 `POST /unreserveMsisdn` 回收，避免占用号码池。
3. 若 011308738770 届时状态变化，备用源号码按第三节顺序选用。

---

## [22:2x 复跑追加] 仍然 BLOCKED —— S-DAT-00020 未恢复；预约号已全部回收（Agent-4 重试轮）

- **执行命令**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`（上轮 PASS 原版，未改动）
- **结果**: 前置两步健康、第三步 `changeMsisdn` 挂 `resultCode=9999 / S-DAT-00020`，与 21:5x 波次完全同签名。
- **执行日志**:
  ```
  queryMsisdnList candidates: ['011303458860', '011573157500', '011570152340']   (rc=0 健康)
  [reserveMsisdn 011303458860] resultCode=0                                       (预约健康)
  >>> TC-10 FINAL: FAIL rc=9999
  >>> TC-10 DETAIL: errorCode = [S-DAT-00020] errorDesc = [Query error...
  ```
- **守则第 3 条的一次修正尝试**（探针 `_tools/probe_tc10_retry.py`）: 利用已预约号 011303458860 直接重发 changeMsisdn → 仍 9999。确认为服务端同波故障，止损。
- **环境副作用清理（本轮新知: unreserveMsisdn 实测可用）**:
  - 本轮预约 011303458860 → `POST /unreserveMsisdn` rc=0 回收成功；
  - 上轮遗留预约 **011170200620** → 同接口 rc=0 回收成功（上轮报告第七节的遗留事项就此销账）；
  - 号码池零残留，源号 011308738770 状态无变更，下一轮可直接复用。
- **恢复条件（不变）**: 服务端 S-DAT-00020 消失后直接重跑同一条命令即可，无需改脚本。
