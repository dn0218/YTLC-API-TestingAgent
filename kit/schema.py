# -*- coding: utf-8 -*-
"""kit.schema - OpenAPI contract reader for the YTLC transferRest interface.

Source of truth: `Default module.openapi.json` (project root, ~1.4MB,
177 paths). Kept as a module-level cache: parse once per process.
"""
import json
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPENAPI_PATH = os.path.join(ROOT_DIR, "Default module.openapi.json")

_cache = {"doc": None}

HTTP_METHODS = ("get", "post", "put", "delete", "patch", "head", "options")


def load_openapi(path=None, force=False):
    """Load (and cache) the OpenAPI document as a dict."""
    if _cache["doc"] is not None and not force:
        return _cache["doc"]
    with open(path or OPENAPI_PATH, encoding="utf-8-sig") as f:
        doc = json.load(f)
    _cache["doc"] = doc
    return doc


def _get_operation(path, method):
    """Locate paths[path][method]; raises KeyError with helpful hints."""
    doc = load_openapi()
    paths = doc.get("paths", {})
    p = path if path.startswith("/") else "/" + path
    if p not in paths:
        # case-insensitive fallback before giving up
        for k in paths:
            if k.lower() == p.lower():
                p = k
                break
        else:
            raise KeyError("path %r not in openapi (have %d paths)" % (path, len(paths)))
    op = paths[p]
    m = (method or "get").lower()
    if m not in op:
        raise KeyError("method %s not defined for %s (have: %s)"
                       % (method, p, [x for x in op if x in HTTP_METHODS]))
    return op[m]


def _resolve_ref(node, depth=0):
    """Inline $ref schemas (components/schemas) up to a sane depth."""
    doc = load_openapi()
    if depth > 6:
        return node
    if isinstance(node, dict):
        if "$ref" in node:
            ref = node["$ref"].lstrip("#/").split("/")
            target = doc
            for part in ref:
                target = target.get(part, {}) if isinstance(target, dict) else {}
            return _resolve_ref(target, depth + 1)
        return {k: _resolve_ref(v, depth + 1) for k, v in node.items()}
    if isinstance(node, list):
        return [_resolve_ref(v, depth + 1) for v in node]
    return node


def _required_of(schema):
    """required-list of a (resolved) schema, OpenAPI 3.1 + swagger-2 style."""
    req = list(schema.get("required") or [])
    if not req:
        req = [k for k, v in (schema.get("properties") or {}).items()
               if isinstance(v, dict) and v.get("required")]
    return req


def _sub_objects(schema):
    """{name: required-list} for every object-typed direct child, including
    array items (paymentTxnDtoList[].amount required 之类)."""
    out = {}
    for name, sub in (schema.get("properties") or {}).items():
        if not isinstance(sub, dict):
            continue
        target = sub
        if target.get("type") == "array" and isinstance(target.get("items"), dict):
            target = target["items"]
        if target.get("type") == "object":
            req = _required_of(target)
            if req:
                out[name] = req
    return out


def get_required_fields(path, method="post"):
    """Extract the required parameters of an endpoint. READ-ONLY.

    Returns dict:
        query:    [name, ...]        required query parameters
        path:     [name, ...]        required path parameters
        header:   [name, ...]        required headers
        body:     [name, ...]        required top-level JSON body fields
        body_nested: {field: [sub-required...]}   object/array-item children,
                     e.g. paymentTxnDtoList -> [amount, paymentMethod]
    """
    op = _get_operation(path, method)
    out = {"query": [], "path": [], "header": [], "body": [], "body_nested": {}}

    for prm in op.get("parameters", []) or []:
        if isinstance(prm, dict) and prm.get("required"):
            loc = prm.get("in", "query")
            if loc in out and prm.get("name"):
                out[loc].append(prm["name"])

    body = op.get("requestBody") or {}
    content = (body.get("content") or {})
    schema = None
    for ctype in ("application/json", "application/x-www-form-urlencoded",
                  "multipart/form-data", "*/*"):
        if ctype in content:
            schema = _resolve_ref(content[ctype].get("schema") or {})
            break
    if schema:
        out["body"] = _required_of(schema)
        out["body_nested"] = _sub_objects(schema)
    return out


def list_paths(filter_str=None):
    """Convenience: list endpoints (optionally filtered by substring)."""
    doc = load_openapi()
    out = []
    for p, ops in doc.get("paths", {}).items():
        for m in ops:
            if m in HTTP_METHODS:
                if filter_str and filter_str.lower() not in p.lower():
                    continue
                out.append((m.upper(), p, (ops[m] or {}).get("summary", "")))
    return out
