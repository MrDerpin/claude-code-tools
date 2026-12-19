#!/usr/bin/env python3
"""docx_check.py <file.docx> [--json]: reports a Word file's formatting so a Worker fixes only what's off (fonts and sizes used, heading order and skipped levels, fake headings, blank-paragraph runs, spacing and alignment mix, margins, tables, images); read-only.

Fonts and sizes are resolved the way Word shows them: the run's own setting, else its paragraph style's (and that
style's parents), else the document default. A theme font shows as the theme's heading (major) or body (minor) font,
marked "(theme)".
"""
import collections, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import open_docx

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _style_attr(style, attr):
    while style is not None:
        v = getattr(style.font, attr, None)
        if v is not None: return v
        style = style.base_style
    return None


def _theme(doc):
    """{"major": heading font, "minor": body font} from the document's theme, each marked "(theme)"."""
    out = {}
    try:
        for rel in doc.part.rels.values():
            if rel.reltype.endswith("/theme"):
                for kind, face in re.findall(rb'<a:(major|minor)Font>\s*<a:latin typeface="([^"]*)"', rel.target_part.blob):
                    if face: out[kind.decode()] = face.decode() + " (theme)"
    except Exception: pass
    return out


def _rfonts(el, theme):
    """The font an rPr-holding element (run, style, docDefaults) sets, or None: a theme ref (+mj/+mn, asciiTheme) wins
    over a named font, the way Word reads it."""
    rpr = el if el is not None and el.tag == W + "rPr" else (el.find(W + "rPr") if el is not None else None)
    f = rpr.find(W + "rFonts") if rpr is not None else None
    if f is None: return None
    ref = f.get(W + "asciiTheme") or f.get(W + "hAnsiTheme")
    if ref: return theme.get("major" if ref.startswith("major") else "minor", "(theme font)")
    name = f.get(W + "ascii") or f.get(W + "hAnsi")
    if name in ("+mj-lt", "+mn-lt"): return theme.get("major" if name == "+mj-lt" else "minor", "(theme font)")
    return name


def _style_font(style, theme):
    while style is not None:
        v = _rfonts(style.element, theme)
        if v: return v
        style = style.base_style
    return None


def _defaults(doc, theme):
    """(font, size in pt) from docDefaults: what Word shows when no style sets them (font falls back to the body theme font)."""
    font = size = None
    try:
        rpr = doc.styles.element.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")
        font = _rfonts(rpr, theme)
        sz = rpr.find(W + "sz") if rpr is not None else None
        if sz is not None: size = int(sz.get(W + "val")) / 2
    except Exception: pass
    return font or theme.get("minor"), size


def report(path):
    doc = open_docx(path)
    import docx
    theme = _theme(doc)
    theme_font, default_pt = _defaults(doc, theme)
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
            name = (_rfonts(r._r, theme) or _style_font(r.style if r.style is not None and r.style.style_id != "DefaultParagraphFont" else None, theme)
                    or _style_font(p.style, theme) or _style_font(dflt, theme) or theme_font or "(theme font)")
            size = r.font.size or _style_attr(p.style, "size") or _style_attr(dflt, "size")
            fonts[name] += len(r.text); sizes[f"{size.pt:g}pt" if size else (f"{default_pt:g}pt" if default_pt else "10pt (Word's built-in default)")] += len(r.text)
    skipped = [(i, prev, lvl) for (i, lvl, _), (_, prev, _) in zip(headings[1:], headings) if lvl > prev + 1]
    sec = doc.sections[0] if doc.sections else None
    inch = lambda v: round(v.inches, 2) if v is not None else None   # a bare <w:sectPr/> has no page size or margins
    margins = {k: inch(getattr(sec, k)) for k in ("top_margin", "bottom_margin", "left_margin", "right_margin")} if sec else {}
    page = (f"{sec.page_width.inches:.2f} x {sec.page_height.inches:.2f} in" if sec.page_width is not None and sec.page_height is not None
            else "size not set (Word's default)") if sec else ""
    return {"file": os.path.basename(path), "paragraphs": len(doc.paragraphs), "tables": len(doc.tables),
            "images": len(doc.inline_shapes), "fonts_by_chars": fonts.most_common(), "sizes_by_chars": sizes.most_common(),
            "headings": headings, "skipped_heading_levels": skipped, "fake_headings": fake, "blank_runs_start_at_para": blanks,
            "spacing_before_after_pt": [[list(k), v] for k, v in spacing.most_common(6)], "alignment": align.most_common(),
            "margins_in": margins, "page": page}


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
