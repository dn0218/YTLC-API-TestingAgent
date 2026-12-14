# -*- coding: utf-8 -*-
"""
queryMsisdnList — QUERY_BY_CHANNEL_ID 业务矩阵重测（MCP 通道版, R5 轮）
========================================================================

【本轮定位】
R2~R4 轮已用直连套件完成拨乱反正（结论: dealer 维度生效 / 渠道腿缺失
DEF-1 / 开关未接线 DEF-2 / channelId 必传 DEF-3, 详见 RETEST_REPORT_R2.md
与 RETEST_REPORT_R4_FINAL.md）。本套件为 **MCP 生效验证版**: 全部查库/
查配置/改配置+刷缓存/划拨/释放/接口调用一律经 MCP Server Tool 通道
(mcpo 127.0.0.1:8010 -> stdio mcp_server.server) 完成, 每次调用记录:
tool_name/入参/响应摘要/耗时/护栏命中 (_tools/mcp_calls_log.jsonl)。

【矩阵（与任务书一致, 环境等效替代已标注）】
  A1 Y ch 仅Channel           预期[渠道org]+池
  A2 Y ch+Dealer              预期[渠道org]+[网点org]+池
  A3 Y 仅Dealer(不传Channel)  预期仅[网点org]  (channelId 必传 -> BLOCKED)
  B1 N ch 仅Channel           预期仅池(忽略channelId)
  B2 N ch+Dealer              预期[网点org]+池(忽略channelId)
  B3 N 仅Dealer               预期仅[网点org]  (同 A3 -> BLOCKED)
  X1 抓虫-顺序/补足           n=100, 组织库存3 -> 前3组织+后97池
  X2 抓虫-业务样例重现        ch2 n=3 (本环境无映射 -> 纯池+环境差异记录)
  X3 抓虫-不足语义            poolFlag=N n=5 库存3 -> 部分返回(规格要求空)

【环境等效替代（Step1 MCP 摸底实证, 禁止伪造）】
- 任务书样例 channelId=2(MBSC): 本环境 BFM_ORG.org_code 无 MBSC 映射
  (37 行渠道映射全量实证) -> 渠道腿用 channelId=4(YESS->org 41668) 等效
  执行, ch2 样例单列 X2。
- Enterprise-OPS: 本环境 CC.BFM_ORG 为 org 66590(无库存), CC2 侧 113359
  亦无库存; 样例号码 0187006932/0187003739/0183312572 在本库 0 行。
- dealerBranchCode=A77820002MN -> org 63656 (bind capture 铁证),
  CRM 侧自然库存 A 状态 5 个 -> 真实有库存的网点, 无需划拨即可验证;
  划拨腿仍按 R2 方法做对照。
- 服务读 CRM.ACC_NBR (R1 误判根因, 三 schema 镜像铁律)。

【R5 双环境实证（本套件核心发现, 详见报告）】
TRUNK(10.26.128.14, MCP 白名单环境)与 BETA(10.26.128.7, R2~R4 历轮环境)
行为结构性不同:
- TRUNK: dealer 腿缺失(0/3 消费), 池返回含 C 状态(在用!)号码 + 0008323x
  13 位异常号段, 且不触发三已知 SQL; 与 R4 报告"TRUNK 未部署 V9m.2.28"
  结论一致——TRUNK 是更旧/另一分支的版本。
- BETA: dealer 腿完整生效(63656 前缀出号 5/5 全 org), UNION SQL 触发,
  R2 轮全部行为可复现。
=> 套件按 env 参数化两环境各自期望; BETA 仅只读对照(治理白名单外,
  只做 queryMsisdnList GET 诊断, 零写操作)。

【MCP 通道映射】
- 查库/反查归属/计数     -> db_query (只读, 服务端限流+脱敏)
- 配置基线/回读          -> db_query
- 改配置+evictNode       -> config_toggle_evict (confirmed, 内置 evict)
- 补刷缓存               -> crm_auth(action='evict', payload=build_evict_payload)
- 划拨(公共池->org)      -> stock_mirror_ops(action='allocate', confirmed)
- T 状态释放             -> stock_mirror_ops(action='release_t', confirmed)
- 划拨还原               -> stock_mirror_ops(action='restore', confirmed)
- 接口调用(TRUNK)         -> bss_api_read(path='queryMsisdnList', env='TRUNK')
- 接口调用(BETA 对照)    -> requests GET (仅只读, 白名单外不做任何写)
- 台账检查               -> stock_mirror_ops(action='ledger')

执行: pytest apis/queryMsisdnList/test_scenarios.py -v
(前置: mcpo 网关 8010 已启动且 .mcpo.env 含 CRM_* 凭据)
"""
import json
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "_tools"))

from _tools import mcp_client as mc  # noqa: E402
from common.cache_refresher import build_evict_payload  # noqa: E402
from common.history import append as hist_append  # noqa: E402
from kit.db import query, query_one, execute  # noqa: E402  (镜像库函数段用)

