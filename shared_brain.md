
### [TC-01/TC-02] 报错：OpenAPI literal Authorization 已失效 (401)
- **API**: `POST /newConnection`
- **错误特征**: `HTTP 401`, `{"res_code": "20313", "res_message": "Access token is invalid!"}`
- **原因分析**: 用例文档要求用 OpenAPI 中的 literal Authorization 示例（已脱敏前缀 OTk5…，值已轮换），该 token 在 YTLC-BETA 环境已过期/无效。
- **解决方案**: 改用 Apifox 环境变量 `{{token}}` 的值（已脱敏前缀 YTUy…，值已轮换）。近期所有 Agent 的成功请求（subsPlanConversion/purchaseAddon 等）均使用该 token。
- **修正后的 Body 片段**: Header `Authorization: <YTLC-BETA token 变量值>`（请求体不变）

### [TC-01/TC-02] 报错：dealerBranchCode 无效 (resultCode 1003)
- **API**: `POST /newConnection`
- **错误特征**: `HTTP 200`, `"resultCode": "1003"`, `"POST-API-CUSTOMERCARE-00036"` `"The dealer branch code does not exist."`
- **原因分析**: DB AGENT 表仅有候选 `YesStore MyStore` / `MyStore  Branch Code1`(双空格)，BSS 侧校验均不认可。
- **解决方案**: `dealerBranchCode` 为可选字段（req=False）——直接**不传**。其他 Agent 的成功请求（TC-07 purchaseAddon、TC-09 subsPlanConversion）均未传 dealerBranchCode。
- **修正后的 Body 片段**: 删除 `"dealerBranchCode": "YesStore MyStore"` 字段即可

### [TC-01] 报错：paymentTxnDtoList 不能为空 (resultCode 1071)
- **API**: `POST /newConnection`
- **错误特征**: `HTTP 200`, `"resultCode": "1071"`, `"POST-API-CUSTOMERCARE-00422"` `"The paymentTxnDtoList can not be empty when submit"`
- **原因分析**: 去掉 dealerBranchCode 后提交，BSS 要求 newConnection 必须携带支付信息（即使金额为 0）。
- **解决方案**: 增加 `"paymentTxnDtoList": [{"amount": "0", "paymentMethod": "01"}]`（cash 0 元，BSS 接受该格式）。
- **修正后的 Body 片段**: `"paymentTxnDtoList": [{"amount": "0", "paymentMethod": "01"}]`

### [TC-01/TC-02/TC-05] 报错：库存 ICCID 被拒 (resultCode 1012/1011, 00106/00064)
- **API**: `POST /newConnection` / `POST /changeSimCard`
- **错误特征**: `"resultCode": "1012"` (newConnection) / `"1011"` (changeSimCard), `"The status of ICCID is not correct."`
- **原因分析**: DB 中 sim_state='I' 的 44 张库存卡 `is_binding_flag` 全部为 'N'（活跃在用卡全部为 'Y'），且都有历史 sim_nbr 绑定记录（state='X'）。BSS 侧的 ICCID 状态校验不止看 sim_state='I'，还看其他库存属性（疑似 is_binding_flag 或预订状态）。docx 预选的 ICCID 已不可直接使用。GET /queryAvailableSim 在本环境 **404 (res_code 30016) 未部署**，无法从 API 侧取可用 SIM。
- **解决方案**: 先调 `POST /reserveSimCard {requestId, simICCID}` 预留卡片再提交 newConnection；若预留仍被拒，则 newConnection 不传 simICCID（schema 允许：system will assign dummy sim based on simType）。
- **修正后的 Body 片段**: 前置调用 `{"requestId": "...", "simICCID": "8960152000005991070"}` 到 `/reserveSimCard`

### [环境] GET /queryAvailableSim 404 未部署
- **API**: `GET /queryAvailableSim`
- **错误特征**: `HTTP 404`, `{"res_code":"30016","res_message":"Error 404 Request Resource not found[CRM/queryAvailableSim(provider_id=50000265)]"}`
- **原因分析**: 网关有路由但 CRM provider 未部署该资源，本环境不可用。
- **解决方案**: 用 DB 只读 SQL 选可用 SIM（注意上面的 00106 坑），或改用系统自动分配 dummy SIM。
- **修正后的 Body 片段**: N/A

### [TC-10] 报错：resultCode 1011 "The status of new MSISDN is not correct."
- **API**: `POST /changeMsisdn`
- **错误特征**: `HTTP 200`, `"resultCode": "1011"`
- **原因分析**: 新号码仅满足 DB `acc_nbr_state='A'` 不够（A/L/带SIM绑定的A 均被拒）；BSS 要求号码先预约。60/无前导0 的格式变体报"号码不存在"，可排除格式问题。
- **解决方案**: 先 `POST /reserveMsisdn {"requestId","channelId","msisdn"}` 预约，newMsisdn 用 `GET /queryMsisdnList?noOfMsisdn=N&commonPoolFlag=Y` 返回的号码。预约后 /changeMsisdn 即成功（custOrderNo=1220948，订单 C）。
- **修正后的 Body 片段**: 两步调用，changeMsisdn 请求体不含 dealerBranchCode

### [TC-11] eligibleCheck=Y 与 =N 行为差异（关键）
- **API**: `POST /termination`
- **错误特征**: =Y 时 `resultCode=0` 但 `custOrderNo=null`、无订单 —— 并非执行失败，而是纯资格校验
- **原因分析**: `eligibleCheck=Y` 只做资格检查不落单；设计稿用它断言 resultCode=0 会漏掉真实执行
- **解决方案**: 实际销户传 `eligibleCheck="N"`（或缺省），断言 `custOrderNo` 非空。实测 =N 得 custOrderNo=1220955（订单 G，异步销户）
- **修正后的 Body 片段**: `{"msisdn":"01721216780","terminationType":"1","eligibleCheck":"N","orderComments":"..."}`

### [TC-11] 报错：prepaid 号码调用销户返回 9999
- **API**: `POST /termination`
- **错误特征**: `resultCode=9999`，`CC-S-SALES-00007` "An unexpected error might have occurred"
- **原因分析**: /termination 仅适用 postpaid；prepaid 号码（011752025930）走该接口触发系统异常，未产生订单/状态变更
- **解决方案**: prepaid 退出需用其他接口（本套件不覆盖），测试数据必须选 postpaid
- **修正后的 Body 片段**: N/A

### [TC-10/TC-11] 订单状态是异步的（queryOrderHis）
- **API**: `POST /queryOrderHis`
- **错误特征**: 订单创建成功但状态非立即完成
- **原因分析**: BSS 订单后端异步处理：C=Completed、G=Processing（受理中）
- **解决方案**: TC-10 订单 1220948 已到 C；TC-11 订单 1220955 停留 G（销户异步），断言终态需等待后复查
- **修正后的 Body 片段**: N/A

### [TC-06] ✅ 成功案例: Prepaid Reload (MyYesApp channelId=2) recharge RM2.00 (Agent-4)
- **Trigger 条件**: rechargeType="1"; rechargeAmount 必须是 GET /queryReloadList 返回的**元格式字符串**（如 "2.00"）；recharge 无 eligibleCheck 字段
- **Request Body**: `{"requestId": "<ms>", "channelId": "2", "msisdn": "011308738770", "rechargeType": "1", "rechargeAmount": "2.00", "paymentTxnInfo": {"amount": "2.00", "paymentMethod": "CA"}}`
- **Response 关键回文**: `{"resultCode": "0", "balanceDtoList": [{"acctResName": "YES Core Balance", "balanceBefore": "0.00", "balanceAfter": "2.00", "expDateBefore": "24-05-2025 23:59:59", "expDateAfter": "30-10-2026 23:59:59"}]}`
- **Rollback 验证点**: 余额 0→RM2.00，有效期延长到 2026-10-30

### [TC-06] ❌ 报错: resultCode=1032 POST-API-CUSTOMERCARE-00304 "Recharge amount does not match the denomination."
- **Request 片段**: `{"rechargeAmount": "100000"}` （用例文档写"100000 cents"）
- **原因及解决**: rechargeAmount 单位是 **RM 元字符串**（"2.00"/"10.00"），不是分！文档与 recharge_denomination 表的数值都不可直接用。先调 `GET /queryReloadList?channelId=2&msisdn=<MSISDN>` 取 reloadAmountDtoList[].reloadAmount 原样传入即可成功。channelId=2 和 34 均可通。

### [TC-07] ✅ 成功案例: purchaseAddon 付费加装包两段式 + DB 落库证据 (Agent-4)
- **Trigger 条件**: 两段式 — Phase A `eligibleCheck="Y"` 取实时官方报价 `priceInfo.withBalance.totalPriceInclTax`(="1.00")；Phase B `eligibleCheck="N"` + `paymentTxnDtoList:[{"amount":"1.00","paymentMethod":"21"}]`
- **踩坑记录**: ① autoRenewal="N" 的 offer 传 enableAutoRenew:"N" → 1035 not auto-renewal offer（须选 autoRenewal="Y" 的付费包再关续订）；② 付费包必须带 paymentTxnDtoList → 2041；③ 支付金额单位与 recharge 一致是**元字符串**，分格式("106"/"10600") → 1043；④ queryAvailableAddon 展示价 priceInclTax=1.06 ≠ 实际扣 1.00，报价必须以 Phase A 返回为准
- **Phase B 请求**: `{"requestId":"<ms>","channelId":"34","msisdn":"01493766270","offerOrderDtoList":[{"offerCode":"5g adv RM1 1GB","enableAutoRenew":"N"}],"paymentTxnDtoList":[{"amount":"1.00","paymentMethod":"21"}],"eligibleCheck":"N"}` → resultCode=0, custOrderNo=1220961, 订购项 2026102601221607
- **DB 落库证据(回滚验证)**: 订单表在 **CRM schema**（CC schema 的 cust_order 7天内 0 行，别白查）！`CRM.cust_order` nbr=1220961 state='C' accept=2026-10-26 17:01:54；同分钟 `CC.EVENT_PAYMENT` id=133815007 charge=10000(1RM=10000) acct_id=69613321(01493766270)。**订单C + 支付流水 + API custOrderNo 三方闭环**
- **TC-06 DB 侧备注**: recharge(paymentMethod=CA 现金) 不产生 EVENT_PAYMENT；其回滚验证以 recharge 响应 balanceDtoList before/after 为准（0→2.00, exp→2026-10-30），CRM.cust_order 无对应订单也属正常

