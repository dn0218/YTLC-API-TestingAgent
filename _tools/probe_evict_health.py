# -*- coding: utf-8 -*-
"""Probe evictNode availability with retries."""
import io
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
sys.path.insert(0, ".")

from common.cache_refresher import evict_config_node  # noqa: E402
from common.db_helper import get_query_by_channel_id  # noqa: E402

v = get_query_by_channel_id()
print("config =", repr(v))
for i in range(6):
    try:
        r = evict_config_node(v)
        print(f"attempt {i+1}: OK resp={r}")
        break
    except Exception as e:
        print(f"attempt {i+1}: FAIL {str(e)[:90]}")
        if i < 5:
            time.sleep(20)
print("DONE")