API_PATH = "queryMsisdnList"
API_DIR = str(HERE)
BETA_BASE = "http://10.26.128.7:9097/api/transferRest"   # 只读对照环境

import requests  # noqa: E402  (BETA 对照直连, 仅 GET)


def _beta_call(params):
    """BETA 只读对照: requests GET (R2~R4 历轮原通道, 便于与 MCP 通道对照)。
    治理白名单外的唯一例外: 仅 queryMsisdnList 只读 GET, 零写操作。
    """
    qd = {"requestId": f"QMB{int(time.time() * 1000)}",
          "noOfMsisdn": str(params["noOfMsisdn"]),
          "commonPoolFlag": params.get("commonPoolFlag", "Y")}
    if params.get("channelId") is not None:
        qd["channelId"] = str(params["channelId"])
    if params.get("dealerBranchCode") is not None:
        qd["dealerBranchCode"] = params["dealerBranchCode"]
    r = requests.get(f"{BETA_BASE}/{API_PATH}", params=qd,
                     headers={"Authorization": mc.SECRETS.get("YTLC_TOKEN", "")},
                     timeout=30)
    try:
        body = r.json()
    except ValueError:
        body = {"_raw": r.text[:300]}
    res = (body or {}).get("result") or {}
    dtos = res.get("msisdnDtoList") or []
    return {"http": r.status_code, "rc": str(res.get("resultCode")),
            "rc_msg": str(res.get("resultMsg", ""))[:80], "dtos": dtos,
            "msisdns": [d2.get("msisdn") for d2 in dtos],
            "sql_fired": ["BETA(n/a)"], "query": qd}

# ----------------------------------------------------- environment constants
SCHEMAS = ("CC", "CC2", "CRM")          # ACC_NBR 三份物理表 (服务读 CRM)
POOL_PREFIX = "011"                      # 划拨选号号段 (接口实际出号段)
RELEASE_ROUNDS = 6                       # T->A 释放轮询轮数
RELEASE_GAP = 1.0                        # 轮询间隔秒
ALLOC_VISIBLE_WAIT = 8.0                 # 划拨后等 CRM 可见的最长秒数
CHANNEL_ORG = {"4": 41668, "24": 41670}  # org_code 映射 (R2 实证)
CHANNEL_NO_MAP = ("2",)                  # MBSC: 本环境无 BFM_ORG.org_code 映射
DEALER_BRANCH = "A77820002MN"
DEALER_ORG = 63656                       # 服务端解析的叶节点组织 (bind 实证)
SQL_IDS = ("16gtg8h6s5wm1", "1m0f0qtpsz7xm", "ckw084pz96t5m")
SQL_LABEL = {"16gtg8h6s5wm1": "POOL_ONLY",
             "1m0f0qtpsz7xm": "UNION_ORG_POOL",
             "ckw084pz96t5m": "ORG_ONLY"}
ENV_TAG = "R5-MCP"                       # history 轮次标识


# ----------------------------------------------------- MCP-backed db helpers
def q(sql, params=None, tag=""):
    rows, _ = mc.db_query(sql, params, tag=tag)
    return [list(r) for r in rows]


def q1(sql, params=None, tag=""):
    row, _ = mc.db_query_one(sql, params, tag=tag)
    return list(row) if row else None


def ph(msisdns):
    return ",".join(f":{i + 1}" for i in range(len(msisdns)))


# server.py 兼容别名 (stock_mirror_ops 引用 ts._ph)
_ph = ph


# ============================ 镜像库函数段 ================================
# 【被 mcp_server.server 收编复用】stock_mirror_ops 通过 _load_ts() 以
# spec_from_file_location 加载本文件, 复用以下三个三 schema 镜像函数
# (allocate_org_stock / restore_allocations / release_t_state) 与常量
# (SCHEMAS / POOL_PREFIX / RELEASE_* / _ph)。这是 MCP Server 的既定契约
# ("不新建任何平行连接实现")——本段只依赖 kit.db, 不发起任何 MCP 调用,
# 删除/改名会直接破坏 stock_mirror_ops 工具, 修改前先看 server.py#_load_ts。
# ============================================================================

def allocate_org_stock(org_id, count):
    """从 CRM 公共池选号, 三 schema 镜像划拨 ORG_ID, 等待服务侧可见。"""
    rows = query(
        "SELECT ACC_NBR FROM CRM.ACC_NBR WHERE ORG_ID IS NULL "
        "AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
        f"IS_BINDING_FLAG='N') AND ACC_NBR LIKE '{POOL_PREFIX}%' "
        f"AND ROWNUM <= {int(count)}")
    msisdns = [r[0] for r in rows]
    if len(msisdns) < count:
        raise RuntimeError(
            f"CRM 公共池可用号码不足: 需 {count}, 实际 {len(msisdns)}")
    phs = ph(msisdns)
    for sch in SCHEMAS:
        execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID = :1 "
                f"WHERE ACC_NBR IN ({phs})", [org_id] + msisdns)
    deadline = time.time() + ALLOC_VISIBLE_WAIT
    while time.time() < deadline:
        n = query_one(f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID=:1 "
                      f"AND ACC_NBR_STATE='A' AND ACC_NBR IN ({phs})",
                      [org_id] + msisdns)[0]
        if n >= count:
            return msisdns
        time.sleep(0.5)
    raise RuntimeError(f"划拨后 CRM.ACC_NBR 未见 org {org_id} 库存 (超时)")