### [TC-07] 🔑 ID 解码知识 (Agent-4 补充)
- purchaseAddon 响应里的订购项 ID（如 2026102601221607）= **日期前缀(20261026) + 序号(01221607)**，尾段 1221607 就是 `CRM.order_item.order_item_id`；验证时拿尾段去 CRM schema 查
- `CRM.order_item`: order_item_id=1221607, cust_order_id=1220961, acc_nbr=01493766270, **offer_id=1304**（即 offerCode "5g adv RM1 1GB" 的内部 ID）, order_state='C', state_date=17:01:58
- 价格交叉验证：EVENT_PAYMENT.charge=10000 即 RM1.00（**1RM=10000**），与 Phase A 报价一致，证实展示价 1.06 不是扣款价


### [TC-05] post-rollback 复跑确认（回滚后回归轮）
- **API**: POST /changeSimCard (011752025930, old 8960152231063492593 -> new 8960152000005993330)
- **结果**: 复现 resultCode=1011 / POST-API-CUSTOMERCARE-00064 / "The status of ICCID is not correct."，Y-probe 与 N 实提交均拒，DB 复核新卡仍 I、无副作用。
- **根因分析（补充）**: BSS 校验不止看 sim_state：教科书合格卡（I + 无 sim_nbr 绑定史）仍被拒。reserveSimCard 本轮实测 404 未部署（与 queryAvailableSim 同命），API 侧无合法取卡路径 -> 换卡链路整条在本环境不可用。属存量环境缺陷，与升级-回滚无关（回滚前后错误码一致）。
- **表关联发现（复确认）**: acc_nbr.acc_nbr --sim_nbr.acc_nbr_id--> sim_nbr.sim_card_id --sim_card--> iccid/sim_state；旧卡 C + sim_nbr.state=A 判定在用。


### [TC-05] 回滚退化: changeSimCard 从 PASS 变 FAILED (2026-10-26 post-rollback 轮)
- **API**: POST /changeSimCard (MSISDN 011752025930, old=...3492593, new=...5993330)
- **错误特征**: resultCode 1011/00064 "The status of ICCID is not correct."，堆栈固定在 ChangeSimCardServiceImpl.validateReq(:388)；Y/N probe、换卡、带/不带 priceInfo 全部命中
- **根因**: BSS 侧 ICCID 状态机校验收紧——库存全部 44 张卡 is_binding_flag='N'（无一张 'Y'），无卡可过校验（环境数据缺陷）；且回滚前同参数是 PASS，属真实回滚退化
- **退化点①**: POST /reserveSimCard 回滚后 404 (30016)——上轮解锁 1011 的唯一手段失效
- **退化点②**: 不带 newICCID + priceInfo.withoutBalance(0.00) 上轮成功受理，本轮 9999 (CC-S-SALES-00007) 内部异常
- **新校验规则**: priceInfo.withBalance 与 withoutBalance 同时非空 -> 2059 "AjakEarn: WithBalance and WithoutBalance can not be non-empt..."（互斥规则，回滚后新增/恢复）
- **校验顺序**: ICCID 状态校验(1011) 先于 priceInfo 校验(2058/2059)——传 withBalance-only 也被 1011 拦截
- **业务隔离**: 失败均发生在 validateReq，未落单，MSISDN 011752025930 状态未变，TC-03 前置不受影响
- **熔断记录**: 2 次绕过预算用尽（withoutBalance 复现 / withBalance-only），判 FAILED 终止

### [TC-03] ✅ SUCCESS: subsPlanConversion prepaid→postpaid (first success on this env, 2026-10-26)
- **API**: `POST /subsPlanConversion` (msisdn 011752025930, channelId 4)
- **失败路径**: 不带 targetAgreementPlanCode → `1001` Insufficient parameters; 带话机捆绑协议但不带 goodsDetailDtoList → `1039` goodsDetailDtoList quantity mismatch (301/304 协议都是话机捆绑)
- **无强制设备的协议** (Infinite Basic 58 仅有3个): 101442 RAHMAH_Disc / **101487 Infinite Basic** / 101369 12m；Y-probe 价格 50.90 / 61.50 / 40.30 (fee="Plan Advanced Payment", priceId 28073/158335/158364)
- **CONFIRMED-WORKING Body**: `{"requestId":"...","channelId":"4","msisdn":"011752025930","targetSubsPlanCode":"Infinite Basic 58","targetAgreementPlanCode":"101487","paymentTxnDtoList":[{"amount":"61.50","paymentMethod":"01"}],"eligibleCheck":"N"}` (金额=Y-probe totalPriceInclTax, 方法同 TC-09)
- **结果**: custOrderNo=1220982 状态 **C (Completed)**, orderItemNo=2026102601221628, subsEventId=206 "Prepaid(CVBS) to Postpaid(CVBS)", 新挂 offer DPP2-1 + PRD07412 YesRoam SG
- **⚠️ 状态变更**: 011752025930 现在是 **postpaid (Infinite Basic 58)**，后续用它做 prepaid 场景的 Agent 请换号；它也不再适用 /termination 的 prepaid-only 限制说明
- **报告**: `v26_prerollback/TC-03-05_测试报告.md`

### [TC-05] ❌ BLOCKED: changeSimCard 环境数据双重缺陷 (完整矩阵见报告)
- **阻塞点 1**: 显式 newICCID → `1011` (库存 44/44 张 I 态卡均非 virgin；`/reserveSimCard` `/queryAvailableSim` `/eligibleCheck` 均 **404 未部署**，TC-01 的预留解法不可用)
- **阻塞点 2**: 不带 newICCID (系统分配 dummy SIM, 可绕过 1011) → `9999 CC-S-SALES-00007` **"Fail to calculate fee, because the product does not have a default price plan."** (换卡产品未配价格计划)
- **priceInfo 手工报价无法替代产品定价**: withBalance→`2058` AjakEarn discount 位置错; 双节点→`2059`; withoutBalance+discountCharge=0→`2062` 必须>0; 折扣位置对了仍回到 9999 (引擎要产品 priceId)
- **解锁需服务端**: 配 virgin ICCID / 部署 reserveSimCard / 配置换卡产品默认价格计划 —— 均非请求格式问题

### [API 知识] priceInfo 语义 (changeSimCard/subsPlanConversion 通用)
- `withBalance`=从余额扣, `withoutBalance`=走 paymentTxnDtoList 支付; 两节点互斥 (2059)
- priceDetailDtoList 项 **必须带 priceId+priceExclTax**; 折扣项必须 voucherCode+discountCharge>0 (2062)
- Y-probe 的 `priceInfo.withBalance.totalPriceInclTax` = 应支付金额 (与 TC-07/09 经验一致)


### [TC-03] post-rollback 复跑：PASS + 查询回归点（回滚后回归轮）
- **结果**: subsPlanConversion 转换成功，custOrderNo=1220984，CRM.cust_order ORDER_STATE=C(17:42:20)，PROD 72047297 翻转为 Infinite Basic_s / postpaid=Y。三方闭环 ✅
- **回归发现**: GET /querySubsPlanForConversion 带 conversionType=2 时，011752025930 返回 subsPlanDtoList=null（回滚前 15:11 同参数有 56 条）；对照号 011309484370(57条)/011732652080(56条) 用 ct=2 仍正常。绕过：paidFlag/conversionType 均留空该号可返回 57 条 -> 疑似 ct 过滤对该号状态（SIM 1011 卡状态异常？）存在回归，提交链路未受影响。
- **成功 Body 模式（复用 TC-09）**: {"targetSubsPlanCode":"Infinite Basic 0","targetAgreementPlanCode":"101479","paymentTxnDtoList":[{"amount":"0","paymentMethod":"01"}],"eligibleCheck":"N"}，金额必须=Y-probe priceInfo.withBalance.totalPriceInclTax（本例 "0"）。目标对必须取自实时查询，选无强制购机(isMandatoryGoods=Y)的 agreement。
- **状态机规则（复确认）**: prepaid->postpaid 0 元转换也必须带 paymentTxnDtoList（2041 规则对 0 元同样生效，TC-09 已证；本例 0 元+paymentMethod=01 通过）。
- **资源变更警告**: 011752025930 现为 postpaid(Infinite Basic_s)，不可再作 prepaid 类用例源号码；备用 prepaid 号：01493766270 / 01450427620 / 011732652080 / 011174747950 / 01829213450。
- **表关联发现（新增列名）**: CRM.cust_order 主键列名是 CUST_ORDER_NBR（非 nbr），状态列 ORDER_STATE，受理时间 ACCEPT_DATE；prod 表无 eff_date 可用列（查 prod_state 即可）。


### [TC-03] 回滚不完整 + subsPlanConversion 校验链全解 (2026-10-26 post-rollback 轮, BLOCKED)
- **表关联发现**: 011752025930 当前 `subs.subs_id=72047297` → `acct.postpaid='Y'` → `prod.agreement_name='Infinite Basic'` (prod_state=A)——**回滚前的套餐转换结果未被回滚**，共享 MSISDN 已永久 postpaid，docx "TC-05 先行/共享 MSISDN" 设计失效。
- **业务细节**: postpaid 号调 step1 (conversionType=2) 返回 rc=0 但 subsPlanDtoList **空**（无可转目标）；空列表≠接口故障，是号码状态不匹配的信号。替代专属 prepaid 号 011304152670 step1 正常返回 56 个套餐。
- **校验链（按触发顺序）**: ① `targetAgreementPlanCode` @NotNull → 1001 Insufficient parameters（上轮脚本少传该字段，回滚前能过疑似因当时校验版本不同）；② agreementPlanCode 取值路径 = step1 `subsPlanDtoList[*].agreementPlanDtoList[*].agreementPlanCode`（**嵌套在协议包列表内，非顶层**，顶层 agreementPlanCode 恒为 null）；③ 带 goodsDetailDtoList 的协议包（合约机）必须成对提交货物明细 → 1039 数量不匹配；④ 费率非零协议包需 `paymentTxnDtoList` → 2041（同 TC-07 已知模式）。
- **熔断点**: Infinite Basic 58 + RAHMAH_Disc(101442, 纯净无设备) 推进到 2041 后按铁律停止；续跑处方 = 补元字符串支付金额或改选 0 元协议包（见 TC-03 报告 §3）。
- **轮次级警示**: upgrade→rollback 不还原业务数据 ⇒ 一次性资源（MSISDN/套餐状态）跨轮消耗。本轮已验证被消耗: 011752025930 (postpaid化)、44 张库存 SIM 卡（is_binding_flag 全 N，1011 不可换）。

