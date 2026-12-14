# -*- coding: utf-8 -*-
"""TC-04 post-payment DB verification for paymentId=1182257765."""
import os, sys
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.db import query

rows = query("""
SELECT b.bill_id, b.due, b.recv_charge,
       NVL(b.due,0)-NVL(b.recv_charge,0) AS outstanding
FROM bill b JOIN acct a ON a.acct_id=b.acct_id
WHERE a.acct_nbr = :1
ORDER BY b.bill_id
""", ["301321070"])
print("bill rows AFTER payment:")
for r in rows or []:
    print("  bill_id=%s due=%s recv_charge=%s outstanding=%s" % (r[0], r[1], r[2], r[3]))