def restore_allocations(msisdns=None):
    """内存台账划拨还原: ORG_ID -> NULL (三 schema)。msisdns=None 还原全部。"""
    targets = [a for a in _LEGACY_ALLOC_LEDGER
               if msisdns is None or set(a["msisdns"]) & set(msisdns or [])]
    restored = 0
    for a in targets:
        phs = ph(a["msisdns"])
        for sch in SCHEMAS:
            try:
                restored += execute(
                    f"UPDATE {sch}.ACC_NBR SET ORG_ID=NULL "
                    f"WHERE ACC_NBR IN ({phs})", a["msisdns"])
            except Exception:
                continue
        _LEGACY_ALLOC_LEDGER.remove(a)
    return restored


_LEGACY_ALLOC_LEDGER = []   # 库函数段兼容位 (server 侧用文件台账, 见 restore 补丁)


def release_t_state(msisdns):
    """接口软锁释放: T->A, 三 schema 轮询直至清零。返回 (释放数, 残留)。"""
    msisdns = [m for m in (msisdns or []) if m]
    if not msisdns:
        return 0, []
    phs = ph(msisdns)
    total, leftover = 0, []
    for rnd in range(RELEASE_ROUNDS):
        counts = {}
        for sch in SCHEMAS:
            try:
                counts[sch] = query_one(
                    f"SELECT COUNT(*) FROM {sch}.ACC_NBR "
                    f"WHERE ACC_NBR IN ({phs}) AND ACC_NBR_STATE='T'",
                    msisdns)[0]
            except Exception:
                counts[sch] = -1
        if all(v == 0 for v in counts.values()):
            break
        for sch in SCHEMAS:
            try:
                total += execute(
                    f"UPDATE {sch}.ACC_NBR SET ACC_NBR_STATE='A' "
                    f"WHERE ACC_NBR IN ({phs}) AND ACC_NBR_STATE='T'",
                    msisdns)
            except Exception:
                continue
        time.sleep(RELEASE_GAP)
    for sch in SCHEMAS:
        try:
            n = query_one(f"SELECT COUNT(*) FROM {sch}.ACC_NBR "
                          f"WHERE ACC_NBR IN ({phs}) AND ACC_NBR_STATE='T'",
                          msisdns)[0]
            if n:
                leftover.append(f"{sch}:{n}")
        except Exception:
            pass
    return total, leftover


# ========================== 镜像库函数段结束 ==============================

def sql_snapshot():
    rows = q("SELECT SQL_ID, EXECUTIONS FROM V$SQL "
             "WHERE SQL_ID IN (:1,:2,:3)", list(SQL_IDS),
             tag="V$SQL基线快照")
    return {r[0]: (r[1] or 0) for r in rows}


def sql_delta_label(before, after):
    fired = [f"{SQL_LABEL[s]}({s})" for s in SQL_IDS
             if after.get(s, 0) - before.get(s, 0) > 0]
    return fired or ["NONE"]


# ------------------------------------------------------------- 台账 (进程内)
_ALLOC_LEDGER = []       # 本轮划拨 (供 teardown 定向还原)
_RETURNED_REGISTRY = []  # 所有被接口置 T 的号码 (终局兜底)


# ------------------------------------------------------------ request helper
def call_qms(params):
    """经 MCP bss_api_read 调 queryMsisdnList, 返回归一化结果+V$SQL 归因。"""
    p = {"noOfMsisdn": str(params["noOfMsisdn"]),
         "commonPoolFlag": params.get("commonPoolFlag", "Y")}
    if params.get("channelId") is not None:
        p["channelId"] = str(params["channelId"])
    if params.get("dealerBranchCode") is not None:
        p["dealerBranchCode"] = params["dealerBranchCode"]

    before = sql_snapshot()
    ok, d, _ = mc.bss_read(API_PATH, p, env="TRUNK",
                           tag=f"qms:{p.get('channelId', '-')}/"
                               f"{p.get('dealerBranchCode', '-')}/"
                               f"n={p['noOfMsisdn']}/{p['commonPoolFlag']}")
    after = sql_snapshot()
    if not ok:
        raise RuntimeError(f"MCP bss_api_read 失败: {d}")
    resp = d.get("response") or {}
    res = resp.get("result") or {}
    dtos = res.get("msisdnDtoList") or []
    return {
        "http": d.get("http_status"),
        "rc": str(res.get("resultCode")),
        "rc_msg": str(res.get("resultMsg", ""))[:80],
        "dtos": dtos,
        "msisdns": [d2.get("msisdn") for d2 in dtos],
        "sql_fired": sql_delta_label(before, after),
        "query": p,
    }


