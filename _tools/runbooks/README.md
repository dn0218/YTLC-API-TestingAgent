# _tools/runbooks/ — 测试执行库（Runbooks）

YTLC-BSS 回滚回归测试的 **“终极通关版本”脚本库**。
每个脚本都是从历史执行长河中提取的 **唯一被报告确认成功的版本**，已用 `kit/` 重构瘦身
（删除内联 requests/Oracle 连接代码，统一走 `kit.api.send_request` / `kit.db.query`）。

## 执行环境约定（所有 runbook 共享）

- `Authorization` = 环境变量 `{{token}}`（`kit.api` 已内置并强制覆盖；
  OpenAPI 字面量 token 全量 401 / res_code 20313）
- **`dealerBranchCode` 一律省略** —— 传任何值都会 1003 (POST-API-CUSTOMERCARE-00036)
- `requestId` 由 `kit.api.gen_request_id()` 生成（毫秒时间戳+序列，进程内唯一）
- 报错展示统一过 `kit.errwin.extract_err()`（只取前 50 字符）
- DB 复核用 `kit.db.query/query_one`（只读 SELECT；`kit.precheck` 可做 MSISDN/ICCID 前置校验）
- 运行方式：从项目根目录 `python _tools/runbooks/<script>.py [args]`

## Runbook 一览

| 脚本 | TC | 核心功能 | 提取自（proven winner） | 已验证结果 |
|---|---|---|---|---|
| `TC01_prepaid.py` | TC-01 | Prepaid 新开户 `POST /newConnection` (ch=4)，dummy 分配 + item 级 newBillingAcctInfo | `_tools/tc0102_run5.py`（报告 TC-01_2report.md 指定） | PASS 1220992，plan 100044/49.00，DB 五处闭环 |
| `TC02_postpaid.py` | TC-02 | Postpaid 新开户 `POST /newConnection` (ch=4)，plan 101442 | `_tools/a5_tc02_run.py`（报告 TC-02_report_a5.md 指定） | PASS 1220996，50.90，一次提交通过 |
| `TC03_conversion.py` | TC-03 | 套餐转换 Prepaid->Postpaid：querySubsPlanForConversion -> subsPlanConversion 两段式 | `_tools/a2_tc03_postrollback.py` | PASS 1220986 (011752025930 -> Infinite Basic 58) |
| `TC04_billpayment.py` | TC-04 | 账单支付 `POST /billPayment` (ch=24 USSP)，**无 dealerBranchCode**，method 21 | `_tools/tc04_run.py` 场景 A + TC-04测试报告.md 修正 | PASS paymentId=1182255763，bill.recv_charge 落账 |
| `TC05_changesim.py` | TC-05 | 换卡 `POST /changeSimCard`：Y-probe 价格 -> N 提交 + 顶层 paymentTxnDtoList（2041 处方） | `_tools/a5_tc05_final.py`（Try C 终版） | PASS 1220999（dummy SIM + 10.00/01） |
| `TC06_recharge.py` | TC-06 | 预付费充值 `POST /recharge` (ch=2)，rechargeAmount 取 queryReloadList 实时档位，method CA | `_tools/a2_tc06_postrollback.py` | PASS +RM2.00 (011308738770) |
| `TC07_addon.py` | TC-07 | 加装包 `POST /purchaseAddon` (ch=34)：Step1 动态选包 -> Y-probe 实价 -> N 提交 | `_tools/a2_tc07_postrollback.py`（报告 TC-07_report.md 指定） | PASS 1220990（5g adv RM20 50GB @20.00） |
| `TC0809_conversion_etc.py` | TC-08/09 | 转换列表过滤矩阵（conversionType 1-5/paidFlag）+ queryEstimateETC 有效目标 ETC 估算 | `_tools/tc789_run4.py` + `tc789_final_verify.py` | PASS：7 项过滤全 OK；ETC=0.00 三值闭环 |
| `TC1011_msisdn_term.py` | TC-10/11 | 改号（reserveMsisdn -> changeMsisdn，ch=4）+ 销户（termination =N；=Y 仅校验） | `_tools/reserve_change.py` + `_tools/tc11_actual.py` | PASS 1220948 (C)；PASS 1220955 (G 异步) |

## 各脚本速查

### TC01_prepaid.py — Prepaid 新开户
- **处方**：不传 msisdn/simICCID（库存卡 is_binding_flag=N 全拒 1012 → 系统自动 dummy 分配）；
  item 级 `newBillingAcctInfo`（顶层无效）；`paymentTxnDtoList.amount` = 套餐费（1065=qryFeeTotal）；
  `billingAddressInfo.state` 用字典精确值 `WILAYAH PERSEKUTUAN KUALA LUMPUR`（1020）。
- `python _tools/runbooks/TC01_prepaid.py [plan=100044] [amount=49.00]`
- 坑：`_tools/a5_tc01_run.py` 是**报告记录在案的失败复跑**（1012/1079，docx 过期 body），勿再提取。

