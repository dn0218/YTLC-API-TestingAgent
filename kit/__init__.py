# -*- coding: utf-8 -*-
"""kit - YTLC BSS shared base library (API + DB + aux infra).

Layers:
    kit.api      -> transferRest HTTP wrapper (forced Authorization, request-id gen)
    kit.db       -> Oracle CC DB wrapper (singleton OracleClient from config_ocs.json)
    kit.errwin   -> error truncation (first 50 chars ONLY - never dump full)
    kit.brain    -> shared_brain.md / task_progress.md append-only recorders
    kit.precheck -> read-only MSISDN (acc_nbr) / ICCID (sim_card) state checks
    kit.schema   -> OpenAPI contract reader (required fields, cached)
    kit.io       -> view_lines (numbered window) + dump_to_file (big payloads)

Usage (run from project root, or from anywhere with kit/ importable):
    from kit.api import send_request, gen_request_id, get_token, BASE_URL
    from kit.db import get_db, query
    from kit.errwin import extract_err
    from kit.brain import append_brain, update_progress
    from kit.precheck import check_msisdn, check_iccid
    from kit.schema import load_openapi, get_required_fields
    from kit.io import view_lines, dump_to_file

Self-tests:
    python -m kit.test_kit     # api + db smoke
    python -m kit.test_kit2    # aux modules + brain x db joint check
"""
