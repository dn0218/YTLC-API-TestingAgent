# agent_sop.md — AI 测试标准操作流程（SOP v1.0）

> 适用范围：YTLC BSS（transferRest）全部接口测试任务。
> 接到任何接口测试任务，**严格按照本 SOP 顺序执行**，不得跳步。
> 配套资产：`apis/`（单接口）、`scenarios/`（业务场景）、`common/`（执行器）、`index.md`（知识库索引）。

---

## 总流程图

```
接任务 → ① 接口解析 → ② 参数推导 → ③ 判断历史 → ④ 执行与断言 → ⑤ 日志沉淀 → ⑥ 场景编排
                │                                              │
                └── OpenAPI 缺业务规则字段 → 人工确认/试错 ──┘
```

---

## 第 1 步：接口解析

1. 从 `Default module.openapi.json`（或用户提供的 openapi_index）读取目标接口：
   `paths.{path}.{method}`。
2. 提取并固化到 `apis/{接口名}/config.json`：
   - **请求体 Schema**：完整 properties 树（含嵌套数组/对象）
   - **必填字段**（`required` 数组，逐层）
   - **枚举限制**（`enum` / description 中隐含的 "1:xx, 2:xx" 编码表）
   - **响应 Schema**（断言的依据）
   - **header/query 参数**（如 Authorization）
3. 接口名 = OpenAPI `summary` 字段（如 `setAutoReload`），目录名与之一致。

> ⚠️ **OpenAPI 没写清楚的字段**（范围、联动、业务规则）：
> 一律在 config.json 中标注 `"note": "... -> 人工确认或使用默认可行值试错"`，
> 并在测试用例中置 `expect.resultCode = "unknown"`，先试探再固化为断言。
> **不得凭空编造预期值**。

## 第 2 步：参数推导

按固定组合矩阵生成 `apis/{接口名}/test_cases.json`：

| 组 | 覆盖 | 说明 |
|---|---|---|
| A 合法主路径 | 正向 happy-path | 每个 enum 值/每个主要分支至少 1 条 |
| B 必填缺失 | 逐个剥离 required 字段 | 需 `raw` 模式绕过 runner 自动补全的字段单独标注 `mode: raw` |
| C 非法值 | 枚举外值、格式错误、不存在资源 | 小写/大写、越界枚举、"abc" 金额 |
| D 边界值 | min/max、min-1、max+1 | 上下限可从配套查询接口获取（如 `queryReloadList`） |
| E 组合 | 字段联动、空数组、null | 特别是 OpenAPI 描述里的条件规则（如"Y 时明细必传"） |

推导依据优先级：**OpenAPI 显式规则 > description 隐含规则 > 业务常识 > 历史经验**。

## 第 3 步：判断历史

查询 `index.md`（知识库索引）：

- **已有历史**（`apis/{接口名}/` 存在）：
  1. 载入 `history.json` 最近 10 条作为**基线**（黄金 payload / 已知错误码）。
  2. 新一轮只跑：基线回归 + 差异增量（新枚举、新边界）。
  3. 历史里的 PASS payload 直接复用，不得重造。
- **全新接口**（`index.md` 无记录）：
  1. 开启**探索/试错模式**：先用最小合法 payload 探通（先跑 A 组 1 条）。
  2. 探通后按 B/C/D/E 组顺序展开；失败即沉淀（写入 history + shared_brain.md）。
  3. 参考 `shared_brain.md` 的历史避坑结晶（token 规则、dealerBranchCode 等）。

## 第 4 步：执行与断言

执行顺序：**A → B → C → D → E**（先通正向再攻负向）。

断言四级（全部通过才算 PASS）：

1. **HTTP 状态码**：`common.asserts.check_http`（200）
2. **业务码**：`check_result_code`（resultCode == "0" 为成功，其它为业务失败）
3. **返回值字段**：`check_field`（按 `a.b[0].c` 路径断言关键值）
4. **DB / UI 状态**（如适用）：
   - DB：`kit.db.query_one` 只读复核（如订单终态、余额变动）
   - 终态轮询：异步接口用 `common.concurrent.verify_final_state`（5 次 1s 退避）

> 断言期望值来源必须是 config.json（OpenAPI）或历史基线，未知项先试探后固化。

## 第 5 步：日志与沉淀（强制）

**无论成功失败**，每条用例执行后立即：

1. 追加写入 `apis/{接口名}/history.json`（用 `common.history.append`，含：
   `ts`（UTC ISO8601 时间戳）/ `request`（完整 payload+params）/ `response`（http_status+body+elapsed）/ `verdict`（PASS|FAIL）/ `notes`）。
2. 更新 `apis/{接口名}/test_cases.json` 对应 case 的 `verdict`。
3. **新增知识点**（新错误码、新避坑规则、Schema 修正）时同步更新 `index.md`；
   深度分析类知识追加到 `shared_brain.md`（用 `kit.brain` 带锁写入）。
4. 每轮结束在 `task_progress.md` 登记进度。

## 第 6 步：场景级编排（并发等复杂场景）

针对报告中的并发情况（1~2s 内多次修改自动充值属性）：

1. 在 `scenarios/` 定义 `SCN-*.json`（见 `scenarios/README.md` 的结构规范）。
2. 用 `common/` 的并发执行器调度：

```python
from common.concurrent import run_barrier, run_burst, verify_final_state

# R1: 3 请求同毫秒齐发
recs = run_barrier("setAutoReload", payloads)

# R2: 300ms 间隔突发（1~2s 窗口）
recs = run_burst("setAutoReload", payloads, interval_ms=300)

# 终态复核（漏补充属性检测）
final = verify_final_state(
    "queryAutoPaymentStatus",
    params={"msisdn": MSISDN, "autoType": "RELOAD"},
    expect={"autoReloadInfo.autoReloadEnabled": "Y",
            "autoReloadInfo.autoReloadDetailDtoList": "__not_none__"},
)
```

3. 场景结论也写 `history.json`（case_id 用场景号，如 `SCN-7193-01.R2`）。

---

## 约束提醒（红线）

- 命名规范：case_id `{接口缩写}-{组}{序号}`（ARL-A01）；场景 `SCN-{任务单}-{序号}`。
- `history.json` 必含：时间戳、请求参数、响应体、测试结论（Pass/Fail）四要素。
- OpenAPI 未写明的业务规则字段 → **依赖人工确认或使用默认可行值试错**，预期值置 `unknown`，禁止臆造。
- `Authorization` 用环境 token `{{token}}`；`dealerBranchCode` 一律省略（黄金规则）。
- DB 只读（SELECT）；一次性资源（MSISDN/ICCID）每轮预检。