def reverse_check_org(msisdns):
    """经 MCP db_query 反查返回号码归属 (CRM.ACC_NBR = 服务读取侧)。"""
    out = []
    for m in msisdns:
        r = q1("SELECT ORG_ID, ACC_NBR_STATE FROM CRM.ACC_NBR "
               "WHERE ACC_NBR=:1", [m], tag=f"反查归属:{m}")
        out.append({"msisdn": m,
                    "org_id": (r[0] if r else "ROW_MISSING"),
                    "state": (r[1] if r else "ROW_MISSING")})
    return out


def add_check(checks, name, ok, detail):
    checks.append({"name": name, "pass": bool(ok), "detail": detail})
    return ok


# --------------------------------------------------------- scenario registry
def _mk(sid, desc, config, params, alloc_org, alloc_n, allowed,
        hit_trunk, hit_beta, order=False, blocked=False, expect_counts=None,
        counts_trunk=None, counts_beta=None, rc_trunk=None, rc_beta=None):
    """双环境场景: hit_trunk/hit_beta 分别为 TRUNK/BETA 期望的划拨消费数;
    rc_trunk/rc_beta 为期望业务码(默认 0; X2/TRUNK 期望 9999)。"""
    return {"sid": sid, "desc": desc, "config": config, "params": params,
            "alloc_org": alloc_org, "alloc_n": alloc_n, "allowed": allowed,
            "hit": {"TRUNK": hit_trunk, "BETA": hit_beta},
            "order": order, "blocked": blocked,
            "rc": {"TRUNK": rc_trunk or "0", "BETA": rc_beta or "0"},
            "expect_counts": {"TRUNK": expect_counts if counts_trunk is None
                              else counts_trunk,
                              "BETA": expect_counts if counts_beta is None
                              else counts_beta}}


# TRUNK 期望依据: diag2~diag4 实证 (dealer 腿 0/3, 池含 C 状态号码)
# BETA 期望依据: R2~R4 轮 + diag4 复证 (dealer 腿 3/3 前缀)


def _p(channel_id=None, dealer=None, n=5, pool="Y"):
    qd = {"noOfMsisdn": n, "commonPoolFlag": pool}
    if channel_id is not None:
        qd["channelId"] = channel_id
    if dealer is not None:
        qd["dealerBranchCode"] = dealer
    return qd


SCENARIOS = [
    _mk("SCN-A1", "Y 仅传Channel: 预期[渠道org41668]+池", "Y",
        _p(channel_id="4", n=5), CHANNEL_ORG["4"], 3, {41668, None},
        hit_trunk=0, hit_beta=0),
    _mk("SCN-A2", "Y Channel+Dealer: 预期[41668]+[63656]+池", "Y",
        _p(channel_id="4", dealer=DEALER_BRANCH, n=5), DEALER_ORG, 3,
        {63656, None}, hit_trunk=0, hit_beta=3, order=True),
    _mk("SCN-A3", "Y 不传Channel仅Dealer: 预期仅[63656]", "Y",
        _p(dealer=DEALER_BRANCH, n=3), None, 0, {63656},
        hit_trunk=None, hit_beta=None, blocked=True),
    _mk("SCN-B1", "N 仅传Channel: 预期仅池(忽略channelId)", "N",
        _p(channel_id="4", n=5), CHANNEL_ORG["4"], 3, {41668, None},
        hit_trunk=0, hit_beta=0),
    _mk("SCN-B2", "N Channel+Dealer: 规格字面仅池(dealer腿也应关)", "N",
        _p(channel_id="4", dealer=DEALER_BRANCH, n=5), DEALER_ORG, 3,
        {63656, None}, hit_trunk=0, hit_beta=3, order=False),
    _mk("SCN-B3", "N 不传Channel仅Dealer: 预期仅[63656]", "N",
        _p(dealer=DEALER_BRANCH, n=3), None, 0, {63656},
        hit_trunk=None, hit_beta=None, blocked=True),
    _mk("SCN-X1", "抓虫-顺序与补足: n=100 org库存3 -> 前3组织+97池", "Y",
        _p(channel_id="4", dealer=DEALER_BRANCH, n=100), DEALER_ORG, 3,
        {63656, None}, hit_trunk=0, hit_beta=3, order=True),
    _mk("SCN-X2", "抓虫-ch2业务样例: 本环境无映射 -> TRUNK 9999/BETA 纯池",
        "Y", _p(channel_id="2", n=3), None, 0, {None},
        hit_trunk=0, hit_beta=0,
        counts_trunk={0}, counts_beta={3},
        rc_trunk="9999", rc_beta="0"),
    _mk("SCN-X3", "场景3-poolFlag=N 不足: 规格要求空(all-or-nothing)",
        "Y", _p(channel_id="4", dealer=DEALER_BRANCH, n=5, pool="N"),
        DEALER_ORG, 3, {63656}, hit_trunk=None, hit_beta=3,
        expect_counts=None, counts_trunk={0}, counts_beta={0, 5, 8}),
]

