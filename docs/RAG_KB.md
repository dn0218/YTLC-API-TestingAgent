# RAG 知识库设计（kb/）

> 检索实现：`kb/search.py`（BM25-lite，零依赖）｜ MCP 消费：`openapi_lookup` / `db_schema_discover` / kb 检索场景
> 原则：**同类知识只留一个权威出处**；原文（shared_brain/INDEX）冻结为审计底稿，派生层是唯一检索面。

## 1. 为什么要派生层

Phase 1 审计发现的知识层问题（`PHASE1_AUDIT_REPORT.md` §1.3）：

| 问题 | 实证 |
|---|---|
| 稳定规范与单次流水混排 | "1RM=10000 分"（永久）与"本轮余额 8.00→10.00"（一次性）紧挨 |
| 整段重复 | shared_brain L185-261 与 L224-261 逐字双份 |
| 幽灵路径 | 引用 `v27_retest_7193/`（不存在），实际是 `Test_7193/` |
| 口径冲突 | 7193 间隔扫描 brain=灰区 vs summary.json=DEFECT |
| 无时效标记 | 事故时间线与永久规则无版本区分 |

## 2. 四层结构与元数据

每篇 md 头部 YAML front matter（`kb/search.py` 解析为过滤维度）：

```yaml
---
id: schema.acc-nbr
domain: db-schema          # db-schema | api | rules | playbook
schema: [CC, CC2, CRM]     # 数据库 schema 归属
access_mode: read          # read | write | read-write-by-tool-only
source_files:              # 溯源（可回溯到冻结底稿）
  - common/db_helper.py#L20-38
keywords: [ACC_NBR, 号码池, 软锁]
freshness: stable          # stable | verified-<date> | semi-stable
updated: 2026-12-11
---
```

| 层 | 篇数 | 内容 | 来源 |
|---|---|---|---|
| `kb/schema/` | 6 | 三 schema 铁律 / ACC_NBR / 状态字典 / 关联链 / 配置表 / 套餐字典 | db_discover 快照萃取 + brain 勘误 |
| `kb/apis/` | 1 index + 16 档案 | 179 op 清洗索引 + 已测接口富档案 | OpenAPI 解析 + v26/7193 实测回填 |
| `kb/rules/` | 3 | 黄金规则 v2.0 / 冲突登记表 / Phase 3 治理规则 | SOP/INDEX/brain 三方比对裁决 |
| `kb/playbooks/` | 7 | 排障处方 | brain 处方节去重 + 重测报告 |

## 3. 检索算法

- **BM25-lite**（k1=1.5, b=0.75）：分词规则 `[A-Za-z_][A-Za-z0-9_-]+` + 单汉字；中英停用词表。
- **分块**：8 行窗口或标题边界；块 id = `(文件, 起始行)`。
- **排序后处理**：
  - 同 md5 hash 片段去重（消灭 brain 双份）
  - 幽灵路径改写（`GHOST_PATHS` 映射表）
  - top-N 截断，snippet ≤1200 字符
- **可选向量扩展**：numpy 存在且 `kb/vectors.npz` 在 → 叠加余弦相似度；默认纯 BM25（本库形态）。

## 4. 检索结果格式（一律带溯源引用）

```
--- score=11.4  source=kb\playbooks\env_facts.md#L27-28  domain=playbook  access=read
MSISDN 每轮预检 + 资源池状态禁入静态索引…
```

`--json` 输出结构化结果（score/source/doc_id/meta/snippet）。

## 5. 冲突裁决机制（kb/rules/conflict_register.md）

| 编号 | 冲突 | 裁决 |
|---|---|---|
| C1 | dealerBranchCode 省略 vs 必传 | 按接口域分流：write 接口省略；queryMsisdnList 传叶节点 |
| C2 | 幽灵路径 v27_retest_7193 | 一律引用 Test_7193；检索自动改写 |
| C3 | 7193 间隔口径 | 以 summary.json 为准（max_repro=2000ms） |
| C4 | brain 整段重复 | 冻结原文；检索层 hash 去重 |
| C5 | task_progress 双位置 | 新写根目录；历史读旧位 |
| C6 | INDEX 大小写 | git/Linux 下统一 INDEX.md |
| C7 | TRUNK vs BETA 权威环境 | 按 R5 双环境铁律分流（见 playbooks/qms_env_diff.md） |

**裁决原则**（治理决策 #5）：以最新通过的回归断言/实证为准；新冲突续记 C8+。

## 6. 剥离纪律（什么不进索引）

1. **高时效资源状态**（号码池/客户池/余额）→ `db_query` 实时查，绝不静态索引（R1 误判的教训之一就是拿快照当现状）。
2. **HAR/抓包**（含凭据）→ 归档区，语料边界外。
3. **单轮执行流水** → 审计 trail，不参与检索。

## 7. 维护操作

```bash
# 检索验证
python kb/search.py "三 schema 镜像 CRM.ACC_NBR 划拨 铁律" --top 3

# 契约变更后重建 apis 索引
python _tools/phase2_build_kb_apis.py

# 回归（含检索用例：引用格式/冲突裁决排名第一/幽灵改写/过滤）
python -m pytest tests/test_phase2.py -q
```
