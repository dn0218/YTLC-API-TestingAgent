# -*- coding: utf-8 -*-
"""Phase 2 Step 2.2 — parse `Default module.openapi.json` into kb/apis/.

Outputs:
  kb/apis/index.json   - 179 operations, cleaned + enriched metadata
  kb/apis/<op>.md      - human-readable dossiers for known/tested APIs
  kb/apis/README.md    - usage + stats

Cleaning rules:
- example Authorization literals (151 x revoked tokens) are NEVER copied;
  auth_type normalised to "env_token_header" with warning.
- Only path/method/summary/param-names/required/enum survive; no raw schema
  dumps (keeps index lean; full contract stays in the 1.4MB source file).
"""
import io
import json
import os
import re
import sys
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "Default module.openapi.json")
OUT = os.path.join(ROOT, "kb", "apis")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- domain knowledge merged from INDEX.md / shared_brain.md / v26 reports / 7193
KNOWN = {
    "/newConnection": {
        "access_mode": "write", "v26_tc": "TC-01",
        "preconditions": [
            "dealerBranchCode 必须省略（传任意值 1003 'The dealer branch code does not exist.'）",
            "agreementPlanCode 用实测锚点 100044（49.00 RM）",
            "newConnectionDtoList[].newBillingAcctInfo 为 item 级必填（accountName+billingAddressInfo 完整地址）",
            "paymentTxnDtoList 金额 = queryEstimateETC/qryFeeTotal 实时计算值",
            "不传 msisdn+simICCID 时系统走 dummy 分配（订单复核看 CC.ACC_NBR dummy 号）",
        ],
        "related_tables": ["CRM.CUST_ORDER", "CRM.ORDER_ITEM", "CC.SUBS", "CC.ACC_NBR", "CC.SIM_CARD", "CC.ACCT"],
        "notes": "v26 proven winner custOrderNo=1220992；异步终态 queryOrderHis C=完成（settle 4~5s）。",
    },
    "/subsPlanConversion": {
        "access_mode": "write", "v26_tc": "TC-02",
        "preconditions": ["转化矩阵需 MD_PLAN_CONVERSION 匹配（见 kb/schema/plan_dicts）"],
        "related_tables": ["CRM.CUST_ORDER", "CC.PROD", "CC.AGREEMENT"],
    },
    "/querySubsPlanForConversion": {
        "access_mode": "read", "v26_tc": "TC-02 前置",
        "related_tables": ["CC.MD_PLAN_CONVERSION_MBSC_0731", "CC.PROD", "CC.OFFER"],
    },
    "/changeSimCard": {
        "access_mode": "write", "v26_tc": "TC-05",
        "preconditions": ["oldICCID 从 SIM_NBR↔SIM_CARD 链考古（kb/schema/core_join_chain）", "目标 ICCID 需未绑定（SIM_CARD.IS_BINDING_FLAG='N'）"],
        "related_tables": ["CC.SIM_CARD", "CC.SIM_NBR", "CC.ACC_NBR", "CRM.CUST_ORDER"],
    },
    "/changeMsisdn": {
        "access_mode": "write", "v26_tc": "TC-10",
        "preconditions": [
            "newMsisdn 必须先经 /reserveMsisdn 预约（否则 1011 'The status of new MSISDN is not correct.'）",
            "新号来源 GET /queryMsisdnList?commonPoolFlag=Y（仅 DB 态 A 不够）",
            "dealerBranchCode 必须省略；channelId=4 可用，24 在存在重复待处理订单时 1019",
        ],
        "related_tables": ["CC.ACC_NBR", "CRM.CUST_ORDER"],
        "notes": "proven winner custOrderNo=1220948；DB 新旧号码状态翻转复核 PASS。",
    },
    "/reserveMsisdn": {
        "access_mode": "write", "v26_tc": "TC-10 前置",
        "related_tables": ["CC.ACC_NBR"],
        "notes": "成功后号码 ACC_NBR_STATE A→R。",
    },
    "/termination": {
        "access_mode": "write", "v26_tc": "TC-11",
        "preconditions": [
            "仅 postpaid（prepaid 号 9999 CC-S-SALES-00007，无订单无状态变更）",
            "eligibleCheck=Y 仅校验（custOrderNo=null，isEligible 回显）；=N 或缺省才实际受理",
            "terminationType 枚举校验生效（非法 1001）；号不存在 2035",
        ],
        "related_tables": ["CRM.CUST_ORDER", "CC.SUBS", "CC.PROD"],
        "notes": "proven winner custOrderNo=1220955（受理后 G=处理中，销户异步）。",
    },
    "/recharge": {
        "access_mode": "write", "v26_tc": "TC-06",
        "preconditions": ["amount 用 RECHARGE_DENOMINATION 档位（单位分，1RM=10000）"],
        "related_tables": ["CRM.EVENT_PAYMENT", "CC.ACCT", "CC.BAL"],
    },
    "/purchaseAddon": {
        "access_mode": "write", "v26_tc": "TC-07",
        "preconditions": [
            "channelId=34 (XPORTAL) + Accept-Language 头实测可用",
            "付费包必须带 paymentTxnDtoList（01=cash），金额= queryAvailableAddon withBalance.totalPriceInclTax",
            "enableAutoRenew 只在 autoRenewal=Y 的 offer 上传",
        ],
        "related_tables": ["CRM.CUST_ORDER", "CRM.ORDER_ITEM", "CC.PROD"],
    },
    "/billPayment": {
        "access_mode": "write", "v26_tc": "TC-04",
        "preconditions": ["channelId=24 (USSP) 实测可用", "金额单位分（1RM=10000）"],
        "related_tables": ["CC.BILL", "CC.ACCT", "CRM.EVENT_PAYMENT"],
    },
    "/queryMsisdnList": {
        "access_mode": "read", "v26_tc": "7193-R2 矩阵",
        "preconditions": [
            "channelId 必传（缺失 1001，DEF-3）",
            "dealerBranchCode 传叶节点 ORG_CODE（如 A77820002MN→63656）才生效；非叶节点返回空列表",
            "无二层映射渠道（如 ch2）在缺陷环境走 POOL_ONLY/报错路径需金丝雀先验证",
        ],
        "related_tables": ["CRM.ACC_NBR", "CC2.CONFIG_ITEM_PARAM", "CONTACT_CHANNEL", "BFM_ORG"],
        "notes": "缺陷 DEF-1/2/3 档案见 kb/playbooks/defect_7193_querymsisdnlist.md；副作用=返回号被软锁 T（teardown 定点释放）。",
    },
    "/queryAutoPaymentStatus": {
        "access_mode": "read", "v26_tc": "7193 复核",
        "preconditions": ["autoType 必须数字 1/2/3（传 RELOAD 报 1011）"],
        "related_tables": ["CC.AUTO_PAY"],
    },
    "/queryReloadList": {
        "access_mode": "read", "v26_tc": "7193 边界源",
        "related_tables": ["CC.AUTO_PAY"],
    },
    "/queryAvailableAddon": {
        "access_mode": "read", "v26_tc": "TC-07 前置",
        "related_tables": ["CC.OFFER", "CC.AGREEMENT"],
    },
    "/queryEstimateETC": {
        "access_mode": "read", "v26_tc": "TC-08/09 前置",
        "related_tables": ["CC.PROD", "CC.AGREEMENT"],
    },
    "/queryOrderHis": {
        "access_mode": "read", "v26_tc": "终态轮询",
        "preconditions": ["异步终态轮询：settle 4~5s + 1s 退避；orderState G=受理中 C=完成"],
        "related_tables": ["CRM.CUST_ORDER"],
    },
}
METHOD_OVERRIDES = {"/queryMsisdnList": "read"}  # (GET default read anyway)


