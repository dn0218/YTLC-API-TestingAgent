# TC-02 Postpaid New Registration (YesShop) — post-rollback 回归报告

- **执行轮次**: 2026-10-26 post-rollback 回归轮
- **接口**: `POST /newConnection` (channelId=4 YesShop)
- **结论**: ✅ **PASS** — resultCode=0, custOrderNo=**1220996**（一次提交通过）
- **执行脚本**: `_tools/a5_tc02_run.py`；预检脚本 `_tools/a5_tc02_precheck.py`

## Request

> Header: `Authorization: <env {{token}}>`；复用 TC-01 验证过的骨架（item 级 newBillingAcctInfo / 无 dealerBranchCode / 不传 msisdn+simICCID / 无 billingAddressInfo 之外的新增字段）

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
- docx 指定 101487 (Infinite Basic)：历史轮报价 61.50，且 docx 备选 102687 为 Biz 变体
- 实际采用 **101442 (Infinite Basic RAHMAH_Disc)**：TC-03 post-rollback 轮刚用它转换成功（无强制货物明细、最干净），历史报价 50.90
- 预检确认 101442/101487/101369/100044/102664/102687 的 **offer 均 A 态**（连通性规则），任选其一首选最便宜的已知价 101442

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
- 系统 dummy 分配：MSISDN 0008324004751、SIM 2000000000005000484
- Billing Address 补充信息已随 newBillingAcctInfo 提交（state 用字典值 WILAYAH PERSEKUTUAN KUALA LUMPUR）

## DB 落库验证（回滚验证证据）

（见下方补充节，由 verify 脚本输出回填）

## 与 docx 原始用例的差异
同 TC-01 六项修正（token/dealerBranchCode/套餐码/dummy 资源/item 级 billing/金额=套餐费），套餐码换为 101442、金额 50.90。
