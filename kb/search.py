# -*- coding: utf-8 -*-
"""kb/search.py — 本地知识库检索（关键词/BM25-lite + 元数据过滤 + 来源引用）

用法:
    python kb/search.py <query> [--domain db-schema|api|rules|playbook]
                       [--schema CC|CC2|CRM] [--access-mode read|write]
                       [--source-file <substring>] [--top 5] [--json]

返回片段一律带来源引用（文件+行号/锚点）。同 hash 片段去重；幽灵路径
v27_retest_7193 自动改写为 Test_7193（kb/rules/conflict_register.md#C2）。

可选向量扩展: 若安装了 numpy 且 kb/vectors.npz 存在（由 kb/build_vectors.py
生成）则叠加余弦相似度；无依赖时退化为纯 BM25-lite（本项目默认）。
"""
import argparse
import glob
import hashlib
import io
import json
import math
import os
import re
import sys
from datetime import datetime

# NOTE: no import-time stdout wrapping — callers (pytest/MCP) own the streams.
# The CLI entry below wraps only when executed directly.


def _wrap_stdout_utf8():
    if hasattr(sys.stdout, "buffer"):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                      errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KB = os.path.join(ROOT, "kb")

GHOST_PATHS = {"v27_retest_7193/": "Test_7193/", "v27_retest_7193": "Test_7193"}
STOP = set("the a an of and or to is are for with on in at by from as "
           "的 了 是 和 与 在 中 对 从 被 把 一个 这个 那些 if then else".split())


# ------------------------------------------------------------------ loading
def parse_front_matter(text):
    m = re.match(r"\A---\s*\n(.*?)\n---\s*\n", text, re.S)
    meta, body = {}, text
    if m:
        body = text[m.end():]
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                k, v = k.strip(), v.strip()
                if v.startswith("[") and v.endswith("]"):
                    v = [x.strip() for x in v[1:-1].split(",") if x.strip()]
                meta[k] = v
    return meta, body


def read_text(path):
    data = open(path, "rb").read()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def load_corpus():
    """Yield docs: {id, path, meta, chunks:[{text, line_start, line_end}]}"""
    for path in sorted(glob.glob(os.path.join(KB, "**", "*.md"), recursive=True)
                       + glob.glob(os.path.join(ROOT, "INDEX.md"))
                       + glob.glob(os.path.join(ROOT, "agent_sop.md"))):
        text = read_text(path)
        meta, body = parse_front_matter(text)
        rel = os.path.relpath(path, ROOT)
        chunks = []
        cur, start = [], 1
        for i, line in enumerate(body.splitlines(), start=1):
            cur.append(line)
            if len(cur) >= 8 or (line.strip().startswith("#") and len(cur) > 2):
                chunks.append({"text": "\n".join(cur), "line_start": start,
                               "line_end": i})
                cur, start = [], i + 1
        if cur:
            chunks.append({"text": "\n".join(cur), "line_start": start,
                           "line_end": start + len(cur) - 1})
        yield {"id": meta.get("id", rel), "path": rel, "meta": meta,
               "chunks": chunks}


def tokenize(text):
    text = re.sub(r"`[^`]*`", " ", text)
    words = re.findall(r"[A-Za-z_][A-Za-z0-9_\-]{1,}|[\u4e00-\u9fff]", text.lower())
    return [w for w in words if w not in STOP]


def ghost_rewrite(text):
    for g, fixed in GHOST_PATHS.items():
        text = text.replace(g, fixed)
    return text


