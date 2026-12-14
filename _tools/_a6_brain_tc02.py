# -*- coding: utf-8 -*-
"""Agent-1: append TC-02 one-shot PASS knowledge + progress."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.brain import append_brain, update_progress

append_brain(
    "[TC-02] ✅ post-rollback 轮一次通过（换客户防 2064）",
    "\n".join([
        "- **API**: POST /newConnection (ch=4), plan 101442 / 50.90",
        "- **结果**: resultCode=0, custOrderNo=1221006, 客户 100028718（PASSPORT, 0 订阅）",
        "- **要点**: TC-02 与 TC-01 同骨架，2064 客户配额坑同样适用——本轮直接预防性换客户，免跑一次必然失败。",
        "- **Runbook 更新**: `TC02_postpaid.py` 同步新增第 3 参 cust（默认 104302958）："
        "`python _tools/runbooks/TC02_postpaid.py [plan] [amount] [custCode]`",
        "- **已用客户记账**: TC-01→100028504, TC-02→100028718（各 1 sub）；"
        "下轮 Agents 取客户前先跑 `_tools/diag_2064_quota.py` 复核。",
    ]),
)
update_progress("TC-02", "PASS",
                "post-rollback 轮 custOrderNo=1221006 (cust 100028718, plan 101442/50.90, 一次通过); "
                "见 v26_postrollback/TC-02_report.md")
print("brain+progress appended OK")
