# -*- coding: utf-8 -*-
"""Append 7193 TRUNK findings to shared_brain.md."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
entry = """
## [7193] setAutoReload TRUNK 实测档案（2026-12-08，YTLC-TRUNK 10.26.128.14:9097）

### [7193] 响应信封：业务码在 body.result.resultCode（不在 body 顶层）
- **API**: `POST /setAutoReload`、`GET /queryAutoPaymentStatus`
- **特征**: TRUNK 返回 `{"res_code":"00000","res_message":"Operation success","result":{"resultCode":...}}`，HTTP 恒 200
- **坑**: 直接取 `body.resultCode` 恒为 None；`common/runner.biz_code()` / `common/asserts.biz_result()` 已做适配；字段路径需加 `biz.` 前缀

### [7193] ❌ 裸 enableFlag=N（无明细）触发服务端 NPE 9999
- **实测**: `{"msisdn":"011480007902","enableFlag":"N"}` -> resultCode=9999，`NullPointerException at ReloadServiceImpl.validateRequestParameters(ReloadServiceImpl.java:439)`，状态不变
- **正确姿势**: 整体关闭用 **N + `autoReloadDetailDtoList: []`（空数组）**，实测 Success 且落库生效

### [7193] 写操作落库异步 0.3~2s+（Success ≠ 立即可见）
- **实测**: 成功响应后立即查询读到旧值；0.3s~2s 后才可见；两次写间隔 <1s 时后者可能撞上前者未落库状态
- **影响**: 快速连发（用户 1~2s 连点）会触发瞬态拒绝：1012（已开启撞旧态）/1013（未开启撞旧态）/2034（事件单冲突）
- **缺陷机理（R1 复现）**: N 落库前，随后 3 个 Y 全被 1012 拒绝 -> 用户开启意图全部丢失，终态停 N（任务单7193"漏补充属性"的现代等价表现）

### [7193] 合法参数边界（实测确认）
- reloadDayofMonth **1-28**（29 报 1011 "The reload day of month should be 1-28"；存量数据 day=29 无法经 API 复原，只能用 28 替代）
- type1 的 **lowBalanceThreshold 必填**（缺 -> 1001），OpenAPI 未标注
- type 混用同请求 -> **1015**；跨请求 type 切换冲突 -> **1014**；type2 同 day 多条 -> **1016**；enableFlag 小写 'y' -> 1001（大小写敏感）
- queryAutoPaymentStatus 的 autoType 必须数字 **"1"**（传 "RELOAD" 报 1011）

### [7193] 测试号基线（执行后必须恢复）
- `011480007902`：Y + type2 day28 金额10（已恢复 ✅）
- `011480004222`：原 day29 不可达（1011），恢复为 Y + type2 day28 金额10 ✅
- 恢复流程：N+[] 全关 -> settle 至查到 N -> Y+基线明细 -> 轮询确认（见 _tools/probe_trunk_7193_restore*.py）
"""
with open(os.path.join(ROOT, 'shared_brain.md'), 'a', encoding='utf-8') as f:
    f.write(entry)
print('appended', len(entry), 'chars')
