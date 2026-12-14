---
id: playbook.changemsisdn
domain: playbook
access_mode: read
source_files:
  - shared_brain.md#TC-10 节
  - v26_prerollback/TC-10-11_测试报告.md
  - kb/apis/changeMsisdn.md
keywords: [changeMsisdn, reserveMsisdn, 换号, 1011, TC-10, 1220948, 预约]
freshness: stable
updated: 2026-12-11
---

# 处方：换号（POST /changeMsisdn）

**Lineage**：custOrderNo=1220948，DB 新旧号码状态翻转复核 PASS（2026-10-26）。

## 关键顺序（1011 → 0 排障链）

1. **新号必须先 POST /reserveMsisdn**（body: requestId/channelId/msisdn → resultCode=0；号码 ACC_NBR_STATE A→R）。直接拿 DB 态 A 的号调 changeMsisdn → 1011 "The status of new MSISDN is not correct."（状态矩阵 A/L/带绑定的 A 均拒）。
2. 新号来源：`GET /queryMsisdnList?noOfMsisdn=N&commonPoolFlag=Y`（副作用：取号即软锁 T，用完定点释放）。
3. **省略 dealerBranchCode**；channelId=4 可用；channelId=24 在存在重复待处理订单时返回 1019。
4. `operationType=1`（换新号）；缺必填 → 1001（参数校验先于 dealer 校验：缺 channelId/operationType 时报 1001 而非 1003）。
5. eligibleCheck 缺省=实际执行；=Y 仅校验。
6. 复核：/queryOrderHis 订单 C；DB 源号→T、新号→C。

## 错误码速查

| 码 | 触发 |
|---|---|
| 1003 | dealerBranchCode 传了任何值 |
| 1011 | 新号未预约 / 号码状态不对 |
| 1019 | 存在重复待处理订单（ch24 实测） |
| 1001 | 缺 msisdnInfoDtoList/operationType/channelId |
