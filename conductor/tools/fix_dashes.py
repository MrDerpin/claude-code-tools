#!/usr/bin/env python3
"""fix_dashes.py <file.md|.txt|.docx> [--check]: closes spaced em dashes ("a — b" -> "a—b", the closed style) in place, keeping Word formatting; --check only counts them.

Only em dashes (—) change; en dashes (–, ranges like 2024–2026) are left alone. A .docx is edited run by run, so bold,
italics and styles stay as they were, including a space and a dash that sit in different runs. Refuses a Word file
that's open (a ~$ lock file next to it). Prints how many dashes it closed (or would close).
"""
import os, re, sys

SPACED = re.compile(r"[ \u00a0]+\u2014[ \u00a0]*|[ \u00a0]*\u2014[ \u00a0]+")


def close_text(text):
    """Returns (new text, how many spaced em dashes were closed)."""
    return SPACED.subn("\u2014", text)


def _paragraphs(doc):
    """Every paragraph in the body, tables (nested too), headers and footers."""
    def walk(container):
        for p in container.paragraphs: yield p
        for t in getattr(container, "tables", []):
            for row in t.rows:
                for cell in row.cells: yield from walk(cell)
    yield from walk(doc)
    for sec in doc.sections:
        for part in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer):
            if part is not None and not part.is_linked_to_previous: yield from walk(part)


def close_docx_paragraph(runs):
    """Closes spaced em dashes inside runs and across run boundaries. Returns how many it closed."""
    n = 0
    for r in runs:
        new, k = close_text(r.text)
        if k: r.text, n = new, n + k
    for a, b in zip(runs, runs[1:]):
        if not a.text or not b.text: continue
        if a.text.endswith("\u2014") and b.text[0] in " \u00a0":
            b.text = b.text.lstrip(" \u00a0"); n += 1
        elif a.text[-1] in " \u00a0" and b.text.startswith("\u2014"):
            a.text = a.text.rstrip(" \u00a0"); n += 1
    return n


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    check = "--check" in argv
    if len(args) != 1: sys.exit(__doc__.splitlines()[0])
    path = os.path.abspath(os.path.expanduser(args[0]))
    if not os.path.isfile(path): sys.exit(f"No file at {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext == ".docx":
        if os.path.exists(os.path.join(os.path.dirname(path), "~$" + os.path.basename(path)[2:])) or \
           os.path.exists(os.path.join(os.path.dirname(path), "~$" + os.path.basename(path))):
            sys.exit("The file is open in Word (a ~$ lock file is next to it). Close it first.")
        import docx
        doc = docx.Document(path)
        n = sum(close_docx_paragraph(list(p.runs)) for p in _paragraphs(doc))
        if n and not check: doc.save(path)
    elif ext in (".md", ".txt", ".markdown"):
        with open(path, encoding="utf-8") as f: text = f.read()
        new, n = close_text(text)
        if n and not check:
            with open(path, "w", encoding="utf-8") as f: f.write(new)
    else:
        sys.exit("Use a .md, .txt or .docx file.")
    print(f"{n} spaced em dash{'es' if n != 1 else ''} {'found' if check else 'closed'} in {os.path.basename(path)}.")


if __name__ == "__main__":
    main(sys.argv[1:])