### TC02_postpaid.py — Postpaid 新开户
- 与 TC-01 同骨架，换 plan 101442 + 50.90。1065 报错时会打印精确重跑命令。
- `python _tools/runbooks/TC02_postpaid.py [plan=101442] [amount=50.90]`

### TC03_conversion.py — 套餐转换
- 两段式：Step1 拉实时转换列表选目标 → Step2a `eligibleCheck=Y` 探价
  （取 `priceInfo.withBalance.totalPriceInclTax`）→ Step2b `=N` 提交（价格>0 时附 payment 01）。
- 2041 → 自动带金额重试一次。conversionType 参数可省（DB 已证实默认回全列表）。
- `python _tools/runbooks/TC03_conversion.py [msisdn=011752025930]`

### TC04_billpayment.py — 账单支付（USSP）
- channelId=24；msisdn+accountNumber 都传；method=21；**绝不能带 dealerBranchCode**。
- `amount=auto` 时用 `kit.db` 实时读 `SUM(due-recv_charge)`。
- 已知上游金额缩放异常（610000 → 落库 ×10^4），金额口径需复核后使用。
- `python _tools/runbooks/TC04_billpayment.py [msisdn] [acct] [amount|auto]`

### TC05_changesim.py — 换卡
- Y-probe（带 priceInfo.withoutBalance 占位）拿实价；拿不到 → 回退 10.00（历史 1043 提示值）；
  N 提交附**顶层** `paymentTxnDtoList`（01）；2041 不消 → method 21 再试一次。
- 坑：正式 newICCID 路径 = 1011（无 virgin 库存）+ reserveSimCard 404，环境缺陷未修，勿走。
- `python _tools/runbooks/TC05_changesim.py [msisdn] [oldICCID]`

### TC06_recharge.py — 预付费充值
- channelId=**2**（MyYesApp）+ `rechargeType=1`；档位取自 GET /queryReloadList（优先 2.00）；
  注意此接口用 **paymentTxnInfo（单数）** + method **CA**。
- `python _tools/runbooks/TC06_recharge.py [msisdn] [amount|auto]`

### TC07_addon.py — 加装包
- Step1 **动态选包**（付费优先、autoRenewal=Y 优先）——已购 offer 会从列表消失，禁硬编码；
  金额必须取 Y-probe 的 `withBalance.totalPriceInclTax`（列表价 21.20 vs 实扣 20.00，用错 → 1043）；
  `enableAutoRenew=N` 仅对 autoRenewal=Y 的 offer 合法；带 `Accept-Language: zh-CN`。
- `python _tools/runbooks/TC07_addon.py [msisdn=01493766270]`

### TC0809_conversion_etc.py — 转换列表过滤 + ETC 估算（只读）
- TC-08：conversionType=1..5 + paidFlag=Y/N 七项过滤逐一断言（2→postpaid 57 条，5→1 条，3/4→0 条）。
- TC-09：从**新鲜列表**选无 goodsDetailDtoList 的目标 agreement（历史教训：陈旧硬编码码必报错），
  再查 ETC（dd-mm-yyyy 日期格式）；附无目标对照查询。
- 只读、可随时重跑：`python _tools/runbooks/TC0809_conversion_etc.py [msisdn08] [msisdn09]`
- ⚠️ 环境备注（2026-10-26 重构冒烟实测）：kit 传输层健康（queryReloadList/queryAvailableAddon/
  queryMsisdnList 均 rc=0），但 `querySubsPlanForConversion` 与 `querySubsInfo` 对所有号码、
  所有请求形态均返回 9999 S-DAT-00020 "Query error" —— 后端数据层故障，非本库请求形态回归，
  环境恢复后重跑即可（证据：`_tools/runbooks/_probe_env_health.txt`）。

### TC1011_msisdn_term.py — 改号 + 销户
- TC-10 三铁律：新号码必须先 `/reserveMsisdn`（号码从 `/queryMsisdnList?commonPoolFlag=Y` 取，
  仅看 DB acc_nbr_state='A' 会 1011）；dealerBranchCode 省略；operationType=1。
- TC-11：`=Y` 仅校验（custOrderNo=null），实际销户必须 `=N`（缺省等同执行）；订单 G→C 异步。
- `python _tools/runbooks/TC1011_msisdn_term.py tc10 [src_msisdn]`
- `python _tools/runbooks/TC1011_msisdn_term.py tc11 [msisdn]` / `tc11-check [msisdn]`

## 安全性说明

- **只读安全**：`TC0809_conversion_etc.py`（纯查询）。
- **有副作用**（产生订单/资金流）：其余全部 runbook —— 仅在测试窗口执行，
  资源（MSISDN/ICCID）每轮执行前用 `kit.precheck` 复核，一次性资产不回收。
- 所有脚本仍保留原版关键避坑注释；历史证据见 `v26_postrollback/`、`v26_prerollback/`、
  `shared_brain.md`、`task_progress.md`。
