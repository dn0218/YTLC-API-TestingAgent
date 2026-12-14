# -*- coding: utf-8 -*-
"""Identify the mystery SQLs fired during Y-S1 (channel-leg investigation)."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
sys.path.insert(0, ".")

from kit.db import query  # noqa: E402

ids = ("4vpfx5p2nz47n", "a6vvt01r5w66v", "ba1vw5tx0djrz",
       "3pv4c5m21zxuy", "2wak4krh2c2mk", "b9c6ffh8tc71f",
       "3hadctg4rwgyf")
for sid in ids:
    rows = query("SELECT SUBSTR(SQL_FULLTEXT,1,700), PARSING_SCHEMA_NAME, "
                 "EXECUTIONS FROM V$SQL WHERE SQL_ID=:1", [sid])
    if rows:
        txt, sch, ex = rows[0]
        print(f"--- {sid} ({sch}, exec={ex}) ---")
        print(txt)
        print()
    else:
        print(f"--- {sid}: not in cache ---")
print("DONE")
