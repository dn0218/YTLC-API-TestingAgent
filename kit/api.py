# -*- coding: utf-8 -*-
"""kit.api - transferRest HTTP base layer for YTLC BSS tests.

Conventions inherited from the shared brain / prior sanity runs:
- env token ({{token}}) is the working Authorization value (raw, no Bearer prefix)
- channelId "4" (YesShop) is the proven-working channel
- requestId must be unique per request

All functions return the raw `requests.Response` so callers can inspect
status_code / json() themselves. Authorization is FORCED: any user-supplied
"Authorization" header is ignored (use get_token() to fetch the value).
"""
import os
import threading
import time

import requests

# ---------------------------------------------------------------- constants
# Environment override: YTLC_BETA_BASE_URL (BETA default per OpenAPI servers).
BASE_URL = os.environ.get(
    "YTLC_BETA_BASE_URL", "http://10.26.128.7:9097/api/transferRest")
DEFAULT_TIMEOUT = 60  # seconds

# NOTE (Phase 2 credential quarantine): the hardcoded base64 BSS token was
# removed. Authorization now resolves via get_token(): env var YTLC_TOKEN
# first, then the gitignored restricted file .secrets_quarantine/env_extract.json.
_SECRETS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".secrets_quarantine", "env_extract.json")

# legacy literal token from the OpenAPI doc — REVOKED (401) and kept as a
# redacted reference only; never used on any request path (see tests:
# test_kit_api_literal_is_revoked_legacy)
AUTH_LITERAL = "<revoked-openapi-example-token (401)>"

# proven-working channel ids (DB-confirmed in prior sanity rounds)
CHANNEL_YES_SHOP = "4"    # YESS / YESSHOP
CHANNEL_USSP = "24"       # USSP
CHANNEL_MYYES = "2"       # MBSC / MOBILESELFCARE
CHANNEL_XPORTAL = "34"    # XPORTAL
DEALER = "YesStore MyStore"


def get_token() -> str:
    """Return the valid environment token ({{token}}).

    Resolution order (Phase 2 credential quarantine):
    1. env var YTLC_TOKEN (recommended; set from your secrets manager)
    2. gitignored restricted file .secrets_quarantine/env_extract.json
    Returns "" when neither is present (requests will then 401 loudly).
    """
    import json
    import os
    tok = os.environ.get("YTLC_TOKEN")
    if tok:
        return tok
    try:
        with open(_SECRETS_FILE, encoding="utf-8") as f:
            return json.load(f).get("YTLC_TOKEN", "")
    except OSError:
        return ""


# ----------------------------------------------------------- request id gen
_RID_LOCK = threading.Lock()
_RID_SEQ = [0]


def gen_request_id(prefix: str = "") -> str:
    """Generate a unique request id based on timestamp + monotonic counter.

    Format: [prefix]<13-digit ms epoch><3-digit seq>  -> collision-free within
    a process even for burst calls in the same millisecond.
    """
    with _RID_LOCK:
        _RID_SEQ[0] += 1
        seq = _RID_SEQ[0]
    return f"{prefix}{int(time.time() * 1000)}{seq % 1000:03d}"


# ---------------------------------------------------------------- transport
def send_request(method, path, headers=None, params=None, json=None,
                 timeout=DEFAULT_TIMEOUT) -> requests.Response:
    """Send an HTTP request to transferRest with forced Authorization.

    Args:
        method: HTTP verb ("GET" / "POST" / ...).
        path:   endpoint name, e.g. "/querySubsPlanForConversion" or "recharge".
        headers: optional extra headers (Authorization here is IGNORED/overridden).
        params:  optional query-string dict.
        json:    optional JSON body.
        timeout: per-request timeout in seconds.

    Returns:
        requests.Response (never raises for HTTP status; caller decides).
    """
    url = path if str(path).lower().startswith("http") else \
        f"{BASE_URL}/{str(path).lstrip('/')}"
    h = dict(headers or {})
    h["Authorization"] = get_token()          # force override
    if method and method.upper() == "POST" and json is not None \
            and "Content-Type" not in h:
        h["Content-Type"] = "application/json"
    t0 = time.time()
    resp = requests.request(method.upper(), url, headers=h, params=params,
                            json=json, timeout=timeout)
    print(f"[kit.api] {method.upper()} {url}"
          f" -> HTTP {resp.status_code} ({time.time() - t0:.1f}s)")
    return resp


# ----------------------------------------------------------- convenience
def get(path, params=None, headers=None, **kw) -> requests.Response:
    return send_request("GET", path, headers=headers, params=params, **kw)


def post(path, json=None, params=None, headers=None, **kw) -> requests.Response:
    return send_request("POST", path, headers=headers, params=params,
                        json=json, **kw)
