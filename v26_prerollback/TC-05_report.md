# TC-05 SIM Card Change (YesShop) — Post-Rollback 测试报告

- **执行轮次**: 升级→回滚后回归 (2026-10-26)
- **接口**: `POST http://10.26.128.7:9097/api/transferRest/changeSimCard`
- **共享 MSISDN**: `011752025930`（prepaid active，与 TC-03 互赖）
- **结论**: ❌ **FAILED（回滚退化：回滚前同参数 PASS，回滚后必现失败）**

---

## 1. 前置数据核验（DB 只读）

- 当前生效绑定: `SIM_NBR(state=A)` → ICCID `8960152231063492593`（sim_state=C，注释 MIG）→ **oldICCID 所有权验证通过**
- 新卡候选 `8960152000005993330`（sim_card_id=210004906）: sim_state=`I`、无任何 sim_nbr 绑定历史 → 满足 docx 设计的"未使用"条件
- ⚠️ 环境固有缺陷: 库存全部 44 张卡 `IS_BINDING_FLAG='N'`（无一张 ='Y'），BSS 的 ICCID 状态机疑似要求该标志，导致**没有任何一张库存卡能通过 BSS 校验**

## 2. 执行过程（Y-Probe 两步法 + 熔断式绕过）

### 尝试 A（复用上轮 PASS 的标准流程，eligibleCheck=Y → reserveSimCard → =N）

**Request (Stage 1 Y-Probe)**:
```json
{"requestId":"1793006864736001","channelId":"4","msisdn":"011752025930",
 "simType":"PHYSICAL","oldICCID":"8960152231063492593",
 "newICCID":"8960152000005993330","activateImmediately":"Y","eligibleCheck":"Y"}
```
**Response (核心)**:
```json
{"res_code":"00000","result":{"resultCode":"1011",
 "errorCode":"POST-API-CUSTOMERCARE-00064",
 "resultMsg":"The status of ICCID is not correct."}}
```
- 堆栈定位: `ChangeSimCardServiceImpl.validateReq(ChangeSimCardServiceImpl.java:388)` — 请求级校验即拒绝

**前置 reserveSimCard（上轮的解锁手段）**:
```json
POST /reserveSimCard {"requestId":"...","simICCID":"8960152000005993330"}
→ HTTP 404 {"res_code":"30016","res_message":"Error 404 Request Resource not found[CRM/reserveSi..."}
```
⚠️ **回滚退化点①: reserveSimCard 从可用变为 404 未部署**，唯一已知绕过手段失效。重试 Y/N 均仍 1011。

### 尝试 B（绕过①: 移除 newICCID，复用上轮成功的 priceInfo.withoutBalance 变体）

**Request**:
```json
{"requestId":"...","channelId":"4","msisdn":"011752025930","simType":"PHYSICAL",
 "oldICCID":"8960152231063492593","activateImmediately":"Y","eligibleCheck":"N",
 "priceInfo":{"withoutBalance":{"totalPriceInclTax":"0.00","totalPriceExclTax":"0.00","totalTaxAmount":"0.00"}}}
```
**Response (核心)**:
```json
{"result":{"resultCode":"9999","errorCode":"CC-S-SALES-00007",
 "resultMsg":"An unexpected error might have occurred. Please contact the ..."}}
```
⚠️ **回滚退化点②: 上轮该变体 resultCode=0 成功受理，本轮 9999 内部异常**。

### 尝试 C（绕过②: 按 2059 报错语义改传 withBalance 单节点 + newICCID）

**Response (核心)**: `resultCode=1011`（ICCID 校验先于 priceInfo 校验，被 1011 拦截）
补充证据: 同时传 withBalance+withoutBalance 双节点时报 `2059 "AjakEarn: WithBalance and WithoutBalance can not be non-empt..."` —— 说明 priceInfo 校验规则回滚后已改变。

## 3. 熔断判定

2 次绕过预算（尝试 B、C）均失败 → **停止探索，判定 FAILED/BLOCKED**。

## 4. 根因分析

1. **1011 根因**: BSS 侧 ICCID 状态校验（00064）在回滚后拒绝所有库存卡（44 张全部 is_binding_flag=N，状态机要求无法满足，属环境数据缺陷 + 服务端校验收紧）。
2. **退化点①**: `/reserveSimCard` 回滚后 404，绕过通道消失。
3. **退化点②**: 无 newICCID + withoutBalance 报价路径从"成功受理"变为 9999 内部错误；priceInfo 双节点新增 2059 校验。证明回滚后 BSS 行为与回滚前不一致（Sanity 回归的核心发现）。

## 5. 对 TC-03 的影响

changeSimCard 均在 validateReq 阶段被拒，**未产生订单、未改变 MSISDN 状态** → 011752025930 仍为 prepaid active，TC-03 前置条件未被破坏，可继续执行。

## 6. 证据文件

- 复用脚本: `_tools/a2_tc05_run3.py`、`_tools/a2_tc05_wob.py`、`_tools/a4_tc05_withbal.py`
- 诊断脚本: `_tools/a4_tc05_diag1.py`（完整堆栈）、`_tools/a4_tc05_cardattr.py`（库存全字段）
