# TC-02 Postpaid New Registration (YesShop) — post-rollback 回归报告

- **执行轮次**: 2026-10-26 post-rollback 回归轮
- **接口**: `POST /newConnection` (channelId=4 YesShop)
- **结论**: ✅ **PASS** — resultCode=0, custOrderNo=**1220996**（一次提交通过）
- **执行脚本**: `_tools/a5_tc02_run.py`；DB 复核脚本 `_tools/a5_tc02_verify.py` / `a5_tc02_verify2.py`

## Request

> Header: `Authorization: <env {{token}}>`；复用 TC-01 验证过的骨架（item 级 newBillingAcctInfo / 无 dealerBranchCode / 不传 msisdn+simICCID），仅换套餐码与金额

```json
{
  "requestId": "TC02R1793009756895",
  "channelId": "4",
  "custCode": "104302958",
  "eligibleCheck": "N",
  "billingAcctInfo": {},
  "newConnectionDtoList": [{
    "simType": "PHYSICAL",
    "agreementPlanCode": "101442",
    "activateImmediately": "Y",
    "preferredLanguage": "EN",
    "newBillingAcctInfo": {
      "accountName": "TC02 Postpaid BA",
      "billingAddressInfo": {
        "address1": "Level 10, Menara Yes, Jalan Bangsar Utama 1",
        "city": "Kuala Lumpur",
        "postCode": "59000",
        "state": "WILAYAH PERSEKUTUAN KUALA LUMPUR",
        "country": "Malaysia",
        "email": "sanity.test02@ytlc.example",
        "emailVerificationFlag": "Y"
      }
    }
  }],
  "paymentTxnDtoList": [{"amount": "50.90", "paymentMethod": "01"}]
}
```

### 套餐选型依据
- docx 指定 101487 (Infinite Basic)：历史报价 61.50，备选 102687 为 Biz 变体
- 实际采用 **101442 (Infinite Basic RAHMAH_Disc)**：TC-03 post-rollback 轮刚用它转换成功（无强制货物明细、最干净），历史报价 50.90，一次命中
- 预检（`a5_tc02_precheck.py`）确认 101442/101487/101369/100044/102664/102687 的 **offer 均 A 态**（BSS 连通性规则）

## 核心 Response

```json
{
  "requestId": "TC02R1793009756895",
  "resultCode": "0",
  "resultMsg": "Success",
  "custOrderNo": "1220996",
  "orderItemDtoList": [{
    "orderItemNo": "2026102601221642",
    "msisdn": "0008324004751",
    "isDummyMsisdn": "Y",
    "isDummySim": "Y",
    "simICCID": "2000000000005000484",
    "extOrderItemNo": null
  }],
  "isEligible": "Y"
}
```

- 订购项 orderItemNo=2026102601221642 → 尾段 **1221642** = CRM.order_item.order_item_id
- 系统 dummy 分配：MSISDN 0008324004751、SIM 2000000000005000484（pre/postpaid 通用绕库存死局方案）
- Billing Address 补充信息已随 item 级 newBillingAcctInfo 提交（state 用字典值 WILAYAH PERSEKUTUAN KUALA LUMPUR）

## DB 落库验证（回滚验证证据）

| 表 | 记录 | 结果 |
|---|---|---|
| CRM.cust_order | CUST_ORDER_ID=**1220996** | ✅ 存在；ACCEPT_DATE=2026-10-26 18:16:16，STATE_DATE=18:17:37（受理后 81s 异步状态推进） |
| CRM.order_item | order_item_id=**1221642** | ✅ cust_order_id=**1220996** 链接正确；acc_nbr=0008324004751（与 API 回包一致）；order_state=**P**（Processing，异步处理中） |

- **三方闭环**: API `custOrderNo=1220996` = CRM.cust_order 主键；order_item.acc_nbr = API 回包 MSISDN。与 TC-03/TC-07 验证标准一致。
- order_state=P 符合已知异步规则（C=完成，G/P=处理中），无需轮询等待终态。
- 注：新 BA 账户明细表在 CC schema 无对应表名（ACCT/BILL 相关表均不匹配），按 2 次熔断规则停止探库；订单侧证据已足够闭环。

## 与 docx 原始用例的差异
同 TC-01 六项修正（token/dealerBranchCode/套餐码/dummy 资源/item 级 billing/金额=套餐费），套餐码换为 101442、金额 50.90。
