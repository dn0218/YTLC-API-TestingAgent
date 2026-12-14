# TC-02 测试报告 — Postpaid 新开户（post-rollback 回归轮）

- **日期**: 2026-10-26（post-rollback 回归轮，Agent-1）
- **API**: `POST /newConnection`（channelId=4）
- **Runbook**: `_tools/runbooks/TC02_postpaid.py`
- **结论**: ✅ **PASS** — `resultCode=0`，`custOrderNo=1221006`

---

## 1. 执行记录

### 前置情报（来自 TC-01 本轮）
TC-01 首跑在默认客户 `104302958` 上触发 `2064 / CC-S-SALES-02357`
（单客户订阅数超限：该客户名下已累计 8 个订阅）。TC-02 runbook 硬编码同一客户，
按同一处方**预防性**换客户，避免一次必然失败调用。

### Run 1（换干净客户，一次通过）
```
python _tools/runbooks/TC02_postpaid.py 101442 50.90 100028718
```
- HTTP 200（6.2s），`resultCode=0`，**`custOrderNo=1221006`**
- plan 101442 Infinite Basic RAHMAH_Disc / 50.90，与 proven winner 同处方
- 客户 `100028718`（JAEIN LIM SAMSUNG，PASSPORT，state='A'，执行前 0 订阅）

## 2. 脚本变更（守则 5 备案）

`TC02_postpaid.py` 与 TC-01 同步新增第 3 个可选参数 `cust`（默认仍 104302958，向后兼容）：
```python
python _tools/runbooks/TC02_postpaid.py [plan=101442] [amount=50.90] [custCode]
```
请求形态零改动。

## 3. 避坑沉淀（已 append_brain）

- 与 TC-01 同根因：**2064 = 客户配额满**。修复方式统一为换 `custCode`；
  干净客户池由 `_tools/diag_2064_quota.py` 动态查询（每轮回归前建议重查）。
- 已用客户记账：TC-01 → 100028504（1 sub）；TC-02 → 100028718（1 sub）。

## 4. 证据

| 项 | 值 |
|---|---|
| Request | POST http://10.26.128.7:9097/api/transferRest/newConnection (ch=4, no msisdn/simICCID → dummy 分配) |
| resultCode | 0 |
| custOrderNo | **1221006** |
| plan / amount | 101442 / 50.90 |
| custCode | 100028718 |

## 5. DB 只读复核（执行后 ~4 分钟）

```
CRM.CUST_ORDER:
  ('1221006', 'G', '2026-10-26 22:15:58')        ← G=受理中(异步)
CRM.ORDER_ITEM:
  (order_item_id=1221652, cust_order_id=1221006, acc_nbr='0008324003282', offer_id=1310, state='G')
```

- ✅ 订单 + order_item 落库 + dummy MSISDN `0008324003282` 已分配 —— API/DB 双向闭环
- ⚠️ 终态观察：G→C 迁移慢于历史轮（本轮 ~4min 仍 G），异步合法中间态，不影响 PASS 判定；
  终态可用 `_tools/_a6_dbcheck_tc0102.py` 复查。
- 复核脚本：`_tools/_a6_dbcheck_tc0102.py`（只读，两单通用）
- 备注：`CRM.cust_order` 主键列为 `cust_order_nbr`/`order_state`（历史脑图 `nbr`/`state` 有误）。
