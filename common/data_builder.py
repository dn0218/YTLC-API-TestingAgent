# -*- coding: utf-8 -*-
"""
DataBuilder - 前置数据构造与还原（方案 C: 环境事实适配版）
==========================================================

⚠⚠⚠ [R2 轮后标记: 已过时, 勿直接复用] (2026-12-09)
本类的 allocate_to_org / release_msisdns 只写 CC.ACC_NBR —— 而 queryMsisdnList
服务端实际读取 CRM.ACC_NBR (详见 common/db_helper.py 模块头"关键教训")。
R1 轮"维度失效"误判即由该缺口导致。现行正确实现:
apis/queryMsisdnList/test_scenarios.py 的 allocate_org_stock() /
release_t_state() (CC+CC2+CRM 三 schema 镜像划拨 + 按号码清单定点释放)。
本文件保留仅作历史参照, 新用例禁止 import 本类做划拨。

职责:
1. allocate_to_org  : 从公共池划拨 N 个 011x 号码到指定 org (UPDATE ORG_ID)
2. restore_all      : 把本次划拨的号码 ORG_ID 还原为原值 (默认 NULL), 环境零残留
3. release_msisdns  : 接口软锁定还原 (ACC_NBR_STATE 'T' -> 'A'), 保证可重复执行

实测依据 (侦察轮实证):
- BSS 选号只消费公共池 (ORG_ID IS NULL); 划拨到任何 org (41673/41668/49099)
  均不会被 queryMsisdnList 返回 → 用例断言采用"反向验证"口径
- A77820002MN 真实 org = 49099 (CRM.X_DEALER_PROFILE, U CORNER SDN BHD)
- channel 4 真实 org 样本 = 41673 (CC.X_BFM_ORG_CHANNEL)

安全机制:
- 划拨前检查公共池库存, 不足直接抛 DataBuilderError (用例层转 pytest.fail)
- 只划拨 011x 前缀号码 (接口实际出号号段, 避免 0008 测试号段的干扰)
- 还原时恢复"原值"而非硬编码 NULL (记录 original_org_id)
- T->A 释放带 AND ACC_NBR_STATE='T' 守卫, 绝不误改其他状态
"""
from kit.db import query, execute

# 侦察实证的 org 常量
CHANNEL_ORG_SAMPLE = 41673   # channel 4 下的真实 org (X_BFM_ORG_CHANNEL)
BRANCH_ORG = 49099           # A77820002MN 的真实 org (X_DEALER_PROFILE)

POOL_PICK_PREFIX = "011"     # 接口实际出号号段 (0008 段不会被返回)


class DataBuilderError(RuntimeError):
    """数据构造失败（库存不足 / UPDATE 行数不符）。"""


class DataBuilder:
    """一次测试会话的划拨台账 + 还原器。"""

    def __init__(self):
        # 台账: [{"msisdn": str, "original_org_id": object}]
        self._allocations = []

    # ------------------------------------------------------------ 划拨
    def pick_fresh_pool_numbers(self, count: int, prefix: str = None) -> list:
        """从公共池选取 count 个 A 状态未绑定的 011x 号码（不改库）。"""
        prefix = prefix or POOL_PICK_PREFIX
        rows = query(
            "SELECT ACC_NBR FROM CC.ACC_NBR "
            "WHERE ORG_ID IS NULL AND ACC_NBR_STATE = 'A' "
            "AND IS_BINDING_FLAG = 'N' AND ACC_NBR LIKE :1 "
            "AND ROWNUM <= :2",
            [prefix + "%", count])
        msisdns = [r[0] for r in rows]
        if len(msisdns) < count:
            raise DataBuilderError(
                f"公共池 {prefix}x 号码不足: 需要 {count}, 实际 {len(msisdns)}"
                " — 前置数据无法构造, fail-fast")
        return msisdns

    def allocate_to_org(self, org_id: int, count: int,
                        prefix: str = None) -> list:
        """划拨 count 个公共池号码到 org_id (记录原值, 供 restore_all 还原)。

        Returns: 被划拨的 msisdn 列表。
        """
        msisdns = self.pick_fresh_pool_numbers(count, prefix)
        # 记录原值 (理论上全是 None, 但以防万一记实值)
        ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
        rows = query(f"SELECT ACC_NBR, ORG_ID FROM CC.ACC_NBR "
                     f"WHERE ACC_NBR IN ({ph})", msisdns)
        for m, orig_org in rows:
            self._allocations.append({"msisdn": m, "original_org_id": orig_org})

        n = execute(f"UPDATE CC.ACC_NBR SET ORG_ID = :1 WHERE ACC_NBR IN ({ph})",
                    [org_id] + msisdns)
        if n != count:
            raise DataBuilderError(
                f"划拨 UPDATE 影响 {n} 行 (期望 {count}) — 中止并还原")
        return msisdns

    # ------------------------------------------------------------ 还原
    def restore_all(self) -> int:
        """把本次会话划拨的号码 ORG_ID 还原为原值。幂等, 可重复调用。"""
        restored = 0
        for alloc in self._allocations:
            try:
                n = execute(
                    "UPDATE CC.ACC_NBR SET ORG_ID = :1 WHERE ACC_NBR = :2",
                    [alloc["original_org_id"], alloc["msisdn"]])
                restored += n
            except Exception:
                # 单条失败不阻塞其余还原
                continue
        self._allocations = []
        return restored

    @property
    def pending_allocations(self) -> int:
        return len(self._allocations)

    # ------------------------------------------------------------ 释放
    @staticmethod
    def release_msisdns(msisdns) -> int:
        """接口软锁定还原: T -> A (带状态守卫, 不误改其他状态)。"""
        msisdns = [m for m in (msisdns or []) if m]
        if not msisdns:
            return 0
        ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
        return execute(
            f"UPDATE CC.ACC_NBR SET ACC_NBR_STATE = 'A' "
            f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE = 'T'",
            msisdns)
