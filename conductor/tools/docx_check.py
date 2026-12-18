#!/usr/bin/env python3
"""docx_check.py <file.docx> [--json]: reports a Word file's formatting so a Worker fixes only what's off (fonts and sizes used, heading order and skipped levels, fake headings, blank-paragraph runs, spacing and alignment mix, margins, tables, images); read-only.

Fonts and sizes are resolved the way Word shows them: the run's own setting, else its paragraph style's (and that
style's parents), else the document default.
"""
import collections, json, os, sys


def _style_attr(style, attr):
    while style is not None:
        v = getattr(style.font, attr, None)
        if v is not None: return v
        style = style.base_style
    return None


def _theme_defaults(doc):
    """(body font from the theme, default size from docDefaults): what Word shows when nothing else sets them."""
    import re
    font = size = None
    try:
        for rel in doc.part.rels.values():
            if rel.reltype.endswith("/theme"):
                m = re.search(rb'<a:minorFont>\s*<a:latin typeface="([^"]+)"', rel.target_part.blob)
                if m: font = m.group(1).decode() + " (theme)"
        rpr = doc.styles.element.find(".//{*}docDefaults/{*}rPrDefault/{*}rPr")
        sz = rpr.find("{*}sz") if rpr is not None else None
        if sz is not None: size = int(sz.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val")) / 2
    except Exception: pass
    return font, size


def report(path):
    import docx
    doc = docx.Document(path)
    theme_font, default_pt = _theme_defaults(doc)
    try: dflt = doc.styles.default(docx.enum.style.WD_STYLE_TYPE.PARAGRAPH)
    except Exception: dflt = None
    fonts, sizes, spacing, align = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    headings, fake, blanks, run_blank = [], [], [], 0
    for i, p in enumerate(doc.paragraphs, 1):
        txt = p.text.strip(); sname = p.style.name if p.style is not None else ""
        if not txt:
            run_blank += 1
            if run_blank == 2: blanks.append(i)
            continue
        run_blank = 0
        if sname.lower().startswith("heading"):
            lvl = int(sname.split()[-1]) if sname.split()[-1].isdigit() else 1
            headings.append((i, lvl, txt[:60]))
        elif len(txt) < 80 and p.runs and all(r.bold for r in p.runs if r.text.strip()) and not txt.endswith((".", ":")):
            fake.append((i, txt[:60]))   # a short all-bold line in a body style: probably meant as a heading
        pf = p.paragraph_format
        spacing[(pf.space_before.pt if pf.space_before is not None else None, pf.space_after.pt if pf.space_after is not None else None)] += 1
        align[str(p.alignment).split(".")[-1].split(" ")[0] if p.alignment is not None else "style default"] += 1
        for r in p.runs:
            if not r.text.strip(): continue
            name = r.font.name or _style_attr(p.style, "name") or _style_attr(dflt, "name") or theme_font or "(theme font)"
            size = r.font.size or _style_attr(p.style, "size") or _style_attr(dflt, "size")
            fonts[name] += len(r.text); sizes[f"{size.pt:g}pt" if size else (f"{default_pt:g}pt" if default_pt else "10pt (Word's built-in default)")] += len(r.text)
    skipped = [(i, prev, lvl) for (i, lvl, _), (_, prev, _) in zip(headings[1:], headings) if lvl > prev + 1]
    sec = doc.sections[0] if doc.sections else None
    margins = {k: round(getattr(sec, k).inches, 2) for k in ("top_margin", "bottom_margin", "left_margin", "right_margin")} if sec else {}
    return {"file": os.path.basename(path), "paragraphs": len(doc.paragraphs), "tables": len(doc.tables),
            "images": len(doc.inline_shapes), "fonts_by_chars": fonts.most_common(), "sizes_by_chars": sizes.most_common(),
            "headings": headings, "skipped_heading_levels": skipped, "fake_headings": fake, "blank_runs_start_at_para": blanks,
            "spacing_before_after_pt": [[list(k), v] for k, v in spacing.most_common(6)], "alignment": align.most_common(),
            "margins_in": margins, "page": f"{sec.page_width.inches:.2f} x {sec.page_height.inches:.2f} in" if sec else ""}


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1 or not args[0].lower().endswith(".docx"): sys.exit(__doc__.splitlines()[0])
    path = os.path.abspath(os.path.expanduser(args[0]))
    if not os.path.isfile(path): sys.exit(f"No file at {path}")
    r = report(path)
    if "--json" in argv: print(json.dumps(r, indent=1)); return
    print(f"{r['file']}: {r['paragraphs']} paragraphs, {r['tables']} tables, {r['images']} images, page {r['page']}, margins {r['margins_in']}")
    print("Fonts (by characters): " + ", ".join(f"{n} {c}" for n, c in r["fonts_by_chars"]))
    print("Sizes (by characters): " + ", ".join(f"{n} {c}" for n, c in r["sizes_by_chars"]))
    print(f"Headings: {len(r['headings'])}" + "".join(f"\n  para {i}: H{l} {t}" for i, l, t in r["headings"][:40]))
    for i, prev, lvl in r["skipped_heading_levels"]: print(f"  skipped level: para {i} is H{lvl} right after an H{prev}")
    for i, t in r["fake_headings"]: print(f"  fake heading? para {i} is bold body text: {t}")
    if r["blank_runs_start_at_para"]: print("Two or more blank paragraphs in a row at para " + ", ".join(map(str, r["blank_runs_start_at_para"])))
    print("Spacing before/after (pt), most used: " + ", ".join(f"{k} x{v}" for k, v in r["spacing_before_after_pt"]))
    print("Alignment: " + ", ".join(f"{k} {v}" for k, v in r["alignment"]))


if __name__ == "__main__":
    main(sys.argv[1:])
