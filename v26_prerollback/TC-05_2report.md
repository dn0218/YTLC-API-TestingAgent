# TC-05 SIM Card Change (YesShop) — Post-Rollback 测试报告（2026-10-26 回归轮）

- **执行轮次**: 升级→回滚后回归（第二轮 post-rollback 复跑）
- **接口**: `POST http://10.26.128.7:9097/api/transferRest/changeSimCard`
- **共享 MSISDN**: `011752025930`（prepaid active，与 TC-03 互赖）
- **结论**: ✅ **PASS（绕过路径成功）** — custOrderNo=1220999，订单状态 C
- **回归价值**: 上轮同轮次判定 BLOCKED，本轮通过"dummy SIM + 顶层 paymentTxnDtoList 官方价"两步法解锁

---

## 1. 尝试矩阵速览

| 尝试 | 路径 | 结果 |
|---|---|---|
| A | 显式 newICCID=8960152000005993330 + reserveSimCard 前置 | ❌ 1011/00064 + reserve 404（未部署） |
| B | 无 newICCID（dummy SIM）+ priceInfo.withoutBalance 0 元 | ❌ 2041/00547 "fee is not zero, payment information is required." |
| C | dummy SIM + Y-probe 官方价 10.00 + 顶层 paymentTxnDtoList | ✅ resultCode=0, custOrderNo=1220999 |

## 2. 尝试 A（显式 newICCID 路径，复跑确认仍阻塞）

**Request (Y-probe)**:
```json
{"requestId":"1793011481389001","channelId":"4","msisdn":"011752025930","simType":"PHYSICAL",
 "oldICCID":"8960152231063492593","newICCID":"8960152000005993330",
 "activateImmediately":"Y","eligibleCheck":"Y"}
```
**Response 核心**:
```json
{"resultCode":"1011","errorCode":"POST-API-CUSTOMERCARE-00064","resultMsg":"The status of ICCID is not correct."}
```
- 前置 `POST /reserveSimCard` → **HTTP 404 (30016) 未部署**（与上轮一致，回滚退化点①仍在）
- N 提交同样 1011。判定：显式换卡路径依旧被环境数据缺陷锁死（44 张 I 态卡 is_binding_flag 全 N，virgin 卡池 0 行）

## 3. 尝试 B → 关键行为漂移发现

**Request**: 同 A 但**省略 newICCID** + `priceInfo.withoutBalance{0.00,0.00,0.00}` + eligibleCheck=N
**Response 核心**:
```json
{"resultCode":"2041","errorCode":"POST-API-CUSTOMERCARE-00547",
 "resultMsg":"Since the fee is not zero, payment information is required."}
```
- 🔑 **与上轮对照**: 上轮同路径报 `9999 CC-S-SALES-00007`（无默认价格计划）→ 本轮已能计价并要求支付。**1011 实际只校验显式 newICCID；dummy SIM 路径一直可通，上轮的真正拦路虎是"未带支付信息"**
- 佐证: 同时传 withBalance+withoutBalance → `2059`（双节点互斥）；单 withoutBalance + 顶层 paymentTxnDtoList 合法共存

## 4. 尝试 C（成功）— Y-Probe 两步法

**Step 1: Y-probe**（须带 priceInfo.withoutBalance 存根才返回报价）
```json
{"requestId":"...001","channelId":"4","msisdn":"011752025930","simType":"PHYSICAL",
 "oldICCID":"8960152231063492593","activateImmediately":"Y","eligibleCheck":"Y",
 "priceInfo":{"withoutBalance":{"totalPriceInclTax":"0.00","totalPriceExclTax":"0.00","totalTaxAmount":"0.00"}}}
```
→ `resultCode=0, isEligible=Y`，官方价 **totalPriceInclTax=10.00**（priceName "Change SIM Card Price", offerCode **DPP2-1**, priceId 13942, feeType ONCE, with/without 两节点同价）

**Step 2: N 提交**（2041 处方：金额=Y-probe 实扣价，顶层支付列表）
```json
{"requestId":"...002","channelId":"4","msisdn":"011752025930","simType":"PHYSICAL",
 "oldICCID":"8960152231063492593","activateImmediately":"Y","eligibleCheck":"N",
 "priceInfo":{"withoutBalance":{"totalPriceInclTax":"0.00","totalPriceExclTax":"0.00","totalTaxAmount":"0.00"}},
 "paymentTxnDtoList":[{"amount":"10.00","paymentMethod":"01"}]}
```
**Response 核心**:
```json
{"result":{"resultCode":"0","resultMsg":"Success","custOrderNo":"1220999",
 "orderItemDtoList":[{"orderItemNo":"2026102601221645","msisdn":"011752025930",
 "isDummySim":"Y","simICCID":"2000000000005000487"}],"isEligible":"Y"}}
```

## 5. 订单闭环核验（queryOrderHis）

- `custOrderNo=1220999`, **custOrderStatus=C (Completed)**, createdDate 26-10-2026 18:49:45, channelId=4
- subsEventName="Change SIM Card" (subsEventId=66)
- resOrderDtoList: operationType=M, oldICCID `8960152231063492593` → newICCID `2000000000005000487`
- paymentTxnInfo: amount=10.00, paymentMethod=01（真实扣费 RM10.00 已记账）
- 主套餐显示 Infinite Basic 0（未被换卡改变）

## 6. 回滚行为漂移结论（Sanity 核心发现）

1. **显式 newICCID 1011 + reserveSimCard 404 未修复**（存量环境缺陷，解锁需服务端：virgin 卡入库或部署 reserveSimCard）
2. **dummy SIM 路径计价行为变化**: 上轮 9999 无默认价计划 → 本轮 DPP2-1 10.00 正常计价（价格配置与上轮 post-rollback 轮不一致，属回滚不彻底/配置漂移证据）
3. **上轮 BLOCKED 判定纠正**: 阻塞根因不是"整条链路不可用"，而是缺 `paymentTxnDtoList`（2041）——TC-03/TC-07/TC-09 的同构处方跨接口复用成功

## 7. 业务影响与跨用例提醒

- 011752025930 现绑定 dummy SIM `2000000000005000487`，原卡 `...3492593` 释放。TC-03 套餐转换不含 ICCID 字段，不受影响；后续如再复跑换卡类用例须用新绑定
- 真实扣费 RM10.00（01 cash）——轮次级资源消耗，与 TC-03 的 2041 提示一致

## 8. 证据文件

- `_tools/a2_tc05_run3.py`（尝试A）、`_tools/a2_tc05_wob.py`（尝试B）、`_tools/a5_tc05_final.py`（尝试C 成功脚本）、`_tools/a5_tc05_verify.py`（订单核验）
