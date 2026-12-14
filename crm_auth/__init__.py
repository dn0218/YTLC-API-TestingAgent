# -*- coding: utf-8 -*-
"""crm_auth - CRM Portal (10.26.128.13:9110) authentication manager.

Exports:
    CrmAuthError        - raised on login/CSRF failures
    CrmAuthManager      - session + CSRF token manager (cached, force-refreshable)
    get_auth_token      - module-level convenience function
"""

from .manager import CrmAuthError, CrmAuthManager, get_auth_token

__all__ = ["CrmAuthError", "CrmAuthManager", "get_auth_token"]
