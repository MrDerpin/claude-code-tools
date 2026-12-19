#!/usr/bin/env python3
"""fix_dashes.py <file.md|.txt|.docx> [--check]: closes spaced em dashes ("a — b" -> "a—b", the closed style) in place, keeping Word formatting; --check only counts them.

Only em dashes (—) change; en dashes (–, ranges like 2024–2026) are left alone. A .docx is edited run by run, so bold,
italics and styles stay as they were, including a space and a dash that sit in different runs. Refuses a Word file
that's open (a ~$ lock file next to it). In a .md/.txt, code (fenced or `inline`), "| — |" table placeholders and a
line-leading "— Attribution" are left alone, and line endings are kept. Prints how many dashes it closed (or would close).
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import open_docx

SPACED = re.compile(r"[ \u00a0]+\u2014[ \u00a0]*|[ \u00a0]*\u2014[ \u00a0]+")


def close_text(text):
    """Returns (new text, how many spaced em dashes were closed)."""
    return SPACED.subn("\u2014", text)


FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})")
CODE_SPAN = re.compile(r"(`+)[^`].*?(?<!`)\1(?!`)")


def close_markdown(text):
    """close_text for a .md/.txt, leaving alone fenced and inline `code`, "| — |" table placeholders and a line-leading
    "— Attribution". Line endings are kept as they are. Returns (new text, count)."""
    out, n, fence = [], 0, None
    for line in text.splitlines(keepends=True):
        m = FENCE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence): fence = None
            out.append(line); continue
        if m: fence = m.group(1); out.append(line); continue
        code = [c.span() for c in CODE_SPAN.finditer(line)]

        def sub(mt):
            nonlocal n
            dash = mt.start() + mt.group().index("\u2014")
            before, after = line[:dash], line[dash + 1:]
            if any(a < mt.end() and mt.start() < b for a, b in code) or not before.strip(" \t>") or \
               (before.rstrip(" \u00a0").endswith("|") and (after.lstrip(" \u00a0").startswith("|") or not after.strip())):
                return mt.group()
            n += 1; return "\u2014"
        out.append(SPACED.sub(sub, line))
    return "".join(out), n


def _paragraphs(doc):
    """Every paragraph in the body, tables (nested too; a merged cell once), headers and footers."""
    seen = set()
    def walk(container):
        for p in container.paragraphs: yield p
        for t in getattr(container, "tables", []):
            for row in t.rows:
                for cell in row.cells:
                    if cell._tc not in seen: seen.add(cell._tc); yield from walk(cell)
    yield from walk(doc)
    for sec in doc.sections:
        for part in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer):
            if part is not None and not part.is_linked_to_previous: yield from walk(part)


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_SKIP = {W + t for t in ("del", "moveFrom", "rPr", "pPr")}                     # deleted text and properties
_ZERO = {W + t for t in ("rPr", "lastRenderedPageBreak", "fldChar", "instrText", "delText", "softHyphen")}


def _pieces(el):
    """(w:t element or None, text) in reading order for one paragraph: runs inside hyperlinks, tracked insertions and
    content controls too; a tab, break, picture or anything else that isn't text gives "\ufffc", so text either side
    of it is never joined. Text boxes (paragraphs inside a run) are left out."""
    for c in el:
        if c.tag == W + "r":
            for x in c:
                if x.tag == W + "t": yield x, x.text or ""
                elif x.tag == W + "noBreakHyphen": yield None, "-"
                elif x.tag not in _ZERO: yield None, "\ufffc"
        elif c.tag not in _SKIP and c.tag != W + "p":
            yield from _pieces(c)


def close_docx_paragraph(p):
    """Closes spaced em dashes in one python-docx paragraph, inside runs and across truly adjacent ones, by deleting the
    spaces in whichever w:t holds them (so each run keeps its formatting). Returns how many it closed."""
    where, text = [], []
    for t, s in _pieces(p._p if hasattr(p, "_p") else p):
        where += [(t, i) for i in range(len(s))]; text.append(s)
    drop = {}
    matches = list(SPACED.finditer("".join(text)))
    for m in matches:
        for i in range(m.start(), m.end()):
            t, k = where[i]
            if t is not None and t.text[k] != "\u2014": drop.setdefault(t, set()).add(k)
    for t, ks in drop.items():
        t.text = "".join(ch for k, ch in enumerate(t.text) if k not in ks)
    return len(matches)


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
        doc = open_docx(path)
        n = sum(close_docx_paragraph(p) for p in _paragraphs(doc))
        if n and not check: doc.save(path)
    elif ext in (".md", ".txt", ".markdown"):
        try:
            with open(path, encoding="utf-8", newline="") as f: text = f.read()
        except UnicodeDecodeError:
            sys.exit(f"couldn't read {os.path.basename(path)}: it isn't UTF-8 text (save it as UTF-8 first)")
        new, n = close_markdown(text)
        if n and not check:
            with open(path, "w", encoding="utf-8", newline="") as f: f.write(new)
    else:
        sys.exit("Use a .md, .txt or .docx file.")
    print(f"{n} spaced em dash{'es' if n != 1 else ''} {'found' if check else 'closed'} in {os.path.basename(path)}.")


if __name__ == "__main__":
    main(sys.argv[1:])
