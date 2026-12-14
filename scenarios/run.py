# -*- coding: utf-8 -*-
"""场景执行入口：python -m scenarios.run SCN-7193-01 --msisdn 011480007902 [--rounds R1,R2] [--dry-run]

从 scenarios/*.json 读取编排，用 common.concurrent 执行器调度，
结果写回 apis/setAutoReload/history.json（case_id=场景号.轮次号）。

TRUNK 实测约定（任务单 7193）：
- 环境 http://10.26.128.14:9097/api/transferRest（YTLC-TRUNK）
- 响应信封 {res_code, result:{resultCode}}，业务码用 runner.biz_code 取
- 写操作落库异步（0.3~2s+），每轮结束后 settle 轮询终态
- 终态断言用 biz.autoReloadInfo.* 路径（asserts.check_field / check_detail）
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.asserts import check_detail, check_field  # noqa: E402
from common.concurrent import run_barrier, run_burst  # noqa: E402
from common.history import append, make_entry  # noqa: E402
from common.runner import biz_code, call_api, now_iso  # noqa: E402
from kit import api as kit_api  # noqa: E402

# YTLC-TRUNK（用户指定测试环境）
kit_api.BASE_URL = "http://10.26.128.14:9097/api/transferRest"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCN_DIR = os.path.join(ROOT, "scenarios")
API_DIR = os.path.join(ROOT, "apis", "setAutoReload")


def load_scenario(sid: str) -> dict:
    for fn in os.listdir(SCN_DIR):
        if fn.startswith(sid) and fn.endswith(".json"):
            with open(os.path.join(SCN_DIR, fn), encoding="utf-8") as f:
                return json.load(f)
    raise SystemExit(f"scenario {sid} not found in {SCN_DIR}")


def query_state(msisdn: str) -> dict:
    """queryAutoPaymentStatus autoType=1 -> autoReloadInfo（信封适配）。"""
    rec = call_api("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": kit_api.CHANNEL_YES_SHOP,
        "msisdn": msisdn, "autoType": "1"})
    body = rec.get("body") or {}
    res = body.get("result") or {}
    return res.get("autoReloadInfo") or {}


def check_final_expect(msisdn: str, fe: dict) -> tuple[bool, str]:
    """按轮次 final_expect 断言终态（settle 后轮询 5 次 x1s）。

    fe: {"enabled": "Y"|"N"|..., "detail_type": "1",
         "detail_field": "reloadAmount", "detail_expect": "30"|"ANY_OF_REQUESTS",
         "no_intermediate": true}
    """
    settle = fe  # alias
    for attempt in range(1, 6):
        info = query_state(msisdn)
        enabled = info.get("autoReloadEnabled")
        ok_enabled = (settle.get("enabled") in ("ANY_OF_REQUESTS", None)
                      or enabled == settle.get("enabled"))
        ok_detail = True
        detail_msg = ""
        dt = settle.get("detail_type")
        if dt:
            lst = info.get("autoReloadDetailDtoList") or []
            hits = [d for d in lst if str(d.get("autoReloadType")) == str(dt)]
            if not hits:
                ok_detail = False
                detail_msg = f"detail type={dt} 缺失（漏补充属性?）: {json.dumps(info, ensure_ascii=False)[:180]}"
            else:
                fld, exp = settle.get("detail_field"), settle.get("detail_expect")
                if fld and exp and exp != "ANY_OF_REQUESTS":
                    actual = hits[0].get(fld)
                    if actual != exp:
                        ok_detail = False
                        detail_msg = f"detail[{dt}].{fld}={actual!r} != {exp!r}（旧值覆盖?）"
        if ok_enabled and ok_detail:
            return True, f"enabled={enabled} detail_ok"
        time.sleep(1.0)
    return False, f"enabled={enabled} {detail_msg}"


def main() -> None:
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    sid = args[0]
    dry = "--dry-run" in args
    msisdn = None
    if "--msisdn" in args:
        msisdn = args[args.index("--msisdn") + 1]
    only_rounds = None
    if "--rounds" in args:
        only_rounds = args[args.index("--rounds") + 1].split(",")

    scn = load_scenario(sid)
    print(f"[scn] {scn['scenario_id']} - {scn['title']}")
    print(f"[env] {scn.get('env', kit_api.BASE_URL)}  msisdn={msisdn}")
    results = []
    for rnd in scn["rounds"]:
        if only_rounds and rnd["round_id"] not in only_rounds:
            continue
        payloads = []
        for p in rnd["payloads"]:
            q = json.loads(json.dumps(p))
            q.setdefault("msisdn", msisdn or "{{test_msisdn}}")
            payloads.append(q)
        mode = rnd.get("mode", "barrier")
        print(f"\n[round] {rnd['round_id']} {rnd['name']} mode={mode} n={len(payloads)}")
        if dry:
            for p in payloads:
                print("  payload:", json.dumps(p, ensure_ascii=False))
            continue
        if mode == "barrier":
            recs = run_barrier(scn["target_api"], payloads)
        else:
            recs = run_burst(scn["target_api"], payloads,
                             interval_ms=rnd.get("interval_ms", 500))
        for rec in recs:
            body = rec.get("body") or {}
            code = biz_code(rec)
            verdict = "PASS" if (rec.get("http_status") == 200 and code == "0") else "FAIL"
            entry = make_entry(f"{scn['scenario_id']}.{rnd['round_id']}",
                               rec, verdict, notes=rnd.get("defect_probe", ""))
            append(API_DIR, entry)
            print(f"  -> req {verdict} http={rec.get('http_status')} code={code} "
                  f"msg={str((body.get('result') or {}).get('resultMsg'))[:60]}")
        # settle + 终态断言
        settle_ms = rnd.get("settle_ms", 4000)
        print(f"  [settle] {settle_ms}ms 后轮询终态...")
        time.sleep(settle_ms / 1000.0)
        if msisdn and rnd.get("final_expect"):
            ok_final, msg = check_final_expect(msisdn, rnd["final_expect"])
            print(f"  [final] {'PASS' if ok_final else 'FAIL'} - {msg}")
            results.append((rnd["round_id"], ok_final, msg))
            append(API_DIR, make_entry(
                f"{scn['scenario_id']}.{rnd['round_id']}.final",
                {"ts": now_iso(), "request": {"msisdn": msisdn},
                 "http_status": 200, "body": {"final_state": query_state(msisdn)}},
                "PASS" if ok_final else "FAIL", notes=msg))
        elif not msisdn:
            print("  [final] 跳过（未指定 --msisdn，无法查终态）")

    print("\n===== scenario summary =====")
    for rid, okf, msg in results:
        print(f"  {rid}: {'PASS' if okf else 'FAIL'}  {msg}")
    if results:
        n_fail = sum(1 for _, okf, _ in results if not okf)
        print(f"[defect] {'未复现' if n_fail == 0 else f'复现 {n_fail} 轮终态异常 -> 漏补充属性/状态覆盖'}")


if __name__ == "__main__":
    main()