# ------------------------------------------------------------------ scoring
class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.n_docs = 0
        self.avgdl = 0.0
        self.df = {}
        self.postings = {}   # term -> {doc_id: tf}
        self.doclen = {}
        for doc in docs:
            for ch in doc["chunks"]:
                did = (doc["path"], ch["line_start"])
                toks = tokenize(ch["text"])
                self.doclen[did] = len(toks)
                self.n_docs += 1
                self.avgdl += len(toks)
                for t in set(toks):
                    self.df[t] = self.df.get(t, 0) + 1
                    self.postings.setdefault(t, {})
                    self.postings[t][did] = self.postings[t].get(did, 0) + toks.count(t)
        self.avgdl = self.avgdl / max(1, self.n_docs)
        self.chunk_by_id = {}
        for doc in docs:
            for ch in doc["chunks"]:
                self.chunk_by_id[(doc["path"], ch["line_start"])] = (doc, ch)

    def score(self, query_toks, did):
        s = 0.0
        dl = self.doclen.get(did, 0)
        for t in query_toks:
            postings = self.postings.get(t)
            if not postings:
                continue
            idf = math.log(1 + (self.n_docs - len(postings) + 0.5) / (len(postings) + 0.5))
            tf = postings.get(did, 0)
            if tf:
                s += idf * (tf * (self.k1 + 1)) / (tf + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s


def chunk_matches_filters(doc, q):
    m = doc["meta"]
    if q.domain and q.domain not in (str(m.get("domain", "")) + "/" + doc["path"]):
        return False
    schemas = m.get("schema") or m.get("schemas") or []
    if q.schema:
        schemas = schemas if isinstance(schemas, list) else [schemas]
        if q.schema.upper() not in [str(s).upper() for s in schemas] and \
           q.schema.upper() not in doc["path"].upper():
            return False
    if q.access_mode and q.access_mode != str(m.get("access_mode", "")) and \
       q.access_mode not in doc["path"]:
        return False
    if q.source_file and q.source_file.lower() not in doc["path"].lower():
        # also search inside front-matter source_files lists
        sf = m.get("source_files") or []
        sf = sf if isinstance(sf, list) else [sf]
        if not any(q.source_file.lower() in str(s).lower() for s in sf):
            return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--domain", default="")
    ap.add_argument("--schema", default="")
    ap.add_argument("--access-mode", dest="access_mode", default="")
    ap.add_argument("--source-file", dest="source_file", default="")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    q = ap.parse_args()

    docs = list(load_corpus())
    idx = BM25(docs)
    qtoks = tokenize(ghost_rewrite(q.query))
    scored = []
    seen_hash = set()
    for (path, ls), (doc, ch) in idx.chunk_by_id.items():
        if not chunk_matches_filters(doc, q):
            continue
        s = idx.score(qtoks, (path, ls))
        if s <= 0:
            continue
        h = hashlib.md5(re.sub(r"\s+", " ", ch["text"]).encode()).hexdigest()
        if h in seen_hash:
            continue  # dedupe identical passages (conflict_register C4)
        seen_hash.add(h)
        scored.append((s, doc, ch))
    scored.sort(key=lambda x: -x[0])

    results = []
    for s, doc, ch in scored[:q.top]:
        snippet = ghost_rewrite(ch["text"]).strip()
        results.append({
            "score": round(s, 3),
            "source": f"{doc['path']}#L{ch['line_start']}-{ch['line_end']}",
            "doc_id": doc["id"],
            "meta": {k: v for k, v in doc["meta"].items()
                     if k in ("domain", "schema", "schemas", "access_mode",
                              "freshness", "updated")},
            "snippet": snippet[:1200],
        })

    if q.json:
        print(json.dumps({"query": q.query, "total_docs": len(docs),
                          "results": results}, ensure_ascii=False, indent=1))
    else:
        print(f"[kb/search] query={q.query!r}  docs={len(docs)}  hits={len(results)}")
        for r in results:
            print(f"\n--- score={r['score']}  source={r['source']}  "
                  f"domain={r['meta'].get('domain')}  access={r['meta'].get('access_mode')}")
            print(r["snippet"])
        if not results:
            print("(no hits — try broader terms or drop filters)")
    return 0


if __name__ == "__main__":
    _wrap_stdout_utf8()
    sys.exit(main())