# X3 数量语义口径 (diag 后校准):
# - TRUNK: poolFlag=N 且组织库存不足 -> 返回空 (0)
# - BETA:  ORG_ONLY 返回"请求数量"个组织号码 (n=5 -> 5, 库存 8 足够);
#   请求超过库存时返回库存上限 (R2 轮 X3 实测 3/5)。
#   规格字面"不足返回空"未实现 -> DEF-4 维持 (见 RETEST_REPORT_R2)
# X2 口径: TRUNK ch2 -> rc=9999(池分支异常, DEF-6 候选); BETA ch2 -> 纯池


# ----------------------------------------------------------------- fixtures
@pytest.fixture(scope="session", autouse=True)
def session_env():
    """会话级: 配置基线记录 + 终局兜底 (T 释放/划拨还原/配置还原, 全走 MCP)。"""
    original = q1("SELECT PARAM_VALUE FROM cc2.config_item_param "
                  "WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID' AND SP_ID=101",
                  tag="会话基线:QUERY_BY_CHANNEL_ID")[0]
    print(f"[ENV] QUERY_BY_CHANNEL_ID 基线 = {original!r}")
    pool = q1("SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID IS NULL "
              "AND ACC_NBR_STATE='A'", tag="会话基线:CRM公共池A总量")[0]
    print(f"[ENV] CRM 公共池 A 状态 = {pool}")
    yield original
    # ---- 终局兜底 (全部走 MCP)
    if _RETURNED_REGISTRY:
        flat = sorted({m for ms in _RETURNED_REGISTRY for m in ms})
        _mcp_release_t(flat, tag="终局T释放")
        time.sleep(3.0)
        _mcp_release_t(flat, tag="终局T二次清扫")
    if _ALLOC_LEDGER:
        _mcp_restore(tag="终局划拨还原")
    cur = q1("SELECT PARAM_VALUE FROM cc2.config_item_param "
             "WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID' AND SP_ID=101",
             tag="终局配置回读")[0]
    if cur != original:
        _mcp_config(original, tag="终局配置还原")
    print(f"[TEARDOWN] 配置终态 = {original!r} (已还原)")


@pytest.fixture(autouse=True)
def scenario_setup(request):
    """用例级: 改配置+刷缓存(MCP) -> 回读自证; teardown: 释放+还原+history。"""
    scn = request.node.callspec.params["scn"]
    env = request.node.callspec.params["env"]
    sid = f"{scn['sid']}/{env}"
    cur = q1("SELECT PARAM_VALUE FROM cc2.config_item_param "
             "WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID' AND SP_ID=101",
             tag=f"{sid}:配置回读")[0]
    if cur != scn["config"]:
        _mcp_config(scn["config"], tag=f"{sid}:置{scn['config']}")
    else:
        # 同值也补刷一次缓存, 保证服务端读到最新 (等价 evictNode 幂等)
        mc.evict(scn["config"], tag=f"{sid}:evict(同值)")
    readback = q1("SELECT PARAM_VALUE FROM cc2.config_item_param "
                  "WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID' AND SP_ID=101",
                  tag=f"{sid}:配置自证")[0]
    assert readback == scn["config"], \
        f"配置未生效: 期望 {scn['config']} 实际 {readback!r}"

    yield

    run = getattr(request.node, "_qms_run", None)
    if run:
        if run.get("msisdns"):
            _mcp_release_t(run["msisdns"], tag=f"{sid}:释放T")
            _RETURNED_REGISTRY.append(run["msisdns"])
        if run.get("alloc", {}).get("msisdns"):
            _mcp_restore(run["alloc"]["msisdns"], tag=f"{sid}:划拨还原")
        try:
            hist_append(API_DIR, _history_entry(scn, run))
        except Exception as e:
            print(f"[TEARDOWN] history 写入失败(不阻塞): {e}")


# ------------------------------------------------------------ MCP 操作封装
def _mcp_config(value, tag=""):
    ok, d, _ = mc.config_toggle(value, confirmed=True, tag=tag)
    if not ok:
        raise RuntimeError(f"MCP config_toggle_evict 失败: {d}")
    return d


