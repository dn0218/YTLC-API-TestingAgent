# TC-03 测试报告 — 套餐转换 Prepaid→Postpaid（回滚后回归轮 · 复跑）

- **执行人**: Agent-2
- **日期**: 2026-10-26（本轮复跑）
- **Runbook**: `_tools/runbooks/TC03_conversion.py`
- **执行命令**: `python -X utf8 _tools/runbooks/TC03_conversion.py`

## 一、结论

| 项目 | 结果 |
|---|---|
| 本轮状态 | ❌ **BLOCKED（环境侧服务端故障）** |
| 阻塞点 | Step1 `GET /querySubsPlanForConversion` 全形态返回 `resultCode=9999 / errorCode=S-DAT-00020 "Query error"` |
| 影响范围 | TC-03 Step1 无法取目标套餐列表 → Step2 提交链路无法启动 |

## 二、执行日志（本轮实跑）

```
===== STEP 1: querySubsPlanForConversion =====
[kit.api] GET http://10.26.128.7:9097/api/transferRest/querySubsPlanForConversion -> HTTP 200 (0.4s)
Step1 resultCode=9999 plans=0
>>> TC-03 STEP1 FAIL -> BLOCKED | errorCode = [S-DAT-00020] errorDesc = [Query error...
```

## 三、止损前的一次诊断性修改尝试（守则第 3 条）

按守则允许修改 1 次，编写探针 `_tools/_tmp_probe_step1.py`：

1. **对照组健康检查**: `queryOrderHis` → `rc=0`（HTTP 200, 0.6s）—— 证明 kit 传输层、token、网关全部正常。
2. **Step1 换 5 个备用 prepaid 号复测**（大脑记录的可用号：01493766270 / 011732652080 / 01829213450 / 01450427620 / 011174747950），全部：
   - 请求形态：省略 `conversionType` 参数（规避已知"conversionType 静默返空"回归点）
   - 结果：`rc=9999 S-DAT-00020` × 5，无一号幸免

```
[CONTROL] queryOrderHis rc = 0
[STEP1] 01493766270  rc=9999 plans=0  err -> S-DAT-00020
[STEP1] 011732652080 rc=9999 plans=0  err -> S-DAT-00020
[STEP1] 01829213450  rc=9999 plans=0  err -> S-DAT-00020
[STEP1] 01450427620  rc=9999 plans=0  err -> S-DAT-00020
[STEP1] 011174747950 rc=9999 plans=0  err -> S-DAT-00020
```

## 四、根因分析

- 与 `shared_brain.md` / `_tools/runbooks/README.md` 既有记载一致：`querySubsPlanForConversion` 与 `querySubsInfo` 服务端持续返回 `9999 S-DAT-00020`（ZSmart 后端 SQL 执行报错，堆栈固定在 `SqlInstance.executeQuery`）。
- 证据链：同 token 下 `queryOrderHis`（本轮）/ `queryReloadList`、`queryAvailableAddon`、`queryMsisdnList`（历史探针）全部 `rc=0` → **后端数据层故障，非请求形态回归、非 kit 缺陷**。
- 历史同构故障曾自愈过一轮（TC-03 曾 PASS 1220986、TC-08 曾 7 组合全 OK），本轮故障为再次发作。诊断错误已在提交链路之外（Step1 查询层），脚本无需修改。

## 五、上轮 PASS 基线（对照存档）

- 上轮成功：custOrderNo=**1220986**（011752025930 → Infinite Basic 0 / agreement 101479），三方闭环 ✅，详见本报告的历史版本与 `shared_brain.md` [TC-03] 节。
- ⚠️ 注意：011752025930 已永久转为 postpaid，后续 TC-03 复跑必须换用备用 prepaid 号（见第三节列表）。

## 六、恢复条件（解除 BLOCKED）

服务端 `S-DAT-00020` 消失后，直接重跑：

```
python _tools/runbooks/TC03_conversion.py <备用prepaid号>
```

无需改脚本——runbook 已内置：省略 conversionType、Y-probe 动态取价、2041 自动补 `paymentTxnDtoList` 重试。
