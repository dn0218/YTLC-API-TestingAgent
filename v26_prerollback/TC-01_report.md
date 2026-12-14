# TC-01 Prepaid New Registration (YesShop) — post-rollback 回归报告

- **执行轮次**: 2026-10-26 post-rollback 回归轮
- **接口**: `POST /newConnection` (channelId=4 YesShop)
- **结论**: ✅ **PASS** — resultCode=0, custOrderNo=**1220992**
- **执行脚本**: `_tools/tc0102_run5.py`；DB 复核脚本 `_tools/tc0102_verify_tc01b.py`

## 最终成功 Request

> Header: `Authorization: <env {{token}}（值已脱敏）>`（OpenAPI 字面量 token 已 401 全量失效）；`Content-Type: application/json`

```json
{
  "requestId": "TC01C4X<ms>",
  "channelId": "4",
  "custCode": "104302958",
  "eligibleCheck": "N",
  "billingAcctInfo": {},
  "newConnectionDtoList": [{
    "simType": "PHYSICAL",
    "agreementPlanCode": "100044",
    "activateImmediately": "Y",
    "preferredLanguage": "EN",
    "newBillingAcctInfo": {
      "accountName": "TC01 Prepaid BA",
      "billingAddressInfo": {
        "address1": "Level 10, Menara Yes, Jalan Bangsar Utama 1",
        "city": "Kuala Lumpur",
        "postCode": "59000",
        "state": "WILAYAH PERSEKUTUAN KUALA LUMPUR",
        "country": "Malaysia",
        "email": "sanity.test01@ytlc.example",
        "emailVerificationFlag": "Y"
      }
    }
  }],
  "paymentTxnDtoList": [{"amount": "49.00", "paymentMethod": "01"}]
}
```

### 与 docx 原始用例的关键差异（回归避坑）
| docx 原样 | 回归修正 | 原因 |
|---|---|---|
| literal Authorization | env `{{token}}` | 字面量 token 全量 401 (20313) |
| `dealerBranchCode: "YesStore MyStore"` | **省略** | 1003 (00036) branch 不存在；字段可选 |
| `agreementPlanCode: "100080"` | **"100044"** (YES FT5G Prepaid Plan) | 100080 在 CC.AGREEMENT 已 D 态 → 1079 (00447) |
| 传 msisdn+simICCID (…0387/…991070) | **不传**，系统自动分配 dummy | 1012 (00106) 库存卡 is_binding_flag=N 全被拒 |
| 无 billingAcctInfo 结构 | item 级 `newBillingAcctInfo`（含 billingAddressInfo） | 1001：accountNumber/newBillingAcctInfo 是 item 级校验，顶层无效 |
| `paymentTxnDtoList.amount="0"` | `"49.00"` | 1065 要求金额=套餐费用 qryFeeTotal（100044=49.00） |
| billingAddressInfo.state="Federal Territory" | `"WILAYAH PERSEKUTUAN KUALA LUMPUR"` | 1020 state 必须精确匹配 CC.POST_STATE.STATE_NAME |

## 核心 Response

```json
{
  "resultCode": "0",
  "custOrderNo": "1220992",
  "newConnectionDtoList": [{
    "accNbr": "0008324003848",
    "simICCID": "2000000000005000480"
  }]
}
```
（关键字段节选；完整响应见执行轮 stdout）

## DB 落库验证（回滚验证证据，verify_tc01b.py 五处闭环）

| 表 | 记录 | 状态 |
|---|---|---|
| CRM.cust_order | nbr=1220992 | C (Completed) |
| CC.SUBS | subs_id=1599367236 | 订阅建立 |
| CC.ACC_NBR | 0008324003848 | C |
| CC.SIM_CARD | 2000000000005000480 | C |
| 新 Billing Account | BA id=303047391（含补充 Billing Address） | A |
| 套餐实例 | plan 100044 实例 | A |

## 18:07 无效复跑备注
`_tools/a5_tc01_run.py`(18:07) 用 docx 过期 body 复跑得 1012/1079 —— 该脚本未携带大脑已知修正（100044/newBillingAcctInfo），其失败结果**不推翻**本报告 PASS 结论，仅再次证实 docx body 在当前环境不可直接使用。