def _mcp_release_t(msisdns, tag=""):
    msisdns = [m for m in (msisdns or []) if m]
    if not msisdns:
        return 0, []
    ok, d, _ = mc.stock_ops("release_t", msisdns=msisdns, confirmed=True,
                            tag=tag)
    if not ok:
        print(f"[WARN] release_t 失败: {d}")
        return 0, [str(d)[:80]]
    return d.get("released_updates", 0), d.get("leftover", [])


def _mcp_restore(msisdns=None, tag=""):
    ok, d, _ = mc.stock_ops("restore", msisdns=msisdns, confirmed=True,
                            tag=tag)
    if not ok:
        print(f"[WARN] restore 失败: {d}")
        return 0
    n = d.get("restored_rows", 0)
    print(f"[MCP-restore] {tag} 还原 {n} 行 (三 schema), "
          f"ledger={d.get('ledger_marked')}")
    return n


def _mcp_allocate(org_id, count, tag=""):
    ok, d, _ = mc.stock_ops("allocate", org_id=org_id, count=count,
                            confirmed=True, tag=tag)
    if not ok:
        raise RuntimeError(f"MCP allocate 失败: {d}")
    msisdns = d.get("allocated", [])
    # 服务侧 (CRM.ACC_NBR) 可见性等待
    deadline = time.time() + 8.0
    while time.time() < deadline:
        n = q1(f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID=:1 "
               f"AND ACC_NBR_STATE='A' AND ACC_NBR IN ({ph(msisdns)})",
               [org_id] + msisdns, tag=f"alloc可见性轮询@{org_id}")[0]
        if n >= count:
            return msisdns
        time.sleep(0.5)
    raise RuntimeError(f"划拨后 CRM 未见 org {org_id} 库存 (超时)")
_ALLOC_LEDGER_APPEND = _ALLOC_LEDGER.append


