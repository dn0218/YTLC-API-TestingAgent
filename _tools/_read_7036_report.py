# -*- coding: utf-8 -*-
"""Extract text from the dev self-test docx ([任务单7036]自测报告)."""
import sys

try:
    from docx import Document
except ImportError:
    print("python-docx not installed")
    sys.exit(1)

path = sys.argv[1]
doc = Document(path)

print("==== PARAGRAPHS ====")
for i, p in enumerate(doc.paragraphs):
    t = p.text.strip()
    if t:
        style = p.style.name if p.style else ""
        print(f"[{i}][{style}] {t}")

print()
print("==== TABLES ====")
for ti, table in enumerate(doc.tables):
    print(f"--- table {ti} ({len(table.rows)}x{len(table.columns)}) ---")
    for row in table.rows:
        cells = [c.text.strip().replace("\n", " ") for c in row.cells]
        print(" | ".join(cells))
