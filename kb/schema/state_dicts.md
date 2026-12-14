---
id: schema.state-dicts
domain: db-schema
schema: [CC]
access_mode: read
source_files:
  - _archive_phase1/80_db_discover_snapshots/db_discover5.txt#L84-112
keywords: [状态机, ACC_NBR_STATE, PROD_STATE, SIM_STATE, 状态字典]
freshness: stable
updated: 2026-12-11
---

# 状态字典（实测全集）

## ACC_NBR_STATE（号码，10 态）

| 码 | EN | 含义 |
|---|---|---|
| `I` | Inactive | 未起用 |
| `A` | Available | 可选（号码池可分配态） |
| `L` | Locked | 锁定 |
| `C` | Active | 占用（在网） |
| `T` | Terminated | 销号（⚠ 查询返回号码的软锁痕迹也落在 T，三 schema 轮询释放） |
| `R` | Reserved | 预留（reserveMsisdn 成功后的态，changeMsisdn 新号必须先到此态） |
| `P` | Port out | 本网号码 Port Out |
| `D` | Discard | 丢弃 |
| `B` | Batch Lock | 批开锁定 |
| `K` | Returned | Port In 号码退回 |

## PROD_STATE（产品/套餐，7 态）

| 码 | 映射 | 含义 |
|---|---|---|
| `G` | G | Registered（注册未激活） |
| `A` | A | Active |
| `H` | G | Non-provisioning |
| `F` | F | Termination For Overdue |
| `B` | B | Terminated |
| `E` | E | Suspended |
| `D` | D | Barred |

## SIM_STATE（SIM 卡，9 态）

| 码 | EN | 含义 |
|---|---|---|
| `C` | Active | 已用 |
| `I` | Inactive | 未用 |
| `D` | Disable | 作废 |
| `L` | Locked | 锁定 |
| `N` | No storage | 未入库 |
| `T` | Transferring | 调拨中 |
| `S` | Stock In | 库存中 |
| `X` | Damage | 损坏 |
| `R` | Recycle | 已回收 |

## 常用筛选语义（brain 沉淀）

- 可销户号（termination/changeMsisdn 源号）：ACC_NBR_STATE='C' + PROD.PROD_STATE='A' + postpaid 判定看 ACCT.POSTPAID。
- 候选新号：ACC_NBR_STATE='A' 且未在 SUBS——**但仅 DB 态 A 不够**，changeMsisdn 新号必须先经 `/reserveMsisdn`（转 R），否则 resultCode=1011。
