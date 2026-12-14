# -*- coding: utf-8 -*-
"""Agent-6: TC-11 BLOCKED 心得写入 shared_brain.md + 进度看板."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.brain import append_brain, update_progress

size = append_brain(
    "[TC-11] ❌ BLOCKED：termination 端点退化 9999 + 卡单号 00109 噪声 + 🔑1220955 落地勘误 (Agent-6, post-rollback 夜航轮)",
    r"""
- **API**: POST /termination (eligibleCheck=N 实提交 ×2, =Y probe ×1)
- **结果**: 01721216780 → 9999/[POST-CUSTOMERCARE-00109]（新错误码，全库无记录）；换备选号
  0008123456 → 9999/[CC-S-SALES-00007]（通用兜底）。两号 DB 前置均健康（postpaid/合约过期/活跃）。
  按"报错截前50字符→改1次→仍失败即 BLOCKED"守则止损。**本轮零副作用**（CRM.cust_order 今日 0 新订单）。
- **🔑 重要勘误**: 上轮"销户订单 1220955 未落地"是误判！实查 `CRM.cust_order`：
  cust_order_nbr=1220955, **order_state='G', accept=10-26 15:48**，item 同 G —— 该销户单
  卡死 G 态 7+ 小时（21:5x S-DAT-00020 波次打挂异步 worker 后未恢复的典型残留）。
  当时误判原因：① queryOrderHis 返回 `order 1220955 None None` 其实就是这张单（status 映射 None≠无单）；
  ② DB 探针口径未命中 CRM schema。
- **00109 处方**: POST-CUSTOMERCARE-00109 仅在"已有在途销户订单"的号码上出现（实提交与
  Y-probe 同签名）→ 高度疑似销户重复订单防护。**01721216780 在 1220955 消化前禁用作销户目标**。
- **金丝雀误区**: queryOrderHis/querySubsInfo 健康 ≠ termination 可用（本轮对照组全绿照样 9999）。
  真正有效的恢复验证只有：对备选号发一次实提交。
- **恢复动作（无需改脚本）**: 金丝雀+`_tools/probe_0008123456_precheck.py`（改 MS 常量）预检活跃
  且无在途订单后，直接 `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 <新号>`，
  非空 custOrderNo 即 PASS。备选池：0008123456（已试 1 次 00007，再失败即弃）、
  0008313000000/10/.../70（YTLH Zoom LTE 4Mbps，2018 到期，未试）。
- **工具沉淀**: _tools/probe_00109_diag.py（DB四类证据+Y-probe）、probe_1220955_order.py（卡单铁证）、
  probe_0008123456_precheck.py（备选号预检模板）、probe_00109_sideeffect.py（副作用清点）。
- **报告**: v26_postrollback2/TC-11_report.md
""")

print("brain size:", size)

size2 = update_progress("TC-11", "BLOCKED",
    "| termination 端点退化: 卡单号01721216780→9999/00109(订单1220955卡G,勘误:该单实已落地15:48), "
    "备选0008123456→9999/00007; 零副作用; 恢复=换新号直接重放runbook; 详见 v26_postrollback2/TC-11_report.md")
print("progress size:", size2)