### [TC-03] post-rollback PASS + 回滚退化点①（2026-10-26 17:44 回归轮）

- **结果**: PASS。011752025930 (Yes 4G LTE Prepaid -> Infinite Basic 0)，custOrderNo=**1220986**，orderItemNo=2026102601221632（尾段 1221632 = CRM.order_item.order_item_id，验证时按 TC-07 解码法取尾段查 CRM schema）。

- **⚠️ 回滚退化点（非阻断）**: `GET /querySubsPlanForConversion` 带 `conversionType=2` 回滚后**静默返回 subsPlanDtoList:null**（HTTP 200 / resultCode=0，无任何报错）！回滚前同号同参返回 56~57 条。省略过滤参数（TC-08 风格 paidFlag/conversionType 全留空）即恢复 57 条完整列表。**回归脚本一律不要再传 conversionType**。paidFlag=Y 正常（57 条），仅 conversionType 参数退化。

- **0 元转换免支付**: Y-probe 报价 withBalance.totalPriceInclTax="0"（Infinite Basic 0 为 0 元档）→ N 提交**无需 paymentTxnDtoList** 直接 resultCode=0。与 TC-09 付费转换（ETC 358.85 必须带 01 cash）形成两极对照：金额是否为 0 决定 paymentTxnDtoList 是否必填。

- **目标选取规则**: docx 矩阵路径 Yes 4G LTE Prepaid Plan -> Infinite Basic；实时列表里选 agreementPlanDtoList 无 goodsDetailDtoList（不绑机）的协议最稳——"Infinite Basic 0" 的 101479 (Infinite Basic_s) 即此类，提交零阻力。绑机型协议（InfinitePlus/iPhone 系列需配机）勿选。

- **业务隔离确认**: TC-05 本轮 changeSimCard 全部失败发生在 validateReq（不落单），011752025930 状态未被污染 → TC-03 在同号上直接成功，证明两用例共享 MSISDN 的依赖链在"前置校验失败"场景下依然安全。

- **证据**: `_tools/a2_tc03_postrollback.py` + `_tools/a2_tc03_postrollback_results.txt`（Step1 全量 57 套餐 + Y/N 两步 RAW）；报告 `v26_postrollback/TC-03_report.md`。

### [TC-06] post-rollback PASS（2026-10-26 17:51 回归轮，Agent-2）

- **结果**: PASS。011308738770 充值 RM2.00：余额 **2.00 -> 4.00**（本次响应 balanceBefore=2.00 即前轮 Agent-4 充值的落库结果，证明升级->回滚未丢失充值链路数据）。报告 `v26_postrollback/TC-06_report.md`。
- **有效期规则确认**: expDate 取 `max(当前到期日, today+validityDays)`。本次 Reload 2 (+4d) 后 exp 不变（30-10-2026），因 before 恰好= today+4d，两值重合，逻辑自洽，不是缺陷。
- **queryReloadList 回滚后正常**: 12 档面额（2.00~100.00 元字符串）+ validityDays 映射完整（Reload2=4d ... Reload100=200d），与面额-有效期 20% 比例规则一致。

### [TC-07] post-rollback PASS（2026-10-26 17:53 回归轮，Agent-2）

- **结果**: PASS。01493766270 购买 `5g adv RM20 50GB`，custOrderNo=**1220990**，orderItemNo=2026102601221636（尾段 1221636=CRM.order_item.order_item_id）。报告 `v26_postrollback/TC-07_report.md`。
- **价格规则再验证（关键）**: 列表展示价 priceInclTax=21.20（含 6% SST=1.20，taxCode=SST），**Y-probe 实扣价 withBalance.totalPriceInclTax=20.00（不含税净价）**。paymentTxnDtoList 必须用 20.00，传 21.20 会 1043。TC-07 的 "RM20" 命名即净价，展示价=净价*1.06。
- **前轮订购痕迹保留**: `Bday Blast 999GB Data`（前轮 1220944 购买）本轮不在 16 条可购列表中（列表换成 Bday Blast 999GB **Hotspot**），证明已购关系在升级->回滚后未丢失/未重复释放。
- **offerOrderDtoList 通用模板（回归直用）**: `{"offerCode":"<实时列表取>","enableAutoRenew":"N"}`——本轮所有付费 5g adv/Hotspot/语音包均 autoRenewal=Y，传 enableAutoRenew=N 合法；唯一 autoRenewal=N 的是 0 元 Bday Blast Hotspot（该字段必须省略）。
- **动态选目标策略**: 不要硬编码 offerCode（前轮购买的会消失）。规则：付费(autoRenewal=Y 优先) > 付费 > 0 元。两段式 Y->N 回滚后一次通过，无行为退化。

### [TC-06] ⚠️ queryReloadList 回滚后新增静态坑：缺 requestId 返回空列表（Agent-2 复核轮发现）

- **API**: `GET /queryReloadList`
- **错误特征**: 不传 `requestId` 时 HTTP 200 / res_code=00000（"Operation success"）但 `reloadAmountDtoList=[]` 空列表，**不报任何错**；补上 requestId 后同号同参立即返回 12 档完整面额
- **影响**: 依赖该接口取官方面额的脚本（TC-06 充值第一步）若漏传 requestId 会误判 "无可用面额"，极易被误写成 BLOCKED
- **解决方案**: 回归脚本调用 queryReloadList 时**必须带 requestId**（同时带 channelId+msisdn）。
- **与已知退化点同构**: 与 TC-03 的 querySubsPlanForConversion(conversionType=2) 静态返因 null 同属"参数组合触发静态空结果"，提醒后续 Agent：面对空列表先检查参数完整性，再考虑环境数据问题

### [TC-06] 复核轮二次充值独立复测也 PASS（交叉验证，Agent-2）

- **Request**: `{"requestId":"1793008417369002","channelId":"2","msisdn":"011308738770","rechargeType":"1","rechargeAmount":"2.00","paymentTxnInfo":{"amount":"2.00","paymentMethod":"CA"}}`
- **Response 核心**: resultCode=0，余额 **4.00 -> 6.00**，expDate 保持 30-10-2026 不变（与 ±validityDays 规则自洽）
- **意义**: 与 17:51 轮（2.00→4.00）构成同号双次独立 PASS，充值链路回滚后行为一致性得到交叉验证；余额基线持续累加（2→4→6）也反证升级-回滚未丢失任何一次充值数据

### [TC-01✅已解决] newConnection 完整打通路径（2026-10-26, 订单 1220992）
- **结论**: TC-01 预付费新注册成功，resultCode=0，custOrderNo=1220992，DB 五处落库全部验证通过
  （subs 1599367236 / acc_nbr 0008324003848=C / sim 2000000000005000480=C / 新BA 303047391=A / 套餐实例 100044=A）
- **关键点1 — accountNumber / newBillingAcctInfo 必须放 item 级**: 放在 newConnectionDtoList 数组项内部（顶层 billingAcctInfo 无效，
  1001 "accountNumber and newBillingAcctInfo can not be null at the same time" 是 item 级校验）。OpenAPI newConnection schema 漏写了这两个字段，
  但 genRebateSql 的 schema 和官方 example（line 10979）证实了 item 级结构。
- **关键点2 — agreementPlanCode**: 文档的 100080（TC-01）/101487（TC-02）在 CC.AGREEMENT 已是 D 态 → 必报 1079 (00447 sales conditions)。
  改用 **100044 (YES FT5G Prepaid Plan)**：agreement 21822 虽 D，但 offer 13025 为 A 态即可用。
  筛选规则：JOIN OFFER o ON o.offer_id=a.offer_id WHERE o.state='A'；offer=X 会报 1015。
- **关键点3 — MSISDN/ICCID 直接不传**: 系统自动分配 dummy（0008324003848 / 2000000000005000480），绕开 1012/1011 库存校验死局。
- **关键点4 — billingAddressInfo.state 必须精确匹配字典**: CC.POST_STATE.STATE_NAME，如 "WILAYAH PERSEKUTUAN KUALA LUMPUR"，
  否则 1020 "State does not exist"。"Federal Territory"/"Kuala Lumpur" 都不行。
- **关键点5 — paymentTxnDtoList.amount 必须等于套餐费用**: 1065 报错会给出 qryFeeTotal（100044=49.00），amount 不匹配即拒。
- **关键点6 — 预付费账户一户一订阅**: 复用已有 accountNumber 报 9999 "The prepaid account does not support multiple subscribers"，
  必须用 item 级 newBillingAcctInfo 让系统新建账务账户。
- **修正后的 Body 片段（完整可复用）**:
```json
{
  "requestId": "<ts>", "channelId": "4", "custCode": "104302958", "eligibleCheck": "N",
  "billingAcctInfo": {},
  "newConnectionDtoList": [{
    "simType": "PHYSICAL",
    "agreementPlanCode": "100044",
    "activateImmediately": "Y", "preferredLanguage": "EN",
    "newBillingAcctInfo": {
      "accountName": "TC01 Prepaid BA",
      "billingAddressInfo": {
        "address1": "Level 10, Menara Yes, Jalan Bangsar Utama 1", "city": "Kuala Lumpur",
        "postCode": "59000", "state": "WILAYAH PERSEKUTUAN KUALA LUMPUR",
        "country": "Malaysia", "email": "sanity.test01@ytlc.example", "emailVerificationFlag": "Y"
      }
    }
  }],
  "paymentTxnDtoList": [{"amount": "49.00", "paymentMethod": "01"}]
}
```
- **环境事实**: CC 库 AGREEMENT 无 A 态（D=3552/E=34）；CC2 有 2186 个 A 态但 BSS 不连它。CC.OFFER 有 5241 个 A 态——按 offer.state='A' 选套餐。
- **执行脚本**: `_tools/tc0102_run5.py`（已验证）；验证脚本 `_tools/tc0102_verify_tc01b.py`

