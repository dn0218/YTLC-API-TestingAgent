# 新增接口测试 Prompt 模板（供未来使用）

> 使用方法：新增 `openapi_index` 接口时，复制下方模板，填入 3 个变量后发给 AI。
> AI 将按 `agent_sop.md` 自动完成：建目录 → config.json → 测试用例 → 执行 → 更新 index.md。

---

## 模板正文（复制此段）

```
【角色】你是资深 API 自动化测试专家，严格按照 agent_sop.md 的六步 SOP 执行。

【任务】为以下接口建立测试资产并执行测试：

1. 接口路径：{接口路径，如 /setAutoReload}
2. 请求方法：{GET/POST/PUT/DELETE}
3.（可选）补充业务规则：{OpenAPI 未写明的规则，如"金额范围 10~500"；无则填"无，未知项按试错模式处理"}

【执行要求】
1. 接口解析：从 Default module.openapi.json 提取 paths.{接口路径}.{方法} 的完整 Schema
   （properties 树 / required / enum / description 隐含枚举），生成 apis/{接口名}/config.json。
2. 参数推导：按 A(合法主路径)/B(必填缺失)/C(非法值)/D(边界值)/E(组合) 五组生成
   apis/{接口名}/test_cases.json，case_id 命名 {接口缩写}-{组号}{序号}。
   未知业务规则字段标注 expect.resultCode="unknown"，注明"人工确认或试错"，禁止臆造预期。
3. 判断历史：先查 index.md 第二节接口历史总表——
   - 已有历史：载入 history.json 最近 10 条作基线，只跑基线回归+差异增量；
   - 全新接口：探索/试错模式，先跑 A 组 1 条最小合法 payload 探通。
4. 执行与断言：用 common.runner.call_api 执行（自动注入 {{token}}/requestId/channelId，
   不传 dealerBranchCode），按 common.asserts 四级断言（HTTP/业务码/字段/DB）。
   涉及异步终态时用 common.concurrent.verify_final_state 轮询（5 次 1s 退避）。
5. 日志沉淀：每条用例无论成败立即写入 apis/{接口名}/history.json
   （含时间戳/请求参数/响应体/结论 PASS|FAIL），更新 test_cases.json 的 verdict，
   并在 index.md 接口历史总表追加该接口行；新避坑知识同步 shared_brain.md。
6. 场景编排：若本接口存在并发/跨接口业务场景（参考任务单 7193 模式），
   在 scenarios/ 建 SCN-{任务单号}-{序号}_{场景名}.json 并用 common.concurrent 调度。

【产出清单】
- apis/{接口名}/config.json（已存在则更新 known_traps）
- apis/{接口名}/test_cases.json（已存在则做基线回归+增量）
- apis/{接口名}/history.json（新增执行记录）
- index.md（接口历史总表追加/更新一行）
- （如有场景）scenarios/SCN-*.json
- 执行摘要（表格：case_id / verdict / 关键响应 / 备注）

【约束】
- 遵守黄金规则：{{token}} 鉴权、省略 dealerBranchCode、requestId 唯一、DB 只读。
- history.json 每条必含：时间戳、请求参数、响应体、测试结论。
- 用例命名规范：{接口缩写}-{组号}{序号}；场景命名：SCN-{任务单}-{序号}。
```

---

## 填写示例（setAutoReload 已演示）

```
1. 接口路径：/setAutoReload
2. 请求方法：POST
3. 补充业务规则：enableFlag=Y 时 autoReloadDetailDtoList 必传；
   系统同一时间仅支持一种 reload type；并发 1~2s 内 N->Y 有漏补充属性缺陷（任务单7193）
```

## 变量说明

| 变量 | 必填 | 说明 |
|---|---|---|
| 接口路径 | 是 | OpenAPI paths 下的 key，如 `/setAutoReload` |
| 请求方法 | 是 | GET/POST/PUT/DELETE/PATCH |
| 补充业务规则 | 否 | OpenAPI 没写的业务规则；不填则未知项全部按"试错+人工确认"处理 |
