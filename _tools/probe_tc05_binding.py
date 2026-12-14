# -*- coding: utf-8 -*-
"""Find current SIM binding for msisdn 011752025930 via sim_nbr/sim_card/subs."""
import io
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, _ROOT)
if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from kit.db import query

MSISDN = "011752025930"

print("===== subs / acc_nbr =====")
for r in query("""
    SELECT s.subs_id, s.acc_nbr, n.acc_nbr_id, n.acc_nbr_state
      FROM subs s JOIN acc_nbr n ON n.acc_nbr = s.acc_nbr
     WHERE s.acc_nbr = :1
""", [MSISDN]):
    print(tuple(str(x) for x in r))
    acc_nbr_id = r[2]

print("===== sim_nbr -> sim_card for this number (ALL states) =====")
for r in query("""
    SELECT sc.iccid, sc.sim_state, sn.state, sn.sim_nbr_id
      FROM sim_nbr sn JOIN sim_card sc ON sc.sim_card_id = sn.sim_card_id
     WHERE sn.acc_nbr_id = :1
     ORDER BY sn.sim_nbr_id
""", [acc_nbr_id]):
    print(tuple(str(x) for x in r))

print("===== oldICCID 8960152231063492593 current state =====")
for r in query("""
    SELECT sc.iccid, sc.sim_state, sn.state, sn.acc_nbr_id
      FROM sim_card sc LEFT JOIN sim_nbr sn ON sn.sim_card_id = sc.sim_card_id
     WHERE sc.iccid = '8960152231063492593'
"""):
    print(tuple(str(x) for x in r))
