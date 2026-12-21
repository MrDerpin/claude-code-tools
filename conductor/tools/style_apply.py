#!/usr/bin/env python3
"""style_apply.py <file.docx|.pptx|.xlsx> --style <style.json> [--out <copy>] [--check] [--json]: saves a copy with fonts and sizes set to the house style from style_extract (default "<name> — styled.<ext>" next to it, "(2)" if taken); --check lists what would change and writes nothing. Never changes the original.

Only font names and sizes change (plus a Word file's line spacing and margins, when style.json has them): bold,
italics, colors, fills, bullets and wording stay. Titles and headings are found the way style_extract finds them.
Body text at the document's own usual size moves to the house body size; body text at other sizes (footnotes, source
lines, a big number) keeps its size and gets only the font, and is listed as kept. Word: body paragraphs and tables
change, headers and footers don't, and the Normal, Title and Heading styles are updated too. PowerPoint: tables and
charts aren't touched; check the copy with deck_check.py afterwards, since bigger text can overflow a box. Excel: the
workbook's font list is edited in place (so charts, formulas and formats all survive); bold text counts as a header.
Refuses a file that's open in Office (a ~$ lock file next to it).
"""
import collections, json, os, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import check_out, need, open_docx, open_pptx
import style_extract as se

W = se.W


class Plan:
    """What changes, counted: (part, what, from, to) -> how many runs/cells; kept sizes: (part, size) -> runs."""
    def __init__(self, unit):
        self.unit, self.changes, self.kept = unit, collections.Counter(), collections.Counter()

    def change(self, part, what, old, new, n=1):
        if old != new: self.changes[(part, what, se._show(old) if old is not None else "(not set)", se._show(new))] += n

    def rows(self):
        def unit(p, w):
            if p.endswith(" style"): return "style"
            return {"line spacing": "paragraphs", "margins": "sections"}.get(w, self.unit)
        ch = [{"part": p, "what": w, "from": a, "to": b, "count": n, "unit": unit(p, w)}
              for (p, w, a, b), n in sorted(self.changes.items()) if n]   # a workbook font no cell uses changes silently
        kept = [{"part": p, "size": s, "count": n} for (p, s), n in sorted(self.kept.items())]
        return ch, kept


def target(style_sect, part):
    t = style_sect.get(part) if isinstance(style_sect.get(part), dict) else {}
    return {k: t[k] for k in ("font", "size") if k in t}


# ---------- Word ----------

def strip_theme_font(el):
    """Drop the theme-font attributes from an element's rFonts, so the named font is the one Word shows."""
    rpr = el if el.tag == W + "rPr" else el.find(W + "rPr")
    f = rpr.find(W + "rFonts") if rpr is not None else None
    if f is not None:
        for a in ("asciiTheme", "hAnsiTheme"): f.attrib.pop(W + a, None)


def set_docx_font(owner, element, name):
    owner.font.name = name
    strip_theme_font(element)


def all_paragraphs(container):
    """Paragraphs of a body, cell, header or footer, then those of its tables (nested tables too)."""
    for p in container.paragraphs: yield p
    for t in getattr(container, "tables", []):
        for row in t.rows:
            for cell in row.cells: yield from all_paragraphs(cell)


def _style_chain(style, getter):
    while style is not None:
        v = getter(style)
        if v is not None: return v
        style = style.base_style
    return None


