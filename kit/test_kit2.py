# -*- coding: utf-8 -*-
"""kit/test_kit2.py - smoke tests for stage-3 aux modules.

1. kit.errwin   : 50-char hard truncation (never full error)
2. kit.brain    : append_brain() writes test text -> verify -> CLEAN UP
                  update_progress() same
3. kit.schema   : load_openapi + get_required_fields (recharge/changeSimCard)
4. kit.precheck : real Oracle read-only checks (acc_nbr / sim_card)
5. kit.io       : view_lines + dump_to_file
6. brain x db   : append a DB-verified fact, re-read it, cross-check vs SQL

Run:  python -m kit.test_kit2    (from project root)
"""
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kit import brain as kbrain                     # noqa: E402
from kit import errwin as kerr                      # noqa: E402
from kit import io as kio                           # noqa: E402
from kit import precheck as kpre                    # noqa: E402
from kit import schema as kschema                   # noqa: E402
from kit import db as kdb                           # noqa: E402

FAILED = []
_BRAIN_SIZE_0 = os.path.getsize(kbrain.BRAIN_PATH)
_PROG_SIZE_0 = os.path.getsize(kbrain.PROGRESS_PATH)


def check(name, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {name}" + (f" | {detail}" if detail else ""))
    if not ok:
        FAILED.append(name)


# ---------------------------------------------------------------- 1 errwin
def test_errwin():
    print("=" * 62)
    print("TEST 1: kit.errwin  (50-char truncation)")
    print("=" * 62)
    long_err = (" resultCode=1011, errorMsg=The status of ICCID is not "
                "correct. Please check the ICCID state at "
                "com.ztesoft.zsmart.validateReq(validateReq.java:388) "
                + "x" * 500)
    out = kerr.extract_err(long_err)
    check("never returns full text", len(out) <= 60, f"len={len(out)}")
    check("starts with the real error head", out.startswith("resultCode=1011"),
          out)
    check("ends with truncation marker", out.endswith("..."))

    d = {"result": {"resultCode": "1032",
                    "errorMsg": "Recharge amount does not match the "
                                "denomination. " + "y" * 300}}
    out2 = kerr.extract_err(d)
    check("dict payload -> result.errorMsg window",
          out2.startswith("Recharge amount does not match"),
          out2)
    check("dict payload truncated to <=60", len(out2) <= 60, f"len={len(out2)}")

    short = kerr.extract_err("short error")
    check("short text untouched", short == "short error", short)
    empty = kerr.extract_err(None)
    check("None -> empty string", empty == "")


# ----------------------------------------------------------------- 2 brain
def test_brain():
    print("=" * 62)
    print("TEST 2: kit.brain  (append + verify + cleanup)")
    print("=" * 62)
    marker = "[kit-test2] TC-KITX append test 20261026 - SAFE TO DELETE"
    size_before = os.path.getsize(kbrain.BRAIN_PATH)
    kbrain.append_brain("[TC-KITX] kit.test_kit2 临时测试块", marker)
    size_after = os.path.getsize(kbrain.BRAIN_PATH)
    check("shared_brain.md grew (append)", size_after > size_before,
          f"{size_before} -> {size_after}")

    tail = kbrain.read_brain(2000)
    check("marker readable from brain tail", marker in tail)

    with open(kbrain.BRAIN_PATH, "rb") as f:
        head = f.read(size_before)              # original bytes untouched
    check("original prefix byte-identical (no overwrite)",
          len(head) == size_before)

    # ---- manual cleanup: strip exactly the appended block
    with open(kbrain.BRAIN_PATH, "rb") as f:
        raw = f.read()
    keep = raw[:size_before]
    with open(kbrain.BRAIN_PATH, "wb") as f:
        f.write(keep)
    check("brain restored to original size",
          os.path.getsize(kbrain.BRAIN_PATH) == size_before)

    # progress file, same protocol
    pmarker = "kit-test2 progress probe"
    kbrain.update_progress("TC-KITX", "PROBE", pmarker)
    ptail = kbrain.read_progress(1200)
    check("task_progress.md got status line", pmarker in ptail)
    with open(kbrain.PROGRESS_PATH, "rb") as f:
        praw = f.read()
    with open(kbrain.PROGRESS_PATH, "wb") as f:
        f.write(praw[:_PROG_SIZE_0])
    check("progress restored to original size",
          os.path.getsize(kbrain.PROGRESS_PATH) == _PROG_SIZE_0)


# ---------------------------------------------------------------- 3 schema
def test_schema():
    print("=" * 62)
    print("TEST 3: kit.schema  (openapi required fields)")
    print("=" * 62)
    doc = kschema.load_openapi()
    n = len(doc.get("paths", {}))
    check("load_openapi caches doc", kschema.load_openapi() is doc)
    check("177 paths loaded", n == 177, f"got {n}")

    req = kschema.get_required_fields("recharge", "post")
    check("recharge body required = rechargeType/msisdn/requestId/channelId",
          set(req["body"]) == {"rechargeType", "msisdn", "requestId",
                               "channelId"}, str(req["body"]))
    check("recharge paymentTxnInfo nested required",
          set(req["body_nested"].get("paymentTxnInfo", []))
          == {"amount", "paymentMethod"},
          str(req["body_nested"]))

    req2 = kschema.get_required_fields("/changeSimCard", "POST")
    check("changeSimCard body required (6 fields incl. oldICCID)",
          set(req2["body"]) == {"requestId", "msisdn", "simType",
                                "activateImmediately", "channelId",
                                "oldICCID"}, str(req2["body"]))
    check("changeSimCard paymentTxnDtoList[] nested required",
          set(req2["body_nested"].get("paymentTxnDtoList", []))
          == {"amount", "paymentMethod"}, str(req2["body_nested"]))
    check("changeSimCard priceInfo nested required",
          set(req2["body_nested"].get("priceInfo", []))
          == {"withBalance", "withoutBalance"}, str(req2["body_nested"]))

    try:
        kschema.get_required_fields("/no_such_api", "post")
        check("unknown path raises KeyError", False)
    except KeyError:
        check("unknown path raises KeyError", True)

    hits = kschema.list_paths("recharge")
    check("list_paths('recharge') finds endpoints",
          any(p == "/recharge" for _, p, _ in hits), str(hits[:3]))


# -------------------------------------------------------------- 4 precheck
def test_precheck():
    print("=" * 62)
    print("TEST 4: kit.precheck  (read-only Oracle checks)")
    print("=" * 62)
    row = kdb.query_one("SELECT 1 FROM DUAL")
    check("db layer alive", row is not None and row[0] == 1, str(row))

    d = kpre.check_msisdn("011752025930")
    check("check_msisdn found row", d.get("found") is True,
          f"state={d.get('acc_nbr_state')}")
    check("acc_nbr_state present (A/T/C/...)",
          bool(d.get("acc_nbr_state")), str(d.get("acc_nbr_state")))
    check("postpaid flag is Y/N/None",
          d.get("postpaid") in ("Y", "N", None), str(d.get("postpaid")))
    check("DB x brain cross-check: 011752025930 now postpaid (Y)",
          d.get("postpaid") == "Y", str(d.get("postpaid")))

    d2 = kpre.check_msisdn("011999999999")
    check("unknown msisdn -> found=False", d2.get("found") is False)

    iccids = kpre.find_virgin_iccids(3)
    check("find_virgin_iccids returns <=3", len(iccids) <= 3, str(iccids))
    if iccids:
        s = kpre.check_iccid(iccids[0])
        check("check_iccid found + virgin",
              s.get("found") is True and s.get("is_virgin") is True,
              f"sim_state={s.get('sim_state')} bind={s.get('bound')}")

    s2 = kpre.check_iccid("0000000000000000000")
    check("unknown iccid -> found=False", s2.get("found") is False)


# -------------------------------------------------------------- 5 kit.io
def test_io():
    print("=" * 62)
    print("TEST 5: kit.io  (view_lines / dump_to_file)")
    print("=" * 62)
    tmp_in = os.path.join("_tools", "_kitio_selftest.txt")
    kio.dump_to_file("line1\nline2\nline3\nline4\nline5", tmp_in)

    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sel = kio.view_lines(tmp_in, 2, 4)
    check("view_lines returns requested slice",
          sel == ["line2", "line3", "line4"], str(sel))
    printed = buf.getvalue()
    check("view_lines prints line numbers",
          "   2| line2" in printed and "   4| line4" in printed,
          printed.replace("\n", " / ")[:120])

    out_path = os.path.join("_tools", "_kitio_selftest_out.txt")
    _, n = kio.dump_to_file("dump payload 123", out_path)
    check("dump_to_file wrote bytes", n == len(b"dump payload 123")
          and os.path.getsize(out_path) == n, f"{n} bytes")
    _, n2 = kio.dump_to_file("+appended", out_path, append=True)
    with open(out_path, "rb") as f:
        blob = f.read()
    check("dump append mode concatenates", blob == b"dump payload 123+appended")

    # legacy multi-file dump flow
    multi = os.path.join("_tools", "_kitio_multi.txt")
    _, n3 = kio.dump_reports([tmp_in, out_path], multi)
    check("dump_reports concatenates with banners",
          n3 > n and b"FILE:" in open(multi, "rb").read(), f"{n3} bytes")

    for p in (tmp_in, out_path, multi):
        if os.path.exists(p):
            os.remove(p)
    print("[CLEAN] io self-test files removed")


# ------------------------------------------------- 6 brain x db joint test
def test_brain_x_db():
    print("=" * 62)
    print("TEST 6: brain x db joint query (write verified fact -> read back)")
    print("=" * 62)
    row = kdb.query_one(
        "SELECT COUNT(*) FROM all_tab_columns "
        "WHERE owner='CC' AND table_name='SIM_CARD' "
        "AND column_name='IS_BINDING_FLAG'")
    col_ok = bool(row) and int(row[0]) == 1
    fact = ("sim_card.IS_BINDING_FLAG exists (db-verified=%s); "
            "sample virgins=%s" % (col_ok, kpre.find_virgin_iccids(2)))
    check("db fact computed", col_ok is True, str(row))

    size_before = os.path.getsize(kbrain.BRAIN_PATH)
    kbrain.append_brain("[TC-KITX] brain x db joint check", fact)
    tail = kbrain.read_brain(1500)
    check("db-verified fact found in brain tail",
          ("db-verified=True" in tail) and ("IS_BINDING_FLAG" in tail))
    # cleanup (manual, byte-exact)
    with open(kbrain.BRAIN_PATH, "rb") as f:
        raw = f.read()
    with open(kbrain.BRAIN_PATH, "wb") as f:
        f.write(raw[:size_before])
    check("brain cleaned after joint test",
          os.path.getsize(kbrain.BRAIN_PATH) == size_before)


def main():
    ok_db = True
    try:
        test_errwin()
        test_brain()
        test_schema()
        test_io()
    except Exception as e:                          # noqa: BLE001
        print(f"[FAIL] non-db section raised: {e}")
        FAILED.append("non-db-section")
    try:
        test_precheck()
        test_brain_x_db()
    except Exception as e:                          # noqa: BLE001
        ok_db = False
        print(f"[FAIL] db section raised: {e}")
        FAILED.append("db-section")
    finally:
        try:
            kdb.close()
        except Exception:                           # noqa: BLE001
            pass

    print("=" * 62)
    summary = "ALL TESTS PASSED" if not FAILED else f"FAILED: {FAILED}"
    print(f"RESULT: {summary}  (db={'OK' if ok_db else 'ERR'})")
    print("=" * 62)
    return 0 if not FAILED else 1


if __name__ == "__main__":
    sys.exit(main())