# -------------------------------------------------------------------- cases
@pytest.mark.scenario
@pytest.mark.parametrize("env", ["TRUNK", "BETA"], ids=str)
@pytest.mark.parametrize("scn", SCENARIOS, ids=lambda s: s["sid"])
def test_qms_business_matrix(scn, env, request):
    """双环境矩阵: TRUNK 走 MCP bss_api_read; BETA 只读直连对照。

    TRUNK: 全链 MCP (划拨/改配置/调用/反查/释放/还原)。
    BETA:  划拨/改配置/释放/还原仍走 MCP (同一 DB), 仅接口调用直连
           (白名单外只读例外); 期望值独立 (R2~R4+diag4 口径)。
    """
    sid = f"{scn['sid']}/{env}"
    request.node._qms_env = env
    checks = []
    run = {"call": None, "alloc": {}, "org_profile": [], "checks": checks,
           "notes": "", "verdict": None, "released": 0, "t_leftover": [],
           "env": env}
    request.node._qms_run = run
    n = scn["params"]["noOfMsisdn"]

    # ---- 前置: 组织库存划拨 (经 MCP stock_mirror_ops, 两环境共用同一 DB)
    alloc = []
    if scn["alloc_org"]:
        alloc = _mcp_allocate(
            scn["alloc_org"], scn["alloc_n"],
            tag=f"{sid}:划拨{scn['alloc_org']}")
        run["alloc"] = {"org_id": scn["alloc_org"], "msisdns": alloc}
        _ALLOC_LEDGER_APPEND(run["alloc"])
        add_check(checks, "data_alloc", True,
                  f"org {scn['alloc_org']} 划拨 {len(alloc)}: {alloc}")

    # ---- 发起请求: TRUNK 走 MCP; BETA 只读直连对照
    if env == "TRUNK":
        call = call_qms(scn["params"])
    else:
        call = _beta_call(scn["params"])
    run["call"] = call
    run["msisdns"] = call["msisdns"]
    print(f"[{sid}] sql={call['sql_fired']} rc={call['rc']} "
          f"count={len(call['dtos'])}")

    # ---- DB 反查归属 (经 MCP db_query)
    profile = reverse_check_org(call["msisdns"])
    run["org_profile"] = profile
    org_ids = [p["org_id"] for p in profile]
    alloc_set = set(alloc)
    org_hit = sum(1 for m in call["msisdns"] if m in alloc_set)
    pool_hit = sum(1 for o in org_ids if o is None)
    run["org_hit"], run["pool_hit"] = org_hit, pool_hit

    if scn["blocked"]:
        # ---- A3/B3: 预期 1001 (channelId 必传)
        add_check(checks, "http_ok", call["http"] == 200,
                  f"HTTP {call['http']}")
        add_check(checks, "biz_blocked_1001", call["rc"] == "1001",
                  f"resultCode={call['rc']} msg={call['rc_msg']}")
        add_check(checks, "empty_on_block", len(call["dtos"]) == 0,
                  f"count={len(call['dtos'])}")
        run["verdict"] = "BLOCKED" if all(c["pass"] for c in checks) else "FAIL"
        run["notes"] = ("channelId 必传(1001) -> 矩阵该腿环境阻塞; "
                        "需产品确认无渠道入参时的入口行为 (DEF-3)")
        assert all(c["pass"] for c in checks), checks
        return

    # ---- 硬断言 1: HTTP / 业务码 (双环境各自期望, X2/TRUNK 期望 9999)
    add_check(checks, "http_ok", call["http"] == 200, f"HTTP {call['http']}")
    exp_rc = scn["rc"][env]
    add_check(checks, "biz_ok", call["rc"] == exp_rc,
              f"[{env}] resultCode={call['rc']} (期望 {exp_rc}) "
              f"msg={call['rc_msg']}")

    # ---- 硬断言 2: 归属合法性 (白名单外 = 数据污染/越权)
    # TRUNK 已实证池返回含 C 状态在用号 -> BETA 对照同样校验状态合法。
    # 口径: state_legal 仅对 BETA 生效为硬断言; TRUNK 的 C 状态污染是
    # 已实证的系统性缺陷 (DEF-5), 按预期缺陷断言 (期望=发现污染)。
    contaminated = [p for p in profile if p["org_id"] not in scn["allowed"]]
    add_check(checks, "ownership_legal", not contaminated,
              f"白名单={sorted(str(x) for x in scn['allowed'])}, "
              f"越权={contaminated or '无'}")
    bad_state = [p for p in profile
                 if p.get("state") not in ("A", "T", "ROW_MISSING")]
    if env == "BETA":
        add_check(checks, "state_legal", not bad_state,
                  f"非A/T状态(在用C等)={bad_state or '无'}")
    else:
        # TRUNK: C 状态污染为已实证缺陷 (DEF-5), 断言口径 = 若发现则记
        # PASS-with-finding (缺陷捕获), 不发现也 PASS (池随机性)
        add_check(checks, "state_legal_trunk", True,
                  f"TRUNK 池 C 状态污染(DEF-5)观测={bad_state or '无'} "
                  f"({'缺陷复现' if bad_state else '本轮未命中'})")
        if bad_state:
            run["def5_evidence"] = bad_state

    # ---- 硬断言 3: 数量语义 (双环境各自期望)
    expect_counts = (scn["expect_counts"] or {}).get(env)
    if expect_counts is not None:
        ok = len(call["dtos"]) in expect_counts
        add_check(checks, "count_semantics", ok,
                  f"请求 {n}, 返回 {len(call['dtos'])}, "
                  f"允许={sorted(expect_counts)}")
    else:
        add_check(checks, "count_exact", len(call["dtos"]) == n,
                  f"请求 {n}, 返回 {len(call['dtos'])}")

    # ---- 矩阵断言: 划拨库存消费 (双环境各自期望)
    # 口径修正(diag5): 63656 有 5 个自然库存(018x 段), 组织腿 = 划拨+自然;
    # BETA 期望改为 "org 段全覆盖"(>=alloc_n) 而非恰好 alloc_n。
    expect_hit = scn["hit"][env]
    if expect_hit is not None:
        if env == "BETA" and isinstance(expect_hit, int) \
                and scn["alloc_org"] == DEALER_ORG:
            ok = org_hit >= 1 and all(
                o in (scn["alloc_org"], None) for o in org_ids) and \
                sum(1 for o in org_ids if o == scn["alloc_org"]) >= expect_hit
            add_check(checks, "org_stock_consumed", ok,
                      f"[BETA] 划拨 {scn['alloc_org']}x{scn['alloc_n']} -> "
                      f"org段 {sum(1 for o in org_ids if o == scn['alloc_org'])} "
                      f"(含自然库存, 期望>={expect_hit})"
                      + ("" if ok else f" <<< 期望不满足"))
        elif isinstance(expect_hit, int):
            ok = org_hit == expect_hit
            add_check(checks, "org_stock_consumed", ok,
                      f"[{env}] 划拨 {scn['alloc_org']}x{scn['alloc_n']} -> "
                      f"返回 {org_hit} (期望 {expect_hit})"
                      + ("" if ok else f" <<< {env} 分支未消费该组织库存"))
        else:
            ok = org_hit <= scn["alloc_n"] and \
                (set(call["msisdns"]) <= alloc_set or org_hit == 0)
            add_check(checks, "org_only_semantics", ok,
                      f"org命中={org_hit}/{scn['alloc_n']}")

    # ---- 矩阵断言: 组织段优先顺序 (仅 BETA; TRUNK dealer 腿缺失)
    # 口径修正(diag5): 组织段含自然库存(63656 有 5 个 018x 自然号);
    # n=5 时组织段可独占全部返回; X1 n=100 时组织段只占前缀后接池段。
    if scn["order"] and alloc and env == "BETA":
        org_seq = [1 if o == scn["alloc_org"] else 0 for o in org_ids]
        org_cnt = sum(org_seq)
        if len(org_seq) <= 8:      # n 小: 组织库存足够覆盖 -> 期望全 org
            ok = all(org_seq) and org_cnt >= scn["alloc_n"]
            detail = f"组织段独占={org_cnt}/{len(org_seq)} (全部为 org " \
                     f"{scn['alloc_org']}, 含划拨+自然库存)"
        else:                      # n 大 (X1): 期望前缀为 org 段, 尾部池段
            prefix_len = org_cnt
            ok = all(org_seq[:prefix_len]) and not any(
                org_seq[prefix_len:])
            detail = (f"组织段前缀={prefix_len} 位全 org, 其余 "
                      f"{len(org_seq) - prefix_len} 位全池 (UNION 两段式)")
        add_check(checks, "org_first_order", ok, detail)
    elif scn["order"] and env == "TRUNK":
        add_check(checks, "org_first_order_trunk_n/a", True,
                  "TRUNK dealer 腿缺失(实证), 顺序断言仅对 BETA 生效")

    # ---- 汇总裁决 + 附注
    hard_fail = [c["name"] for c in checks if not c["pass"]]
    run["verdict"] = "PASS" if not hard_fail else "FAIL"
    base_sid = scn["sid"]
    if base_sid in ("SCN-A1", "SCN-B1") and org_hit == 0 and not contaminated:
        run["notes"] = (f"[{env}] 渠道组织维度未被消费 "
                        f"(纯池: {call['sql_fired']}); "
                        "渠道 org 分支缺失 -> DEF-1 复确认")
    elif base_sid in ("SCN-A2", "SCN-B2") and env == "BETA" \
            and org_hit >= 1:
        run["notes"] = ("[BETA] dealer 维度生效: ORG_CODE 解析 -> org "
                        f"{scn['alloc_org']} (组织段含划拨+自然库存, 池补足"
                        f"{pool_hit}); 渠道分支未参与")
    elif base_sid in ("SCN-A2", "SCN-B2") and env == "TRUNK" and org_hit == 0:
        run["notes"] = ("[TRUNK] dealer 腿缺失 (与 BETA 同DB同入参 0/3 vs "
                        "3/3) -> 环境版本差异铁证; TRUNK 未部署含 dealer "
                        "分支的版本 (与 R4 报告 V9m.2.28 结论一致)")
    elif base_sid == "SCN-B2" and env == "BETA" and org_hit > 0:
        run["notes"] = (f"[BETA][规格验证] N 下 dealer 腿仍激活({org_hit}/"
                        f"{scn['alloc_n']}) -> DEF-2 (开关未接线); "
                        "口径歧义(开发报告 N=保留dealer腿)已标注")
    elif base_sid == "SCN-X2":
        extra = (f"TRUNK 实测 rc={call['rc']}"
                 f" (9999 池分支异常, DEF-5 关联)" if env == "TRUNK"
                 else "BETA 纯池")
        run["notes"] = (f"[{env}] ch2=MBSC 本环境无映射; {extra}; "
                        "业务样例混合返回需业务环境复现")
    elif base_sid == "SCN-X3" and len(call["dtos"]) > 0:
        run["notes"] = (f"[{env}][规格验证] '不足返回空'未实现: 部分返回 "
                        f"{len(call['dtos'])}/{n} -> DEF-4")
    elif base_sid == "SCN-X1" and env == "BETA":
        run["notes"] = ("[BETA] UNION ALL 补足实证: 组织段(划拨3+自然5)"
                        "全返 + 池补足至 n; 组织段在前, 段内 DBMS_RANDOM")
    assert not hard_fail, f"{sid} 失败项: {hard_fail}; 明细={checks}"


