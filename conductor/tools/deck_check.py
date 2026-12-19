#!/usr/bin/env python3
"""deck_check.py <file.pptx> [--json]: lists a deck's likely problems slide by slide (shapes off the slide, text that probably overflows its box, empty placeholders, missing titles) plus the fonts, sizes and colors used across it; read-only.

Overflow is an estimate from the box size, font size and text length (python-pptx can't render), so treat it as
"look at this slide", not proof. Colors are explicit RGB text colors; theme colors show as their theme name. A size
nobody sets on the run or paragraph comes from the placeholder's layout and master (or the deck default for a text
box); "inherited" means none of them says.
"""
import collections, json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import open_pptx

EMU_PER_PT = 12700
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
TITLES = {"TITLE", "CENTER_TITLE", "VERTICAL_TITLE"}   # a subtitle isn't a title


def _name(e): return str(e).split(".")[-1].split(" ")[0]   # "TITLE (1)" -> "TITLE" in old and new python-pptx


def _ph_type(sh):
    try: return _name(sh.placeholder_format.type) if sh.is_placeholder and sh.placeholder_format.type is not None else None
    except (AttributeError, ValueError): return None


def _lvl_sz(lst, level):
    """Size in pt that a list style (a:lstStyle, p:titleStyle...) gives paragraphs at this level, or None."""
    rpr = lst.find(f"{A}lvl{level + 1}pPr/{A}defRPr") if lst is not None else None
    return int(rpr.get("sz")) / 100 if rpr is not None and rpr.get("sz") else None


def _inherited_pt(sh, level, slide, prs):
    """The size a paragraph's text gets when neither the run nor the paragraph sets one: the shape's own list style, then
    its layout and master placeholders', then the master's title/body/other style (placeholders) or the deck's
    default text style (text boxes). None if none of them says."""
    chain, base = [sh], sh
    for _ in range(2):   # slide placeholder -> layout placeholder -> master placeholder
        try: base = base._base_placeholder if base.is_placeholder else None
        except (AttributeError, KeyError, ValueError): base = None
        if base is None: break
        chain.append(base)
    for shp in chain:
        v = _lvl_sz(shp._element.find(f"{P}txBody/{A}lstStyle"), level)
        if v: return v
    try: styles = slide.slide_layout.slide_master._element.find(f"{P}txStyles")
    except AttributeError: styles = None
    t = _ph_type(sh)
    if t: which = "titleStyle" if t in TITLES else "otherStyle" if t in ("DATE", "FOOTER", "SLIDE_NUMBER", "HEADER") else "bodyStyle"
    v = _lvl_sz(styles.find(P + which), level) if styles is not None and t else None
    return v or _lvl_sz(prs.part._element.find(P + "defaultTextStyle"), level)


def _size_pt(run, para, inherited):
    """(size in pt for the overflow estimate, label for the sizes list): "inherited" when nothing says."""
    for f in (run.font, para.font):
        if f.size: return f.size.pt, f"{f.size.pt:g}pt"
    return (inherited, f"{inherited:g}pt") if inherited else (18.0, "inherited")


def _color(font):
    """An explicit text color: "RRGGBB" for RGB, the theme name (ACCENT_1, TEXT_1...) for a theme color, else None."""
    try:
        c = font.color
        if c is None or c.type is None: return None
        if _name(c.type) == "RGB": return str(c.rgb)
        if _name(c.type) == "SCHEME" and c.theme_color is not None: return _name(c.theme_color)
    except (AttributeError, TypeError, ValueError): pass
    return None


def report(path):
    prs = open_pptx(path)
    W, H = prs.slide_width, prs.slide_height
    fonts, sizes, colors = collections.Counter(), collections.Counter(), collections.Counter()
    slides = []
    for si, slide in enumerate(prs.slides, 1):
        issues, has_title = [], False
        for sh in slide.shapes:
            name = sh.name
            if _ph_type(sh) in TITLES:
                has_title = has_title or (sh.has_text_frame and bool(sh.text_frame.text.strip()))
            if sh.left is not None and sh.width is not None:
                if sh.left < -EMU_PER_PT or sh.top < -EMU_PER_PT or sh.left + sh.width > W + EMU_PER_PT or sh.top + sh.height > H + EMU_PER_PT:
                    issues.append(f"'{name}' runs off the slide")
            if not sh.has_text_frame: continue
            tf = sh.text_frame
            if sh.is_placeholder and not tf.text.strip():
                issues.append(f"empty placeholder '{name}'"); continue
            need = 0.0
            for p in tf.paragraphs:
                inh = _inherited_pt(sh, p.level, slide, prs)
                size = max([_size_pt(r, p, inh)[0] for r in p.runs] or [inh or 18.0])
                for r in p.runs:
                    if not r.text.strip(): continue
                    fonts[r.font.name or "(theme font)"] += len(r.text); sizes[_size_pt(r, p, inh)[1]] += len(r.text)
                    c = _color(r.font)
                    if c: colors[c] += len(r.text)
                if sh.width:
                    chars_per_line = max(1, (sh.width / EMU_PER_PT) / (size * 0.5))   # average glyph ~0.5 em
                    lines = p.text.replace("\n", "\v").split("\v")   # a line break (<a:br/>) inside the paragraph starts a line
                    need += sum(max(1, math.ceil(len(l) / chars_per_line)) for l in lines) * size * 1.2
            if sh.height and need > sh.height / EMU_PER_PT * 1.15 and tf.text.strip():
                issues.append(f"'{name}' text probably overflows (~{need:.0f}pt of text in a {sh.height / EMU_PER_PT:.0f}pt box)")
        if not has_title: issues.append("no title")
        slides.append({"slide": si, "issues": issues})
    return {"file": os.path.basename(path), "slides": len(slides), "size_in": f"{W / 914400:.2f} x {H / 914400:.2f}",
            "fonts_by_chars": fonts.most_common(), "sizes_by_chars": sizes.most_common(12), "colors_by_chars": colors.most_common(12),
            "per_slide": [s for s in slides if s["issues"]]}


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1 or not args[0].lower().endswith(".pptx"): sys.exit(__doc__.splitlines()[0])
    path = os.path.abspath(os.path.expanduser(args[0]))
    if not os.path.isfile(path): sys.exit(f"No file at {path}")
    r = report(path)
    if "--json" in argv: print(json.dumps(r, indent=1)); return
    print(f"{r['file']}: {r['slides']} slides, {r['size_in']} in")
    print("Fonts (by characters): " + ", ".join(f"{n} {c}" for n, c in r["fonts_by_chars"]))
    print("Sizes: " + ", ".join(f"{n} {c}" for n, c in r["sizes_by_chars"]))
    if r["colors_by_chars"]: print("Text colors: " + ", ".join(f"{n} {c}" for n, c in r["colors_by_chars"]))
    if not r["per_slide"]: print("No slide-level problems found."); return
    for s in r["per_slide"]: print(f"  slide {s['slide']}: " + "; ".join(s["issues"]))


if __name__ == "__main__":
    main(sys.argv[1:])
