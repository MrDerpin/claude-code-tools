#!/usr/bin/env python3
"""deck_delete.py <file.pptx> --slides 3,5-7 [--out <copy.pptx>]: saves a copy of the deck without those slides (default "<name> — edited.pptx" next to it, or "... (2)" if that's taken); never changes the original.

Slide numbers are the ones PowerPoint shows (1 = first). Prints what it removed and how many slides are left.
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import check_out, open_pptx


def parse_slides(spec, total):
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if not part: continue
        m = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", part)
        if not m: raise SystemExit(f"--slides takes slide numbers and ranges like 3,5-7 (got '{part}').")
        lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
        if lo < 1 or hi > total or lo > hi: raise SystemExit(f"Slide range {part} is outside 1–{total}.")
        out.update(range(lo, hi + 1))
    if not out: raise SystemExit("Name at least one slide, e.g. --slides 3,5-7.")
    if len(out) == total: raise SystemExit("That would remove every slide.")
    return sorted(out)


P14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def forget_slides(pres, gone_ids, gone_rids):
    """Takes deleted slides out of the deck's sections and custom shows too, or PowerPoint asks to repair the copy
    (2026-12-19 audit). Sections that end up empty stay, with their names, as PowerPoint itself leaves them."""
    for el in list(pres.iter(P14 + "sldId")):
        if el.get("id") in gone_ids: el.getparent().remove(el)
    for el in list(pres.iter(P + "sld")):
        if el.get(R_ID) in gone_rids and el.getparent() is not None and el.getparent().tag == P + "sldLst":
            el.getparent().remove(el)


def main(argv):
    if "--slides" not in argv: sys.exit(__doc__.splitlines()[0])
    i = argv.index("--slides"); spec = argv[i + 1] if i + 1 < len(argv) else ""
    out = argv[argv.index("--out") + 1] if "--out" in argv and argv.index("--out") + 1 < len(argv) else ""
    if "--out" in argv and (not out or out.startswith("--")): sys.exit("--out needs a file name.\n" + __doc__.splitlines()[0])
    files = [a for j, a in enumerate(argv) if not a.startswith("--") and (j == 0 or argv[j - 1] not in ("--slides", "--out"))]
    if len(files) != 1 or not files[0].lower().endswith(".pptx"): sys.exit(__doc__.splitlines()[0])
    src = os.path.abspath(os.path.expanduser(files[0]))
    if not os.path.isfile(src): sys.exit(f"No file at {src}")
    if out:
        dst = os.path.abspath(os.path.expanduser(out))
    else:   # never overwrite an earlier copy: "<name> — edited (2).pptx" and so on
        base = os.path.splitext(src)[0] + " \u2014 edited"; dst, k = base + ".pptx", 2
        while os.path.exists(dst): dst, k = f"{base} ({k}).pptx", k + 1
    check_out(src, dst)
    prs = open_pptx(src)
    ids = prs.slides._sldIdLst
    total = len(ids)
    drop = parse_slides(spec, total)
    gone_ids, gone_rids = set(), set()
    for n in reversed(drop):
        sld = ids[n - 1]
        gone_ids.add(str(sld.id)); gone_rids.add(sld.rId)
        prs.part.drop_rel(sld.rId)
        ids.remove(sld)
    forget_slides(prs.part._element, gone_ids, gone_rids)
    prs.save(dst)
    print(f"Removed slide{'s' if len(drop) != 1 else ''} {', '.join(map(str, drop))} of {total}; {total - len(drop)} left. Saved {dst}")


if __name__ == "__main__":
    main(sys.argv[1:])
