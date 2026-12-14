# -*- coding: utf-8 -*-
"""Append Stage-4 (runbooks extraction/refactor) records to shared memory."""
import io
import sys

sys.path.insert(0, r"C:\Users\User\Downloads\Apifox agent")
from kit.brain import append_brain, update_progress

out = []

BRAIN = u"""### [STAGE-4] runbooks 提取与 kit 重构完成 (测试执行库)
- **产物**: `_tools/runbooks/` 9 个终极通关版本 + README.md（含 lineage 表）
- **提取来源修正（与任务提示不同处, 以报告为准）**:
  - TC-01: 用 `_tools/tc0102_run5.py`（1220992 通关版）, **非** a5_tc01_run.py
    —— 后者是报告记录在案的失败复跑(1012/1079, docx 过期 body)
  - TC-02: 用 `_tools/a5_tc02_run.py`（1220996 一次过）, **非** a5_tc02_run2.py
    （后者是顶层 newBillingAcctInfo 探针版）
  - TC-04: tc04_run.py 场景 A + TC-04报告的致命修正（**省略 dealerBranchCode**）
  - TC-07: 用 `_tools/a2_tc07_postrollback.py`（1220990 通关版, 动态选包）, 非 a4_tc07_twophase
- **重构**: 删除内联 requests/oracle_conn 连接样板, 统一 kit.api.send_request /
  kit.db.query / kit.errwin.extract_err / kit.brain; UTF-8 stdout 守卫改为幂等版
  （多 runbook 同进程互导时不得重复包装 sys.stdout, 否则 GC 关闭底层 buffer -> I/O crash）
- **冒烟**: 9/9 import OK（含 kit 依赖/无残留 requests/oracle_conn 断言）;
  TC0809 实跑: kit 传输健康, 但 querySubsPlanForConversion + querySubsInfo 服务端
  9999 S-DAT-00020 "Query error"（所有号码/所有形态, 含空 paidFlag/conversionType 键）,
  对照组 queryReloadList/queryAvailableAddon/queryMsisdnList 均 rc=0
  -> 后端数据层故障, 非重构回归。环境恢复后重跑 TC0809_conversion_etc.py 即可。"""

PROG = u"""- [STAGE-4] runbooks 提取+重构 -> DONE | 9/9 import OK; TC0809 冒烟遇后端
  9999 S-DAT-00020（环境侧, 已在 README/脚本头记录）"""

try:
    n1 = append_brain(u"[STAGE-4] runbooks 提取与 kit 重构（测试执行库）", BRAIN)
    out.append("brain appended, size=%s" % n1)
    n2 = update_progress("STAGE-4", "DONE", PROG.split("-> ", 1)[1].splitlines()[0])
    out.append("progress appended, size=%s" % n2)
except Exception as e:
    out.append("ERR: %r" % (e,))

io.open(r"C:\Users\User\Downloads\Apifox agent\_tools\runbooks\_brain_append_log.txt",
        "w", encoding="utf-8").write("\n".join(out) + "\n")
