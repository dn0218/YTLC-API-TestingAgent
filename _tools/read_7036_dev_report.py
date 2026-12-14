# -*- coding: utf-8 -*-
"""Extract full text of the dev self-test report docx."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")

from docx import Document

SRC = r"C:\Users\User\.cptr\uploads\52e0d873-5886-4a51-8d41-4cdec65ddb69"
doc = Document(SRC)

print("==== PARAGRAPHS ====")
for p in doc.paragraphs:
    t = p.text.strip()
    if t:
        print(t)

print()
print("==== TABLES ====")
for ti, table in enumerate(doc.tables):
    print(f"--- table {ti} ({len(table.rows)} rows) ---")
    for row in table.rows:
        cells = [c.text.strip().replace("\n", " ") for c in row.cells]
        # dedupe merged cells
        out = []
        for c in cells:
            if not out or out[-1] != c:
                out.append(c)
        print(" | ".join(out))
