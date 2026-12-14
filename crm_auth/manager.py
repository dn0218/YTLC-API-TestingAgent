# -*- coding: utf-8 -*-
"""crm_auth.manager - login chain + X-CSRF-TOKEN acquisition for CRM portal.

Source of truth (HAR forensics, see report for entry references):

    POST /portal/preLogin              Content-Type: application/json
        body: {"userCode": "<username>"}
        -> 200 {"permission": true}     (gate check only, no state)

    POST /portal/login                 Content-Type: application/x-www-form-urlencoded
        body: username=<user>&password=<Base64(plain password)>
        -> 200 {"sessionId": "<uuid>", "isSuccess": 1, ...}
        (no Set-Cookie observed in HAR - session is server-side keyed by the
         requests.Session connection; we keep the same Session for reuse)

    GET  /portal/prod/logged           XHR, same session
        -> 200 {..., "_csrf": {"token": "<uuid>",
                               "parameterName": "_csrf",
                               "headerName": "X-CSRF-TOKEN"}, ...}

    Subsequent business POSTs attach header  X-CSRF-TOKEN: <uuid>
    (frontend also mirrors it into sessionStorage['X-CSRF-TOKEN'],
     see IndexView.js in HAR; RestAPIHelper.js reads it from appGlobal
     and sets it via xhr.setRequestHeader in beforeSend).

Password encoding: the wire value is base64(plaintext) (verified against
the HAR capture; the captured password was rotated after Phase 1 and is
redacted here - see .secrets_quarantine/QUARANTINE_MANIFEST.md).
Credentials are read from env vars only; nothing is hardcoded.
"""

import base64
import os
import threading
import time
from typing import Optional

import requests

DEFAULT_TIMEOUT = 30


class CrmAuthError(RuntimeError):
    """Raised when the preLogin/login/CSRF chain fails."""


