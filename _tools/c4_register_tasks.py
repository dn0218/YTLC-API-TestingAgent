# -*- coding: utf-8 -*-
"""C4 · schtasks 幂等注册器 (幂等键 C4.ops.v1)。

注册两个普通计划任务 (当前用户身份, 非管理员即可 — 实探测证):
  - ApifoxMCP_HealthProbe: 每分钟探针 -> c4_probe.py --once (含即刻自愈)
  - ApifoxMCP_DailyBackup: 每日 03:30 -> c4_backup.py --run

幂等防重 (卡片红线):
  - 同名任务已存在且 TR(执行命令)与目标一致 → SKIP (不重复创建);
  - 同名任务存在但 TR 不一致 → 打印差异, 提示 --force 覆盖 (默认不动);
  - 任务不存在 → 创建;
  - 绝不重复追加 cron 行 (schtasks 天然任务名唯一)。

TR 口径: 工作目录随任务无法直接设置 -> 命令行里 cd /d 到项目根再执行,
schtasks /TR 不接受 && 连接符时使用 cmd /c "cd /d <root> && ..." 单串形式。
"""
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "tools_json_placeholder")
CONFIG_PATH = os.path.join(ROOT, "_tools", "c4_ops_config.json")


def load_cfg():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def _run(cmd, encoding=None):
    r = subprocess.run(cmd, capture_output=True, text=(encoding is None),
                       encoding=encoding)
    out = (r.stdout or "") + (r.stderr or "")
    if isinstance(out, bytes):
        out = out.decode("utf-16", errors="replace")
    return r.returncode, out


def _query_xml_raw(task_name):
    """schtasks /XML 输出是 UTF-16 (BOM); 按字节收再解 utf-16。"""
    r = subprocess.run(["schtasks", "/Query", "/TN", task_name, "/XML"],
                       capture_output=True)
    if r.returncode != 0:
        return None
    raw = r.stdout or b""
    # schtasks /XML 的坑: 声明 "UTF-16" 但实际字节常是 UTF-8 (带 \r\r\n);
    # 按 BOM 优先, 无 BOM 时看头部可打印性判定。
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    try:
        raw.decode("ascii")
        dec = raw.decode("utf-8", errors="replace")
    except UnicodeDecodeError:
        dec = raw.decode("utf-16", errors="replace")
    return dec


def get_task_actions_xml(task_name):
    """取已注册任务的 Actions XML 片段 (比对 TR 是否一致)。"""
    out = _query_xml_raw(task_name)
    if out is None:
        return None
    if out.startswith("<?xml"):
        # ET 严格校验声明编码 vs 实际字节; schtasks 的声明常撒谎 -> 剥掉首行
        out = out.split("?>", 1)[-1].lstrip("\r\n")
    try:
        root = ET.fromstring(out.encode("utf-8", errors="replace"))
        ns = {"n": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        actions = []
        for exec_el in root.findall(".//n:Exec", ns):
            cmd_el = exec_el.find("n:Command", ns)
            arg_el = exec_el.find("n:Arguments", ns)
            actions.append((cmd_el.text or "", arg_el.text or ""))
        return actions
    except ET.ParseError:
        return None


def desired_tr(cfg, kind):
    """目标 TR (cmd /c cd && python ...)。python 用绝对路径防 PATH 漂移。"""
    py = sys.executable
    if kind == "probe":
        script = "c4_probe.py --once"
        sched = ["/SC", "MINUTE", "/MO", str(cfg["probe"]["probe_interval_min"])]
    else:
        script = "c4_backup.py --run"
        sched = ["/SC", "DAILY", "/ST", cfg["backup"]["daily_time"]]
    tr = (f'cmd /c "cd /d "{ROOT}" && "{py}" -X utf8 _tools\\{script} '
          f'>> _tools\\c4_task_{kind}.log 2>&1"')
    return tr, sched


def register_one(cfg, kind, force=False):
    name = cfg["tasks"][f"{kind}_task_name"]
    tr, sched = desired_tr(cfg, kind)
    existing = get_task_actions_xml(name)
    if existing:
        cur_cmd, cur_args = existing[0]
        cur_tr = f"{cur_cmd} {cur_args}".strip()
        # 归一化比对 (XML 里的引号形态可能与注册串不同, 比对脚本与参数主体)
        def canon(s):
            return (s.replace('"', "").replace("/", "\\").lower()
                    .replace(ROOT.lower(), "")
                    .replace(sys.executable.lower(), "")
                    .replace("&amp;", "&").strip())
        if canon(cur_tr) == canon(tr):
            print(f"SKIP: task {name} already registered with identical TR.")
            return "skip"
        print(f"DIFF: task {name} TR mismatch:")
        print(f"  current : {cur_tr}")
        print(f"  desired : {tr}")
        if not force:
            print("  (not touching; pass --force to overwrite)")
            return "diff"
    cmd = ["schtasks", "/Create", "/TN", name, "/F", *sched, "/TR", tr]
    rc, out = _run(cmd)
    ok = rc == 0 and "SUCCESS" in out.upper()
    print(f"{'OK' if ok else 'FAIL'}: create {name}: {out.strip()[:120]}")
    return "created" if ok else "error"


def status_all(cfg):
    for kind in ("probe", "backup"):
        name = cfg["tasks"][f"{kind}_task_name"]
        existing = get_task_actions_xml(name)
        if existing is None:
            print(f"{kind}: task {name} NOT registered")
            continue
        rc, out = _run(["schtasks", "/Query", "/TN", name, "/FO", "LIST"])
        status = next((ln.split(":", 1)[1].strip() for ln in out.splitlines()
                       if "Status" in ln or "状态" in ln), "?")
        nxt = next((ln.split(":", 1)[1].strip() for ln in out.splitlines()
                    if "Next Run" in ln or "下次运行" in ln), "?")
        tr, _ = desired_tr(cfg, kind)
        match = "TR-match" if existing and _tr_match(existing[0], tr) else "TR-DIFF"
        print(f"{kind}: {name} registered [{status}] next={nxt} [{match}]")


def _tr_match(existing_action, desired_tr):
    cur_cmd, cur_args = existing_action
    cur_tr = f"{cur_cmd} {cur_args}".strip()
    def canon(s):
        return (s.replace('"', "").replace("/", "\\").lower()
                .replace(ROOT.lower(), "").replace(sys.executable.lower(), "")
                .strip())
    return canon(cur_tr) == canon(desired_tr)


def main():
    cfg = load_cfg()
    if "--status" in sys.argv:
        return status_all(cfg) or 0
    force = "--force" in sys.argv
    results = {}
    for kind in ("probe", "backup"):
        results[kind] = register_one(cfg, kind, force=force)
    # 注册后立即触发一次探针任务验证可执行性 (下一分钟内会自然运行)
    if results.get("probe") in ("created", "skip"):
        rc, out = _run(["schtasks", "/Run", "/TN", cfg["tasks"]["probe_task_name"]])
        print(f"probe task kickstarted: rc={rc} {out.strip()[:80]}")
    return 0 if all(v in ("created", "skip") for v in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
