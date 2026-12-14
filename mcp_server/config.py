# -*- coding: utf-8 -*-
"""mcp_server.config — 可配置低风险免确认白名单（治理决策 #2）。

仅"受控测试低风险动作"可按需免确认；baseline_restore 等高影响动作
不在此表 = 永远强制二次确认。
"""
import os

# 低风险动作: 幂等、可逆、影响面=单配置项
LOW_RISK_TOOLS = {"config_toggle_evict"}


def autoconfirm_allowed(tool_name: str) -> bool:
    """True iff tool may skip explicit confirmation (env-gated)."""
    if os.environ.get("YTLC_AUTOCONFIRM_LOW_RISK") != "1":
        return False
    return tool_name in LOW_RISK_TOOLS
