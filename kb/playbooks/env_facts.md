---
id: playbook.env-facts
domain: playbook
access_mode: read
source_files:
  - INDEX.md
  - kit/api.py
  - scenarios/run.py
  - PHASE1_AUDIT_REPORT.md#§3.2
keywords: [环境, BETA, TRUNK, 端点, 白名单, 信封, settle, 异步, 一次性资源]
freshness: stable (地址变更时更新)
updated: 2026-12-11
---

# 处方：环境事实卡（Environment Facts）

## 端点矩阵（MCP 白名单 = env `YTLC_ALLOWED_ENVS`）

| 环境 | transferRest | 用途 | 切换方式 |
|---|---|---|---|
| YTLC-BETA | `http://10.26.128.7:9097/api/transferRest` | 回归基线 | 默认（kit.api.BASE_URL / env YTLC_BETA_BASE_URL） |
| YTLC-TRUNK | `http://10.26.128.14:9097/api/transferRest` | 缺陷复现（7193） | scenarios/run.py 运行时 patch / env YTLC_TRUNK_BASE_URL |
| Oracle OCS | `10.26.128.2:11521/cc`（user cc） | DB 复核（三 schema） | config_ocs.json（密码已 enc:v1:）或 ORACLE_* env |
| Oracle preprod | `10.26.128.32:11521/cc` | 预生产对照 | config_preprod.json |
| CRM Portal | `10.26.128.13:9110` | evictNode 缓存刷新 | CRM_* env（凭据从不落盘） |

## 响应信封两代

- **BETA 网关信封**：`res_code`（"00000"=网关成功）+ `result.resultCode`（"0"=业务成功）。业务断言取 `result.resultCode`。
- **TRUNK 信封**：同结构（7193 实测确认）。401 时 `res_code=20313` "Access token is invalid!"（=token 失效，不是用例问题）。

## 异步语义

| 操作 | 落库延迟 | 复核方式 |
|---|---|---|
| 写订单类（newConnection/changeMsisdn/termination/purchaseAddon/subsPlanConversion） | 4~5s | /queryOrderHis settle 轮询（1s 退避，G→C） |
| setAutoReload | 0.3~2s+ | queryAutoPaymentStatus（autoType 数字 1/2/3） |
| queryMsisdnList 软锁 | 即时（CC/CC2 可见，CRM 0.5s 内未见） | 三 schema 轮询释放 |

## 一次性资源纪律

MSISDN/ICCID 每轮执行前预检（MCP `db_query` 动态查）；用后基线恢复（黄金规则#5）。**资源池状态禁止进静态知识索引**（Phase 1 剥离原则）——本文件不记录具体号码池。
