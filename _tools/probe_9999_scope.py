# -*- coding: utf-8 -*-
"""One-off diagnostic: is the 9999/S-DAT-00020 a gateway-wide or isolated fault?"""
import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

PROBES = [
    ("queryReloadList",             {"channelId": "2", "msisdn": "011308738770"}),
    ("queryOrderHis",               {"channelId": "4", "msisdn": "011748498010"}),
    ("querySubsInfo",               {"channelId": "4", "msisdn": "011748498010"}),
    ("querySubsPlanForConversion",  {"channelId": "4", "msisdn": "011309484370"}),
    ("querySubsPlanForConversion",  {"channelId": "4", "msisdn": "011748498010"}),
]

for name, params in PROBES:
    q = dict(params)
    q.setdefault("requestId", gen_request_id())
    try:
        d = send_request("GET", name, params=q).json()
        r = (d.get("result") or {})
        rc = r.get("resultCode")
        n = ""
        if rc == "0":
            for key in ("subsPlanDtoList", "orderDtoList", "reloadAmountDtoList", "subsDto"):
                if r.get(key) is not None:
                    n = f" {key}={len(r[key]) if isinstance(r[key], list) else 'present'}"
                    break
            print(f"{name:30s} {q.get('msisdn')} -> OK rc=0{n}")
        else:
            print(f"{name:30s} {q.get('msisdn')} -> ERR rc={rc} | {extract_err(d, 50)}")
    except Exception as e:
        print(f"{name:30s} {q.get('msisdn')} -> EXC {type(e).__name__}: {str(e)[:50]}")