### [TC-01✅已解决] newConnection 完整打通路径（2026-10-26, 订单 1220992）
- **结论**: TC-01 预付费新注册成功，resultCode=0，custOrderNo=1220992，DB 五处落库全部验证通过
  （subs 1599367236 / acc_nbr 0008324003848=C / sim 2000000000005000480=C / 新BA 303047391=A / 套餐实例 100044=A）
- **关键点1 — accountNumber / newBillingAcctInfo 必须放 item 级**: 放在 newConnectionDtoList 数组项内部（顶层 billingAcctInfo 无效，
  1001 "accountNumber and newBillingAcctInfo can not be null at the same time" 是 item 级校验）。OpenAPI newConnection schema 漏写了这两个字段，
  但 genRebateSql 的 schema 和官方 example（line 10979）证实了 item 级结构。
- **关键点2 — agreementPlanCode**: 文档的 100080（TC-01）/101487（TC-02）在 CC.AGREEMENT 已是 D 态 → 必报 1079 (00447 sales conditions)。
  改用 **100044 (YES FT5G Prepaid Plan)**：agreement 21822 虽 D，但 offer 13025 为 A 态即可用。
  筛选规则：JOIN OFFER o ON o.offer_id=a.offer_id WHERE o.state='A'；offer=X 会报 1015。
- **关键点3 — MSISDN/ICCID 直接不传**: 系统自动分配 dummy（0008324003848 / 2000000000005000480），绕开 1012/1011 库存校验死局。
- **关键点4 — billingAddressInfo.state 必须精确匹配字典**: CC.POST_STATE.STATE_NAME，如 "WILAYAH PERSEKUTUAN KUALA LUMPUR"，
  否则 1020 "State does not exist"。"Federal Territory"/"Kuala Lumpur" 都不行。
- **关键点5 — paymentTxnDtoList.amount 必须等于套餐费用**: 1065 报错会给出 qryFeeTotal（100044=49.00），amount 不匹配即拒。
- **关键点6 — 预付费账户一户一订阅**: 复用已有 accountNumber 报 9999 "The prepaid account does not support multiple subscribers"，
  必须用 item 级 newBillingAcctInfo 让系统新建账务账户。
- **修正后的 Body 片段（完整可复用）**:
```json
{
  "requestId": "<ts>", "channelId": "4", "custCode": "104302958", "eligibleCheck": "N",
  "billingAcctInfo": {},
  "newConnectionDtoList": [{
    "simType": "PHYSICAL",
    "agreementPlanCode": "100044",
    "activateImmediately": "Y", "preferredLanguage": "EN",
    "newBillingAcctInfo": {
      "accountName": "TC01 Prepaid BA",
      "billingAddressInfo": {
        "address1": "Level 10, Menara Yes, Jalan Bangsar Utama 1", "city": "Kuala Lumpur",
        "postCode": "59000", "state": "WILAYAH PERSEKUTUAN KUALA LUMPUR",
        "country": "Malaysia", "email": "sanity.test01@ytlc.example", "emailVerificationFlag": "Y"
      }
    }
  }],
  "paymentTxnDtoList": [{"amount": "49.00", "paymentMethod": "01"}]
}
```
- **环境事实**: CC 库 AGREEMENT 无 A 态（D=3552/E=34）；CC2 有 2186 个 A 态但 BSS 不连它。CC.OFFER 有 5241 个 A 态——按 offer.state='A' 选套餐。
- **执行脚本**: `_tools/tc0102_run5.py`（已验证）；验证脚本 `_tools/tc0102_verify_tc01b.py`


### [TC-01 报告落盘] v26_postrollback/TC-01_report.md 已生成（2026-10-26 post-rollback 轮）
- PASS 证据：custOrderNo=1220992 + DB 五处落库闭环（subs 1599367236 / acc_nbr 0008324003848 / sim ...5000480 / BA 303047391 / plan 100044）
- 报告含"修正后 body vs docx 原始 body"六项差异对照表（token/dealerBranchCode/100044/dummy SIM/item级newBillingAcctInfo/49.00/state字典）
- 注意：18:07 a5_tc01_run.py 用过期 docx body 复跑（1012/1079）为无效尝试，勿据此改判 PASS 结论

### [TC-01/TC-02] Post-rollback 复跑结论 (2026-10-26 Agent-5)
- **结果**: 双双 ❌ FAILED，错误签名与 prerollback **完全一致（无退化）**：ICCID 1012/POST-API-CUSTOMERCARE-00106。
- **环境缺陷确认仍在**: DB 复核 sim_card 44 张 I 态卡 is_binding_flag='N' 且全部带 sim_nbr 绑定历史（virgin 卡池 0 行，SQL: `sim_state='I' AND NOT EXISTS (SELECT 1 FROM sim_nbr sn WHERE sn.sim_card_id=sc.sim_card_id)` 返回空）。reserveSimCard/queryAvailableSim 404 未部署（本轮未复测，沿用已证结论）。
- **🔑 dummy-SIM 路径分叉（新发现，Y-probe 免费验证）**: newConnection 省略 simICCID 时不走 ICCID 校验，但 prepaid(100080) 与 postpaid(101487) 命中**不同校验器**：
  - prepaid → `resultCode=1079` POST-API-CUSTOMERCARE-00447 "The contact channel YESSHOP fails to meet the sales conditions." @ `checkSalesConditions(:3111)` —— YESSHOP(channelId=4) 无 dummy SIM 销售资格。
  - postpaid → `resultCode=1001` POST-API-CUSTOMERCARE-00101 "accountNumber and newBillingAcctInfo can not be null at the same time." @ `validateReq(:2556)`。
- **❗ 1001/00101 根因（TC-02 专属）**: 该报错与 newBillingAcctInfo 的**放置位置无关**——嵌套在 billingAcctInfo 内（docx/OpenAPI 契约位置）与提升到顶层（OpenAPI:16899 邻近接口示例位置）都报 1001，Y/N probe 皆然 → 服务端对两种位置均不识别，疑似该部署版本 dummy-SIM + 新建账单账户路径直接缺陷。含完整 address1/city/postCode/state/country（schema required 五件套）也已过 JSON 绑定层，报错在校验器内部而非入参校验。
- **billingAddressInfo 契约确认（替代 docx PENDING 项）**: required 子字段 = `address1, city, postCode, state, country`；完整合法 body 见 `v26_postrollback/TC-02_report.md`。HTTP 层全 200（docx 预警的 HTTP 400 未发生）。
- **MSISDN 池健康**: 0184310387/0184310386 仍 A 态无 subs，可复用；备用空闲号 0184310491/0184310274/0184310055。
- **解锁条件（服务端三选一 + TC-02 附加）**: virgin ICCID 入库 / reserveSimCard 部署 / YESSHOP 渠道开通 dummy SIM 销售条件；TC-02 另需修复 validateReq:2556 对 newBillingAcctInfo 的识别。

### [TC-02✅已解决] Postpaid newConnection 打通路径（2026-10-26, 订单 1220995）
- **结论**: TC-02 后付费新注册成功，resultCode=0，custOrderNo=1220995，DB 八点闭环
  （cust_order C / order_item 1221641=OFFER 1312 / subs 1599367266 / dummy 0008324009060=C、2000000000005000483=C /
  postpaid BA 303047394=A / 套餐实例 142037263(102664)=A / EVENT_PAYMENT 133815014 charge=371000）
- **套餐选择**: 文档 101487 (Infinite Basic) 已 D 态。用 **102664 (Yes Biz Power 35)**（AGREEMENT type=3 后付费 + JOIN OFFER state='A'，
  offer_id=1312）。筛选 SQL 同 TC-01 关键点2。
- **⚠️ 金额坑（与 TC-07 报价坑同族）**: 后付费 paymentTxnDtoList.amount 不是套餐面值！1065 报错会直接给出含税总价：
  `amount is 35.00, qryFeeTotal is 37.10`（35.00 + 6% tax）。**先按面值发一发，用 1065 返回的 qryFeeTotal 重发即成**——
  该错误发生在订单分发最末端，前面校验全过，不会浪费尝试。
- **postpaid 无一户一订阅限制**: 同一客户 (104302958) 预付费(TC-01)与后付费(TC-02)注册共存，各自新建 BA。
  复用 accountNumber 的 9999 限制只针对 prepaid。
- **失败尝试副作用**: 1065 被拒的请求也会**遗留 BA**（303047393 "TC02 Postpaid BA"，A 态孤儿账户）——DB 复核时按
  subs.acct_id 关联判定真实成功，勿把孤儿 BA 当证据。
- **Body**: 与 TC-01 完全同构（item 级 newBillingAcctInfo / 不传 msisdn+simICCID+dealerBranchCode / eligibleCheck=N / channelId=4），
  仅 plan=102664、amount=37.10、accountName 不同。执行脚本 `_tools/tc0102_run_tc02.py`，报告 `v26_postrollback/TC-02_report.md`。


### [TC-02 ✅ PASS] Postpaid New Registration post-rollback 一次通过（2026-10-26, 订单 1220996）
- **结论**: resultCode=0, custOrderNo=**1220996**, orderItemNo=2026102601221642（尾段 1221642=CRM.order_item.order_item_id）
- **Body**: 完全复用 TC-01 骨架（item级 newBillingAcctInfo/无 dealerBranchCode/不传 msisdn+simICCID/env token/amount=套餐费），仅换 agreementPlanCode=**101442**（Infinite Basic RAHMAH_Disc, amount=50.90）
- **套餐选型规则（新增）**: postpaid 首选**近期刚成功过的套餐码**而非 docx 指定码——101442 是 TC-03 post-rollback 刚转换成功的无货物明细纯净包，报价已知 50.90，一次命中。预检 SQL: JOIN OFFER 确认 offer.state='A'（101442/101487/101369/100044/102664/102687 全部 A 态可用）
- **DB 验证**: CRM.cust_order 主键就是 API custOrderNo（列名 **CUST_ORDER_NBR** 不是 nbr/order_nbr！）；order_item 1221642 state='P'（异步处理中），acc_nbr=0008324004751 与回包一致。受理 18:16:16 → STATE_DATE 18:17:37，异步链路活跃
- **dummy 分配**: postpaid 新注册系统同样自动分配 dummy（0008324004751 / 2000000000005000484），绕开库存校验死局的方案对 pre/postpaid 通用
- **执行脚本**: `_tools/a5_tc02_run.py`（可复用, argv: plan amount）；报告 `v26_postrollback/TC-02_report.md`


