# -*- coding: utf-8 -*-
"""common.concurrent - 并发执行器（1~2s 突发多发的核心武器）。

针对《任务单 7193》报告的并发缺陷模式：
    用户在 1~2 秒内多次调用"修改自动充值属性"接口（N -> Y 切换），
    系统出现"漏补充属性"（部分 reload 明细未生效/丢失）。

能力：
- barrier 模式：N 个线程对齐到同一瞬间齐发（模拟极端并发）
- burst 模式：间隔 0~500ms 随机/等距突发（模拟用户连点）
- 每个请求独立 requestId（业务幂等键），可溯源
- 收集每次调用的完整 rec（时间戳/请求/响应/耗时/线程）
"""
from __future__ import annotations

import random
import threading
import time

from common.runner import call_api, now_iso


def run_barrier(op: str, payloads: list[dict], timeout: float = 30) -> list[dict]:
    """N 线程对齐同一瞬间齐发（同一 ms 发出全部请求）。

    payloads 数量即线程数。返回按完成顺序的 rec 列表（附加 thread 字段）。
    """
    n = len(payloads)
    barrier = threading.Barrier(n)
    out: list[dict] = []

    def work(i: int):
        try:
            barrier.wait(timeout=timeout)
        except threading.BrokenBarrierError:
            pass
        rec = call_api(op, payloads[i])
        rec["thread"] = i
        out.append(rec)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    t0 = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    out.sort(key=lambda r: r.get("elapsed_ms") or 0)
    print(f"[concurrent] barrier {n} 发齐射完成，墙钟 {(time.time()-t0)*1000:.0f}ms")
    return out


def run_burst(op: str, payloads: list[dict], interval_ms: int = 300,
              jitter_ms: int = 0, timeout: float = 30) -> list[dict]:
    """间隔突发模式：请求在 interval_ms±jitter_ms 间隔内发出（模拟 1~2s 连点）。"""
    out: list[dict] = []
    threads: list[threading.Thread] = []
    t0 = time.time()

    def work(i: int):
        if i > 0:
            delay = (interval_ms + random.randint(-jitter_ms, jitter_ms)) / 1000.0
            time.sleep(max(0.0, delay))
        rec = call_api(op, payloads[i])
        rec["thread"] = i
        out.append(rec)

    for i, p in enumerate(payloads):
        th = threading.Thread(target=work, args=(i,))
        threads.append(th)
        th.start()
        # 顺序启动线程，靠 work 内 sleep 实现间隔
    for th in threads:
        th.join()
    out.sort(key=lambda r: r.get("thread"))
    print(f"[concurrent] burst {len(payloads)} 发完成，墙钟 {(time.time()-t0)*1000:.0f}ms")
    return out


def verify_final_state(op_query: str, params: dict, expect: dict,
                       retries: int = 5, backoff_s: float = 1.0) -> dict:
    """终态复核：轮询查询接口，断言最终状态符合 expect。

    并发结束后系统可能异步落库，立即查询可能读到旧值（正是 7193 报告
    的"漏补充属性"表现窗口），因此带退避重试。
    expect: {"path": expect_value, ...}  path 形如 autoReloadInfo.autoReloadEnabled
    """
    from common.asserts import check_field
    last = None
    for attempt in range(1, retries + 1):
        rec = call_api(op_query, params=params)
        last = rec
        all_ok = True
        for path, val in expect.items():
            okk, _msg = check_field(rec, path, val)
            if not okk:
                all_ok = False
        if all_ok:
            rec["_final_state_pass"] = True
            return rec
        time.sleep(backoff_s * attempt)
    last["_final_state_pass"] = False
    return last
