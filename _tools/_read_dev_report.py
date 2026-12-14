# -*- coding: utf-8 -*-
"""Read dev self-test report docx."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")

from docx import Document  # noqa: E402

PATH = r"C:\Users\User\.cptr\uploads\52e0d873-5886-4a51-8d41-4cdec65ddb69"
d = Document(PATH)
for p in d.paragraphs:
    if p.text.strip():
        print(p.text)
for t_i, t in enumerate(d.tables):
    print(f"--- TABLE {t_i} ---")
    for row in t.rows:
        cells = [c.text.strip().replace("\n", " ") for c in row.cells]
        print(" | ".join(cells))
print("---- END ----")
