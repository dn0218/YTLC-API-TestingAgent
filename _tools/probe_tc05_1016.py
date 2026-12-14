# -*- coding: utf-8 -*-
"""One-off probe: changeSimCard Y-probe full response to diagnose rc=1016."""
import io
import json
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, _ROOT)
if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from kit.api import send_request, gen_request_id

PRICE = {"withoutBalance": {"totalPriceInclTax": "0.00",
                            "totalPriceExclTax": "0.00",
                            "totalTaxAmount": "0.00"}}
body = {"requestId": gen_request_id("TC05"), "channelId": "4",
        "msisdn": "011752025930", "simType": "PHYSICAL",
        "oldICCID": "8960152231063492593", "activateImmediately": "Y",
        "eligibleCheck": "Y", "priceInfo": PRICE}
d = send_request("POST", "changeSimCard", json=body).json()
print(json.dumps(d, ensure_ascii=False, indent=1)[:3000])
