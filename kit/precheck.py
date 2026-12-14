# -*- coding: utf-8 -*-
"""kit.precheck - read-only resource state checks before test execution.

全局规则 (shared brain): 一次性资源 (MSISDN/ICCID) 每轮执行前必须重新验证,
上轮的 "已知可用" 到这一轮可能已被占用/释放/转 postpaid。

All functions are strictly SELECT-only (no DML).
State codes observed in this env: acc_nbr_state A=可用 T=已预约/占用 C=在用;
sim_card.sim_state A/C=已分配, I=库存未分配; is_binding_flag Y=有号码绑定。
"""
import sys

if sys.version_info >= (3,):
    long = int  # noqa: A001  (py2 compat shim for numeric returns)

from kit import db as kdb

# MSISDN -> 状态 + active 产品绑定 + 计费账户属性
# 关联路径(实测): used_res(res_type='A', res_id=acc_nbr_id) -> prod;
# acct 经 subs(acc_nbr/acct_id) 标量子查询取得, 避免 1:N 扇出。
# acct.postpaid: 'Y'=postpaid / 'N'=prepaid (TC-03 已把 011752025930 转 postpaid)
SQL_MSISDN = """
SELECT an.acc_nbr, an.acc_nbr_state,
       TO_CHAR(an.state_date,'YYYY-MM-DD HH24:MI:SS'),
       ur.state, ur.prod_id, p.prod_state, p.agreement_name,
       (SELECT MAX(a.postpaid) FROM subs s
         JOIN acct a ON a.acct_id = s.acct_id
         WHERE s.acc_nbr = an.acc_nbr) AS postpaid
FROM acc_nbr an
LEFT JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'
LEFT JOIN prod p ON p.prod_id = ur.prod_id
WHERE an.acc_nbr = :1
ORDER BY an.state_date DESC
"""

# ICCID -> 卡状态 + 绑定标志 + 当前绑定的号码 (sim_nbr.state A=active binding)
SQL_ICCID = """
SELECT sc.iccid, sc.sim_state, NVL(sc.is_binding_flag, '?'),
       sn.state AS bind_state, an.acc_nbr
FROM sim_card sc
LEFT JOIN sim_nbr sn ON sn.sim_card_id = sc.sim_card_id
LEFT JOIN acc_nbr an ON an.acc_nbr_id = sn.acc_nbr_id
WHERE sc.iccid = :1
ORDER BY sn.state_date DESC
"""

# 库存中未分配且无 active 绑定的 virgin ICCID (TC-05 备卡候选)
SQL_VIRGIN_ICCID = """
SELECT iccid FROM sim_card sc
WHERE sc.sim_state = 'I'
  AND NOT EXISTS (SELECT 1 FROM sim_nbr sn
                  WHERE sn.sim_card_id = sc.sim_card_id AND sn.state = 'A')
  AND ROWNUM <= :1
"""

# 号码是否已绑定 active 产品 (有 => 非 virgin, 不能用于新开户)
SQL_MSISDN_BUSY = """
SELECT COUNT(*) FROM used_res ur
JOIN acc_nbr an ON an.acc_nbr_id = ur.res_id
WHERE ur.res_type = 'A' AND ur.state = 'A' AND an.acc_nbr = :1
"""


def _fmt_row(cols, row):
    return {c: (str(v) if v is not None else None)
            for c, v in zip(cols, row)}


def check_msisdn(msisdn):
    """Query ACC_NBR for an MSISDN's state. READ-ONLY.

    Returns dict:
        found / msisdn / acc_nbr_state / state_date
        / has_active_prod (bool) / prod_id / prod_state
        / postpaid ('N' prepaid, 'Y' postpaid, None=无账户) / agreement_name
    """
    rows = kdb.query(SQL_MSISDN, [str(msisdn)])
    if not rows:
        return {"found": False, "msisdn": str(msisdn)}
    r = rows[0]
    cols = ["acc_nbr", "acc_nbr_state", "state_date",
            "used_res_state", "prod_id", "prod_state", "agreement_name",
            "postpaid"]
    d = _fmt_row(cols, r)
    d.update({
        "found": True,
        "msisdn": str(msisdn),
        "has_active_prod": bool(d["prod_id"]) and d["prod_state"] == "A",
    })
    return d


def check_iccid(iccid):
    """Query SIM_CARD for an ICCID's state + is_binding_flag. READ-ONLY.

    Returns dict:
        found / iccid / sim_state / is_binding_flag (raw flag)
        / bound ('Y'/'N') / bind_state / bound_msisdn / is_virgin (bool)
    """
    rows = kdb.query(SQL_ICCID, [str(iccid)])
    if not rows:
        return {"found": False, "iccid": str(iccid)}
    r = rows[0]
    cols = ["iccid", "sim_state", "is_binding_flag",
            "bind_state", "bound_msisdn"]
    d = _fmt_row(cols, r)
    active_bind = d["bind_state"] == "A" and d["bound_msisdn"]
    d.update({
        "found": True,
        "iccid": str(iccid),
        "bound": "Y" if (d["is_binding_flag"] == "Y" or active_bind) else "N",
        "is_virgin": d["sim_state"] == "I" and not active_bind,
    })
    return d


def find_virgin_iccids(limit=5):
    """Return up to `limit` virgin (state=I, unbound) ICCIDs. READ-ONLY."""
    return [r[0] for r in kdb.query(SQL_VIRGIN_ICCID, [int(limit)])]


def msisdn_is_free(msisdn):
    """True when the MSISDN has no active product binding (safe to reuse)."""
    n = kdb.query_one(SQL_MSISDN_BUSY, [str(msisdn)])
    return bool(n) and int(n[0]) == 0