### [TC-01/TC-02 运维事件] 报告文件消失现象 + 并行 Agent 撞车（2026-10-26 18:1x-18:2x）
- **消失现象**: Agent-5 用 write_file 工具写入 `v26_postrollback/TC-01_report.md` 显示成功，数分钟后目录为 0 文件（Agent-2 更早声称写入的 TC-03/TC-05 报告同样不在盘上）。**python open().write() 写入的文件（_tools/ 与 18:21 重写的报告）均存活**。处方：报告落盘一律用 python 脚本写，写完立刻 `dir` 验证。
- **并行撞车**: 本轮有两个 Agent 同时执行 TC-02，各自独立 PASS：Agent-5 用 **101442/50.90 → 订单 1220996**（报告在盘，副本 `TC-02_report_a5.md`）；另一 Agent 用 **102664/37.10 → 订单见其大脑记录**（1065 返回 qryFeeTotal 重发方案）。两个订单均为真实成功受理，DB 可交叉验证。文件名冲突时按惯例后写方用 `_2` 后缀。
- **复跑副作用警示**: 并行 Agent 记录 1065 被拒请求也会遗留孤儿 BA（如 303047393），DB 复核必须以 subs/cust_order 关联判定，勿把孤儿 BA 当成功证据。


### [TC-05] ✅ PASS 突破：dummy SIM + 顶层 paymentTxnDtoList 两步法（2026-10-26 回归轮, 上轮 BLOCKED 已解锁）
- **CONFIRMED-WORKING 两步法**: ① Y-probe（须带 priceInfo.withoutBalance 存根才返回报价）→ resultCode=0, isEligible=Y, 官方价 totalPriceInclTax=**10.00**（"Change SIM Card Price", offerCode=DPP2-1, priceId=13942, feeType=ONCE, with/without 两节点同价）；② N 提交：同样省略 newICCID + withoutBalance 存根 + **顶层** `"paymentTxnDtoList":[{"amount":"10.00","paymentMethod":"01"}]` → resultCode=0, **custOrderNo=1220999**, orderItem 2026102601221645, isDummySim=Y, simICCID=2000000000005000487
- **🔑 根因纠正（推翻上轮判定）**: 1011 "The status of ICCID is not correct." @validateReq(:388) **只校验显式 newICCID**；省略 newICCID 走 dummy SIM 分配（本单分配 2000000000005000487）完全绕过 ICCID 状态机。上轮 dummy 路径的 9999 "no default price plan" 本轮未复现——本轮系统可计价（DPP2-1 10.00），上轮真正拦截点是 2041 缺支付信息，非链路不可用
- **priceInfo 语义修正**: 2059 仅禁止 withBalance+withoutBalance **并传**；`withoutBalance` 节点与顶层 `paymentTxnDtoList` **合法共存**（withoutBalance 语义="支付走 paymentTxnDtoList"，即 TC-09 同构处方跨接口复用）
- **回滚行为漂移（新增证据）**: dummy 换卡计价 上轮9999→本轮10.00，价格配置跨轮不一致；显式 newICCID 的 1011 与 reserveSimCard 404 维持未修复（存量缺陷）
- **状态机确认**: queryOrderHis 1220999 → custOrderStatus=**C**（同步完成），subsEventId=66 "Change SIM Card"，resOrder operationType=M，paymentTxnInfo 10.00/01 真实扣费
- **跨用例提醒**: 011752025930 现绑 dummy SIM 2000000000005000487（原 8960152231063492593 释放）；TC-03 subsPlanConversion 不含 ICCID 不受影响
- **证据**: `_tools/a5_tc05_final.py`（成功脚本）、`_tools/a5_tc05_verify.py`、报告 `v26_postrollback/TC-05_report.md`


---

## [勘误] post-rollback 报告目录归位（2026-10-26 19:38:58）

[勘误] 部分 Agent 误将 post-rollback 轮的报告写入了 `v26_prerollback/`，现已人工核准并移动至 `v26_postrollback/`，请后续 Agent 查阅时以此为准。

本次核准移动的文件清单（共 10 个）:
- `TC-01_2report.md`
- `TC-01_report.md`
- `TC-02_2report.md`
- `TC-02_report.md`
- `TC-02_report_a5.md`
- `TC-03_report.md`
- `TC-05_2report.md`
- `TC-05_report.md`
- `TC-06_report.md`
- `TC-07_report.md`

> 注: `v26_prerollback/` 中保留的 4 个文件（TC-03-05 / TC-04 / TC-07-08-09 / TC-10-11）为真实 pre-rollback 轮报告，未移动。

---

## [基建] kit/ 阶段 3 辅助模块上线

[记录时间 2026-10-26 20:07:56]

## [基建] kit/ 阶段 3 辅助模块上线 (errwin/brain/precheck/schema/io)

- **kit.errwin.extract_err(response_text)**: 报错只取前 50 字符(超长加 "...")，dict 入参优先取 result.errorMsg；铁律"绝不全量返回"已固化为代码。
- **kit.brain.append_brain(title, body) / update_progress(tc_id, status, notes)**: 追加写入 shared_brain.md / task_progress.md，绝不覆盖；并发用旁路锁文件 `<target>.lock`(Windows msvcrt / POSIX fcntl)——直接锁数据文件在 Windows 上会让其他句柄追加报 PermissionError，勿改回。
- **kit.precheck.check_msisdn / check_iccid / find_virgin_iccids / msisdn_is_free**: 只读预检查。实测要点: `acct.postpaid` 取值是 **Y/N**（不是 0/1）；acct 归属走 `subs(acc_nbr/acct_id)` 标量子查询（prod 表无 acct_id，subs 表无 prod_id，勿按猜的路径 join）。`sim_card.is_binding_flag` 确认存在；virgin 判据 sim_state='I' 且无 sim_nbr active 绑定。
- **kit.schema.load_openapi / get_required_fields(path, method)**: 缓存加载 Default module.openapi.json(177 paths)；body 必填+嵌套必填(含 array items，如 paymentTxnDtoList[]->amount/paymentMethod)。注意: changeSimCard 文档里实际有 6 个 required（requestId/msisdn/simType/activateImmediately/channelId/oldICCID），与既往"全可选"的口头印象不符，以 schema 为准。
- **kit.io.view_lines(filepath, start, end) / dump_to_file(content, out_path)**: 收编 _tools/_sed.py 与 _dump_reports*.py；编码自适应 utf-8-sig/utf-16/gbk。
- 自测: `python -m kit.test_kit2` -> 40 项全 PASS（含 brain 写入后字节级还原清理、brain×db 联合验证）。

---

## [STAGE-4] runbooks 提取与 kit 重构（测试执行库）

[记录时间 2026-10-26 20:43:49]

### [STAGE-4] runbooks 提取与 kit 重构完成 (测试执行库)
- **产物**: `_tools/runbooks/` 9 个终极通关版本 + README.md（含 lineage 表）
- **提取来源修正（与任务提示不同处, 以报告为准）**:
  - TC-01: 用 `_tools/tc0102_run5.py`（1220992 通关版）, **非** a5_tc01_run.py
    —— 后者是报告记录在案的失败复跑(1012/1079, docx 过期 body)
  - TC-02: 用 `_tools/a5_tc02_run.py`（1220996 一次过）, **非** a5_tc02_run2.py
    （后者是顶层 newBillingAcctInfo 探针版）
  - TC-04: tc04_run.py 场景 A + TC-04报告的致命修正（**省略 dealerBranchCode**）
  - TC-07: 用 `_tools/a2_tc07_postrollback.py`（1220990 通关版, 动态选包）, 非 a4_tc07_twophase
- **重构**: 删除内联 requests/oracle_conn 连接样板, 统一 kit.api.send_request /
  kit.db.query / kit.errwin.extract_err / kit.brain; UTF-8 stdout 守卫改为幂等版
  （多 runbook 同进程互导时不得重复包装 sys.stdout, 否则 GC 关闭底层 buffer -> I/O crash）
- **冒烟**: 9/9 import OK（含 kit 依赖/无残留 requests/oracle_conn 断言）;
  TC0809 实跑: kit 传输健康, 但 querySubsPlanForConversion + querySubsInfo 服务端
  9999 S-DAT-00020 "Query error"（所有号码/所有形态, 含空 paidFlag/conversionType 键）,
  对照组 queryReloadList/queryAvailableAddon/queryMsisdnList 均 rc=0
  -> 后端数据层故障, 非重构回归。环境恢复后重跑 TC0809_conversion_etc.py 即可。

---

## [STAGE-4] runbooks 提取与 kit 重构（测试执行库）

[记录时间 2026-10-26 21:47:25]

### [STAGE-4] runbooks 提取与 kit 重构完成 (测试执行库)
- **产物**: `_tools/runbooks/` 9 个终极通关版本 + README.md（含 lineage 表）
- **提取来源修正（与任务提示不同处, 以报告为准）**:
  - TC-01: 用 `_tools/tc0102_run5.py`（1220992 通关版）, **非** a5_tc01_run.py
    —— 后者是报告记录在案的失败复跑(1012/1079, docx 过期 body)
  - TC-02: 用 `_tools/a5_tc02_run.py`（1220996 一次过）, **非** a5_tc02_run2.py
    （后者是顶层 newBillingAcctInfo 探针版）
  - TC-04: tc04_run.py 场景 A + TC-04报告的致命修正（**省略 dealerBranchCode**）
  - TC-07: 用 `_tools/a2_tc07_postrollback.py`（1220990 通关版, 动态选包）, 非 a4_tc07_twophase
