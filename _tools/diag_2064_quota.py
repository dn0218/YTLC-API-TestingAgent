# -*- coding: utf-8 -*-
"""Count subscribers per cert (quota check) and find alternative A-state customers."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

if hasattr(sys.stdout, "buffer") and \
        getattr(sys.stdout, "encoding", "").lower() not in ("utf-8", "utf8"):
    import io
    _prev = sys.stdout
    sys.stdout = io.TextIOWrapper(_prev.buffer, encoding="utf-8",
                                  errors="replace", line_buffering=True)

from kit.db import query

CERT_ID = "1106908"   # cert of test cust 104302958 (BK1893144, PASSPORT)

print("== cert_type 5 ==")
print(query("SELECT cert_type_id, cust_type, cert_type_name, cert_type_code FROM cert_type WHERE cert_type_id = :1", ["5"]))

print("\n== all certs with same nbr BK1893144 ==")
rows = query("SELECT cert_id, cert_type_id FROM cert WHERE cert_nbr = :1", ["BK1893144"])
print(rows)
cert_ids = [str(r[0]) for r in rows]

print("\n== customers using these certs ==")
ph = ",".join(":" + str(i + 1) for i in range(len(cert_ids)))
cust_rows = query(
    "SELECT cust_id, cust_code, cust_name, state FROM cust WHERE cert_id IN (" +
    ph + ")", cert_ids)
print(cust_rows)
cust_ids = [str(r[0]) for r in cust_rows]

print("\n== active-ish subs per customer (all states) ==")
ph = ",".join(":" + str(i + 1) for i in range(len(cust_ids)))
rows = query(f"""
SELECT c.cust_code, s.acc_nbr, s.created_date
  FROM subs s JOIN cust c ON c.cust_id = s.cust_id
 WHERE s.cust_id IN ({ph})
 ORDER BY s.created_date
""", cust_ids)
for r in rows:
    print(r)

print("\n== alternative A-state individual customers with fewest subs ==")
rows = query("""
SELECT * FROM (
    SELECT c.cust_id, c.cust_code, c.cust_name, ct.cert_type_code,
           (SELECT COUNT(*) FROM subs s WHERE s.cust_id = c.cust_id) AS n_subs
      FROM cust c
      JOIN cert cert ON cert.cert_id = c.cert_id
      JOIN cert_type ct ON ct.cert_type_id = cert.cert_type_id
     WHERE c.state = 'A' AND c.cust_code IS NOT NULL
     ORDER BY n_subs, c.cust_id
) WHERE ROWNUM <= 15
""")
for r in rows:
    print(r)