def apply_docx(doc, sect, plan):
    from docx.shared import Pt
    fonts = se.DocxFonts(doc)
    rows, body_size = se.classify_docx(doc, fonts)
    want = []   # (run, paragraph, font it should end with, size it should end with)

    def decide(r, p, part, f, s, t, size_ok):
        nf = t.get("font") or f
        ns = s
        if "size" in t:
            if size_ok: ns = t["size"]
            elif s != t["size"]: plan.kept[(part, s)] += 1
        plan.change(part, "font", f, nf); plan.change(part, "size", s, ns)
        want.append((r, p, nf, ns))

    for p, kind, rs in rows:
        t = target(sect, kind) if kind != "skip" else {}
        for r, f, s in rs:
            decide(r, p, kind, f, s, t, kind != "body" or (body_size is not None and abs(s - body_size) <= 0.5))
    seen = {id(p._p) for p, _, _ in rows}
    body = target(sect, "body")
    for t in doc.tables:   # table text is body text; the same size rule
        for row in t.rows:
            for cell in row.cells:
                for p in all_paragraphs(cell):
                    if id(p._p) in seen: continue
                    seen.add(id(p._p))
                    for r in se.runs_of(p):
                        if r.text.strip():
                            s = fonts.size(r, p)
                            decide(r, p, "table", fonts.font(r, p), s, body, body_size is not None and abs(s - body_size) <= 0.5)
    for sec in doc.sections:   # headers and footers keep what they have, even when a style they use changes
        for hf in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer, sec.even_page_header, sec.even_page_footer):
            try:
                if hf.is_linked_to_previous: continue
                paras = list(all_paragraphs(hf))
            except Exception: continue
            for p in paras:
                for r in se.runs_of(p):
                    if r.text.strip(): want.append((r, p, fonts.font(r, p), fonts.size(r, p)))
    # the styles themselves, so new text typed into the copy matches
    for sname, part in [("Normal", "body"), ("Title", "title")] + [(f"Heading {i}", f"heading{i}") for i in range(1, 10)]:
        t = target(sect, part)
        if not t: continue
        try: st = doc.styles[sname]
        except KeyError: continue
        if "font" in t:
            cur = fonts._plain(_style_chain(st, lambda x: fonts.dc._rfonts(x.element, fonts.theme)) or fonts.default_font)
            if cur != t["font"]:
                plan.change(f"{sname} style", "font", cur, t["font"]); set_docx_font(st, st.element, t["font"])
        if "size" in t:
            cur = _style_chain(st, lambda x: x.font.size)
            cur = se.num(cur.pt) if cur else se.num(fonts.default_pt or 10)
            if cur != t["size"]:
                plan.change(f"{sname} style", "size", cur, t["size"]); st.font.size = Pt(t["size"])
    ls = sect.get("line_spacing")
    if ls is not None:
        for p, kind, _ in rows:
            if kind != "body": continue
            cur = fonts.line_spacing(p)
            if cur != ls:
                plan.change("body", "line spacing", cur, ls)
                p.paragraph_format.line_spacing = Pt(float(str(ls)[:-2])) if isinstance(ls, str) else float(ls)
    m = sect.get("margins_in")
    if isinstance(m, dict):
        from docx.shared import Inches
        for sec in doc.sections:
            for k in ("top", "bottom", "left", "right"):
                if k not in m: continue
                cur = getattr(sec, f"{k}_margin")
                cur = round(cur.inches, 2) if cur is not None else None
                if cur != m[k]:
                    plan.change("page", "margins", cur, m[k]); setattr(sec, f"{k}_margin", Inches(m[k]))
    for r, p, nf, ns in want:   # set each run so it ends up as planned, now that the styles may have moved
        if nf and fonts.font(r, p) != nf: set_docx_font(r, r._r, nf)
        if ns is not None and fonts.size(r, p) != ns: r.font.size = Pt(ns)


# ---------- PowerPoint ----------

def apply_pptx(prs, sect, plan):
    from pptx.util import Pt
    theme = se.theme_fonts(prs)
    has_titles = se.deck_has_titles(prs)
    slides = [se.classify_slide(s, prs, theme, has_titles) for s in prs.slides]
    c = collections.Counter()
    for items in slides:
        for r, kind, _, s in items:
            if kind == "body": c[s] += len(r.text)
    body_size = se.top(c)[0]
    title, body = target(sect, "title"), target(sect, "body")
    for items in slides:
        for r, kind, f, s in items:
            if kind == "skip":   # display text on a slide without a title (a cover, a big number): font only
                t, size_ok = {"font": title.get("font")} if title.get("font") else {}, False
            else:
                t = title if kind == "title" else body
                size_ok = kind == "title" or (body_size is not None and abs(s - body_size) <= 0.5)
            nf, ns = t.get("font") or f, s
            if "size" in t:
                if size_ok: ns = t["size"]
                elif s != t["size"]: plan.kept[(kind, s)] += 1
            plan.change(kind, "font", f, nf); plan.change(kind, "size", s, ns)
            if nf and nf != f: r.font.name = nf
            if ns != s: r.font.size = Pt(ns)


# ---------- Excel ----------

def apply_xlsx(path, sect, plan):
    """The new styles.xml bytes (None if nothing changes). Each font record in the workbook's font list gets the house
    font; its size moves only when it's the workbook's usual size for that part (body or header)."""
    etree = need("lxml.etree", "lxml")
    X = se.X
    fonts, cells = se.xlsx_cells(path)
    used = collections.Counter()
    sizes = {"body": collections.Counter(), "header": collections.Counter()}
    for (fi, is_text), n in cells.items():
        f = fonts[fi] if fi < len(fonts) else (None, 11, False)
        sizes[se.xlsx_kind(f, is_text)][f[1]] += n; used[fi] += n
    usual = {k: se.top(v)[0] for k, v in sizes.items()}
    with zipfile.ZipFile(path) as z:
        if "xl/styles.xml" not in z.namelist(): return None
        root = etree.fromstring(z.read("xl/styles.xml"), etree.XMLParser(resolve_entities=False, no_network=True))
    changed = False
    for i, el in enumerate(root.iterfind(f"{X}fonts/{X}font")):
        name, bold = fonts[i][0], fonts[i][2]
        part = "header" if bold and target(sect, "header") else "body"
        t = target(sect, part)
        size = fonts[i][1]
        n = used.get(i, 0)
        if t.get("font") and t["font"] != name:
            plan.change(part, "font", name, t["font"], n)
            ne = el.find(X + "name")
            if ne is None: ne = etree.SubElement(el, X + "name")
            ne.set("val", t["font"])
            sc = el.find(X + "scheme")   # a theme-bound font follows the theme, not its name: unbind it
            if sc is not None: el.remove(sc)
            changed = True
        if "size" in t and size != t["size"]:
            if usual.get(part) is not None and abs(size - usual[part]) <= 0.25:
                plan.change(part, "size", size, t["size"], n)
                sz = el.find(X + "sz")
                if sz is None: sz = etree.SubElement(el, X + "sz")
                sz.set("val", f"{t['size']:g}")
                changed = True
            elif n: plan.kept[(part, size)] += n
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True) if changed else None


