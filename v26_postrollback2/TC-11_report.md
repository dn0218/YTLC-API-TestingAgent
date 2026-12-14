# TC-11 测试报告 — Postpaid Termination（恢复轮 · post-rollback2）

- **执行人**: Agent-6（本轮）
- **日期**: 2026-10-27 16:56
- **Runbook**: `_tools/runbooks/TC1011_msisdn_term.py`（**原版，零修改**）
- **执行命令**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 0008313000000`
- **成功标准**: `POST /termination`（eligibleCheck=N）返回非空 `custOrderNo`（销户异步，受理即 PASS）
- **结论**: ✅ **PASS —— custOrderNo = 1221042**，订单已落地 CRM（G=processing 异步处理中）

---

## 一、结论

| 项目 | 结果 |
|---|---|
| 本轮状态 | ✅ **PASS（原版 runbook 一次通过，零修改）** |
| 销户订单 | **custOrderNo = 1221042** |
| 目标号码 | **0008313000000**（YTLH Zoom LTE 4Mbps Plan，postpaid=Y，合约 2018-04-02 已过期，prod_state=A / acc_nbr_state=C） |
| 订购项 | orderItemNo = 2026102701221683 |
| 落地复核 | CRM.cust_order 1221042 = **G**, accept **10-27 16:56**；order_item acc_nbr=0008313000000 / G / offer_id=1313 |
| API 复核 | queryOrderHis rc=0，订单列表含 **1221042**（status 字段映射 None，≠无单，沿用上轮勘误口径） |
| 上轮卡单 | 1220955（01721216780）本轮复查**仍为 G 态未消化** → 该号继续禁用 |
| 环境副作用 | 0008313000000 正常受理销户单（业务预期内唯一副作用），无其他残留 |

## 二、执行记录（时间序）

| # | 动作 | 目标/对象 | 结果 |
|---|---|---|---|
| 1 | 只读预检 `_tools/probe_tc11_r2_precheck.py`（新增沉淀） | 卡单 1220955 | 仍 G（10-26 15:48），未消化 |
| 2 | 同上：备选池体检 | 0008123456 + 0008313000xxx ×14 | 全部 postpaid / 合约过期 / 活跃（A/C）；**在途订单 0 行** |
| 3 | runbook 原版重放 `tc11 0008313000000` | 0008313000000 | ✅ HTTP 200 → **custOrderNo=1221042**，`>>> TC-11 FINAL: SUCCESS` |
| 4 | 只读复核 `_tools/probe_tc11_r2_verify.py`（新增沉淀） | 1221042 | API rc=0 订单在列；DB cust_order=G（16:56 受理）、order_item=G/offer 1313 |

执行日志（runbook 原样输出）：

```
===== TC-11 termination ACTUAL (eligibleCheck=N) on 0008313000000 =====
[kit.api] POST http://10.26.128.7:9097/api/transferRest/termination -> HTTP 200 (1.8s)
>>> TC-11 FINAL: SUCCESS
custOrderNo=1221042 orderItems=[{'orderItemNo': '2026102701221683', 'msisdn': '60008313000000'}]
NOTE: termination is async (order G -> C); re-check /queryOrderHis later.
```

## 三、恢复判定与遗留

1. **恢复定性**：上轮 BLOCKED 的唯一根因（S-DAT-00020 波次打挂销户链路 + 卡单 00109 噪声）本轮已消失——对**无在途订单的干净号**实提交一次即受理成功。上轮处方"换新号直接重放、无需改脚本"被本轮验证成立。
2. **00007 兜底错误的定性**：上轮 0008123456 的 `CC-S-SALES-00007` 属故障波次的端点退化，非该号码本身问题（本轮未再触它，池内其他号直接成功佐证）。
3. **遗留-禁用号**：`01721216780`（卡单 1220955 仍 G 态，24h+ 未消化）——在 1220955 被 worker 消化或人工清障前，继续禁止用作销户/改号类目标。
4. **遗留-观察项**：1221042 当前 G 态属异步合法中间态（与 TC-01/02 本轮 G→C 迁移变慢一致）；后续轮次可复查 `cust_order 1221042` 是否迁 C、`acc_nbr 0008313000000` 是否转 T 作附加证据，但**不影响本轮受理即 PASS 的判定**。
5. **备选池存量**：0008313000010/20/.../0120（13 个 YTLH Zoom LTE）全部干净可用，后续同类测试无需再扫池。

## 四、本轮产物

- 报告：`v26_postrollback2/TC-11_report.md`（本文件，上轮 BLOCKED 报告保留于附录）
- 新增只读探针（全部 SELECT / 只读 API，零写副作用）：
  - `_tools/probe_tc11_r2_precheck.py`（卡单状态 + 备选池体检 + 在途订单清点）
  - `_tools/probe_tc11_r2_verify.py`（订单落地双重复核：queryOrderHis + CRM.cust_order/order_item）

## 五、结论

**TC-11 = PASS（post-rollback2 恢复轮）。** 原版 runbook 对干净备选号 0008313000000 实提交，
API 受理返回 custOrderNo=1221042 且订单落地 CRM（G 异步处理中），满足"受理即通过"标准。
至此 post-rollback2 轮 TC-01~TC-11 全部收敛（前轮 BLOCKED 的 TC-03/05/07/08/09/10/11 均已恢复 PASS）。


---

# 附录：上轮 BLOCKED 报告（post-rollback 夜航轮 · 2026-10-26/27）

# TC-11 Postpaid Termination 测试报告（post-rollback 回归轮 · Agent-6）

- **日期**: 2026-10-26（本日夜航轮）
- **执行人**: Agent-6
- **Runbook**: `_tools/runbooks/TC1011_msisdn_term.py tc11 <msisdn>`（原版，未改脚本）
- **成功标准**: `POST /termination`（eligibleCheck=N）返回非空 `custOrderNo`（销户异步，受理即 PASS）
- **结论**: ❌ **BLOCKED** —— termination 端点退化，两次尝试（1 次原号 + 1 次换备选号）均 9999，按止损守则停止重试

---

## 一、执行记录（时间序）

| # | 动作 | 目标号 | 结果 |
|---|---|---|---|
| 0 | 金丝雀 `_tools/probe_tc11_recovery.py` | 01721216780 | ✅ queryOrderHis rc=0；querySubsInfo rc=0（Infinite Standard 12m）→ 上轮 S-DAT-00020 故障已恢复 |
| 1 | runbook `tc11 01721216780`（实提交 eligibleCheck=N） | 01721216780 | ❌ HTTP 200, `resultCode=9999`, `errorCode=[POST-CUSTOMERCARE-00109]`，custOrderNo=None |
| 2 | 诊断 Y-probe（eligibleCheck=Y 只读） | 01721216780 | ❌ 同签名 `9999 / POST-CUSTOMERCARE-00109` |
| 3 | 换备选号重跑 runbook（唯一一次修复尝试） | 0008123456 | ❌ `resultCode=9999`, `errorCode=[CC-S-SALES-00007]`（"Fail t..."），custOrderNo=None |
| 4 | 副作用清点（CRM.cust_order 今日两号新订单） | 两号 | ✅ 0 行，两次失败尝试零环境副作用 |

两号 DB 前置状态均正常（postpaid=Y / prod_state=A / acc_nbr_state=C）：
- `01721216780`: Infinite Standard 12m，合约 2025-07-26 已过期
- `0008123456`: Infinite Premium 12m，合约 2026-08-14 已过期（querySubsInfo rc=0 确认活跃；历史订单 1141011/1070345 非在途）

## 二、根因诊断

### 🔑 新发现：上轮销户订单 1220955 实际存在且卡死（勘误上轮大脑结论）

```
CRM.cust_order:  cust_order_nbr=1220955, order_state='G', accept=10-26 15:48
CRM.order_item:  acc_nbr=01721216780, order_state='G', offer_id=1310
```

- 上轮大脑记录"1220955 并未落地（22:04 DB+queryOrderHis 双重确认）"系**误判**：
  当时 DB 探针查的订单号模式/口径未命中 CRM schema 该行；queryOrderHis 返回的
  `order 1220955 None None` 其实就是这张单（status 字段映射为 None）。
- 该销户订单自 **15:48 受理后卡在 G（Processing）态 7+ 小时未迁移终态**，期间还经历了
  21:5x 的 S-DAT-00020 订阅数据层故障波次——异步销户 worker 疑似当时被打挂后再未恢复。

### 00109 与退化判断

- `POST-CUSTOMERCARE-00109`：大脑/文档/错误码表均无记录（全新错误）。仅在卡单号
  01721216780 上复现（实提交与 Y-probe 同签名），高度疑似「该号码已有在途销户订单，
  重复受理被拒」的订单防护噪声——**该号在订单 1220955 消化前不可再用作销户目标**。
- 换干净备选号 0008123456 后错误变为 `CC-S-SALES-00007`（通用兜底异常，
  与上轮 9999/S-DAT-00020 的 "An unexpected error might have occurred" 同族），
  说明 **termination 端点本身仍处于退化状态**，不只是单号数据问题。
- 判定：销户链路后端（异步订单处理/资格校验服务）在本轮回滚环境上不可用。
  与上轮 S-DAT-00020 爆炸半径（termination 同样命中）一脉相承，属环境侧存量故障，
  非请求形态回归（runbook 为上轮 PASS 原版：eligibleCheck=N / terminationType=1 /
  channelId=4 / 无 dealerBranchCode）。

## 三、止损与恢复处方（故障消失后可直接执行，无需改脚本）

1. **目标号必须换新**：01721216780 已被卡单 1220955 占用（00109），修复后也不能用。
   备选池（postpaid + 合约过期 + 活跃，`_tools/probe_tc11_target.py` 可复查）：
   - `0008123456`（Infinite Premium 12m，本轮已试过一次 00007，若再次失败同弃）
   - `0008313000000` / `0008313000010` / ... / `0008313000070`（YTLH Zoom LTE 4Mbps，
     2018 年到期，未试）
   - 取号前先跑 `_tools/probe_0008123456_precheck.py`（改 MS 常量）确认活跃且无在途订单。
2. **直接重放**：`python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 <新号>`
   返回非空 custOrderNo 即 PASS。
3. **先行金丝雀**：`python -X utf8 _tools/probe_tc11_recovery.py`（对照组 queryOrderHis 健康
   不能证明销户可用——本轮它就是健康的；真正有效的验证只有对备选号发一次实提交）。
4. 若备选池全灭（全 00007/00109），把 `v26_postrollback2/TC-11_report.md` 追加一条
   "复测仍 BLOCKED" 即可，不要扩大改动面。

## 四、本轮产物

- 诊断脚本（全部只读 SELECT / 只读 API，零写副作用）：
  - `_tools/probe_00109_diag.py`（DB 在途订单+欠费+合约 & Y-probe）
  - `_tools/probe_1220955_order.py`（卡单铁证）
  - `_tools/probe_0008123456_precheck.py`（备选号预检模板）
  - `_tools/probe_00109_sideeffect.py`（副作用清点，今日 0 新订单）
- 报告：`v26_postrollback2/TC-11_report.md`（本文件）

## 五、结论

**TC-11 = BLOCKED（环境侧服务退化：termination 端点 9999，卡单号另有 00109 噪声）。**
API 未受理（无 custOrderNo、无新订单落库），按"API 受理即通过"标准不通过；
失败尝试零环境副作用，号码池与订单库均干净。已按守则停止重试并留档交接。
