#!/usr/bin/env python3
"""pdf_text.py <file.pdf> [--toc | --find "<words>" | --pages 12-15]: a PDF's table of contents with page numbers, the pages that mention some words, or the text of just those pages, so nobody reads a whole guide; read-only.

With no option it prints the page count and the table of contents (or, if the PDF has none, each page's first line).
--find is case-insensitive and shows a short snippet per hit. Scanned PDFs without a text layer print nothing useful:
say so in your report instead of guessing.
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import open_pdf


def _opt(argv, name):
    """The value after --find/--pages, or a usage error if it's missing."""
    i = argv.index(name)
    v = argv[i + 1] if i + 1 < len(argv) else ""
    if not v.strip() or v.startswith("--"): sys.exit(f"{name} needs a value.\n" + __doc__.splitlines()[0])
    return v


def main(argv):
    files = [a for j, a in enumerate(argv) if not a.startswith("--") and (j == 0 or argv[j - 1] not in ("--find", "--pages"))]
    if len(files) != 1 or not files[0].lower().endswith(".pdf"): sys.exit(__doc__.splitlines()[0])
    path = os.path.abspath(os.path.expanduser(files[0]))
    if not os.path.isfile(path): sys.exit(f"No file at {path}")
    spec = _opt(argv, "--pages") if "--pages" in argv else None
    words = _opt(argv, "--find") if "--find" in argv else None
    m = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", spec) if spec is not None else None
    if spec is not None and not m: sys.exit(f"--pages takes a page or a range like 12 or 12-15 (got '{spec}').")
    with open_pdf(path) as doc:
        n = doc.page_count
        if spec is not None:
            lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
            if lo < 1 or hi > n or lo > hi: sys.exit(f"Pages {spec} are outside 1–{n}.")
            for p in range(lo, hi + 1):
                print(f"--- page {p} ---\n{doc[p - 1].get_text().strip()}")
            return
        if words is not None:
            rx = re.compile(re.escape(words), re.I); hits = 0
            for p in range(n):
                t = " ".join(doc[p].get_text().split())
                for m in rx.finditer(t):
                    hits += 1; print(f"p.{p + 1}: …{t[max(0, m.start() - 60):m.end() + 60]}…")
                    if hits >= 60: print("(stopped at 60 hits; narrow the words)"); return
            if not hits: print(f'"{words}" isn\'t in {os.path.basename(path)} (or the PDF has no text layer).')
            return
        toc = doc.get_toc()
        print(f"{os.path.basename(path)}: {n} pages")
        if toc:
            for lvl, title, page in toc: print(f"{'  ' * (lvl - 1)}{title} .... p.{page}")
        else:
            print("No table of contents; first line of each page (running headers skipped):")
            pages = [[l.strip() for l in doc[p].get_text().splitlines() if l.strip()] for p in range(n)]
            seen = {}
            for ls in pages:
                for l in set(ls): seen[l] = seen.get(l, 0) + 1
            for p, ls in enumerate(pages, 1):
                first = next((l for l in ls if seen[l] <= max(2, n * 0.2) and not l.isdigit()), "(no text)")
                print(f"  p.{p}: {first[:80]}")


if __name__ == "__main__":
    main(sys.argv[1:])