def write_xlsx_copy(src, dst, styles):
    import tempfile   # a fresh temp file next to dst (O_EXCL), never a fixed name a symlink could sit on (2026-12-20 audit)
    fd, tmp = tempfile.mkstemp(prefix=".style_apply-", suffix=".xlsx", dir=os.path.dirname(os.path.abspath(dst)))
    try:
        with os.fdopen(fd, "wb") as fh, zipfile.ZipFile(src) as zi, zipfile.ZipFile(fh, "w") as zo:
            for info in zi.infolist():
                zo.writestr(info, styles if info.filename == "xl/styles.xml" else zi.read(info.filename))
        os.replace(tmp, dst)
    except BaseException:
        try: os.remove(tmp)
        except OSError: pass
        raise


# ---------- command ----------

def copy_name(src):
    base, ext = os.path.splitext(src)
    dst, k = f"{base} \u2014 styled{ext}", 2
    while os.path.exists(dst): dst, k = f"{base} \u2014 styled ({k}){ext}", k + 1
    return dst


def opt(argv, name):
    if name not in argv: return None
    i = argv.index(name)
    v = argv[i + 1] if i + 1 < len(argv) else ""
    if not v or v.startswith("--"): sys.exit(f"{name} needs a file name.\n" + __doc__.splitlines()[0])
    return v


def main(argv):
    style_path, out = opt(argv, "--style"), opt(argv, "--out")
    files = [a for j, a in enumerate(argv) if not a.startswith("--") and (j == 0 or argv[j - 1] not in ("--style", "--out"))]
    unknown = {a for a in argv if a.startswith("--")} - {"--style", "--out", "--check", "--json"}
    if len(files) != 1 or not style_path or unknown: sys.exit(__doc__.splitlines()[0])
    src = os.path.abspath(os.path.expanduser(files[0]))
    ext = os.path.splitext(src)[1].lower()
    if ext not in se.KINDS: sys.exit("Use a .docx, .pptx or .xlsx file.")
    if not os.path.isfile(src): sys.exit(f"No file at {src}")
    if se.locked(src): sys.exit(f"{os.path.basename(src)} is open in Office (a ~$ lock file is next to it). Close it first.")
    try:
        with open(os.path.expanduser(style_path), encoding="utf-8") as f: style = json.load(f)
    except (OSError, ValueError) as e: sys.exit(f"couldn't read {os.path.basename(style_path)}: {str(e).splitlines()[0][:120]}")
    sect = style.get(ext[1:]) if isinstance(style, dict) else None
    if not isinstance(sect, dict) or not sect:
        sys.exit(f"{os.path.basename(style_path)} has no {ext[1:]} style (its samples had none, or nothing was consistent enough).")
    check = "--check" in argv
    dst = os.path.abspath(os.path.expanduser(out)) if out else copy_name(src)
    check_out(src, dst)
    if os.path.splitext(dst)[1].lower() != ext: sys.exit(f"--out must end in {ext}.")
    plan = Plan("cells" if ext == ".xlsx" else "runs")
    if ext == ".docx":
        doc = open_docx(src); apply_docx(doc, sect, plan)
        if not check: doc.save(dst)
    elif ext == ".pptx":
        prs = open_pptx(src); apply_pptx(prs, sect, plan)
        if not check: prs.save(dst)
    else:
        styles = apply_xlsx(src, sect, plan)
        if not check:
            if styles is None: import shutil; shutil.copy2(src, dst)
            else: write_xlsx_copy(src, dst, styles)
    changes, kept = plan.rows()
    if "--json" in argv:
        print(json.dumps({"file": os.path.basename(src), "out": None if check else dst, "changes": changes, "kept": kept}, indent=1)); return
    head = f"{os.path.basename(src)}: " + ("would change" if check else "changed")
    if not changes: print(f"{os.path.basename(src)}: already matches the style." + ("" if check else f" Saved {dst}")); return
    print(head + ":")
    for c in changes: print(f"  {c['part']}: {c['what']} {c['from']} -> {c['to']} ({c['count']} {c['unit']})")
    for k in kept: print(f"  kept {k['part']} text at {k['size']:g}pt ({k['count']} {plan.unit}): not the usual size, so only the font changed")
    if not check: print(f"Saved {dst}")


if __name__ == "__main__":
    main(sys.argv[1:])
