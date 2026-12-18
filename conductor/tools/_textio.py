"""Shared by the tools: read a document as numbered units (lines of a .md/.txt, paragraphs of a .docx, lines of a .pdf
page), so every report can say exactly where something is. Not a tool itself (files starting with _ aren't listed)."""
import os


def units(path):
    """[(where, text)] for a .md/.txt/.markdown, .docx or .pdf. `where` is "line 12", "para 7" or "p.3 line 4"."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".md", ".txt", ".markdown"):
        with open(path, encoding="utf-8", errors="replace") as f:
            return [(f"line {i}", l.rstrip("\n")) for i, l in enumerate(f, 1)]
    if ext == ".docx":
        import docx
        doc = docx.Document(path)
        out, n = [], 0
        for p in doc.paragraphs:
            n += 1; out.append((f"para {n}", p.text))
        for ti, t in enumerate(doc.tables, 1):
            for ri, row in enumerate(t.rows, 1):
                for ci, cell in enumerate(row.cells, 1):
                    out.append((f"table {ti} r{ri}c{ci}", cell.text))
        return out
    if ext == ".pdf":
        try: import pymupdf as fitz
        except ImportError: import fitz
        out = []
        with fitz.open(path) as doc:
            for pi, page in enumerate(doc, 1):
                for li, l in enumerate(page.get_text().splitlines(), 1): out.append((f"p.{pi} line {li}", l))
        return out
    raise SystemExit(f"Can't read {ext or 'that'} files: use .md, .txt, .docx or .pdf.")
