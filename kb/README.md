# kb/ — 分层知识库（Phase 2 结构化派生层）

> 本目录是 Phase 1 知识资产的**结构化派生层**：`shared_brain.md`/`INDEX.md` 原文冻结为审计底稿不改；
> 冲突与勘误以 `kb/rules/conflict_register.md` 为权威裁决。检索：`python kb/search.py "<关键词>" [--domain ... --schema ... --access-mode ... --source-file ... --json]`。

## 布局

| 层 | 目录 | 内容 | 时效性 |
|---|---|---|---|
| Schema | `kb/schema/` | 三 schema 归属铁律、ACC_NBR、状态字典、核心关联链、配置表、套餐字典 | 稳定 |
| APIs | `kb/apis/` | 179 op 清洗索引（`index.json`）+ 16 个已测接口富档案 | 稳定（契约变更重跑 `_tools/phase2_build_kb_apis.py`） |
| Rules | `kb/rules/` | 黄金规则 v2.0（含废止/新增生命周期）、冲突登记表 C1~C7 | 稳定 |
| Playbooks | `kb/playbooks/` | v26/7193 排障处方（开户/换号/销户/自动充值/号码查询缺陷/环境事实卡） | 半稳定（随部署更新） |

## 剥离原则（Phase 1 §5 Q3，本库执行）

- **稳定规范** → 静态知识（本库，可检索）。
- **高时效资源状态**（号码池/客户池/余额）→ 不进索引，走 MCP `db_query` 实时查。
- **单轮执行流水** → 归档为审计 trail（`_archive_phase1/`），不参与检索。

## 与 MCP 的关系

`mcp_server/` 的 `openapi_lookup`、`db_schema_discover` 直接读取本目录；`kb_search`（第 9 个
只读 Tool，C1）检索统一经 `kb/search.py`（带来源引用、片段去重、幽灵路径改写；进程内
`_KB_INDEX_CACHE` 缓存，语料 mtime/size 变更自动失效重建）。
