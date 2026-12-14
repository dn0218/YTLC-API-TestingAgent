# -*- coding: utf-8 -*-
"""Agent-1: append DB double-check findings for TC-01/02 to shared_brain.md."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.brain import append_brain, update_progress

append_brain(
    "[TC-01/TC-02] DB 复核证据 + CRM.cust_order 列名勘误（2026-10-26 post-rollback 轮）",
    "\n".join([
        "- **复核脚本**: `_tools/_a6_dbcheck_tc0102.py`（只读，两单通用，可复用于后续订单查询）",
        "- **列名勘误（重要）**: `CRM.cust_order` 主键列是 `cust_order_nbr` / `order_state`，"
        "历史脑图写的 `nbr` / `state` 不存在（ORA-00904）。order_item 关联同用 `c.cust_order_id`。",
        "- **落库证据**: 1221005 → (G, accept 22:12:48) + item 1221651 / dummy MSISDN 0008324000829 / offer 1304；"
        "1221006 → (G, accept 22:15:58) + item 1221652 / dummy MSISDN 0008324003282 / offer 1310。",
        "- **终态观察**: 本轮 newConnection 单 ~4 分钟后仍为 G（受理中），G→C 迁移慢于历史轮；"
        "属异步合法中间态，PASS 判定以 resultCode=0 + 落库闭环为准。",
        "- **已用客户记账**: TC-01→100028504(1 sub), TC-02→100028718(1 sub)；"
        "干净客户池用 `_tools/diag_2064_quota.py` 实时查。",
    ]),
)
update_progress("TC-01/02-DBCHECK", "DONE",
                "cust_order/order_item 落库闭环 (均 G 异步); 列名 cust_order_nbr/order_state 勘误已入脑图")
print("brain+progress appended OK")
