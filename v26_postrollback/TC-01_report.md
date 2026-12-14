# TC-01 测试报告 — Prepaid 新开户（post-rollback 回归轮）

- **日期**: 2026-10-26（post-rollback 回归轮，Agent-1）
- **API**: `POST /newConnection`（channelId=4）
- **Runbook**: `_tools/runbooks/TC01_prepaid.py`
- **结论**: ✅ **PASS** — `resultCode=0`，`custOrderNo=1221005`

---

## 1. 执行记录

### Run 1（默认参数，沿用 proven winner 处方）
```
python _tools/runbooks/TC01_prepaid.py
```
- HTTP 200，`resultCode=2064`，`custOrderNo=None`
- 错误窗口（前 50 字符）：`errorCode = [CC-S-SALES-02357] errorDesc = [The ma...`

### 根因诊断（复用 `_tools/diag_2064_quota.py`）
- 固定测试客户 `custCode=104302958`（PASSPORT BK1893144）名下已有 **8 个订阅**
  （含本轮前 Agents 遗留的 3 个当日 dummy 开户：0008324003848 / 0008324009060 / 0008324004751）
- → 触发 BSS 单客户订阅数配额校验（2064 / CC-S-SALES-02357），属**测试数据耗尽**，非请求形态回归
- DB 另选替代客户：`100028504`（LOKE CHEE LOONG，PASSPORT，state='A'，0 订阅）

### Run 2（换客户复跑）
```
python _tools/runbooks/TC01_prepaid.py 100044 49.00 100028504
```
- HTTP 200（6.1s），`resultCode=0`，**`custOrderNo=1221005`**
- plan 100044 YES FT5G Prepaid / 49.00，与 proven winner 同处方一次通过

## 2. 脚本变更（守则 5 备案）

`TC01_prepaid.py` 新增第 3 个可选参数 `cust`（默认仍为 104302958，向后兼容）：
```python
python _tools/runbooks/TC01_prepaid.py [plan=100044] [amount=49.00] [custCode]
```
请求形态零改动（六条 proven 避坑处方全部保留）。

## 3. 避坑沉淀（已 append_brain）

- `2064 / CC-S-SALES-02357` = 客户订阅数配额上限。原主力客户 104302958 已满（8 subs），
  换 `custCode` 即解锁；可用干净客户池见 `_tools/diag_2064_quota.py`（如 100028504 / 100028718 / 100028732）。
- 提示：**每轮回归开跑前应先用该脚本查一次客户名下 subs 数**，优先选 0 订阅客户。

## 4. 证据

| 项 | 值 |
|---|---|
| Request | POST http://10.26.128.7:9097/api/transferRest/newConnection (ch=4, no msisdn/simICCID → dummy 分配) |
| resultCode | 0 |
| custOrderNo | **1221005** |
| plan / amount | 100044 / 49.00 |
| custCode | 100028504 |

## 5. DB 只读复核（执行后 ~4 分钟）

```
CRM.CUST_ORDER (col: CUST_ORDER_NBR/ORDER_STATE/ACCEPT_DATE):
  ('1221005', 'G', '2026-10-26 22:12:48')        ← G=受理中(异步)
CRM.ORDER_ITEM:
  (order_item_id=1221651, cust_order_id=1221005, acc_nbr='0008324000829', offer_id=1304, state='G')
```

- ✅ 订单落库 + order_item 落库 + dummy MSISDN `0008324000829` 已分配 —— API/DB 双向闭环
- ⚠️ 终态观察：G→C 迁移慢于历史轮（历轮 newConnection 曾直接见 C；本轮 ~4min 仍 G）。
  与 TC-11 销户单长期停 G 同为异步合法中间态，**不影响 PASS 判定**；终态可稍后
  用 `_tools/_a6_dbcheck_tc0102.py` 复查。
- 复核脚本：`_tools/_a6_dbcheck_tc0102.py`（只读，两单通用）
- 备注：列名勘误——`CRM.cust_order` 主键列是 `cust_order_nbr`/`order_state`，历史脑图写的 `nbr`/`state` 不存在（ORA-00904）。