- **重构**: 删除内联 requests/oracle_conn 连接样板, 统一 kit.api.send_request /
  kit.db.query / kit.errwin.extract_err / kit.brain; UTF-8 stdout 守卫改为幂等版
  （多 runbook 同进程互导时不得重复包装 sys.stdout, 否则 GC 关闭底层 buffer -> I/O crash）
- **冒烟**: 9/9 import OK（含 kit 依赖/无残留 requests/oracle_conn 断言）;
  TC0809 实跑: kit 传输健康, 但 querySubsPlanForConversion + querySubsInfo 服务端
  9999 S-DAT-00020 "Query error"（所有号码/所有形态, 含空 paidFlag/conversionType 键）,
  对照组 queryReloadList/queryAvailableAddon/queryMsisdnList 均 rc=0
  -> 后端数据层故障, 非重构回归。环境恢复后重跑 TC0809_conversion_etc.py 即可。

---

## [TC-03] 复跑 BLOCKED: S-DAT-00020 服务端故障复发（本轮 Agent-2）

[记录时间 2026-10-26 21:52:01]

- **API**: GET /querySubsPlanForConversion (runbooks/TC03_conversion.py Step1)
- **结果**: BLOCKED。Step1 返回 resultCode=9999 / errorCode=S-DAT-00020 "Query error"（ZSmart SQL 层）。
- **探针证据** (_tools/_tmp_probe_step1.py): 对照组 queryOrderHis rc=0（传输/token 健康）；
  5 个备用 prepaid 号 01493766270 / 011732652080 / 01829213450 / 01450427620 / 011174747950
  全部 rc=9999（请求均省略 conversionType，规避已知静默返空回归点）→ 服务端数据层故障复发，
  与 TC-03 曾 PASS(1220986)/TC-08 曾全 OK 时期对比，该故障有"发作-自愈-再发作"波动性。
- **处置**: 按守则止损，未改 runbook（故障在服务端查询层，请求形态无关）。
- **恢复动作**: S-DAT-00020 消退后直接 `python _tools/runbooks/TC03_conversion.py <备用prepaid号>`
  （011752025930 已永久 postpaid 不可用）。报告: v26_postrollback/TC-03_report.md

---

## [TC-05] 复跑 BLOCKED: 9999 S-DAT-00020 叠加存量退化（本轮 Agent-2）

[记录时间 2026-10-26 21:52:01]

- **API**: POST /changeSimCard (runbooks/TC05_changesim.py Try C 版)
- **结果**: BLOCKED。Y-probe 与 N 提交均返回 9999 / S-DAT-00020 "Query error"——
  换卡链路这次在服务端 SQL 层提前爆发，连上轮的 1011 卡状态校验都未到达。
- **叠加分析**: 存量硬伤不变（1011 无 virgin 卡 + reserveSimCard/queryAvailableSim 404 未部署 +
  dummy SIM 路径依赖换卡产品默认价格计划），本轮再叠加 S-DAT-00020 服务端故障，双重死锁。
- **处置**: 按排错指南"死胡同预警"立即熔断，Y/N 变体均未再试（上轮已穷尽）；未改 runbook。
- **恢复动作**: S-DAT-00020 消退 且 服务端满足 virgin ICCID/部署 reserveSimCard/配价格计划任一后，
  `python _tools/runbooks/TC05_changesim.py <msisdn> <oldICCID>`。报告: v26_postrollback/TC-05_report.md

---

## [TC-08/TC-09] ❌ 服务端订阅数据层故障: 9999/S-DAT-00020 爆炸半径与排除证据 (Agent-5 post-rollback)

[记录时间 2026-10-26 21:55:20]

- **错误特征**: querySubsPlanForConversion（全部 conversionType=1..5 / paidFlag=Y/N / 空 / 无过滤 / ch=2/34/4）、querySubsInfo、queryEstimateETC（含历史验证目标 102631/101475 直打）全部 `resultCode=9999, S-DAT-00020 [Query error]`，HTTP 200 秒回。
- **健康对照（同一时间窗）**: queryReloadList rc=0（12 档）、queryOrderHis rc=0、DB acc_nbr 两测试号均在（state='C'，19806235/011309484370、67427209/011748498010）——传输/鉴权/订单/DB 全正常，**故障锁定在订阅数据访问层**，与请求形态无关。
- **时间线**: Agent-2 17:45 时该接口可返回（仅 conversionType 过滤退化）→ STAGE-4 冒烟 20:43 记录 TC0809 遇后端 → Agent-5 复跑仍全 9999。故障在回归轮窗口内出现且为整体性新形态，**不能归因为回滚退化**（回滚前 TC-08 PASS）。
- **处置**: 按 Y-Probe 两步法定性为环境事故，BLOCKED 落盘（v26_postrollback/TC-08_report.md、TC-09_report.md）。subsPlanConversion 写请求**不要在故障期间提交**（金额必须来自实时 Y-probe，硬编码有错误扣费风险）。
- **恢复后动作**: 直接重放 `python _tools/runbooks/TC0809_conversion_etc.py`（只读幂等）。TC-09 目标选择铁律不变：只选 agreementPlanDtoList 中**无 goodsDetailDtoList 绑定**的协议包（queryEstimateETC 只接受该形态，stale/hardcode code 会报 1019/no bound goods）。

---

## [TC-07/TC-10] ❌ BLOCKED: S-DAT-00020 故障面扩大 (Agent-4, 2026-10-26 21:4x-21:5x 回归轮)

[记录时间 2026-10-26 21:59:51]

- **结论**: 本轮 TC-07 purchaseAddon 与 TC-10 changeMsisdn 复跑均 BLOCKED 于
  `resultCode=9999 / errorCode=S-DAT-00020 "Query error"`，报告见
  `v26_postrollback/TC-07_report.md` / `TC-10_report.md`。
- **故障面扩大（关键新知）**: STAGE-4 冒烟时 S-DAT-00020 仅命中
  `querySubsPlanForConversion` + `querySubsInfo`；本轮波及
  `purchaseAddon`（Y-probe 与 N 提交均挂，含历史成功包 5g adv RM1 1GB）与
  `changeMsisdn`（reserveMsisdn rc=0 后提交挂）。受影响特征：**含订户/订购数据 JOIN 的 SQL 路径**；
  健康对照组：queryAvailableAddon(16 包 rc=0) / queryMsisdnList / reserveMsisdn / queryOrderHis(Agent-2 验证)。
- **堆栈特征**: `com.ztesoft.zsmart.core.jdbc.sql.SqlInstance.executeQuery` -> ZSmart SQL 执行层，
  请求未进业务校验；**改请求形态无用**（runbook 均为上轮 PASS 原版：TC-07=1220990 版、TC-10=1220948 版）。
- **TC-10 环境副作用**: 新号 011170200620 已 reserveMsisdn 预约未消费——重跑成功会自动绑定；
  弃用需 `POST /unreserveMsisdn` 回收。
- **TC-10 选号新知**: 上轮成功源号 011614820300 已不在 DB（T 态消费完）；本轮预检选用
  011308738770（prepaid, Yes 4G LTE Prepaid, prod A, 无合约约束）。01148000977 有活跃合约
  （Infinite Basic, 2026-05-28 到期）勿选；01493766270 留给 TC-07 场景。预检 SQL 存档：
  `_tools/archive/r_probes/probe_tc10_src.py`（kit.db 只读）。
- **号码池补充**: A 态 FREE 样例 0184310387 / 0184310386 / 0184310491 / 0184310274。
- **恢复动作**: 服务端 S-DAT-00020 消失后直接重跑两条 runbook，无需改脚本：
  `python _tools/runbooks/TC07_addon.py 01493766270`
  `python _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`
- **运维事件**: 21:4x 发现 v26_postrollback/ 历史 10 份报告被移至 v26_prerollback/（postrollback
  只剩 TC-03/TC-05 两份 21:48-21:50 新报告，系并行整理流程）。本轮两份报告用 python 落盘后复验存在。

---

## [TC-11] S-DAT-00020 爆炸半径补全：termination 同样命中 (Agent-6, post-rollback 回归轮)

[记录时间 2026-10-26 22:08:23]

- **API**: POST /termination (01721216780, eligibleCheck=Y 探测 与 =N 实提交均试)
- **错误特征**: resultCode=9999 / errorCode=[S-DAT-00020] "Query error"，与 21:5x 波次 TC-03/05/07/08/09/10 完全同签名
- **爆炸半径最终版**: querySubsInfo / querySubsPlanForConversion / purchaseAddon / changeMsisdn / **termination** 全挂；对照组 queryOrderHis / queryMsisdnList / reserveMsisdn 持续健康（22:04 复测仍如此）。判据：凡需订户/订购数据 JOIN 查询的路径均命中
- **🔑 重要数据勘误**: 回滚前轮的销户订单 1220955 **并未落地** —— 22:04 DB + queryOrderHis 双重确认 01721216780 仍是活跃 postpaid（Infinite Standard 12m，合约 2025-07-26 已过期，prod_state=A / acc_nbr_state=C）。TC-11 复跑无需换号
- **止损与恢复**: 处方无问题（runbook 内置 eligibleCheck=N/terminationType=1/channelId=4/无 dealerBranchCode），故障期间修改请求无意义。恢复后直接：`python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 01721216780`，返回非空 custOrderNo 即 PASS
- **工具沉淀**: `_tools/probe_tc11_target.py`（目标号只读预检+备选池）、`_tools/probe_tc11_recovery.py`（故障金丝雀探测）；报告 `v26_postrollback/TC-11_report.md`


---

## [TC-04] ✅ 复跑 PASS paymentId=1182257765 + ❌ S-DAT-00021 避坑：bill 污染行撑爆 auto 金额 (Agent-3)

[记录时间 2026-10-26 22:10:24]


- **结果**: TC-04 复跑 PASS。Run 1 (amount=auto) FAIL 9999/S-DAT-00021 Update error；
  Run 2 重发即 SUCCESS paymentId=1182257765，payment 表落库 + bill.recv_charge 落账双闭环。
- **根因（新知, S-DAT-00021 ≠ 服务端全面故障）**: acct 301321070 的 bill 表存在污染行
  bill_id=1175451352, recv_charge=-61012200000000（天文数字负值），runbook auto 模式
  SUM(due-recv_charge) 被撑爆成 61012200610000，服务端对该量级写账直接 Update error。
