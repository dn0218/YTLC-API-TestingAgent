# TC-06 Prepaid Reload 测试报告（post-rollback 回归轮）

- **执行时间**: 2026-10-26 22:1x
- **执行人**: Agent-3
- **Runbook**: `python _tools/runbooks/TC06_recharge.py 011308738770 auto`（一次通过，未改脚本）
- **结论**: ✅ **PASS**（+RM2.00，balanceAfter 断言成立，API 报文自闭环）

---

## 一、执行日志

```
===== STEP 1: queryReloadList =====
GET /queryReloadList -> HTTP 200 (0.1s)
Step1 resultCode=0 denominations=['25.00','60.00','30.00','5.00','100.00','15.00',
     '40.00','10.00','2.00','35.00','50.00','20.00']
CHOSEN amount=2.00

===== STEP 2: recharge =====
POST /recharge -> HTTP 200 (0.5s)
>>> TC-06 FINAL: SUCCESS
balanceDtoList=[{'acctResName': 'YES Core Balance',
                 'balanceAfter': '10.00', 'balanceBefore': '8.00',
                 'rechargeAmount': '2.00',
                 'expDateAfter': '30-10-2026 23:59:59',
                 'expDateBefore': '30-10-2026 23:59:59'}]
```

## 二、断言核对

| 检查点 | 结果 |
|---|---|
| Step1 queryReloadList resultCode=0 且返回面额列表 | ✅ 12 档 |
| rechargeAmount 为元字符串 "2.00"（非分值，规避 1032） | ✅ |
| channelId=2 (MyYesApp) + rechargeType=1 | ✅ |
| paymentTxnInfo（单数）method=CA (cash) | ✅ |
| **balanceAfter - balanceBefore = rechargeAmount** | ✅ 10.00 - 8.00 = 2.00 |
| 账户有效期不被充值重置 | ✅ expDate 前后一致（30-10-2026） |

## 三、环境观察

- 本轮 queryReloadList 正常（rc=0），recharge 写链路正常——TC-04/TC-06 所在的
  支付/充值域**未受** S-DAT-00020/00021 订阅数据层故障波及。
- 复用号码 011308738770 余额已从 8.00 变为 10.00，累计充值轨迹 +2.00/轮，交接下一轮注意。

**TC-06 = PASS**