def resolve_ref(spec, ref):
    node = spec
    for part in ref.lstrip("#/").split("/"):
        node = node.get(part, {})
    return node


def param_meta(p, spec):
    out = {"name": p.get("name"), "in": p.get("in"), "required": bool(p.get("required"))}
    sch = p.get("schema") or {}
    if "$ref" in sch:
        sch = resolve_ref(spec, sch["$ref"])
    if sch.get("enum"):
        out["enum"] = sch["enum"][:20]
    if p.get("description"):
        out["description"] = re.sub(r"\s+", " ", str(p.get("description")))[:200]
    return out


def main():
    spec = json.load(open(SRC, encoding="utf-8"))
    entries = []
    for path, methods in spec.get("paths", {}).items():
        for method, op in methods.items():
            if method not in ("get", "post", "put", "delete", "patch"):
                continue
            k = KNOWN.get(path, {})
            params = [param_meta(p, spec) for p in op.get("parameters", [])]
            rb = op.get("requestBody", {}).get("content", {}).get("application/json", {})
            sch = rb.get("schema", {})
            if "$ref" in sch:
                sch = resolve_ref(spec, sch["$ref"])
            req_fields = sch.get("required", [])
            props = list((sch.get("properties") or {}).keys())
            # auth: OpenAPI documents a securityScheme named "permission"; the
            # 151 literal example tokens are revoked -> never copied.
            auth_type = "env_token_header"
            entry = {
                "op_id": f"{method.upper()} {path}",
                "path": path,
                "method": method.upper(),
                "summary": (op.get("summary") or "").strip(),
                "tags": op.get("tags", []),
                "has_operation_id": bool(op.get("operationId")),
                "auth_type": auth_type,
                "auth_warning": "OpenAPI 示例 Authorization 为已失效字面量（401/20313）；实际用 env {{token}}（raw base64，无 Bearer 前缀）",
                "access_mode": k.get("access_mode", "read" if method == "get" else "write"),
                "preconditions": k.get("preconditions", []),
                "related_tables": k.get("related_tables", []),
                "v26_tc": k.get("v26_tc", ""),
                "notes": k.get("notes", ""),
                "params": params,
                "body_required": req_fields,
                "body_properties": props[:40],
                "source_files": ["Default module.openapi.json"] + (k.get("source", []) or []),
            }
            entries.append(entry)

    entries.sort(key=lambda e: (0 if e["v26_tc"] else 1, e["path"], e["method"]))
    index = {
        "_meta": {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "source": "Default module.openapi.json (1.4MB, openapi 3.1.0)",
            "servers": spec.get("servers", []),
            "total_operations": len(entries),
            "cleaning": "151 处失效示例 token 未复制进本索引；auth_type 统一 env_token_header",
            "stats": {
                "by_method": {m: sum(1 for e in entries if e["method"] == m)
                              for m in ("GET", "POST", "PUT", "DELETE")},
                "known_enriched": sum(1 for e in entries if e["v26_tc"]),
                "write_ops": sum(1 for e in entries if e["access_mode"] == "write"),
                "read_ops": sum(1 for e in entries if e["access_mode"] == "read"),
            },
        },
        "operations": entries,
    }
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)

    # dossiers for known APIs
    for e in entries:
        if not e["v26_tc"]:
            continue
        fn = e["path"].strip("/").replace("/", "_") + ".md"
        with open(os.path.join(OUT, fn), "w", encoding="utf-8") as f:
            f.write(f"---\nid: api.{e['path'].strip('/').replace('/','-')}\ndomain: api\n"
                    f"access_mode: {e['access_mode']}\nauth_type: {e['auth_type']}\n"
                    f"method: {e['method']}\npath: {e['path']}\n"
                    f"source_files:\n  - Default module.openapi.json\n"
                    f"  - INDEX.md\n  - shared_brain.md\n"
                    f"keywords: [{e['path'].strip('/')}, {e['summary'][:30]}]\n"
                    f"freshness: stable\nupdated: 2026-12-11\n---\n\n")
            f.write(f"# {e['method']} {e['path']} — {e['summary']}\n\n")
            f.write(f"- access_mode: **{e['access_mode']}**\n- 鉴权: env {{token}}（OpenAPI 字面量全失效）\n")
            if e["v26_tc"]:
                f.write(f"- v26/7193 对应: {e['v26_tc']}\n")
            if e["preconditions"]:
                f.write("\n## 前置条件\n\n")
                for p in e["preconditions"]:
                    f.write(f"- {p}\n")
            if e["body_required"]:
                f.write(f"\n## Body required 字段\n\n`{', '.join(e['body_required'])}`\n")
            if e["body_properties"]:
                f.write(f"\n## Body properties\n\n`{', '.join(e['body_properties'])}`\n")
            if e["params"]:
                f.write("\n## Parameters\n\n| name | in | required |\n|---|---|---|\n")
                for p in e["params"]:
                    f.write(f"| {p['name']} | {p['in']} | {p['required']} |\n")
            if e["related_tables"]:
                f.write(f"\n## 关联表\n\n`{', '.join(e['related_tables'])}`\n")
            if e["notes"]:
                f.write(f"\n## 实测备注\n\n{e['notes']}\n")

    # README
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8") as f:
        st = index["_meta"]["stats"]
        f.write(f"# kb/apis/ — 接口知识层\n\n")
        f.write(f"- 来源: `Default module.openapi.json`（{index['_meta']['total_operations']} 个 operation，"
                f"{st['by_method']}）\n")
        f.write(f"- 已富化（v26/7193 实测知识回填）: **{st['known_enriched']}** 个 → 本目录 md 档案\n")
        f.write(f"- access_mode: read={st['read_ops']} write={st['write_ops']}\n")
        f.write("- 清洗: 151 处失效示例 token **未复制**；`auth_type=env_token_header` 统一标注\n")
        f.write("- 检索: `python kb/search.py \"<关键词>\"` 或 MCP `openapi_lookup`\n\n")
        f.write("## 结构\n\n- `index.json`：全量 179 op 的结构化条目（含 preconditions/related_tables/access_mode）\n")
        f.write("- `<name>.md`：已测接口的富档案（YAML front matter 供 RAG 索引）\n")
    print("[kb/apis] operations:", len(entries),
          "| enriched:", st["known_enriched"],
          "| read:", st["read_ops"], "write:", st["write_ops"])
    print("[kb/apis] dossiers written:",
          sum(1 for e in entries if e["v26_tc"]))


if __name__ == "__main__":
    main()
