"""Shared by the tools: read a document as numbered units (lines of a .md/.txt, paragraphs of a .docx, lines of a .pdf
page), so every report can say exactly where something is. Not a tool itself (files starting with _ aren't listed)."""
import importlib, os, sys


def need(module, package=None):
    """Imports a library a tool needs, or exits with one line saying how to install it."""
    package = package or module
    try: return importlib.import_module(module)
    except ImportError: sys.exit(f"needs {package}: pip3 install {package}")


def need_fitz():
    """PyMuPDF under either of its import names."""
    try: return importlib.import_module("pymupdf")
    except ImportError: return need("fitz", "pymupdf")


def check_out(src, dst):
    """Exits with one line unless dst is a new file, not the original under another spelling (2026-12-19 audit: on a
    Mac "MODEL.xlsx" and "model.xlsx" are the same file, and an existing --out file was overwritten or even deleted)."""
    same = os.path.normcase(dst).casefold() == os.path.normcase(src).casefold()
    try: same = same or (os.path.exists(dst) and os.path.samefile(src, dst))
    except OSError: pass
    if same: sys.exit("--out must be a different file: this tool never changes the original.")
    if os.path.lexists(dst): sys.exit(f"{os.path.basename(dst)} already exists. Pick another --out name (nothing was written).")


def couldnt_open(path, e):
    """Exits 1 with one line on stderr: "couldn't open <file>: <reason>"."""
    reason = (str(e).strip().splitlines() or [""])[0][:150] or type(e).__name__
    if type(e).__name__ in ("PackageNotFoundError", "BadZipFile", "FileDataError", "EmptyFileError", "KeyError") or \
       "not a zip file" in reason.lower():
        reason = f"it's empty, damaged or not really a {os.path.splitext(path)[1] or 'document'}"
    sys.exit(f"couldn't open {os.path.basename(path)}: {reason}")


def open_docx(path):
    docx = need("docx", "python-docx")
    try: return docx.Document(path)
    except Exception as e: couldnt_open(path, e)


def open_pptx(path):
    pptx = need("pptx", "python-pptx")
    try: return pptx.Presentation(path)
    except Exception as e: couldnt_open(path, e)


def open_pdf(path):
    """A PyMuPDF document (use it in a with block); exits with one line if it's damaged or password-protected."""
    fitz = need_fitz()
    try: doc = fitz.open(path)
    except Exception as e: couldnt_open(path, e)
    if doc.needs_pass: doc.close(); couldnt_open(path, "it's password-protected")
    if not doc.is_pdf: doc.close(); couldnt_open(path, "it isn't a PDF")
    return doc


def units(path):
    """[(where, text)] for a .md/.txt/.markdown, .docx or .pdf. `where` is "line 12", "para 7" or "p.3 line 4"."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".md", ".txt", ".markdown"):
        with open(path, encoding="utf-8", errors="replace") as f:
            return [(f"line {i}", l.rstrip("\n")) for i, l in enumerate(f, 1)]
    if ext == ".docx":
        doc = open_docx(path)
        out, n = [], 0
        for p in doc.paragraphs:
            n += 1; out.append((f"para {n}", p.text))
        for ti, t in enumerate(doc.tables, 1):
            for ri, row in enumerate(t.rows, 1):
                for ci, cell in enumerate(row.cells, 1):
                    out.append((f"table {ti} r{ri}c{ci}", cell.text))
        return out
    if ext == ".pdf":
        out = []
        with open_pdf(path) as doc:
            for pi, page in enumerate(doc, 1):
                for li, l in enumerate(page.get_text().splitlines(), 1): out.append((f"p.{pi} line {li}", l))
        return out
    raise SystemExit(f"Can't read {ext or 'that'} files: use .md, .txt, .docx or .pdf.")
