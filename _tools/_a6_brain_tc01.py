# -*- coding: utf-8 -*-
"""Agent-1: append 2064 quota knowledge to shared_brain.md + progress."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.brain import append_brain, update_progress

append_brain(
    "[TC-01] 报错: resultCode=2064 / CC-S-SALES-02357 单客户订阅数超限（2026-10-26 post-rollback 轮）",
    "\n".join([
        "- **API**: POST /newConnection",
        "- **错误特征**: HTTP 200, resultCode=2064, errorCode=[CC-S-SALES-02357]",
        "- **原因分析**: 固定测试客户 custCode=104302958 名下已累计 8 个订阅"
        "（含此前 Agents 的 dummy 开户），触发 BSS 单客户订阅数配额校验。属测试数据耗尽，非请求形态回归。",
        "- **解决方案**: 换干净客户。用 `_tools/diag_2064_quota.py` 查 A-state 0 订阅客户池，"
        "实测 custCode=100028504 一次通过 → custOrderNo=1221005。",
        "- **Runbook 更新**: `TC01_prepaid.py` 新增第 3 参 cust（默认 104302958）："
        "`python _tools/runbooks/TC01_prepaid.py [plan] [amount] [custCode]`",
        "- **预防**: 每轮回归开跑前先跑 diag_2064_quota.py 复核客户名下 subs 数，优先 0 订阅客户"
        "（备选: 100028718 / 100028732 / 100028739 ...）。",
    ]),
)
update_progress("TC-01", "PASS",
                "post-rollback 轮 custOrderNo=1221005 (cust 100028504, plan 100044/49.00); "
                "首轮 2064 配额满已解锁, 见 v26_postrollback/TC-01_report.md")
print("brain+progress appended OK")