- **处方**: 遇 S-DAT-00021 先别定性环境故障，用 kit.db 逐行查 bill：
  `SELECT b.bill_id,b.due,b.recv_charge FROM bill b JOIN acct a ON a.acct_id=b.acct_id
  WHERE a.acct_nbr=:1 ORDER BY b.bill_id`，取健康行 outstanding 作 paymentAmount 重发。
- **环境遗留**: 污染行仍在（本轮付款后 recv_charge 增至 -61012300000000，且落账挂在
  污染行而非健康行，服务端账务分配行为）。该账号后续轮次勿再用 amount=auto。
- **DB schema 备忘**: bill 无 state 列(ORA-00904)；有 payment 表（含 msisdn/时间戳）；
  payment_his/recv_payment/payment_log 不存在(ORA-00942)。
- **探针存档**: _tools/tc04_retry_probe.py（查行+重发一体）、tc04_verify_db.py、tc04_verify_payment.py。
- **报告**: v26_postrollback/TC-04_report.md


---

## [TC-06] ✅ 复跑 PASS：011308738770 余额 8.00→10.00 (+RM2.00) (Agent-3)

[记录时间 2026-10-26 22:10:24]


- **结果**: TC06_recharge.py 原版一次通过。Step1 queryReloadList rc=0 共 12 档面额；
  Step2 recharge rc=0，balanceBefore=8.00 / balanceAfter=10.00 / rechargeAmount=2.00，
  expDate 前后一致（30-10-2026，充值不重置有效期）。
- **结论**: 支付/充值域（billPayment/recharge/queryReloadList）本轮健康，未受
  S-DAT-00020/00021 订阅数据层故障波及。
- **副作用交接**: 011308738770 现余额 10.00（每轮 +2.00 累加），下一轮断言基线注意。
- **报告**: v26_postrollback/TC-06_report.md


---

## [TC-01] 报错: resultCode=2064 / CC-S-SALES-02357 单客户订阅数超限（2026-10-26 post-rollback 轮）

[记录时间 2026-10-26 22:14:24]

- **API**: POST /newConnection
- **错误特征**: HTTP 200, resultCode=2064, errorCode=[CC-S-SALES-02357]
- **原因分析**: 固定测试客户 custCode=104302958 名下已累计 8 个订阅（含此前 Agents 的 dummy 开户），触发 BSS 单客户订阅数配额校验。属测试数据耗尽，非请求形态回归。
- **解决方案**: 换干净客户。用 `_tools/diag_2064_quota.py` 查 A-state 0 订阅客户池，实测 custCode=100028504 一次通过 → custOrderNo=1221005。
- **Runbook 更新**: `TC01_prepaid.py` 新增第 3 参 cust（默认 104302958）：`python _tools/runbooks/TC01_prepaid.py [plan] [amount] [custCode]`
- **预防**: 每轮回归开跑前先跑 diag_2064_quota.py 复核客户名下 subs 数，优先 0 订阅客户（备选: 100028718 / 100028732 / 100028739 ...）。

---

## [TC-02] ✅ post-rollback 轮一次通过（换客户防 2064）

[记录时间 2026-10-26 22:17:04]

- **API**: POST /newConnection (ch=4), plan 101442 / 50.90
- **结果**: resultCode=0, custOrderNo=1221006, 客户 100028718（PASSPORT, 0 订阅）
- **要点**: TC-02 与 TC-01 同骨架，2064 客户配额坑同样适用——本轮直接预防性换客户，免跑一次必然失败。
- **Runbook 更新**: `TC02_postpaid.py` 同步新增第 3 参 cust（默认 104302958）：`python _tools/runbooks/TC02_postpaid.py [plan] [amount] [custCode]`
- **已用客户记账**: TC-01→100028504, TC-02→100028718（各 1 sub）；下轮 Agents 取客户前先跑 `_tools/diag_2064_quota.py` 复核。

---

## [TC-07/TC-10] 22:2x 复跑仍 S-DAT-00020 + unreserveMsisdn 回收处方 (Agent-4 重试轮)

[记录时间 2026-10-26 22:20:30]

- **复跑结论**: TC-07（queryAvailableAddon 健康/购买挂 9999）与 TC-10（reserve 健康/changeMsisdn 挂 9999）与 21:5x 波次完全同签名，服务端数据层故障未恢复。金丝雀 querySubsInfo 同挂 + 换 RM1 1GB 历史成功包 Y-probe 仍 9999 → 非单包/单号数据问题。
- **🔑 新处方: 预约号回收** `POST /unreserveMsisdn {requestId, channelId:4, msisdn}` 本环境实测可用（rc=0）。本轮已回收 011303458860（本轮新预约）+ 011170200620（上轮遗留），号码池零残留。此前 brain 只记载'弃用需 unreserveMsisdn'，本条补齐可直接重放的请求形态。
- **恢复动作（不变）**: 故障消失后直接重跑 `python -X utf8 _tools/runbooks/TC07_addon.py 01493766270` / `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`，无需改脚本。

---

## [TC-01/TC-02] DB 复核证据 + CRM.cust_order 列名勘误（2026-10-26 post-rollback 轮）

[记录时间 2026-10-26 22:24:01]

- **复核脚本**: `_tools/_a6_dbcheck_tc0102.py`（只读，两单通用，可复用于后续订单查询）
- **列名勘误（重要）**: `CRM.cust_order` 主键列是 `cust_order_nbr` / `order_state`，历史脑图写的 `nbr` / `state` 不存在（ORA-00904）。order_item 关联同用 `c.cust_order_id`。
- **落库证据**: 1221005 → (G, accept 22:12:48) + item 1221651 / dummy MSISDN 0008324000829 / offer 1304；1221006 → (G, accept 22:15:58) + item 1221652 / dummy MSISDN 0008324003282 / offer 1310。
- **终态观察**: 本轮 newConnection 单 ~4 分钟后仍为 G（受理中），G→C 迁移慢于历史轮；属异步合法中间态，PASS 判定以 resultCode=0 + 落库闭环为准。
- **已用客户记账**: TC-01→100028504(1 sub), TC-02→100028718(1 sub)；干净客户池用 `_tools/diag_2064_quota.py` 实时查。

---

## [TC-07] ✅ 恢复轮 PASS (post-rollback2)

[记录时间 2026-10-27 16:43:47]

### [TC-07] ✅ 恢复轮 PASS: S-DAT-00020 自愈, 原版 runbook 零修改通关 (Agent-4, post-rollback2)
- **执行**: `python -X utf8 _tools/runbooks/TC07_addon.py 01493766270`（与 BLOCKED 轮完全同命令）
- **结果**: custOrderNo=**1221024**（queryOrderHis 复核 status=**C**），"5g adv RM20 50GB"，Y-probe 实价 20.00（列表 21.20 ≠ 实扣，规则再验证），orderItemNo=2026102701221665
- **恢复时间窗**: 22:2x（复跑仍 9999/S-DAT-00020）→ 本次 PASS 之间；故障为**服务端自愈**，非请求形态问题——BLOCKED 轮"无需改脚本、直接重跑"的预案成立
- **TC-07 本环境 PASS 流水**: 1220961 → 1220990 → 1221024（处方持续有效）

---

## [TC-10] ✅ 恢复轮 PASS (post-rollback2)

[记录时间 2026-10-27 16:43:47]

