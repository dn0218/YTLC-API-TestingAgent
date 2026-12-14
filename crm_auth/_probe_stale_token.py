# -*- coding: utf-8 -*-
"""_probe_stale_token.py - extra check: stale-token auto recovery via authed_post.

Simulates a cached CSRF token going stale, then verifies authed_post()
detects the rejection and transparently re-logins + retries once.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crm_auth import CrmAuthManager  # noqa: E402

EVICT = "/portal/cvbs/api/order/userRole/evictNode"
PAYLOAD = {
    "requestParam": {
        "nodeName": "ACC_NBR_MAX_QUERY_QUANTITY",
        "isLock": "false",
        "path": "/CONFIG_ITEM_101/CUSTOMER_CARE/ACC_NBR_CHOOSE/ACC_NBR_MAX_QUERY_QUANTITY",
        "nodeValue": "500",
        "isOpen": "false",
        "level": 4,
        "parent": "/CONFIG_ITEM_101/CUSTOMER_CARE/ACC_NBR_CHOOSE",
        "isLeaf": True,
        "expanded": False,
        "zsmart_fish_flag": True,
    }
}
STALE = "00000000-0000-0000-0000-000000000000"

mgr = CrmAuthManager()
t = mgr.get_auth_token()
print("initial valid token :", t[:8], "...")

# corrupt the cached token to simulate expiry/invalidation
mgr._csrf_token = STALE
r = mgr.authed_post(EVICT, json_body=PAYLOAD)
print("recovered status    :", r.status_code, "body:", r.text[:50])
print("token after recovery:", mgr.csrf_token[:8],
      "... changed:", mgr.csrf_token != STALE)

ok = r.status_code == 200 and mgr.csrf_token != STALE
print("RESULT:", "PASS" if ok else "FAIL")
mgr.close()
sys.exit(0 if ok else 1)
