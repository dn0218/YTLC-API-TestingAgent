# -*- coding: utf-8 -*-
"""[7193] Part-2 concurrency RE-TEST with full request/response evidence capture.

Phase A: SCN-7193-01 R1~R4 full re-run (exact payloads + raw responses saved)
Phase B: interval sweep N->Y->Y->Y (defect trigger) at 100/300/500/700/1000/1200/1500/2000 ms
         PASS at interval X = final state == last accepted request intent (Y, type1, amount 30)
         defect reproducible = final enabled=N / detail missing / stale amount
Phase C: restore baselines of both MSISDNs

Evidence: v27_retest_7193/evidence_scn.json, evidence_sweep.json, summary.json
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kit import api as kit_api
from common.runner import call_api
from common.concurrent import run_barrier

kit_api.BASE_URL = "http://10.26.128.14:9097/api/transferRest"

M = "011480007902"
M2 = "011480004222"
OUT_DIR = os.path.join(ROOT, "v27_retest_7193")
os.makedirs(OUT_DIR, exist_ok=True)

CHAN = "4"
BASELINE_7902 = {"autoReloadType": "2", "reloadAmount": "10", "reloadDayofMonth": "28"}
BASELINE_4222 = {"autoReloadType": "2", "reloadAmount": "10", "reloadDayofMonth": "28"}


# ---------------------------------------------------------------- helpers
def q_state(m):
    r = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": CHAN,
        "msisdn": m, "autoType": "1"})
    try:
        res = (r.json().get("result") or {})
    except Exception:
        res = {}
    return {"http_status": r.status_code, "body": r.json() if r.status_code == 200 else {"_raw": r.text[:500]},
            "autoReloadInfo": res.get("autoReloadInfo")}


def q_rec(m):
    """query with full rec for evidence."""
    r = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": CHAN,
        "msisdn": m, "autoType": "1"})
    return {"op": "GET queryAutoPaymentStatus autoType=1",
            "request": {"requestId": r.request.url.split("requestId=")[1].split("&")[0] if "requestId=" in (r.request.url or "") else "?",
                        "channelId": CHAN, "msisdn": m, "autoType": "1"},
            "http_status": r.status_code, "body": r.json(), "elapsed_ms": int(r.elapsed.total_seconds() * 1000)}


def call_set(payload):
    rec = call_api("setAutoReload", payload)
    return rec


def enabled(info):
    return (info or {}).get("autoReloadEnabled")


def details(info):
    return (info or {}).get("autoReloadDetailDtoList") or []


def settle_until(m, pred, tries=8, gap=1.0):
    """poll query until pred(info) true; returns (ok, last_qrec, polls)."""
    polls = []
    for i in range(tries):
        qr = q_rec(m)
        polls.append(qr)
        info = qr["body"].get("result", {}).get("autoReloadInfo")
        if pred(info):
            return True, qr, polls
        time.sleep(gap)
    return False, polls[-1], polls


def ensure_enabled_y(m, baseline_detail):
    """pre-condition: make sure state is enabled=Y (settle)."""
    qr = q_rec(m)
    info = qr["body"].get("result", {}).get("autoReloadInfo")
    if enabled(info) == "Y":
        return None  # already Y
    rec = call_set({"msisdn": m, "enableFlag": "Y", "autoReloadDetailDtoList": [baseline_detail]})
    ok, _, polls = settle_until(m, lambda i: enabled(i) == "Y", tries=8)
    return {"restore_call": rec, "polls": polls, "ok": ok}


# ---------------------------------------------------------------- timed burst
def timed_burst(payloads, interval_ms):
    """absolute-schedule sequential dispatch, gaps == interval_ms."""
    out = []
    t0 = time.time()
    for i, p in enumerate(payloads):
        if i:
            target = t0 + i * interval_ms / 1000.0
            if target > time.time():
                time.sleep(target - time.time())
        disp = (time.time() - t0) * 1000
        rec = call_set(p)
        rec["seq"] = i
        rec["dispatch_ms"] = round(disp)
        rec["dispatch_gap_ms"] = round(disp - (out[-1]["dispatch_ms"] if out else 0))
        out.append(rec)
    wall = (time.time() - t0) * 1000
    print("  [burst] %d reqs interval=%sms wall=%.0fms dispatch_gaps=%s" % (
        len(payloads), interval_ms, wall, [r["dispatch_gap_ms"] for r in out]))
    return out


def fmt_req(p, rid_map):
    return p


# ---------------------------------------------------------------- Phase A
def phase_a():
    print("=" * 70)
    print("PHASE A: SCN-7193-01 full re-run (R1~R4)")
    ev = {"scenario": "SCN-7193-01", "msisdn": M, "rounds": []}

    # --- R1 burst N->Y->Y->Y @500ms
    print("\n[R1] N->Y->Y->Y burst @500ms")
    p1 = [
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "N", "autoReloadDetailDtoList": []},
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "Y", "autoReloadDetailDtoList": [
             {"autoReloadType": "1", "reloadAmount": "10", "lowBalanceThreshold": "10"}]},
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "Y", "autoReloadDetailDtoList": [
             {"autoReloadType": "1", "reloadAmount": "20", "lowBalanceThreshold": "10"}]},
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "Y", "autoReloadDetailDtoList": [
             {"autoReloadType": "1", "reloadAmount": "30", "lowBalanceThreshold": "10"}]},
    ]
    recs = timed_burst(p1, 500)
    time.sleep(5)
    okf, fq, polls = settle_until(M, lambda i: enabled(i) in ("Y", "N") and (
        enabled(i) == "N" or (details(i) and details(i)[0].get("reloadAmount") in ("10", "20", "30"))), tries=6)
    final_info = fq["body"].get("result", {}).get("autoReloadInfo")
    amt = (details(final_info) or [{}])[0].get("reloadAmount")
    verdict = "PASS" if (enabled(final_info) == "Y" and amt == "30") else "FAIL(DEFECT)"
    print("  [final] enabled=%s amount=%s -> %s" % (enabled(final_info), amt, verdict))
    ev["rounds"].append({"round": "R1", "design": "N->Y(10)->Y(20)->Y(30) @500ms burst",
                         "requests": [{"dispatch_ms": r["dispatch_ms"], "gap_ms": r["dispatch_gap_ms"],
                                       "payload": p, "http_status": r.get("http_status"),
                                       "response": r.get("body"), "elapsed_ms": r.get("elapsed_ms")}
                                      for p, r in zip(p1, recs)],
                         "final_query": fq, "final_info": final_info, "verdict": verdict})

    # --- R2 barrier Y,Y,Y
    print("\n[R2] Y,Y,Y barrier (3 threads)")
    pre = ensure_enabled_y(M, BASELINE_7902)
    p2 = [{"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
           "enableFlag": "Y", "autoReloadDetailDtoList": [
               {"autoReloadType": "1", "reloadAmount": str(a), "lowBalanceThreshold": "10"}]}
          for a in (10, 20, 30)]
    recs2 = run_barrier("setAutoReload", p2)
    time.sleep(5)
    okf, fq2, polls2 = settle_until(M, lambda i: enabled(i) == "Y", tries=6)
    final2 = fq2["body"].get("result", {}).get("autoReloadInfo")
    amt2 = (details(final2) or [{}])[0].get("reloadAmount")
    v2 = "PASS" if enabled(final2) == "Y" and amt2 in ("10", "20", "30") else "FAIL(DEFECT)"
    print("  [final] enabled=%s amount=%s -> %s" % (enabled(final2), amt2, v2))
    ev["rounds"].append({"round": "R2", "design": "Y(10)/Y(20)/Y(30) barrier simultaneous",
                         "pre_restore": pre,
                         "requests": [{"payload": p, "http_status": r.get("http_status"),
                                       "response": r.get("body"), "elapsed_ms": r.get("elapsed_ms")}
                                      for p, r in zip(p2, recs2)],
                         "final_query": fq2, "final_info": final2, "verdict": v2})

    # --- R3 barrier N || Y
    print("\n[R3] N+[] || Y type1 barrier")
    pre = ensure_enabled_y(M, BASELINE_7902)
    p3 = [
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "N", "autoReloadDetailDtoList": []},
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "Y", "autoReloadDetailDtoList": [
             {"autoReloadType": "1", "reloadAmount": "10", "lowBalanceThreshold": "10"}]},
    ]
    recs3 = run_barrier("setAutoReload", p3)
    time.sleep(5)
    okf, fq3, polls3 = settle_until(M, lambda i: enabled(i) in ("Y", "N"), tries=6)
    final3 = fq3["body"].get("result", {}).get("autoReloadInfo")
    v3 = "PASS" if enabled(final3) in ("Y", "N") and (
        enabled(final3) == "N" or details(final3)) else "FAIL(DEFECT)"
    print("  [final] enabled=%s -> %s" % (enabled(final3), v3))
    ev["rounds"].append({"round": "R3", "design": "N+[] and Y type1 simultaneous barrier",
                         "pre_restore": pre,
                         "requests": [{"payload": p, "http_status": r.get("http_status"),
                                       "response": r.get("body"), "elapsed_ms": r.get("elapsed_ms")}
                                      for p, r in zip(p3, recs3)],
                         "final_query": fq3, "final_info": final3, "verdict": v3})

    # --- R4 burst N->Y(d1)->N->Y(d15) @400ms
    print("\n[R4] N->Y(day1)->N->Y(day15) burst @400ms")
    pre = ensure_enabled_y(M, BASELINE_7902)
    p4 = [
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "N", "autoReloadDetailDtoList": []},
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "Y", "autoReloadDetailDtoList": [
             {"autoReloadType": "2", "reloadAmount": "10", "reloadDayofMonth": "1"}]},
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "N", "autoReloadDetailDtoList": []},
        {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
         "enableFlag": "Y", "autoReloadDetailDtoList": [
             {"autoReloadType": "2", "reloadAmount": "10", "reloadDayofMonth": "15"}]},
    ]
    recs4 = timed_burst(p4, 400)
    time.sleep(5)
    okf, fq4, polls4 = settle_until(M, lambda i: enabled(i) in ("Y", "N"), tries=6)
    final4 = fq4["body"].get("result", {}).get("autoReloadInfo")
    day = (details(final4) or [{}])[0].get("reloadDayofMonth")
    v4 = "PASS" if (enabled(final4) == "Y" and day in ("1", "15")) else "FAIL(DEFECT)"
    print("  [final] enabled=%s day=%s -> %s" % (enabled(final4), day, v4))
    ev["rounds"].append({"round": "R4", "design": "N->Y(day1)->N->Y(day15) @400ms burst",
                         "pre_restore": pre,
                         "requests": [{"dispatch_ms": r["dispatch_ms"], "gap_ms": r["dispatch_gap_ms"],
                                       "payload": p, "http_status": r.get("http_status"),
                                       "response": r.get("body"), "elapsed_ms": r.get("elapsed_ms")}
                                      for p, r in zip(p4, recs4)],
                         "final_query": fq4, "final_info": final4, "verdict": v4})

    with open(os.path.join(OUT_DIR, "evidence_scn.json"), "w", encoding="utf-8") as f:
        json.dump(ev, f, ensure_ascii=False, indent=1)
    print("\n[Phase A done] -> evidence_scn.json")
    return ev


# ---------------------------------------------------------------- Phase B
def phase_b():
    print("=" * 70)
    print("PHASE B: interval sweep on defect trigger N->Y(10)->Y(20)->Y(30)")
    intervals = [100, 300, 500, 700, 1000, 1200, 1500, 2000]
    ev = {"design": "N+[] -> Y type1(10) -> Y type1(20) -> Y type1(30), varying dispatch interval; "
                    "PASS = final (Y, amount 30); DEFECT = enabled N / detail missing / stale amount",
          "msisdn": M, "trials": []}
    for iv in intervals:
        print("\n[sweep] interval=%dms" % iv)
        pre = ensure_enabled_y(M, BASELINE_7902)
        ps = [
            {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
             "enableFlag": "N", "autoReloadDetailDtoList": []},
            {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
             "enableFlag": "Y", "autoReloadDetailDtoList": [
                 {"autoReloadType": "1", "reloadAmount": "10", "lowBalanceThreshold": "10"}]},
            {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
             "enableFlag": "Y", "autoReloadDetailDtoList": [
                 {"autoReloadType": "1", "reloadAmount": "20", "lowBalanceThreshold": "10"}]},
            {"requestId": kit_api.gen_request_id(), "channelId": CHAN, "msisdn": M,
             "enableFlag": "Y", "autoReloadDetailDtoList": [
                 {"autoReloadType": "1", "reloadAmount": "30", "lowBalanceThreshold": "10"}]},
        ]
        recs = timed_burst(ps, iv)
        time.sleep(5)
        okf, fq, polls = settle_until(M, lambda i: enabled(i) in ("Y", "N"), tries=6)
        final = fq["body"].get("result", {}).get("autoReloadInfo")
        amt = (details(final) or [{}])[0].get("reloadAmount")
        codes = [str(((r.get("body") or {}).get("result") or {}).get("resultCode")) for r in recs]
        verdict = "PASS" if (enabled(final) == "Y" and amt == "30") else "DEFECT"
        print("  codes=%s final enabled=%s amount=%s -> %s" % (codes, enabled(final), amt, verdict))
        # normalize for next round
        post = None
        if enabled(final) != "Y":
            post = ensure_enabled_y(M, BASELINE_7902)
        ev["trials"].append({"interval_ms": iv, "gaps": [r["dispatch_gap_ms"] for r in recs],
                             "codes": codes,
                             "requests": [{"dispatch_ms": r["dispatch_ms"], "gap_ms": r["dispatch_gap_ms"],
                                           "payload": p, "http_status": r.get("http_status"),
                                           "response": r.get("body"), "elapsed_ms": r.get("elapsed_ms")}
                                          for p, r in zip(ps, recs)],
                             "final_query": fq, "final_info": final,
                             "verdict": verdict, "post_normalize": bool(post)})
        with open(os.path.join(OUT_DIR, "evidence_sweep.json"), "w", encoding="utf-8") as f:
            json.dump(ev, f, ensure_ascii=False, indent=1)
    defect_ivs = [t["interval_ms"] for t in ev["trials"] if t["verdict"] == "DEFECT"]
    ev["max_repro_interval_ms"] = max(defect_ivs) if defect_ivs else None
    ev["min_pass_interval_ms"] = min([t["interval_ms"] for t in ev["trials"] if t["verdict"] == "PASS"] or [None])
    with open(os.path.join(OUT_DIR, "evidence_sweep.json"), "w", encoding="utf-8") as f:
        json.dump(ev, f, ensure_ascii=False, indent=1)
    print("\n[Phase B done] defect intervals=%s max_repro=%s min_pass=%s" % (
        defect_ivs, ev["max_repro_interval_ms"], ev["min_pass_interval_ms"]))
    return ev


# ---------------------------------------------------------------- Phase C
def phase_c():
    print("=" * 70)
    print("PHASE C: restore baselines")
    for m, b in ((M, BASELINE_7902), (M2, BASELINE_4222)):
        call_set({"msisdn": m, "enableFlag": "N", "autoReloadDetailDtoList": []})
        ok1, _, _ = settle_until(m, lambda i: enabled(i) == "N", tries=6)
        call_set({"msisdn": m, "enableFlag": "Y", "autoReloadDetailDtoList": [b]})
        ok2, fq, _ = settle_until(m, lambda i: any(
            d.get("reloadDayofMonth") == b["reloadDayofMonth"] for d in details(i)), tries=8)
        print("  %s restore ok=%s" % (m, ok1 and ok2))


if __name__ == "__main__":
    a = phase_a()
    b = phase_b()
    phase_c()
    summary = {
        "phaseA": [{"round": r["round"], "verdict": r["verdict"]} for r in a["rounds"]],
        "phaseB": [{"interval_ms": t["interval_ms"], "verdict": t["verdict"]} for t in b["trials"]],
        "max_repro_interval_ms": b["max_repro_interval_ms"],
        "min_pass_interval_ms": b["min_pass_interval_ms"],
    }
    with open(os.path.join(OUT_DIR, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print("\nALL DONE ->", OUT_DIR)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