### [TC-10] ✅ 恢复轮 PASS: changeMsisdn 复通, 预约-改号-随迁全链闭环 (Agent-4, post-rollback2)
- **执行**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`
- **结果**: custOrderNo=**1221025**，011308738770 → **011572912240**（号码池实时取号+reserveMsisdn 预约后提交），orderItemNo=2026102701221666，isDummySim=N
- **复核**: 新号 querySubsInfo rc=0 plan=Yes 4G LTE Prepaid Plan（套餐随迁）；源号订户查询 rc=2035（改号后退订，预期链路）
- **勘误**: runbook 内联 `[querySubsInfo] plan=None status=None` 打印误导——`agreementPlanName` 在该响应为空，plan 值在其他字段；后续脚本建议打印整个 result 的 plan 相关字段
- **副作用**: 预约号即消费号，零 unreserve 遗留；TC-10 PASS 流水 1220948 → 1221025

---

## [TC-05] ✅ changeSimCard 复跑处方更新：oldICCID 必须用当前 C 态绑定卡 (Agent-2)

[记录时间 2026-10-27 16:44:18]

- **现象**: runbook 直放（默认 oldICCID=8960152231063492593）报 rc=1016
  CUSTOMERCARE-00264 "The oldICCID does not match the msisdn."
- **根因**: 该默认值是 011752025930 的历史旧卡（sim_nbr state=X / sim_card sim_state=D）。
  号码当前绑定卡已变为 **2000000000005000487**（C/A，TC-01 dummy SIM 号段）。
  1016 是 BSS 正确校验，非环境故障。
- **处方**: 换卡前先查 DB 取当前绑定：
  `sim_nbr sn JOIN sim_card sc ON sc.sim_card_id=sn.sim_card_id WHERE sn.acc_nbr_id=(acc_nbr 号码的 id)`，
  取 sim_nbr.state='A' 的 ICCID 作 oldICCID；再以
  `python _tools/runbooks/TC05_changesim.py <msisdn> <currentICCID>` 参数化重放。
- **本轮结果**: Y-probe rc=0 price=10.00 -> N submit rc=0, **custOrderNo=1221032**。
  dummy SIM + 顶层 paymentTxnDtoList 两步法处方继续有效。
- 同轮 TC-03 runbook 直放一次通过：custOrderNo=**1221020**（9999/S-DAT-00020 已恢复）。

---

## [TC-08/TC-09] ✅ 复跑双 PASS（post-rollback 轮 2）：S-DAT-00020 已自愈

[记录时间 2026-10-27 16:44:23]

### [TC-08/TC-09] ✅ 复跑双 PASS：S-DAT-00020 已自愈，7 过滤器+ETC 边值与回滚前基线一致 (Agent-5 post-rollback 轮2)
- **结果**: `python -X utf8 _tools/runbooks/TC0809_conversion_etc.py` 原版一次全绿。
  TC-08: ct=1→3({1,5}) / ct=2→57({2}) / ct=3→0 / ct=4→0 / ct=5→1({5}) / paidFlag=Y→57 / N→3，
  与回滚前 PASS 基线逐项一致；ct=2 静默返 null 的退化点本轮也未复现。
  TC-09: fresh list 57，自动选中无 goodsDetailDtoList 绑定目标 101479(Infinite Basic_s)，
  queryEstimateETC rc=0 → estimatedETC=0.00 / netEstimatedETC=0.00 / discount=0.00，
  无目标变体 OK，0 元边值闭环与回滚前一致。
- **故障生命周期闭环**: 21:5x 波次 S-DAT-00020（订阅数据层：querySubsPlanForConversion/
  querySubsInfo/queryEstimateETC/purchaseAddon/changeMsisdn/termination 全挂）本轮已自愈，
  证实"发作-自愈-再发作"波动性判断。⚠️ 21:5x~22:2x 被 BLOCKED 的 TC-03/05/07/10/11
  各 runbook 现在值得直接重放（对照组接口当时就健康，写路径应已随之恢复）。
- **回滚结论**: TC-08/09 回滚后行为与回滚前 PASS 完全一致，无退化；上轮 BLOCKED 定性为
  环境事故而非回滚退化的判断被本轮复跑证实。
- **报告**: v26_postrollback2/TC-08_report.md、TC-09_report.md（runbook 未改动，无需记录修改心得）

---

## [TC-11] ❌ BLOCKED：termination 端点退化 9999 + 卡单号 00109 噪声 + 🔑1220955 落地勘误 (Agent-6, post-rollback 夜航轮)

[记录时间 2026-10-27 16:50:27]


- **API**: POST /termination (eligibleCheck=N 实提交 ×2, =Y probe ×1)
- **结果**: 01721216780 → 9999/[POST-CUSTOMERCARE-00109]（新错误码，全库无记录）；换备选号
  0008123456 → 9999/[CC-S-SALES-00007]（通用兜底）。两号 DB 前置均健康（postpaid/合约过期/活跃）。
  按"报错截前50字符→改1次→仍失败即 BLOCKED"守则止损。**本轮零副作用**（CRM.cust_order 今日 0 新订单）。
- **🔑 重要勘误**: 上轮"销户订单 1220955 未落地"是误判！实查 `CRM.cust_order`：
  cust_order_nbr=1220955, **order_state='G', accept=10-26 15:48**，item 同 G —— 该销户单
  卡死 G 态 7+ 小时（21:5x S-DAT-00020 波次打挂异步 worker 后未恢复的典型残留）。
  当时误判原因：① queryOrderHis 返回 `order 1220955 None None` 其实就是这张单（status 映射 None≠无单）；
  ② DB 探针口径未命中 CRM schema。
- **00109 处方**: POST-CUSTOMERCARE-00109 仅在"已有在途销户订单"的号码上出现（实提交与
  Y-probe 同签名）→ 高度疑似销户重复订单防护。**01721216780 在 1220955 消化前禁用作销户目标**。
- **金丝雀误区**: queryOrderHis/querySubsInfo 健康 ≠ termination 可用（本轮对照组全绿照样 9999）。
  真正有效的恢复验证只有：对备选号发一次实提交。
- **恢复动作（无需改脚本）**: 金丝雀+`_tools/probe_0008123456_precheck.py`（改 MS 常量）预检活跃
  且无在途订单后，直接 `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 <新号>`，
  非空 custOrderNo 即 PASS。备选池：0008123456（已试 1 次 00007，再失败即弃）、
  0008313000000/10/.../70（YTLH Zoom LTE 4Mbps，2018 到期，未试）。
- **工具沉淀**: _tools/probe_00109_diag.py（DB四类证据+Y-probe）、probe_1220955_order.py（卡单铁证）、
  probe_0008123456_precheck.py（备选号预检模板）、probe_00109_sideeffect.py（副作用清点）。
- **报告**: v26_postrollback2/TC-11_report.md


---

## [TC-11] ✅ 恢复轮 PASS (post-rollback2)

[记录时间 2026-10-27 17:00:46]

### [TC-11] ✅ 恢复轮 PASS: 干净备选号一次受理, 原版 runbook 零修改 (Agent-6, post-rollback2)
- **执行**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 0008313000000`（与 BLOCKED 轮同命令形态，仅换目标号）
- **结果**: custOrderNo=**1221042**（orderItemNo=2026102701221683），订单落地 CRM.cust_order=G（10-27 16:56 受理），
  order_item acc_nbr=0008313000000 / offer 1313；queryOrderHis rc=0 订单在列 → "受理即 PASS"标准达成
- **目标号选择处方（本轮验证）**: 上轮 00109 卡单号 01721216780 本轮复查 **1220955 仍 G 态未消化（24h+）**，继续禁用；
  干净池 = postpaid + 合约过期 + prod_state=A + acc_nbr_state=C + **在途订单 0 行**（用
  `_tools/probe_tc11_r2_precheck.py` 一键体检：subs/acc_nbr/used_res/prod/acct JOIN，勿用 CRM.subs 之类不存在口径，
  subs 表无 subs_state 列）。0008313000xxx 系 14 个 YTLH Zoom LTE（2018 到期）全部可用，本轮消费 0000，余 13 个。
- **恢复定性**: 上轮 9999/S-DAT-00020 端点退化已消失；上轮 0008123456 的 CC-S-SALES-00007 属故障波次噪声，
  非号码问题。上轮"换新号直接重放、无需改脚本"预案成立。
- **遗留观察**: 1221042 当前 G 属异步合法中间态（本轮 G→C 迁移普遍变慢），后续轮可复查迁 C + acc_nbr 转 T 作附加证据。
- **工具沉淀**: _tools/probe_tc11_r2_precheck.py（卡单+备选池+在途订单预检）、probe_tc11_r2_verify.py（订单落地双重复核）。
- **报告**: v26_postrollback2/TC-11_report.md（本轮 PASS 报告 + 上轮 BLOCKED 报告附录保留）
- **TC-11 本环境 PASS 流水**: 1220955(上轮,G卡单) → **1221042(本轮受理)**

## [7193] setAutoReload TRUNK 实测档案（2026-12-08，YTLC-TRUNK 10.26.128.14:9097）

### [7193] 响应信封：业务码在 body.result.resultCode（不在 body 顶层）
- **API**: `POST /setAutoReload`、`GET /queryAutoPaymentStatus`
- **特征**: TRUNK 返回 `{"res_code":"00000","res_message":"Operation success","result":{"resultCode":...}}`，HTTP 恒 200
- **坑**: 直接取 `body.resultCode` 恒为 None；`common/runner.biz_code()` / `common/asserts.biz_result()` 已做适配；字段路径需加 `biz.` 前缀

### [7193] ❌ 裸 enableFlag=N（无明细）触发服务端 NPE 9999
- **实测**: `{"msisdn":"011480007902","enableFlag":"N"}` -> resultCode=9999，`NullPointerException at ReloadServiceImpl.validateRequestParameters(ReloadServiceImpl.java:439)`，状态不变
- **正确姿势**: 整体关闭用 **N + `autoReloadDetailDtoList: []`（空数组）**，实测 Success 且落库生效

### [7193] 写操作落库异步 0.3~2s+（Success ≠ 立即可见）
- **实测**: 成功响应后立即查询读到旧值；0.3s~2s 后才可见；两次写间隔 <1s 时后者可能撞上前者未落库状态
- **影响**: 快速连发（用户 1~2s 连点）会触发瞬态拒绝：1012（已开启撞旧态）/1013（未开启撞旧态）/2034（事件单冲突）
- **缺陷机理（R1 复现）**: N 落库前，随后 3 个 Y 全被 1012 拒绝 -> 用户开启意图全部丢失，终态停 N（任务单7193"漏补充属性"的现代等价表现）

### [7193] 合法参数边界（实测确认）
- reloadDayofMonth **1-28**（29 报 1011 "The reload day of month should be 1-28"；存量数据 day=29 无法经 API 复原，只能用 28 替代）
- type1 的 **lowBalanceThreshold 必填**（缺 -> 1001），OpenAPI 未标注
- type 混用同请求 -> **1015**；跨请求 type 切换冲突 -> **1014**；type2 同 day 多条 -> **1016**；enableFlag 小写 'y' -> 1001（大小写敏感）
- queryAutoPaymentStatus 的 autoType 必须数字 **"1"**（传 "RELOAD" 报 1011）

### [7193] 测试号基线（执行后必须恢复）
- `011480007902`：Y + type2 day28 金额10（已恢复 ✅）
- `011480004222`：原 day29 不可达（1011），恢复为 Y + type2 day28 金额10 ✅
- 恢复流程：N+[] 全关 -> settle 至查到 N -> Y+基线明细 -> 轮询确认（见 _tools/probe_trunk_7193_restore*.py）

### [7193] 并发复测+间隔扫描（2026-12-08 第二轮，v27_retest_7193/）
- **复测结论（SCN-7193-01 R1~R4）**：R1 FAIL(缺陷复现: N后3个Y全被1012吞掉,终态N)、R2 PASS(已开启态下改额被1012拒——开启态无法直接改属性)、R3 PASS(响应/效果倒挂+疑似requestId回包交叉 ...024<->...025)、R4 FAIL(两个Success均丢失,终态N——已确认成功的写入也会丢)
- **间隔扫描（N->Y(10)->Y(20)->Y(30)，8档）**：100/300/500/700ms -> 缺陷（意图丢失,终态N）；**1000/1200ms -> PASS**（0/1012/1012/0,终态Y/30，满足"间隔1秒成功"判据）；1500/2000ms -> 灰区（N->Y切换成功但改额被2034拒,终态=最后被接受的20）
- **最长复现间隔 = 700ms**；机制：成功写操作异步落库 ~2~3s，窗口内读到旧态（1012/1013）或撞事件单（2034）；安全间隔 >=3s
- **证据**：v27_retest_7193/evidence_scn.json(63KB)+evidence_sweep.json(127KB)+summary.json，全部请求/回文含java栈；报告 [任务单7193]并发场景复测报告.docx（TA_template 格式）
- **测试号基线**：双号 Y/type2/day28/amt10 已恢复并验证 ✅
