# -*- coding: utf-8 -*-
"""Append retest record to shared_brain.md + INDEX update note."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
entry = """
### [7193] 并发复测+间隔扫描（2026-12-08 第二轮，v27_retest_7193/）
- **复测结论（SCN-7193-01 R1~R4）**：R1 FAIL(缺陷复现: N后3个Y全被1012吞掉,终态N)、R2 PASS(已开启态下改额被1012拒——开启态无法直接改属性)、R3 PASS(响应/效果倒挂+疑似requestId回包交叉 ...024<->...025)、R4 FAIL(两个Success均丢失,终态N——已确认成功的写入也会丢)
- **间隔扫描（N->Y(10)->Y(20)->Y(30)，8档）**：100/300/500/700ms -> 缺陷（意图丢失,终态N）；**1000/1200ms -> PASS**（0/1012/1012/0,终态Y/30，满足"间隔1秒成功"判据）；1500/2000ms -> 灰区（N->Y切换成功但改额被2034拒,终态=最后被接受的20）
- **最长复现间隔 = 700ms**；机制：成功写操作异步落库 ~2~3s，窗口内读到旧态（1012/1013）或撞事件单（2034）；安全间隔 >=3s
- **证据**：v27_retest_7193/evidence_scn.json(63KB)+evidence_sweep.json(127KB)+summary.json，全部请求/回文含java栈；报告 [任务单7193]并发场景复测报告.docx（TA_template 格式）
- **测试号基线**：双号 Y/type2/day28/amt10 已恢复并验证 ✅
"""
with open(os.path.join(ROOT, 'shared_brain.md'), 'a', encoding='utf-8') as f:
    f.write(entry)
print('appended', len(entry))
