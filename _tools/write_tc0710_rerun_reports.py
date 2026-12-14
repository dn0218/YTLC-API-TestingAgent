# -*- coding: utf-8 -*-
"""Agent-4 rerun round: append rerun sections to TC-07/TC-10 reports, brain + progress.
All writes via python open() (write_file tool artifacts once vanished). Verify existence at end."""
import os, sys, datetime

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(_ROOT)
TS = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

TC07 = """
---

## [22:2x 复跑追加] 仍然 BLOCKED —— S-DAT-00020 未恢复（Agent-4 重试轮）

- **执行命令**: `python -X utf8 _tools/runbooks/TC07_addon.py 01493766270`（上轮 PASS 原版，未改动）
- **结果**: 仍为 `resultCode=9999 / errorCode=S-DAT-00020 "Query error"`，与 21:5x 波次完全同签名。
- **执行日志**:
  ```
  Step1 resultCode=0 addons=16   （对照组健康：queryAvailableAddon 正常返回 16 包）
  CHOSEN offerCode=5g adv RM20 50GB paid=True autoRenewal=True
  Yprobe core: {'resultCode': '9999', ...}
  N-submit resultCode=9999
  >>> TC-07 DETAIL: errorCode = [S-DAT-00020] errorDesc = [Query error...
  ```
- **守则第 3 条的一次修正尝试**（探针 `_tools/probe_tc07_canary.py`，输出 `_diag_canary.out`）:
  1. 金丝雀 `querySubsInfo`(01493766270) → 9999 S-DAT-00020（订户数据 JOIN 路径仍在故障面内）；
  2. 换用上轮成功包 `5g adv RM1 1GB` Y-probe（只查价不落单）→ 同样 9999。
  → 排除"单个包数据问题"，确认为服务端同波故障，按守则止损，不再重试。
- **环境副作用**: Y/N 均无 custOrderNo，零落单、零资金流。
- **恢复条件（不变）**: 服务端 S-DAT-00020 消失后直接重跑同一条命令即可，无需改脚本。
"""

TC10 = """
---

## [22:2x 复跑追加] 仍然 BLOCKED —— S-DAT-00020 未恢复；预约号已全部回收（Agent-4 重试轮）

- **执行命令**: `python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`（上轮 PASS 原版，未改动）
- **结果**: 前置两步健康、第三步 `changeMsisdn` 挂 `resultCode=9999 / S-DAT-00020`，与 21:5x 波次完全同签名。
- **执行日志**:
  ```
  queryMsisdnList candidates: ['011303458860', '011573157500', '011570152340']   (rc=0 健康)
  [reserveMsisdn 011303458860] resultCode=0                                       (预约健康)
  >>> TC-10 FINAL: FAIL rc=9999
  >>> TC-10 DETAIL: errorCode = [S-DAT-00020] errorDesc = [Query error...
  ```
- **守则第 3 条的一次修正尝试**（探针 `_tools/probe_tc10_retry.py`）: 利用已预约号 011303458860 直接重发 changeMsisdn → 仍 9999。确认为服务端同波故障，止损。
- **环境副作用清理（本轮新知: unreserveMsisdn 实测可用）**:
  - 本轮预约 011303458860 → `POST /unreserveMsisdn` rc=0 回收成功；
  - 上轮遗留预约 **011170200620** → 同接口 rc=0 回收成功（上轮报告第七节的遗留事项就此销账）；
  - 号码池零残留，源号 011308738770 状态无变更，下一轮可直接复用。
- **恢复条件（不变）**: 服务端 S-DAT-00020 消失后直接重跑同一条命令即可，无需改脚本。
"""

for path, sec in (("v26_postrollback/TC-07_report.md", TC07),
                  ("v26_postrollback/TC-10_report.md", TC10)):
    with open(path, "a", encoding="utf-8") as f:
        f.write(sec)

# ---- brain + progress (Rule 5) ----
sys.path.insert(0, _ROOT)
from kit.brain import append_brain, update_progress

append_brain(
    "[TC-07/TC-10] 22:2x 复跑仍 S-DAT-00020 + unreserveMsisdn 回收处方 (Agent-4 重试轮)",
    "- **复跑结论**: TC-07（queryAvailableAddon 健康/购买挂 9999）与 TC-10（reserve 健康/"
    "changeMsisdn 挂 9999）与 21:5x 波次完全同签名，服务端数据层故障未恢复。"
    "金丝雀 querySubsInfo 同挂 + 换 RM1 1GB 历史成功包 Y-probe 仍 9999 → 非单包/单号数据问题。\n"
    "- **🔑 新处方: 预约号回收** `POST /unreserveMsisdn {requestId, channelId:4, msisdn}` "
    "本环境实测可用（rc=0）。本轮已回收 011303458860（本轮新预约）+ 011170200620（上轮遗留），"
    "号码池零残留。此前 brain 只记载'弃用需 unreserveMsisdn'，本条补齐可直接重放的请求形态。\n"
    "- **恢复动作（不变）**: 故障消失后直接重跑 "
    "`python -X utf8 _tools/runbooks/TC07_addon.py 01493766270` / "
    "`python -X utf8 _tools/runbooks/TC1011_msisdn_term.py tc10 011308738770`，无需改脚本。")
update_progress("TC-07", "BLOCKED-S-DAT-00020未恢复",
                "22:2x复跑同签名; 金丝雀+换包Y-probe均9999; 零落单; 报告已追加 v26_postrollback/TC-07_report.md")
update_progress("TC-10", "BLOCKED-S-DAT-00020未恢复",
                "22:2x复跑同签名; reserve健康/提交9999; 一次重试仍9999; 新旧预约号均unreserve回收rc=0; 报告已追加 v26_postrollback/TC-10_report.md")

# ---- verify existence (handover warning: parallel movers) ----
lines = []
for p in ("v26_postrollback/TC-07_report.md", "v26_postrollback/TC-10_report.md",
          "shared_brain.md", "task_progress.md"):
    ok = os.path.isfile(p)
    tail = ""
    if ok:
        with open(p, "rb") as f:
            f.seek(max(0, os.path.getsize(p) - 200))
            tail = f.read().decode("utf-8", errors="replace").replace("\n", " ")[:100]
    lines.append("%s | exists=%s | size=%d | tail~ %s" % (p, ok, os.path.getsize(p) if ok else -1, tail))
with open("_tools/_report_verify.out", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("done")
