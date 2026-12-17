# -*- coding: utf-8 -*-
"""R4: crmapi 层持久 tail 监听 (SOP 步骤1, ssh3=crmapi 用户)。

tail -F crmapiService.log + crmapiSql.log (与开发日志同构的两文件),
本地落盘 _tools/crmapi_live_tail.txt, stop 文件终止。

用法:
  start: python -X utf8 _tools\\crmapi_live_tail.py start   (另开终端)
  stop : python -X utf8 _tools\\crmapi_live_tail.py stop

人类测试工程师等价命令 (Linux 终端直接复制):
  ssh crmapi@10.26.128.6 "tail -n 0 -F /web/crmapi/r13/logs/crmapi/crmapiService.log /web/crmapi/r13/logs/crmapi/crmapiSql.log" > local_logs.txt 2>&1 &
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import paramiko  # noqa: E402
from oracle_conn_kit.oracle_conn import decrypt_value  # noqa: E402

CFG = json.load(open(os.path.join(ROOT, "config_ocs.json"),
                     encoding="utf-8"))
SSH = CFG["ssh3"]

OUT_LOG = os.path.join(ROOT, "_tools", "crmapi_live_tail.txt")
MARKER = os.path.join(ROOT, "_tools", "crmapi_live_tail.marker.json")
STOPF = os.path.join(ROOT, "_tools", "crmapi_live_tail.stop")
FILES = ("/web/crmapi/r13/logs/crmapi/crmapiService.log "
         "/web/crmapi/r13/logs/crmapi/crmapiSql.log")


def main():
    cmd = f"tail -n 0 -F {FILES} 2>&1"
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(SSH["host"], username=decrypt_value(SSH["username"]),
                password=decrypt_value(SSH["password"]),
                timeout=15, banner_timeout=15, auth_timeout=15)
    chan = cli.get_transport().open_session()
    chan.settimeout(0.0)
    chan.exec_command(cmd)

    _, out, _ = cli.exec_command(f"stat -c '%n %s' {FILES}", timeout=15)
    stat_out = out.read().decode("utf-8", "replace").strip()
    marker = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
              "cmd": cmd, "file_sizes": stat_out}
    json.dump(marker, open(MARKER, "w", encoding="utf-8"), indent=2)
    print(f"[tail] started at {marker['ts']}")
    print(f"[tail] baseline sizes:\n{stat_out}")

    if os.path.exists(STOPF):
        os.remove(STOPF)

    with open(OUT_LOG, "wb") as f:
        f.write(f"\n===== CRMAPI LIVE TAIL START {marker['ts']} =====\n"
                .encode())
        f.write(f"baseline: {stat_out}\n".encode())
        while True:
            if os.path.exists(STOPF):
                f.write(b"\n===== CRMAPI LIVE TAIL STOP (stop file) =====\n")
                break
            got = b""
            while chan.recv_ready():
                chunk = chan.recv(65536)
                if chunk:
                    got += chunk
            if got:
                f.write(got)
                f.flush()
            if chan.exit_status_ready() and not chan.recv_ready():
                f.write(b"\n===== CRMAPI LIVE TAIL STOP (channel exit) =====\n")
                break
            time.sleep(0.5)
    chan.close()
    cli.close()
    print(f"\n[tail] stopped, log -> {OUT_LOG}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stop":
        open(STOPF, "w").write("stop")
        print("stop file written")
    else:
        main()
