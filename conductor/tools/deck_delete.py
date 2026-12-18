#!/usr/bin/env python3
"""deck_delete.py <file.pptx> --slides 3,5-7 [--out <copy.pptx>]: saves a copy of the deck without those slides (default "<name> — edited.pptx" next to it); never changes the original.

Slide numbers are the ones PowerPoint shows (1 = first). Prints what it removed and how many slides are left.
"""
import os, sys


def parse_slides(spec, total):
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if not part: continue
        a, _, b = part.partition("-")
        lo, hi = int(a), int(b or a)
        if lo < 1 or hi > total or lo > hi: raise SystemExit(f"Slide range {part} is outside 1–{total}.")
        out.update(range(lo, hi + 1))
    if not out: raise SystemExit("Name at least one slide, e.g. --slides 3,5-7.")
    if len(out) == total: raise SystemExit("That would remove every slide.")
    return sorted(out)


def main(argv):
    if "--slides" not in argv: sys.exit(__doc__.splitlines()[0])
    i = argv.index("--slides"); spec = argv[i + 1] if i + 1 < len(argv) else ""
    out = argv[argv.index("--out") + 1] if "--out" in argv and argv.index("--out") + 1 < len(argv) else ""
    files = [a for j, a in enumerate(argv) if not a.startswith("--") and argv[j - 1] not in ("--slides", "--out")]
    if len(files) != 1 or not files[0].lower().endswith(".pptx"): sys.exit(__doc__.splitlines()[0])
    src = os.path.abspath(os.path.expanduser(files[0]))
    if not os.path.isfile(src): sys.exit(f"No file at {src}")
    dst = os.path.abspath(os.path.expanduser(out)) if out else os.path.splitext(src)[0] + " \u2014 edited.pptx"
    if dst == src: sys.exit("--out must be a different file: this tool never changes the original.")
    from pptx import Presentation
    prs = Presentation(src)
    ids = prs.slides._sldIdLst
    total = len(ids)
    drop = parse_slides(spec, total)
    for n in reversed(drop):
        sld = ids[n - 1]
        prs.part.drop_rel(sld.rId)
        ids.remove(sld)
    prs.save(dst)
    print(f"Removed slide{'s' if len(drop) != 1 else ''} {', '.join(map(str, drop))} of {total}; {total - len(drop)} left. Saved {dst}")


if __name__ == "__main__":
    main(sys.argv[1:])
