# -*- coding: utf-8 -*-
"""Agent-6: 落盘 v26_postrollback/TC-11_report.md (BLOCKED 版本)."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

REPORT = r"""# TC-11 测试报告 — Postpaid Termination 销户（回滚后回归轮）

- **执行人**: Agent-6
- **日期**: 2026-10-26 22:0x（post-rollback 回归轮）
- **Runbook**: `_tools/runbooks/TC1011_msisdn_term.py`（tc11 / tc11-check 子命令）
- **执行命令**:
  - `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11-check 01721216780`（Y 探测）
  - `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 01721216780`（实际销户）

## 一、结论

| 项目 | 结果 |
|---|---|
| 本轮状态 | ⛔ **BLOCKED（服务端数据层故障 S-DAT-00020，与 TC-03/05/07/08/09/10 同一波）** |
| 阻塞点 | `POST /termination` 返回 `resultCode=9999 / errorCode=S-DAT-00020 "Query error"`（Y 探测与 N 实提交均挂） |
| 成功标准达成情况 | 未取得本轮 `custOrderNo`（API 未受理，无订单产生，无环境副作用） |
| 复跑命令（恢复后） | `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 01721216780` |

## 二、执行日志（本轮实跑）

```
===== TC-11 termination CHECK (eligibleCheck=Y) on 01721216780 =====
[kit.api] POST http://10.26.128.7:9097/api/transferRest/termination -> HTTP 200 (0.2s)
>>> TC-11 CHECK: FAIL rc=9999 custOrderNo=None isEligible=None

===== TC-11 termination ACTUAL (eligibleCheck=N) on 01721216780 =====
[kit.api] POST http://10.26.128.7:9097/api/transferRest/termination -> HTTP 200 (0.2s)
>>> TC-11 FINAL: FAIL rc=9999
custOrderNo=None orderItems=None
>>> TC-11 DETAIL: errorCode = [S-DAT-00020] errorDesc = [Query error...
```

## 三、目标号码预检（DB 只读 `_tools/probe_tc11_target.py`）

**关键发现：默认目标 01721216780 仍为活跃 postpaid，可直接复用。**

```
01721216780  postpaid=Y  Infinite Standard 12m  合约到期 2025-07-26（已过期）  prod_state=A  acc_nbr_state=C
```

- 回滚前轮曾对该号提交销户（订单 1220955，G 态异步），但本轮 DB + 对照 API 双重确认：订户仍在册且活跃、订单未生效 —— 上轮销户未落地，号码无需更换。
- 备选池（postpaid+合约过期+活跃，`_tools/probe_tc11_target.py`）：0008123456（Infinite Premium 12m，注意 expd=2026-08-14 展示但同查询条件命中）、0008313000000/10/20/30/...（YTLH Zoom LTE 4Mbps，2018 年过期）。

## 四、止损前的一次诊断尝试（守则第 3 条：只改 1 次）

- 处方本身无懈可击（runbook 内置：eligibleCheck=N、terminationType=1、channelId=4、无 dealerBranchCode、postpaid 目标），仍 9999。
- 22:04:19 恢复探测（`_tools/probe_tc11_recovery.py`，只读）：
  - 对照组 `queryOrderHis` rc=0 健康（顺带确认订单 1220955 在册）；
  - 金丝雀 `querySubsInfo` rc=9999 S-DAT-00020 —— 与销户同一爆炸半径。
- 结论：请求形态与测试数据均无问题，判定为与 TC-03/05/07/08/09/10 同一波后端数据层故障（21:5x 起持续至 22:04+），修改请求无意义，按守则止损，不重试、不造轮子。

## 五、根因分析（与同波故障一致）

- 错误签名：`resultCode=9999 / S-DAT-00020 "Query error"`，堆栈在 ZSmart `SqlInstance.executeQuery` 数据层。
- 爆炸半径 = 含**订户/订购数据 JOIN 查询**的路径（querySubsInfo / querySubsPlanForConversion / purchaseAddon / changeMsisdn / termination）；对照组（queryOrderHis / queryMsisdnList / reserveMsisdn）健康。
- **非回滚退化**：TC-11 上轮（回滚前）同脚本 PASS（订单 1220955 受理成功）；本轮故障形态与回滚无关，属服务端存量/时段性故障。

## 六、上轮 PASS 基线（对照存档）

- 回滚前轮：custOrderNo=**1220955**（01721216780，terminationType=1，eligibleCheck=N，订单 G 异步销户）。
- 铁律（已内置 runbook）：eligibleCheck=Y 仅资格校验（custOrderNo=null）；实际销户必须 =N；prepaid 号码打销户会 9999（数据必须是 postpaid）；断言 `custOrderNo` 非空即通过，不轮询 DB 终态。

## 七、恢复条件（解除 BLOCKED）与遗留事项

1. 服务端 S-DAT-00020 消失后直接重跑（无需改任何脚本/数据）：
   ```
   python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 01721216780
   ```
   成功标准：返回非空 `custOrderNo` 即 PASS（销户异步，无需查终态）。
2. 目标号码 01721216780 无状态变更、无副作用，可原号复跑；若届时已不活跃，备选池见第三节。
3. 本轮零订单产生、零环境副作用（销户请求未受理即报错）。
"""

with open("v26_postrollback/TC-11_report.md", "w", encoding="utf-8") as f:
    f.write(REPORT)

import os
print("written:", os.path.abspath("v26_postrollback/TC-11_report.md"),
      os.path.getsize("v26_postrollback/TC-11_report.md"), "bytes")