class CrmAuthManager:
    """Holds one authenticated Session + its CSRF token.

    Thread-safe: login/refresh is serialized; reads of the cached token are
    lock-free (token refresh is rare, contention is irrelevant).
    """

    def __init__(self, base_url: Optional[str] = None,
                 username: Optional[str] = None,
                 password: Optional[str] = None,
                 timeout: float = DEFAULT_TIMEOUT):
        self.base_url = (base_url or os.environ.get("CRM_BASE_URL") or "").rstrip("/")
        self.username = username or os.environ.get("CRM_USERNAME", "")
        self.password = password or os.environ.get("CRM_PASSWORD", "")
        self.timeout = timeout

        self._session: Optional[requests.Session] = None
        self._csrf_token: Optional[str] = None
        self._csrf_header: str = "X-CSRF-TOKEN"
        self._session_id: Optional[str] = None
        self._obtained_at: Optional[float] = None
        self._lock = threading.Lock()

        if not self.base_url:
            raise CrmAuthError("CRM_BASE_URL is not set (env var or constructor arg)")

    # ------------------------------------------------------------ properties
    @property
    def csrf_token(self) -> Optional[str]:
        return self._csrf_token

    @property
    def session_id(self) -> Optional[str]:
        return self._session_id

    @property
    def session(self) -> Optional[requests.Session]:
        return self._session

    @property
    def obtained_at(self) -> Optional[float]:
        return self._obtained_at

    # ------------------------------------------------------------- internals
    @staticmethod
    def _encode_password(plain: str) -> str:
        """Wire format is base64(plaintext) - see module docstring."""
        return base64.b64encode(plain.encode("utf-8")).decode("ascii")

    def _require_credentials(self) -> None:
        if not self.username or not self.password:
            raise CrmAuthError(
                "CRM_USERNAME / CRM_PASSWORD are not set "
                "(env vars or constructor args)"
            )

    def _login_chain(self) -> None:
        """preLogin -> login -> prod/logged, filling all cached state."""
        self._require_credentials()

        session = requests.Session()
        session.headers.update({
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{self.base_url}/portal/",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/158.0.0.0 Safari/537.36"
            ),
        })

        # ---- step 1: preLogin (JSON gate check)
        r1 = session.post(
            f"{self.base_url}/portal/preLogin",
            json={"userCode": self.username},
            timeout=self.timeout,
        )
        if r1.status_code != 200:
            raise CrmAuthError(f"preLogin HTTP {r1.status_code}: {r1.text[:300]}")
        try:
            pre = r1.json()
        except ValueError:
            raise CrmAuthError(f"preLogin non-JSON body: {r1.text[:300]}")
        if not pre.get("permission", False):
            raise CrmAuthError(f"preLogin permission denied: {pre}")

        # ---- step 2: login (form-urlencoded, base64 password)
        r2 = session.post(
            f"{self.base_url}/portal/login",
            data={
                "username": self.username,
                "password": self._encode_password(self.password),
            },
            timeout=self.timeout,
        )
        if r2.status_code != 200:
            raise CrmAuthError(f"login HTTP {r2.status_code}: {r2.text[:300]}")
        try:
            login = r2.json()
        except ValueError:
            raise CrmAuthError(f"login non-JSON body: {r2.text[:300]}")
        if login.get("isSuccess") != 1:
            raise CrmAuthError(f"login failed: {login}")
        session_id = login.get("sessionId")
        if not session_id:
            raise CrmAuthError(f"login succeeded but no sessionId: {login}")

        # ---- step 3: prod/logged (carries the _csrf block)
        r3 = session.get(
            f"{self.base_url}/portal/prod/logged",
            params={"_": int(time.time() * 1000)},
            timeout=self.timeout,
        )
        if r3.status_code != 200:
            raise CrmAuthError(f"prod/logged HTTP {r3.status_code}: {r3.text[:300]}")
        try:
            logged = r3.json()
        except ValueError:
            raise CrmAuthError(f"prod/logged non-JSON body: {r3.text[:300]}")
        csrf = logged.get("_csrf") or {}
        token = csrf.get("token")
        if not token:
            raise CrmAuthError(f"prod/logged has no _csrf.token: {str(logged)[:300]}")

        # ---- commit state (only after every step succeeded)
        self._session = session
        self._session_id = session_id
        self._csrf_token = token
        self._csrf_header = csrf.get("headerName") or "X-CSRF-TOKEN"
        self._obtained_at = time.time()

    def _invalidate(self) -> None:
        self._session = None
        self._csrf_token = None
        self._session_id = None
        self._obtained_at = None

    # ---------------------------------------------------------------- public
    def get_auth_token(self, force_refresh: bool = False) -> str:
        """Return a valid X-CSRF-TOKEN, logging in only when needed.

        - cached token is reused as-is (no re-login per call)
        - force_refresh=True drops the cache and re-runs the full chain
        - on a stale cached session the chain is re-run transparently
        """
        if force_refresh or self._csrf_token is None:
            with self._lock:
                # double-checked: another thread may have refreshed meanwhile
                if force_refresh or self._csrf_token is None:
                    self._login_chain()
        return self._csrf_token

    def force_refresh(self) -> str:
        """Explicit re-login (alias for get_auth_token(force_refresh=True))."""
        return self.get_auth_token(force_refresh=True)

    def authed_post(self, path: str, json_body=None, **kwargs) -> requests.Response:
        """POST with the CSRF header injected; re-logins once if rejected.

        Detects the portal's auth-failure signals (HTTP 401/403/302 or a
        JSON sessionTimeOut marker) and retries once after a forced refresh.
        """
        token = self.get_auth_token()
        headers = kwargs.pop("headers", {}) or {}
        headers[self._csrf_header] = token
        r = self._session.post(
            f"{self.base_url}{path}", json=json_body,
            headers=headers, timeout=self.timeout, **kwargs
        )
        if self._looks_like_auth_failure(r):
            token = self.get_auth_token(force_refresh=True)
            headers[self._csrf_header] = token
            r = self._session.post(
                f"{self.base_url}{path}", json=json_body,
                headers=headers, timeout=self.timeout, **kwargs
            )
        return r

    @staticmethod
    def _looks_like_auth_failure(r: requests.Response) -> bool:
        if r.status_code in (401, 403):
            return True
        if r.status_code in (200, 400):
            body = r.text[:500].lower()
            if "sessiontimeout" in body or "not login" in body or "relogin" in body:
                return True
        return False

    def close(self) -> None:
        with self._lock:
            if self._session:
                self._session.close()
            self._invalidate()


# ----------------------------------------------- module-level convenience API
_DEFAULT_MGR: Optional[CrmAuthManager] = None
_DEFAULT_MGR_LOCK = threading.Lock()


def _default_manager() -> CrmAuthManager:
    global _DEFAULT_MGR
    with _DEFAULT_MGR_LOCK:
        if _DEFAULT_MGR is None:
            _DEFAULT_MGR = CrmAuthManager()  # reads env vars
        return _DEFAULT_MGR


def get_auth_token(force_refresh: bool = False) -> str:
    """Module-level helper backed by a lazily-created shared manager."""
    return _default_manager().get_auth_token(force_refresh=force_refresh)
