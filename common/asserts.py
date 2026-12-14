# -*- coding: utf-8 -*-
"""common.asserts - 断言库（HTTP / 业务码 / 字段 / DB 状态四级校验）。

TRUNK (10.26.128.14) 实测：响应为信封结构
    {"res_code": "00000", "res_message": ..., "result": {"resultCode": ...}}
业务码在 body.result.resultCode（裸结构环境则直接在 body.resultCode）。
biz_result() 统一适配两种结构。
"""
from __future__ import annotations


def biz_result(rec: dict) -> dict:
    """取业务结果层：信封结构返回 body['result']，裸结构返回 body 本身。"""
    body = rec.get("body") or {}
    res = body.get("result")
    return res if isinstance(res, dict) else body


def check_http(rec: dict, expect: int = 200) -> tuple[bool, str]:
    actual = rec.get("http_status")
    return actual == expect, f"http_status {actual} != {expect}" if actual != expect else ""


def check_result_code(rec: dict, expect: str = "0") -> tuple[bool, str]:
    actual = biz_result(rec).get("resultCode")
    return actual == expect, f"resultCode {actual!r} != {expect!r}" if actual != expect else ""


def check_field(rec: dict, path: str, expect) -> tuple[bool, str]:
    """按 a.b.c 路径取字段并比对（数组下标用 [0]）。

    path 以 'biz.' 开头时从业务结果层（result 信封）开始解析，
    如 biz.autoReloadInfo.autoReloadEnabled；否则从原始 body 解析（兼容旧用例）。
    """
    if path.startswith("biz."):
        cur = biz_result(rec)
        path = path[len("biz."):]
    else:
        cur = rec.get("body")
    for seg in _split_path(path):
        if cur is None:
            return False, f"path {path}: {seg} 前值为 None"
        if isinstance(cur, list):
            cur = cur[int(seg.strip("[]"))]
        else:
            cur = cur.get(seg)
    return cur == expect, f"{path}={cur!r} != {expect!r}" if cur != expect else ""


def _split_path(path: str):
    out, cur = [], ""
    for ch in path:
        if ch == ".":
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def check_detail(rec: dict, auto_reload_type: str,
                 field: str | None = None, expect=None) -> tuple[bool, str]:
    """在 autoReloadInfo.autoReloadDetailDtoList 中按 autoReloadType 检查明细。

    - 只给 type：断言该类型明细存在（漏补充属性缺陷的核心断言）
    - 给 field+expect：断言该类型明细中字段值相等（多条取第一条）
    """
    info = biz_result(rec).get("autoReloadInfo") or {}
    lst = info.get("autoReloadDetailDtoList") or []
    hits = [d for d in lst if str(d.get("autoReloadType")) == str(auto_reload_type)]
    if not hits:
        return False, f"detail type={auto_reload_type} 不存在（列表 {len(lst)} 条）"
    if field is None:
        return True, ""
    actual = hits[0].get(field)
    return actual == expect, f"detail[{auto_reload_type}].{field}={actual!r} != {expect!r}" if actual != expect else ""


def run_checks(rec: dict, checks: list[dict]) -> tuple[bool, list[dict]]:
    """执行一组断言并返回 (总结论, 明细)。每个 check: {type, path/expect}。

    type: http | result_code | field | field_not_none | detail_exists | detail_field
    """
    results, all_pass = [], True
    for c in checks:
        t = c.get("type")
        if t == "http":
            okk, msg = check_http(rec, c.get("expect", 200))
        elif t == "result_code":
            okk, msg = check_result_code(rec, c.get("expect", "0"))
        elif t == "field":
            okk, msg = check_field(rec, c["path"], c.get("expect"))
        elif t == "detail_exists":
            okk, msg = check_detail(rec, c["autoReloadType"])
        elif t == "detail_field":
            okk, msg = check_detail(rec, c["autoReloadType"], c["field"], c.get("expect"))
        elif t == "field_not_none":
            okk, msg = check_field(rec, c["path"], rec.get("body", {}).get(
                "__placeholder__") if False else _not_none_sentinel())
            okk, msg = _check_not_none(rec, c["path"])
        else:
            okk, msg = False, f"未知断言类型 {t}"
        results.append({"type": t, "path": c.get("path"), "pass": okk, "detail": msg})
        all_pass = all_pass and okk
    return all_pass, results


def _not_none_sentinel():
    return None


def _check_not_none(rec: dict, path: str) -> tuple[bool, str]:
    cur = rec.get("body")
    for seg in _split_path(path):
        if cur is None:
            return False, f"path {path}: 在 {seg} 处为 None"
        if isinstance(cur, list):
            cur = cur[int(seg.strip("[]"))]
        else:
            cur = cur.get(seg)
    return cur is not None, f"{path} 为 None/缺失" if cur is None else ""


def check_db_row(sql: str, expect_map: dict, row: tuple | None) -> tuple[bool, str]:
    """DB 行断言：row 为 query_one 返回的 tuple/None，expect_map 为 {序号: 期望值}。"""
    if row is None:
        return False, "DB 无匹配行"
    for idx, exp in expect_map.items():
        try:
            actual = row[int(idx)]
        except (IndexError, TypeError, ValueError):
            return False, f"列 {idx} 越界"
        if str(actual) != str(exp):
            return False, f"DB 列 {idx}: {actual!r} != {exp!r}"
    return True, ""
