#!/usr/bin/env python3
"""deck_check.py <file.pptx> [--json]: lists a deck's likely problems slide by slide (shapes off the slide, text that probably overflows its box, empty placeholders, missing titles) plus the fonts, sizes and colors used across it; read-only.

Overflow is an estimate from the box size, font size and text length (python-pptx can't render), so treat it as
"look at this slide", not proof. Colors are explicit RGB text colors; theme colors show as their theme name.
"""
import collections, json, math, os, sys

EMU_PER_PT = 12700


def _size_pt(run, para, frame_default=18.0):
    for f in (run.font, para.font):
        if f.size: return f.size.pt
    return frame_default


def report(path):
    from pptx import Presentation
    from pptx.util import Emu
    prs = Presentation(path)
    W, H = prs.slide_width, prs.slide_height
    fonts, sizes, colors = collections.Counter(), collections.Counter(), collections.Counter()
    slides = []
    for si, slide in enumerate(prs.slides, 1):
        issues, has_title = [], False
        for sh in slide.shapes:
            name = sh.name
            if sh.is_placeholder and sh.placeholder_format.type is not None and "TITLE" in str(sh.placeholder_format.type):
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
                text = "".join(r.text for r in p.runs)
                size = max([_size_pt(r, p) for r in p.runs] or [18.0])
                for r in p.runs:
                    if not r.text.strip(): continue
                    fonts[r.font.name or "(theme font)"] += len(r.text); sizes[f"{_size_pt(r, p):g}pt"] += len(r.text)
                    try:
                        c = r.font.color
                        if c and c.type is not None: colors[str(c.rgb) if c.rgb is not None else str(c.theme_color).split(".")[-1].split(" ")[0]] += len(r.text)
                    except (AttributeError, TypeError): pass
                if sh.width:
                    chars_per_line = max(1, (sh.width / EMU_PER_PT) / (size * 0.5))   # average glyph ~0.5 em
                    need += max(1, math.ceil(len(text) / chars_per_line)) * size * 1.2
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
