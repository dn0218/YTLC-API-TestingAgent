# -*- coding: utf-8 -*-
"""C4 · 统一日志查询 (幂等键 C4.ops.v1)。

用法:
  python -X utf8 _tools\\c4_logs.py                       # 全源一览(每源末3行)
  python -X utf8 _tools\\c4_logs.py --source gateway --tail 50
  python -X utf8 _tools\\c4_logs.py --source audit --tail 20 --grep kb_search
  python -X utf8 _tools\\c4_logs.py --events              # ops 事件流
  python -X utf8 _tools\\c4_logs.py --backup-manifest     # 备份台账

源清单 (卡片验收"日志可查"):
  gateway   _tools/mcp_proxy_server.log    网关 stdout (mcp-proxy 启动/请求)
  watchdog  _tools/mcp_proxy_watchdog.log  C2 watchdog (loop/respawn)
  probe     _tools/c4_task_probe.log       C4 探针任务 stdout (每分钟心跳)
  backup    _tools/c4_task_backup.log      C4 备份任务 stdout
  events    _tools/c4_ops_events.jsonl     C4 结构化事件 (rescue/unhealthy)
  audit     mcp_server/audit_logs/mcp_audit.jsonl  应用审计 (治理轮转)
  ledger    mcp_server/audit_logs/stock_ledger.jsonl  写台账 (永不清理)
  server    mcpo server 兼容日志 (mcpo 并存面)
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "_tools", "c4_ops_config.json")

SOURCES = {
    "gateway": os.path.join(ROOT, "_tools", "mcp_proxy_server.log"),
    "watchdog": os.path.join(ROOT, "_tools", "mcp_proxy_watchdog.log"),
    "probe": os.path.join(ROOT, "_tools", "c4_task_probe.log"),
    "backup": os.path.join(ROOT, "_tools", "c4_task_backup.log"),
    "events": os.path.join(ROOT, "_tools", "c4_ops_events.jsonl"),
    "audit": os.path.join(ROOT, "mcp_server", "audit_logs", "mcp_audit.jsonl"),
    "ledger": os.path.join(ROOT, "mcp_server", "audit_logs", "stock_ledger.jsonl"),
    "server": os.path.join(ROOT, "_tools", "mcpo_server.log"),
}
DESC = {
    "gateway": "网关 stdout",
    "watchdog": "C2 watchdog",
    "probe": "C4 探针任务心跳",
    "backup": "C4 备份任务",
    "events": "C4 结构化事件(rescue/unhealthy)",
    "audit": "应用审计(治理轮转)",
    "ledger": "写台账(永不清理)",
    "server": "mcpo 网关(并存)",
}


def _tail(path, n, grep=None):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    if grep:
        lines = [ln for ln in lines if grep.lower() in ln.lower()]
    return lines[-n:]


def _show(name, n, grep=None):
    path = SOURCES[name]
    lines = _tail(path, n, grep)
    size = os.path.getsize(path) if os.path.exists(path) else 0
    print(f"== {name} ({DESC[name]}) == {path}")
    if lines is None:
        print("   (not found / empty)")
    else:
        for ln in lines:
            print(f"   {ln}")
    print(f"   [{size} bytes]\n")


def main():
    args = sys.argv[1:]
    n = 50
    grep = None
    source = None
    i = 0
    while i < len(args):
        if args[i] == "--tail":
            n = int(args[i + 1]); i += 2
        elif args[i] == "--grep":
            grep = args[i + 1]; i += 2
        elif args[i] == "--source":
            source = args[i + 1]; i += 2
        elif args[i] == "--events":
            source = "events"; i += 1
        elif args[i] == "--backup-manifest":
            with open(os.path.join(ROOT, "_backup", "manifest.jsonl"),
                      encoding="utf-8") as f:
                for ln in f.read().splitlines():
                    if ln.strip():
                        print(ln)
            return 0
        else:
            i += 1

    if source:
        if source not in SOURCES:
            print(f"unknown source '{source}'; choose from: {', '.join(SOURCES)}")
            return 1
        _show(source, n, grep)
        return 0

    # 一览模式: 每源末 3 行
    for name in SOURCES:
        _show(name, 3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
