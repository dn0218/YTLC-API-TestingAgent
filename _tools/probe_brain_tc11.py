# -*- coding: utf-8 -*-
"""Agent-6: TC-11 知识入库 (shared_brain.md + task_progress.md)."""
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kit.brain import append_brain, update_progress

BRAIN_TITLE = "[TC-11] S-DAT-00020 爆炸半径补全：termination 同样命中 (Agent-6, post-rollback 回归轮)"
BRAIN_BODY = """- **API**: POST /termination (01721216780, eligibleCheck=Y 探测 与 =N 实提交均试)
- **错误特征**: resultCode=9999 / errorCode=[S-DAT-00020] "Query error"，与 21:5x 波次 TC-03/05/07/08/09/10 完全同签名
- **爆炸半径最终版**: querySubsInfo / querySubsPlanForConversion / purchaseAddon / changeMsisdn / **termination** 全挂；对照组 queryOrderHis / queryMsisdnList / reserveMsisdn 持续健康（22:04 复测仍如此）。判据：凡需订户/订购数据 JOIN 查询的路径均命中
- **🔑 重要数据勘误**: 回滚前轮的销户订单 1220955 **并未落地** —— 22:04 DB + queryOrderHis 双重确认 01721216780 仍是活跃 postpaid（Infinite Standard 12m，合约 2025-07-26 已过期，prod_state=A / acc_nbr_state=C）。TC-11 复跑无需换号
- **止损与恢复**: 处方无问题（runbook 内置 eligibleCheck=N/terminationType=1/channelId=4/无 dealerBranchCode），故障期间修改请求无意义。恢复后直接：`python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc11 01721216780`，返回非空 custOrderNo 即 PASS
- **工具沉淀**: `_tools/probe_tc11_target.py`（目标号只读预检+备选池）、`_tools/probe_tc11_recovery.py`（故障金丝雀探测）；报告 `v26_postrollback/TC-11_report.md`
"""

append_brain(BRAIN_TITLE, BRAIN_BODY)
update_progress("TC-11",
                "BLOCKED-服务端数据层故障(9999/S-DAT-00020)",
                "Y/N 全挂, 金丝雀 querySubsInfo 同挂/对照组健康; 上轮订单 1220955 未落地, 号 01721216780 仍活跃可复跑; 恢复后重放 runbook tc11; 报告 v26_postrollback/TC-11_report.md")
print("brain + progress appended OK")
