# 场景目录说明

本目录存放**跨接口/业务级**测试场景（区别于 `apis/{接口}/` 的单接口参数测试）。

## 命名规范

```
SCN-{来源任务单}-{序号}_{场景简述小写下划线}.json
```

例：`SCN-7193-01_concurrent_setAutoReload.json`

## 文件结构（每个场景一个 JSON）

| 字段 | 说明 |
|---|---|
| `scenario_id` | 场景唯一 ID（SCN-7193-01） |
| `title` / `source` | 标题与出处（任务单/缺陷单号） |
| `target_api` / `verify_api` | 被测接口与复核接口 |
| `executor` | 使用的执行器（`common.concurrent.run_barrier` 等） |
| `rounds` | 多轮编排：每轮含 payloads、mode（barrier/burst）、expect_final、defect_probe |
| `pass_criteria` / `fail_criteria` | 场景级通过/失败标准 |

## 已有场景

| 场景 | 说明 | 状态 |
|---|---|---|
| `SCN-7193-01` | 1~2s 内多次调用 setAutoReload（N→Y 切换）并发，专测漏补充属性 | 待执行 |
| `SCN-7193-02` | 并发后终态一致性巡检（轮询+DB 复核） | 待执行 |

## 执行方式

场景脚本从 JSON 读取编排，调用 `common/` 执行器：

```bash
# 项目根目录
python -m scenarios.run SCN-7193-01
```

（`run.py` 入口待后续实现；当前可直接 import `common.concurrent` 手工驱动，见 `agent_sop.md` 第 6 步。）
