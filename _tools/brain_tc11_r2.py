# -*- coding: utf-8 -*-
"""Agent-6 round2: append TC-11 recovery PASS record to shared_brain.md."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.brain import append_brain, update_progress

TITLE = "[TC-11] ✅ 恢复轮 PASS (post-rollback2)"

BODY = """### [TC-11] ✅ 恢复轮 PASS: 干净备选号一次受理, 原版 runbook 零修改 (Agent-6, post-rollback2)
- **执行**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 0008313000000`（与 BLOCKED 轮同命令形态，仅换目标号）
- **结果**: custOrderNo=**1221042**（orderItemNo=2026102701221683），订单落地 CRM.cust_order=G（10-27 16:56 受理），
  order_item acc_nbr=0008313000000 / offer 1313；queryOrderHis rc=0 订单在列 → "受理即 PASS"标准达成
- **目标号选择处方（本轮验证）**: 上轮 00109 卡单号 01721216780 本轮复查 **1220955 仍 G 态未消化（24h+）**，继续禁用；
  干净池 = postpaid + 合约过期 + prod_state=A + acc_nbr_state=C + **在途订单 0 行**（用
  `_tools/probe_tc11_r2_precheck.py` 一键体检：subs/acc_nbr/used_res/prod/acct JOIN，勿用 CRM.subs 之类不存在口径，
  subs 表无 subs_state 列）。0008313000xxx 系 14 个 YTLH Zoom LTE（2018 到期）全部可用，本轮消费 0000，余 13 个。
- **恢复定性**: 上轮 9999/S-DAT-00020 端点退化已消失；上轮 0008123456 的 CC-S-SALES-00007 属故障波次噪声，
  非号码问题。上轮"换新号直接重放、无需改脚本"预案成立。
- **遗留观察**: 1221042 当前 G 属异步合法中间态（本轮 G→C 迁移普遍变慢），后续轮可复查迁 C + acc_nbr 转 T 作附加证据。
- **工具沉淀**: _tools/probe_tc11_r2_precheck.py（卡单+备选池+在途订单预检）、probe_tc11_r2_verify.py（订单落地双重复核）。
- **报告**: v26_postrollback2/TC-11_report.md（本轮 PASS 报告 + 上轮 BLOCKED 报告附录保留）
- **TC-11 本环境 PASS 流水**: 1220955(上轮,G卡单) → **1221042(本轮受理)**"""

size = append_brain(TITLE, BODY)
print("brain appended, size =", size)

size2 = update_progress("TC-11", "PASS",
                        "post-rollback2 恢复轮 | custOrderNo=1221042 (0008313000000, 受理即PASS) | "
                        "报告 v26_postrollback2/TC-11_report.md | 卡单1220955未消化, 01721216780续禁")
print("progress appended, size =", size2)
