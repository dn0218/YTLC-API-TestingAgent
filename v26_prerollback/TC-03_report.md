# TC-03 Plan Conversion Prepaid→Postpaid (YesShop) — Post-Rollback 测试报告

- **执行轮次**: 升级→回滚后回归 (2026-10-26)
- **接口**: `GET /querySubsPlanForConversion` → `POST /subsPlanConversion`（channelId=4，conversionType=2）
- **结论**: ⛔ **BLOCKED**（环境状态缺陷 + 协议包费率门槛；BSS 校验链已推进至最后一道闸口，附精确续跑处方）

---

## 0. 🚨 核心回滚发现（先于用例本身）

**回滚前的 TC-03 转换结果未被回滚**。原共享 MSISDN `011752025930` 当前 DB 状态：
`subs_id=72047297, postpaid='Y', agreement_name='Infinite Basic', prod_state='A'`
→ 已是 **postpaid**（回滚前转换的残留）。因此：
- 对其调用 step1（conversionType=2）返回 `resultCode=0` 但 `subsPlanDtoList` 为**空**（postpaid 无可转目标）；
- docx 的"TC-05 先行、共享 MSISDN"设计在本轮已失效（MSISDN 被上轮消耗且未还原）。

按 docx 替代方案改用专属 prepaid 号码 **`011304152670`**（DB 确认 prepaid active，'YES Prepaid FT5G Plan'）。

## 1. Step 1 查询（替代号码上正常）

```
GET /querySubsPlanForConversion?channelId=4&msisdn=011304152670&conversionType=2
→ resultCode=0, subsPlanDtoList=56 条
   含 "Infinite Basic 58"（agreementPlanDtoList=301 条协议包）
```

## 2. Step 2 转换 — 校验链推进记录

### 尝试 ①（复用上轮脚本形态，仅 targetSubsPlanCode）
**Request**:
```json
{"requestId":"1793007643305001","channelId":"4","msisdn":"011304152670",
 "targetSubsPlanCode":"Infinite Basic 58"}
```
**Response (核心)**:
```json
{"resultCode":"1001","errorCode":"POST-API-CUSTOMERCARE-00001","resultMsg":"Insufficient parameters"}
```
errorMsg 校验明细: `Field error in object 'subsPlanConversionRequest' on field 'targetAgreementPlanCode': rejected value [null]; ... default message [may not be null]`
→ **绕过 #1**: `targetAgreementPlanCode` 为 @NotNull 必填，取值须来自 step1 的 `subsPlanDtoList[*].agreementPlanDtoList[*].agreementPlanCode`（注意：嵌套在协议包列表内，非顶层字段）。

### 尝试 ②（补 agreementPlanCode=101282）
**Response (核心)**:
```json
{"resultCode":"1039","errorCode":"POST-API-CUSTOMERCARE-00186",
 "resultMsg":"The quantity of goodsDetailDtoList does not match the agreement configuration."}
```
根因: agreementPlanCode=101282 对应**合约机协议包**（goodsDetailDtoList 含 "(8+8)GB+512GB" 设备明细），需按配置成对提交货物明细。
→ **绕过 #2**: 改选 `goodsDetailDtoList=[]` 的纯净协议包 `Infinite Basic 58 / RAHMAH_Disc / agreementPlanCode=101442`。

### 尝试 ③（101442，被 BSS 接受后进入费率校验）
**Response (核心)**:
```json
{"resultCode":"2041","errorCode":"POST-API-CUSTOMERCARE-00547",
 "resultMsg":"Since the fee is not zero, payment information is required."}
```
→ RAHMAH_Disc 协议费率非零，BSS 要求携带 `paymentTxnDtoList`（与 TC-07 purchaseAddon 已知 2041 模式一致）。
**按熔断铁律（2 次绕过用尽），停止探索，判定 BLOCKED。**

## 3. 续跑处方（下一轮直接执行，勿再探索）

在尝试 ③ 基础上二选一：
1. **补支付信息**: 在 body 中增加 `"paymentTxnDtoList":[{"amount":"<RAHMAH 协议费率>","paymentMethod":"21"}]`（金额单位为元字符串，参照 TC-07 成功经验；费率在 step1 的 agreementPlanDtoList 条目内）；
2. **改选 0 元协议包**: 在 301 条协议包中筛选 `goodsDetailDtoList=[]` 且费率=0 的条目（如 Infinite Basic 0 名下的纯净包）重试。

## 4. 根因与业务洞察摘要

1. **回滚不完整**: upgrade 前的业务数据（套餐转换）未随版本回滚还原 → 共享测试资产（MSISDN）跨轮次被消耗，用例互赖设计失效。
2. `subsPlanConversion.targetAgreementPlanCode` 实际必填，正确取值路径: step1 `subsPlanDtoList[目标套餐].agreementPlanDtoList[*].agreementPlanCode`。
3. 协议包三闸口校验链: @NotNull(1001) → goodsDetail 数量匹配(1039) → 费率>0 需支付(2041)。前两闸已破，卡在第三闸。
4. API 本身工作正常（校验逐层深入、报错码语义清晰），阻塞点为**数据选择**而非环境部署缺陷。

## 5. 对其他用例的影响提示

`011752025930` 已永久变为 postpaid：**TC-05/TC-03 相关"共享 MSISDN"假设在本环境不再成立**；后续凡引用该号码 prepaid 状态的用例（如 TC-11 结论中"prepaid 走 termination 报 9999"）需重新评估适用性。

## 6. 证据文件

- `_tools/a4_tc03_run.py`（原号码复现 step1 空列表 + 1001）
- `_tools/a4_tc03_diag.py`（DB 状态诊断 + 替代号码确认）
- `_tools/a4_tc03_diag2.py`（1001 校验明细提取）
- `_tools/a4_tc03_final3.py` / `a4_tc03_final4.py`（1039 → 2041 推进）
