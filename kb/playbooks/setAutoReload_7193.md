---
id: playbook.setdefaultreload-7193
domain: playbook
access_mode: read
source_files:
  - INDEX.md#setAutoReload 节
  - apis/setAutoReload/config.json#known_traps
  - scenarios/SCN-7193-01_concurrent_setAutoReload.json
  - kb/rules/conflict_register.md#C3
keywords: [setAutoReload, 7193, 并发, 漏补充属性, 错误码目录, N+[], 基线恢复, 1012, 1014, 1015, 1016, 2034, 9999]
freshness: stable (修复部署后按 Retest_Guide 复测)
updated: 2026-12-11
---

# 处方：setAutoReload 修改自动充值属性（任务单 7193）

## 环境

YTLC-TRUNK `http://10.26.128.14:9097/api/transferRest`（**缺陷复现权威环境**，conflict_register C7）；
测试号 `011480007902` / `011480004222`，基线均为 Y + type2 金额10，day 28/29。
信封：`{"res_code":"00000","result":{...}}`，业务码取 `body.result.resultCode`，HTTP 恒 200。

## 参数规则（TRUNK 实测）

- `enableFlag`：仅 `Y`/`N`（小写 y → 1001，大小写敏感）。
- `autoReloadType`：`1` 低余额（lowBalanceThreshold 必填，缺→1001）/ `2` 固定日期（reloadDayofMonth **1-28**，越界→1011；不同 day 可多条、同 day→1016）/ `3` 到期前（范围未探明，待人工确认）。
- `Y`：明细必传且字段齐全（缺参 1001；非法 type 归 1001；同请求 type 混用→1015）。
- `N`：**裸 N（无明细字段）= 9999 NPE**；**N + `[]` 空数组 = 合法整体关闭**；N+带明细选择性关闭需完整字段且易撞 1013/1014，实用价值低。
- 跨请求 type 切换冲突 → 1014。

## 错误码目录（实测）

9999 NPE / 1012 已开启撞未落库旧态 / 1013 未开启撞未落库旧态 / 1014 type 切换冲突 /
1015 type 混用 / 1016 day 重复 / 2034 事件单冲突（同号必须串行化）/ 1001 参数不足 / 1011 日越界。

## 缺陷核心（SCN-7193-01）

1~2s 内多次 N→Y 切换 →"漏补充属性"（部分明细未生效，终态≠最后操作）。
复现窗口：**结构化口径 max_repro=2000ms**（Test_7193/summary.json，brain 的 700ms 为最早复现观测——见 conflict_register C3）；安全间隔 ≥3s。
写操作落库异步 0.3~2s+：**Success ≠ 立即可见**，复核用 `queryAutoPaymentStatus?autoType=1`（autoType 必须数字，传 RELOAD→1011）。

## 基线恢复（铁律，黄金规则#5）

```
setAutoReload(N, []) → settle 轮询 → setAutoReload(Y, 基线明细[type2, 金额10, day 各自])
```

## 执行入口

- 并发场景：`python -m scenarios.run SCN-7193-01 --msisdn 011480007902`
- 用例回归：`apis/setAutoReload/test_cases.json`（24 条，verdict 已回填）
