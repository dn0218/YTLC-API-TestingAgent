# -*- coding: utf-8 -*-
"""
Query-Channel-Configuration 测试前置工具库
========================================

封装三个职责（供 apis/queryMsisdnList/test_scenarios.py 调用）:
1. DB 配置项读写   : get_query_by_channel_id / set_query_by_channel_id
2. 前置数据探针    : 联合校验 ACC_NBR 表中组织/公共池号码的库存与状态分布
3. 返回号码反查    : msisdn -> ORG_ID / STATE / IS_BINDING_FLAG (联合断言用)

依赖关系:
    kit.db  (既有: Oracle 连接层, 复用全局单例, 带重连)
    kit.api (既有: transferRest HTTP 层)

设计约定:
    - 所有 SQL 只带绑定变量, 不拼接用户输入
    - 所有失败抛 DbHelperError, 让 pytest 明确报错而非静默跳过
    - 模块级零状态, 每个函数自包含

【⚠⚠⚠ 关键教训 (R2 轮重测实证, 2026-12-09): 服务端读取的是 CRM.ACC_NBR ⚠⚠⚠】
    queryMsisdnList 服务端 SQL 以 CRM 身份解析裸表 ACC_NBR (V$SQL
    PARSING_SCHEMA_NAME='CRM', ALL_SYNONYMS 中无 ACC_NBR 同义词),
    即实际读取 CRM.ACC_NBR —— 762 万行的独立物理表, 并非本库连接
    直觉里的 CC.ACC_NBR / CC2.ACC_NBR (后两者是另一代/镜像副本,
    与 CRM 侧存在复制延迟, 数据不保证同步)。

    由此得出两条铁律, 违反即复现 R1 轮"维度失效"误判:
    1. 组织库存划拨必须三 schema 镜像写入 (CC + CC2 + CRM 三张
       ACC_NBR 同时 UPDATE ORG_ID), 只写 CC/CC2 服务端"看不见";
       R1 轮 12 次划拨实验全数失效的根因即此。
    2. 接口软锁 T 状态释放也必须三 schema 轮询 (T 可能只出现在
       CC/CC2, CRM 侧 0.5s 内未见 T); 且 CRM.ACC_NBR 存量 T≈580 万条
       属环境既有业务状态 —— 绝不允许批量 UPDATE 释放, 只能按本轮
       返回的号码清单定点释放。

    现行正确实现: apis/queryMsisdnList/test_scenarios.py 的
    allocate_org_stock() / release_t_state() (三 schema 镜像+定点释放);
    common/data_builder.py 为 R1 遗留 (只写 CC), 已标记勿直接复用。
"""
import sys
import threading

from kit.db import query, query_one, execute

# --------------------------------------------------------------- constants
# 前置数据探针使用的组织号段规划（与任务书一致）:
#   channelId=4  -> org 8001, 8002 (渠道自有)
#   dealerBranchCode=A77820002MN -> 属于该渠道的网点
#   org 8003 = 对照组（不应出现在结果里）
CHANNEL_ORG_IDS = (8001, 8002)
CONTROL_ORG_IDS = (8003,)
DEALER_BRANCH_CODE = "A77820002MN"

SQL_SELECT_CONFIG = (
    "SELECT PARAM_VALUE FROM cc2.config_item_param "
    "WHERE PARAM_CODE = 'QUERY_BY_CHANNEL_ID' AND SP_ID = 101"
)
SQL_UPDATE_CONFIG = (
    "UPDATE cc2.config_item_param SET PARAM_VALUE = :1 "
    "WHERE PARAM_CODE = 'QUERY_BY_CHANNEL_ID' AND SP_ID = 101"
)


class DbHelperError(RuntimeError):
    """DB 层操作失败（连接/SQL/配置行不存在）。"""


# ------------------------------------------------------------ 配置项读写
def get_query_by_channel_id() -> str:
    """读取 QUERY_BY_CHANNEL_ID 当前值 ('Y' / 'N' / None)。"""
    try:
        row = query_one(SQL_SELECT_CONFIG)
    except Exception as e:
        raise DbHelperError(f"读取配置项失败: {e}") from e
    if row is None:
        raise DbHelperError(
            "cc2.config_item_param 中不存在 PARAM_CODE='QUERY_BY_CHANNEL_ID',"
            " SP_ID=101 的行 — 前置数据缺失, 无法继续")
    return row[0]


def set_query_by_channel_id(value: str) -> str:
    """UPDATE 配置项并 commit (值约束 'Y'/'N', 期望行数 1)。

    返回更新后的值（供 evictNode payload 的 nodeValue 使用）。
    """
    if value not in ("Y", "N"):
        raise DbHelperError(f"非法配置值: {value!r} (只允许 'Y'/'N')")
    try:
        n = execute(SQL_UPDATE_CONFIG, [value])
    except Exception as e:
        raise DbHelperError(f"更新配置项失败: {e}") from e
    if n != 1:
        raise DbHelperError(
            f"UPDATE 影响 {n} 行 (期望 1) — 检查 WHERE 条件是否命中")
    return value


# ------------------------------------------------------------ 前置数据探针
# ⚠ 以下探针查询 CC.ACC_NBR, 仅作环境画像参考; 判定"服务能否看到库存"
# 必须以 CRM.ACC_NBR 为准 (见模块头部关键教训)。
def count_available_by_org(org_id) -> int:
    """org 下 A 状态、未绑定、可被 queryMsisdnList 返回的号码数。"""
    try:
        row = query_one(
            "SELECT COUNT(*) FROM CC.ACC_NBR "
            "WHERE ORG_ID = :1 AND ACC_NBR_STATE = 'A' AND IS_BINDING_FLAG = 'N'",
            [org_id])
    except Exception as as_db_error:
        raise DbHelperError(
            f"查询 org {org_id} 可用号码数失败: {as_db_error}") from as_db_error
    return (row or (0,))[0]


def count_common_pool() -> int:
    """公共池（ORG_ID IS NULL）A 状态未绑定号码数。"""
    try:
        row = query_one(
            "SELECT COUNT(*) FROM CC.ACC_NBR "
            "WHERE ORG_ID IS NULL AND ACC_NBR_STATE = 'A' "
            "AND IS_BINDING_FLAG = 'N'")
    except Exception as db_error:
        raise DbHelperError(f"查询公共池数量失败: {db_error}") from e
    return (row or (0,))[0]


def get_msisdn_db_state(msisdn: str) -> dict:
    """返回号码在 ACC_NBR 表的状态画像 (联合断言核心)。

    Returns:
        {"org_id": ..., "state": ..., "is_bound": ..., "row_found": bool}
    """
    try:
        rows = query(
            "SELECT ORG_ID, ACC_NBR_STATE, IS_BINDING_FLAG "
            "FROM CC.ACC_NBR WHERE ACC_NBR = :1", [msisdn])
    except Exception as e:
        raise DbHelperError(f"查询号码 {msisdn} 失败: {e}") from e
    if not rows:
        return {"org_id": None, "state": None, "is_bound": None,
                "row_found": False}
    org_id, state, is_bound = rows[0]
    return {"org_id": org_id, "state": state, "is_bound": is_bound,
            "row_found": True}
