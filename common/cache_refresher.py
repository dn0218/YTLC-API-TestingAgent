# -*- coding: utf-8 -*-
"""
缓存刷新工具（evictNode 封装）
================================

SOP 绝对关键路径: 修改 cc2.config_item_param 后必须调用 evictNode,
否则服务端缓存的配置项不生效。本模块封装:
1. evict_config_node        : 刷新 QUERY_BY_CHANNEL_ID 节点
2. evict_node(payload)      : 通用节点刷新（其他配置项复用）

调用方式（强制约定）:
    from crm_auth.manager import _default_manager
    manager.authed_post(path, json_body=payload)

    说明: crm_auth.manager 模块级只导出了 get_auth_token,
    authed_post 是 CrmAuthManager 实例方法 — 通过 _default_manager()
    拿到进程级共享单例（自动重登/CSRF 注入/401 重试已内置）。
"""
import time

from crm_auth.manager import _default_manager

# --------------------------------------------------------------- constants
EVICT_PATH = "/portal/cvbs/api/order/userRole/evictNode"

# 节点路径结构（与 10.26.128.13 侧 CacheRefresh 树一致）
CONFIG_NODE_PARENT = "/CONFIG_ITEM_101/CUSTOMER_CARE/ACC_NBR_CHOOSE"
CONFIG_NODE_PATH = f"{CONFIG_NODE_PARENT}/QUERY_BY_CHANNEL_ID"

EVICT_OK_STATUS = 200


class CacheRefreshError(RuntimeError):
    """evictNode 调用失败（HTTP 非 200 / 网络异常）。"""


def build_evict_payload(node_value: str) -> dict:
    """构造 QUERY_BY_CHANNEL_ID 节点的 evictNode payload。

    Args:
        node_value: 'Y' 或 'N' — DB 更新后的目标值（写入 nodeValue 字段）。
    """
    return {
        "requestParam": {
            "nodeName": "QUERY_BY_CHANNEL_ID",
            "isLock": "false",
            "path": CONFIG_NODE_PATH,
            "nodeValue": node_value,
            "isOpen": "false",
            "level": 4,
            "parent": CONFIG_NODE_PARENT,
            "isLeaf": True,
            "expanded": False,
            "zsmart_fish_flag": True,
        }
    }


def evict_node(payload: dict) -> dict:
    """调用 evictNode（唯一合法通道: authed_post），返回响应 JSON。

    authed_post 已内置: token 失效自动重登 + 重试、CSRF header 注入。
    """
    manager = _default_manager()
    try:
        resp = manager.authed_post(EVICT_PATH, json_body=payload)
    except Exception as e:
        raise CacheRefreshError(f"evictNode 网络失败: {e}") from e
    if resp.status_code != EVICT_OK_STATUS:
        raise CacheRefreshError(
            f"evictNode HTTP {resp.status_code}: {resp.text[:200]}")
    try:
        return resp.json()
    except ValueError:
        # evictNode 成功时返回空 body（HAR 实证）, 空文本按成功处理
        if not resp.text.strip():
            return {}
        raise CacheRefreshError(
            f"evictNode 返回非 JSON body: {resp.text[:200]}")


def evict_config_node(node_value: str, retries: int = 2,
                      backoff_seconds: float = 1.0) -> dict:
    """刷新 QUERY_BY_CHANNEL_ID 节点（带轻量重试）。

    Args:
        node_value: 'Y'/'N'，写入 payload 的 nodeValue。
        retries:    失败重试次数（默认 2 次）。
        backoff_seconds: 重试间隔（指数退避基准）。

    Raises:
        CacheRefreshError: 所有重试均失败。
    """
    payload = build_evict_payload(node_value)
    last_err = None
    for attempt in range(retries + 1):
        try:
            return evict_node(payload)
        except CacheRefreshError as e:
            last_err = e
            if attempt < retries:
                time.sleep(backoff_seconds * (attempt + 1))
    raise CacheRefreshError(
        f"evictNode 重试 {retries + 1} 次仍失败: {last_err}") from last_err


# ---------------------------------------------------------------- aliases
# 常用别名: 测试代码里语义更直接
def refresh_query_by_channel_id_cache(node_value: str) -> dict:
    """set_query_by_channel_id -> evict 的标准两步走（第二步）。"""
    return evict_config_node(node_value)
