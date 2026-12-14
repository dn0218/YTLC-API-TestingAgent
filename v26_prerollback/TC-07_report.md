# TC-07 Prepaid Add-on Purchase (Xportal) — Post-Rollback 测试报告

- **执行轮次**: 升级→回滚后回归 (2026-10-26 17:53)
- **接口**: `GET /queryAvailableAddon` + `POST /purchaseAddon`（两段式 Y-Probe）
- **MSISDN**: `01493766270`（prepaid，与前轮 TC-07 PASS 同号）
- **结论**: ✅ **PASS**（付费加装包订购成功，custOrderNo=1220990）

---

## 1. Step 1: queryAvailableAddon

**Request**:
```
GET /queryAvailableAddon?requestId=...&channelId=34&msisdn=01493766270
Header: Authorization: {{token}} | Accept-Language: zh-CN
```
**Response (核心)**: `resultCode="0"`，**16 条**可购加装包：
- 5g adv 系列 8 款（RM1 1GB=1.06 / RM2 2GB=2.12 / RM20 50GB=21.20 / RM49 100GB=51.94 ...），全部 autoRenewal=Y
- Hotspot 10/20/30/50GB 四款（10.60~53.00）
- 语音包 2 款（PRD06460 1000mins=21.20 / PRD06459 500mins=10.60）
- 0 元款：Bday Blast 999GB **Hotspot**（autoRenewal=N）

**动态目标选取**（避坑复用）：前轮已购的 `Bday Blast 999GB Data` 已从列表消失（购买生效），故本轮**不硬编码** offerCode，按规则自动选取付费且 autoRenewal=Y 的第一款 → `5g adv RM20 50GB`（列表价 21.20 含 6% SST=1.20）。

## 2. Step 2a: purchaseAddon eligibleCheck="Y"（价格探测）

**Request**:
```json
{"requestId":"...","channelId":"34","msisdn":"01493766270",
 "offerOrderDtoList":[{"offerCode":"5g adv RM20 50GB","enableAutoRenew":"N"}],
 "eligibleCheck":"Y"}
```
**Response (核心)**:
```json
{"result":{"resultCode":"0","isEligible":"Y","custOrderNo":null,
 "priceInfo":{"withBalance":{"totalPriceInclTax":"20.00",...}}}}
```
- 资格通过；**实扣价 = 20.00**（列表展示价 21.20 为含税价，实际报价不含税）——再次验证共享大脑规则：**金额必须取 Y-probe 返回值，不能用列表价**（否则 1043 amount incorrect）。

## 3. Step 2b: purchaseAddon eligibleCheck="N"（实际提交）

**Request**:
```json
{"requestId":"...","channelId":"34","msisdn":"01493766270",
 "offerOrderDtoList":[{"offerCode":"5g adv RM20 50GB","enableAutoRenew":"N"}],
 "paymentTxnDtoList":[{"amount":"20.00","paymentMethod":"01"}],
 "eligibleCheck":"N"}
```
**Response (核心)**:
```json
{"res_code":"00000","result":{"resultCode":"0","resultMsg":"Success",
 "custOrderNo":"1220990",
 "orderItemDtoList":[{"orderItemNo":"2026102601221636","msisdn":"601493766270"}],
 "isEligible":"Y"}}
```

## 4. 断言结果

| 断言 | 期望 | 实际 | 结果 |
|---|---|---|---|
| Step1 resultCode / 列表非空 | "0" / 非空 | "0" / 16 条 | ✅ |
| Y-probe resultCode / isEligible | "0" / "Y" | "0" / "Y" | ✅ |
| N 提交 resultCode | "0" | "0" | ✅ |
| custOrderNo 非空 | 非空 | 1220990 | ✅ |

## 5. 业务观察（非缺陷）

1. **两段式（Y→N）回滚后一次通过**，金额规则（Y-probe 实价 vs 列表价 21.20）与回滚前一致，无行为退化。
2. 前轮购买生效的痕迹保留：`Bday Blast 999GB Data` 仍在已购状态（不在可购列表），说明升级→回滚未破坏订购关系数据。
3. `enableAutoRenew:"N"` 仅对 autoRenewal=Y 的 offer 合法（本轮目标 autoRenewal=Y，传 N 合规）。

## 6. 复用要点

- channelId=34 (XPORTAL) + `Accept-Language` 头；付费包必须带 `paymentTxnDtoList`（01=cash），金额= Y-probe `withBalance.totalPriceInclTax`；`enableAutoRenew` 只在 autoRenewal=Y 的 offer 上传。
- DB 验证路径（沿用大脑）：订单查 `CRM.cust_order`（nbr=1220990），订购项查 `CRM.order_item.order_item_id=1221636`（orderItemNo 尾段）。

## 7. 证据文件

- 执行脚本: `_tools/a2_tc07_postrollback.py`
- 完整日志: `_tools/a2_tc07_postrollback_results.txt`（16 offer 清单 + 目标全字段 + Y/N 两步报文）
- 历史基线: `v26_prerollback/TC-07-08-09_测试报告.md`（同号 custOrderNo=1220952/1220944）
