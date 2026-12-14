# TC-05 测试报告 — 换卡 changeSimCard（回滚后回归轮 · 复跑）

- **执行人**: Agent-2
- **日期**: 2026-10-26（本轮复跑）
- **Runbook**: `_tools/runbooks/TC05_changesim.py`（Try C 解锁版：dummy SIM + 顶层 paymentTxnDtoList 10.00/01）
- **执行命令**: `python -X utf8 _tools/runbooks/TC05_changesim.py`

## 一、结论

| 项目 | 结果 |
|---|---|
| 本轮状态 | ❌ **BLOCKED（回滚退化 + 环境侧服务端故障叠加）** |
| 上轮错误码 | `1011 / POST-API-CUSTOMERCARE-00064` "The status of ICCID is not correct."（validateReq 拒卡） |
| 本轮错误码 | `9999 / S-DAT-00020` "Query error"（Y-probe 与 N 提交同报，服务端数据层故障提前爆发） |

## 二、执行日志（本轮实跑）

```
===== STAGE 1: Y-probe (dummy SIM + priceInfo.withoutBalance) =====
[kit.api] POST http://10.26.128.7:9097/api/transferRest/changeSimCard -> HTTP 200 (0.2s)
Y-probe rc = 9999 | price = (none returned)
no price in Y-probe -> fallback amt = 10.00 (1043 hint from history)
===== STAGE 2: N submit + top-level paymentTxnDtoList =====
[kit.api] POST http://10.26.128.7:9097/api/transferRest/changeSimCard -> HTTP 200 (0.1s)
>>> TC-05 FINAL: FAIL rc=9999
custOrderNo: None
>>> TC-05 DETAIL: errorCode = [S-DAT-00020] errorDesc = [Query error...
```

## 三、根因分析（叠加型阻塞）

1. **存量硬伤（上轮已熔断，shared_brain [TC-05] 两节记载）**：
   - 显式 newICCID → `1011` 拒卡（库存 44/44 张 I 态卡全非 virgin，`is_binding_flag` 全 N）；
   - `/reserveSimCard` / `/queryAvailableSim` 均 **404 未部署**，API 侧无合法取卡路径；
   - dummy SIM 路径曾靠 Try C（10.00/01）解锁拿到 1220999，但该路径依赖换卡产品默认价格计划。
2. **本轮新增叠加**：`changeSimCard` 整链路（含 Y-probe）现返回 `9999 S-DAT-00020`——与 TC-03 Step1 阻塞点**同源**（ZSmart 后端 SQL 执行报错）。对照组证据：同 token 下 `queryOrderHis` 于本轮探针 `rc=0`（见 TC-03 报告第三节），证明传输/token/网关健康，属服务端数据层故障。
3. 诊断错误发生在服务端查询层（先于 ICCID 状态校验），修改请求形态无法触及，**按排错指南立即熔断，不再尝试**。

## 四、历史基线（对照存档）

- Pre-rollback / Try C 曾 PASS：custOrderNo=**1220999**（dummy SIM + 10.00/01，订单 C）。
- 回滚退化结论（上轮）：换卡链路在本环境不可用属**存量环境缺陷**，与升级-回滚无关（回滚前后 1011 错误码一致）。
- 解锁需服务端配合（三者任一）：配 virgin ICCID / 部署 reserveSimCard / 配置换卡产品默认价格计划，且本轮还需 S-DAT-00020 故障先恢复。

## 五、恢复条件

- `S-DAT-00020` 消退 **且** 满足上述服务端任一解锁条件后，直接重跑：
  `python _tools/runbooks/TC05_changesim.py <msisdn> <oldICCID>`
- 无需改脚本——Try C 版本已是历史唯一被报告确认成功的形态。
