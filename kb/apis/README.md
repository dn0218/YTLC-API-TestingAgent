# kb/apis/ — 接口知识层

- 来源: `Default module.openapi.json`（179 个 operation，{'GET': 59, 'POST': 118, 'PUT': 1, 'DELETE': 1}）
- 已富化（v26/7193 实测知识回填）: **16** 个 → 本目录 md 档案
- access_mode: read=59 write=120
- 清洗: 151 处失效示例 token **未复制**；`auth_type=env_token_header` 统一标注
- 检索: `python kb/search.py "<关键词>"` 或 MCP `openapi_lookup`

## 结构

- `index.json`：全量 179 op 的结构化条目（含 preconditions/related_tables/access_mode）
- `<name>.md`：已测接口的富档案（YAML front matter 供 RAG 索引）