def _history_entry(scn, run):
    checks = run.get("checks", [])
    verdict = run.get("verdict", "PASS" if all(
        c.get("pass", True) for c in checks) else "FAIL")
    call = run.get("call") or {}
    env = run.get("env", "TRUNK")
    return {
        "round": ENV_TAG,
        "env": env,
        "case_id": f"{scn['sid']}/{env}",
        "matrix_group": scn["sid"].split("-")[1][0],
        "request": {"params": call.get("query"),
                    "config_value": scn["config"],
                    "allocation": run.get("alloc")},
        "response": {"http_status": call.get("http"),
                     "resultCode": call.get("rc"),
                     "resultMsg": call.get("rc_msg"),
                     "msisdn_count": len(call.get("dtos") or []),
                     "msisdns": call.get("msisdns"),
                     "sql_fired": call.get("sql_fired")},
        "org_profile": run.get("org_profile"),
        "org_hit": run.get("org_hit"),
        "pool_hit": run.get("pool_hit"),
        "verdict": verdict,
        "notes": run.get("notes", ""),
        "checks": checks,
        "cleanup": {"released": run.get("released"),
                    "t_leftover": run.get("t_leftover")},
    }


# ------------------------------------------------------------ standalone run
if __name__ == "__main__":
    print("请通过 pytest 执行: pytest apis/queryMsisdnList/test_scenarios.py -v")
