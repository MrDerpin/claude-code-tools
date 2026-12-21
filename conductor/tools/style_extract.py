#!/usr/bin/env python3
"""style_extract.py <context folder | files...> [--json] [--write] [--force]: measures the house style of the .docx/.pptx/.xlsx samples (body and title fonts and sizes, heading sizes, line spacing, margins, deck text color, spreadsheet fonts) into a small style.json, no model; --write saves it in the folder.

Counting is by characters (cells in a spreadsheet), and every sample file gets an equal say: each file's shares are
averaged, so one long file can't outvote the rest. A value goes in only when one choice has at least 70% (THRESHOLD);
anything closer is left out and listed, since a script shouldn't guess. Titles and headings: a Word paragraph styled
Title or Heading N, or a short line (at most 15 words, not ending in . , ; :) at least 1.5 pt larger than the body text.
The first such line near the top is the title, the rest are headings ranked by size. A slide's title is its title
placeholder (or a shape still named "Title N"), else the short text at the slide's largest size. Tables, charts,
headers and footers aren't counted. A folder is read one level deep (files in subfolders are skipped).

--write saves style.json into the folder, marked "made_by": "style_extract" with a fingerprint of its contents. A
style.json that's missing the marker or whose values were changed by hand is kept, unless --force.
"""
import collections, datetime, hashlib, json, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import couldnt_open, need, open_docx, open_pptx

THRESHOLD = 0.70
LARGER_PT = 1.5          # a heading is at least this much larger than the body text
SHORT_WORDS, SHORT_CHARS = 15, 120
KINDS = (".docx", ".pptx", ".xlsx")
MARK = "style_extract"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def num(v):
    """A size as JSON wants it: 13 rather than 13.0, two decimals at most."""
    v = round(float(v), 2)
    return int(v) if v == int(v) else v


def short(text):
    t = text.strip()
    return bool(t) and len(t) <= SHORT_CHARS and len(t.split()) <= SHORT_WORDS and not t.endswith((".", ",", ";", ":"))


def top(counter):
    """(value, share) of the most common value in a Counter of weights, or (None, 0)."""
    total = sum(counter.values())
    if not total: return None, 0.0
    v, c = counter.most_common(1)[0]
    return v, c / total


def locked(path):
    """True if Office has the file open: a ~$ lock file next to it (Word drops the first two letters of long names)."""
    d, b = os.path.dirname(path), os.path.basename(path)
    return any(os.path.exists(os.path.join(d, "~$" + n)) for n in (b, b[2:]))


# ---------- Word ----------

class DocxFonts:
    """Resolves a run's font and size the way Word shows them (run, then paragraph style chain, then document
    defaults and theme). Reuses docx_check's readers."""
    def __init__(self, doc):
        import docx_check as dc
        self.dc, self.doc = dc, doc
        self.theme = dc._theme(doc)
        self.default_font, self.default_pt = dc._defaults(doc, self.theme)
        try:
            from docx.enum.style import WD_STYLE_TYPE
            self.dflt = doc.styles.default(WD_STYLE_TYPE.PARAGRAPH)
        except Exception: self.dflt = None

    def _plain(self, name):
        return name.replace(" (theme)", "") if name else name

    def font(self, run, para):
        dc = self.dc
        rstyle = run.style if run.style is not None and run.style.style_id != "DefaultParagraphFont" else None
        name = (dc._rfonts(run._r, self.theme) or dc._style_font(rstyle, self.theme) or dc._style_font(para.style, self.theme)
                or dc._style_font(self.dflt, self.theme) or self.default_font)
        return self._plain(name) if name and name != "(theme font)" else None

    def size(self, run, para):
        s = run.font.size or self.dc._style_attr(para.style, "size") or self.dc._style_attr(self.dflt, "size")
        return num(s.pt) if s else num(self.default_pt or 10)

    def line_spacing(self, para):
        """A multiple (1.15) or a fixed height ("14pt"), from the paragraph, its style chain, then docDefaults."""
        v, st = para.paragraph_format.line_spacing, para.style
        while v is None and st is not None:
            v, st = st.paragraph_format.line_spacing, st.base_style
        if v is None:
            sp = self.doc.styles.element.find(f"{W}docDefaults/{W}pPrDefault/{W}pPr/{W}spacing")
            line = sp.get(W + "line") if sp is not None else None
            if line:
                rule = sp.get(W + "lineRule") or "auto"
                return num(int(line) / 240) if rule == "auto" else f"{num(int(line) / 20)}pt"
            return 1
        return num(v) if isinstance(v, float) else f"{num(v.pt)}pt"


def runs_of(p):
    """Every text run in a paragraph, including runs inside hyperlinks and fields (python-docx's p.runs skips those)."""
    from docx.text.run import Run
    return [Run(r, p) for r in p._p.iter(W + "r")]


def _style_kind(p):
    """'title', 'headingN', 'skip' (subtitle, TOC, caption...) or None (decide by size) from the paragraph's style name."""
    name = (p.style.name if p.style is not None else "").strip().lower()
    if name == "title": return "title"
    m = re.fullmatch(r"heading (\d)", name)
    if m: return f"heading{m.group(1)}"
    if name in ("subtitle", "caption") or name.startswith("toc"): return "skip"
    return None


def classify_docx(doc, fonts, body_size=None):
    """[(paragraph, kind, [(run, font, size)])] for the body's non-empty paragraphs (tables, headers and footers are
    not included). kind: body, title, heading1..9 or skip. body_size: the document's own body size, measured here when
    not given."""
    rows = []
    for p in doc.paragraphs:
        if not p.text.strip(): continue
        rs = [(r, fonts.font(r, p), fonts.size(r, p)) for r in runs_of(p) if r.text.strip()]
        if rs: rows.append([p, _style_kind(p), rs])
    def psize(rs):   # the size most of the paragraph's characters are in
        c = collections.Counter()
        for r, _, s in rs: c[s] += len(r.text)
        return top(c)[0]
    if body_size is None:
        c = collections.Counter()
        for p, k, rs in rows:
            if k is None:
                for r, _, s in rs: c[s] += len(r.text)
        body_size = top(c)[0]
    cands = [i for i, (p, k, rs) in enumerate(rows) if k is None and body_size and short(p.text) and psize(rs) >= body_size + LARGER_PT]
    title_size = None
    if cands and cands[0] < 3 and psize(rows[cands[0]][2]) == max(psize(rows[i][2]) for i in cands):
        title_size = psize(rows[cands[0]][2])
    ranks = sorted({psize(rows[i][2]) for i in cands} - {title_size}, reverse=True)
    for i in cands:
        s = psize(rows[i][2])
        rows[i][1] = "title" if s == title_size and i < 3 else f"heading{min(ranks.index(s) + 1, 9)}" if s in ranks else "heading1"
    for row in rows:
        if row[1] is None: row[1] = "body"
    return [tuple(r) for r in rows], body_size


def docx_counts(path):
    """{field: Counter} for one Word file: body/title/headingN font and size, line spacing, margins."""
    doc = open_docx(path)
    fonts = DocxFonts(doc)
    out = collections.defaultdict(collections.Counter)
    rows, _ = classify_docx(doc, fonts)
    for p, kind, rs in rows:
        if kind == "skip": continue
        for r, f, s in rs:
            n = len(r.text)
            if f: out[f"{kind}.font"][f] += n
            out[f"{kind}.size"][s] += n
        if kind == "body": out["line_spacing"][fonts.line_spacing(p)] += len(p.text)
    for sec in doc.sections:
        m = tuple(getattr(sec, k) for k in ("top_margin", "bottom_margin", "left_margin", "right_margin"))
        if all(v is not None for v in m): out["margins_in"][tuple(round(v.inches, 2) for v in m)] += 1
    return out


# ---------- PowerPoint ----------

def deck_helpers():
    import deck_check as dk
    return dk


def theme_fonts(prs):
    """{"major": title font, "minor": body font} from the first slide master's theme."""
    try:
        master = prs.slide_masters[0]
        for rel in master.part.rels.values():
            if rel.reltype.endswith("/theme"):
                blob = rel.target_part.blob
                out = {}
                for kind in ("major", "minor"):
                    m = re.search(rb"<a:" + kind.encode() + rb"Font>\s*<a:latin typeface=\"([^\"]*)\"", blob)
                    if m and m.group(1): out[kind] = m.group(1).decode()
                return out
    except Exception: pass
    return {}


def text_shapes(shapes):
    """Shapes with text, groups opened up; tables, charts and pictures are left out."""
    for sh in shapes:
        if sh.shape_type is not None and "GROUP" in str(sh.shape_type):
            yield from text_shapes(sh.shapes)
        elif getattr(sh, "has_text_frame", False) and sh.has_text_frame:
            yield sh


SKIP_PH = {"SUBTITLE", "DATE", "FOOTER", "SLIDE_NUMBER", "HEADER"}


def is_title_shape(sh, dk):
    t = dk._ph_type(sh)
    return t in dk.TITLES or (t is None and re.fullmatch(r"Title \d+", sh.name or "") is not None)


def deck_has_titles(prs):
    """True if any slide has a title placeholder (or a shape still named "Title N") with text in it."""
    dk = deck_helpers()
    return any(is_title_shape(sh, dk) and sh.text_frame.text.strip() for s in prs.slides for sh in text_shapes(s.shapes))


FALLBACK_TITLE_PT = 16


def classify_slide(slide, prs, theme, has_titles):
    """[(run, kind, font, size)] for one slide's text: kind is title, body or skip. Footers, dates, slide numbers and
    subtitles are left out. A slide without a title shape: its short text at the slide's largest size is the title, or,
    when other slides of the deck do have title shapes (has_titles), display text (a cover, a big number) marked skip."""
    dk = deck_helpers()
    items = []   # (run, shape kind, font, size, paragraph)
    for sh in text_shapes(slide.shapes):
        t = dk._ph_type(sh)
        if t in SKIP_PH: continue
        is_title = is_title_shape(sh, dk)
        for p in sh.text_frame.paragraphs:
            inh = dk._inherited_pt(sh, p.level, slide, prs)
            for r in p.runs:
                if not r.text.strip(): continue
                f = r.font.name or p.font.name
                if f in (None, "+mj-lt", "+mn-lt"):
                    f = theme.get("major" if (is_title or f == "+mj-lt") and f != "+mn-lt" else "minor")
                s = num(dk._size_pt(r, p, inh)[0])
                items.append([r, "title" if is_title else "body", f, s, p])
    if not any(k == "title" for _, k, _, _, _ in items) and items:
        c = collections.Counter()
        for r, _, _, s, _ in items: c[s] += len(r.text)
        biggest, common = max(c), top(c)[0]
        # a stand-in title must look like one: at least FALLBACK_TITLE_PT and clearly bigger than the slide's usual text
        # (a dense one-page deck's 11pt section labels aren't slide titles)
        if biggest >= FALLBACK_TITLE_PT and biggest >= common * 1.3:
            for it in items:
                if it[3] == biggest and short(it[4].text): it[1] = "skip" if has_titles else "title"
    return [(r, k, f, s) for r, k, f, s, _ in items]


def pptx_counts(path):
    prs = open_pptx(path)
    dk = deck_helpers()
    theme = theme_fonts(prs)
    out = collections.defaultdict(collections.Counter)
    has_titles = deck_has_titles(prs)
    for slide in prs.slides:
        for r, kind, f, s in classify_slide(slide, prs, theme, has_titles):
            if kind == "skip": continue
            n = len(r.text)
            if f: out[f"{kind}.font"][f] += n
            out[f"{kind}.size"][s] += n
            out["color"][dk._color(r.font) or "(not set)"] += n
    return out


# ---------- Excel (read straight from the file's XML: fast, and nothing is loaded that isn't needed) ----------

def xlsx_parts(path):
    """(fonts [(name, size, bold)], xf index -> font index, [sheet part names]) from a workbook's styles and sheets."""
    etree = need("lxml.etree", "lxml")
    try:
        z = zipfile.ZipFile(path)
    except Exception as e: couldnt_open(path, e)
    with z:
        names = z.namelist()
        if "xl/styles.xml" not in names and not any(n.startswith("xl/worksheets/") for n in names):
            couldnt_open(path, "not a zip file")
        fonts, xf_font = [], []
        if "xl/styles.xml" in names:
            st = etree.fromstring(z.read("xl/styles.xml"), etree.XMLParser(resolve_entities=False, no_network=True))
            for f in st.iterfind(f"{X}fonts/{X}font"):
                name, sz, b = f.find(X + "name"), f.find(X + "sz"), f.find(X + "b")
                fonts.append((name.get("val") if name is not None else None,
                              num(sz.get("val")) if sz is not None and sz.get("val") else 11,
                              b is not None and b.get("val", "1") not in ("0", "false")))
            xf_font = [int(x.get("fontId") or 0) for x in st.iterfind(f"{X}cellXfs/{X}xf")]
        sheets = sorted(n for n in names if re.fullmatch(r"xl/worksheets/[^/]+\.xml", n))
    return fonts, xf_font, sheets


def xlsx_cells(path):
    """Counter of (font index, is text) over every cell that holds a value."""
    etree = need("lxml.etree", "lxml")
    fonts, xf_font, sheets = xlsx_parts(path)
    c = collections.Counter()
    with zipfile.ZipFile(path) as z:
        for sh in sheets:
            with z.open(sh) as fh:
                for _, el in etree.iterparse(fh, tag=X + "c", resolve_entities=False, no_network=True):
                    if el.find(X + "v") is not None or el.find(X + "is") is not None:
                        s = int(el.get("s") or 0)
                        fi = xf_font[s] if s < len(xf_font) else 0
                        c[(fi, el.get("t") in ("s", "inlineStr", "str"))] += 1
                    el.clear()
    return fonts, c


def xlsx_kind(font, is_text):
    """A spreadsheet cell is a header when it's bold text, else body."""
    return "header" if is_text and font[2] else "body"


def xlsx_counts(path):
    fonts, cells = xlsx_cells(path)
    out = collections.defaultdict(collections.Counter)
    for (fi, is_text), n in cells.items():
        f = fonts[fi] if fi < len(fonts) else (None, 11, False)
        kind = xlsx_kind(f, is_text)
        if f[0]: out[f"{kind}.font"][f[0]] += n
        out[f"{kind}.size"][f[1]] += n
    return out


# ---------- putting it together ----------

COUNTERS = {".docx": docx_counts, ".pptx": pptx_counts, ".xlsx": xlsx_counts}


def combine(per_file):
    """{field: (value, share)} with every file's shares averaged over the files that have that field."""
    fields = {k for c in per_file for k in c}
    out = {}
    for k in fields:
        shares = collections.Counter()
        files = [c[k] for c in per_file if sum(c[k].values())]
        for c in files:
            t = sum(c.values())
            for v, n in c.items(): shares[v] += n / t / len(files)
        v, s = shares.most_common(1)[0]
        out[k] = (v, s, shares)
    return out


def build(files):
    """(style dict, [what was left out and why]) for these sample files."""
    by_ext = collections.defaultdict(list)
    for f in files: by_ext[os.path.splitext(f)[1].lower()].append(COUNTERS[os.path.splitext(f)[1].lower()](f))
    style, left_out = {}, []
    for ext in KINDS:
        if not by_ext.get(ext): continue
        sect = {}
        for field, (v, share, shares) in sorted(combine(by_ext[ext]).items()):
            if share < THRESHOLD:
                pretty = ", ".join(f"{_show(x)} {s:.0%}" for x, s in shares.most_common(3))
                left_out.append(f"{ext[1:]} {field.replace('.', ' ')}: {pretty}")
                continue
            if v == "(not set)": continue   # most text keeps the template's own color: nothing to say
            if field == "margins_in":
                sect["margins_in"] = dict(zip(("top", "bottom", "left", "right"), v)); continue
            if "." in field:
                part, what = field.split(".")
                sect.setdefault(part, {})[what] = v
            else:
                sect[field] = v
        if sect: style[ext[1:]] = sect
    return style, left_out


def _show(v):
    if isinstance(v, tuple): return "/".join(f"{x:g}" for x in v) + " in"
    if isinstance(v, (int, float)): return f"{v:g}"
    return str(v)


def fingerprint(style):
    body = {k: v for k, v in style.items() if k != "fingerprint"}
    return hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]


def made_by_script(path):
    """True if the style.json at path is this script's, unchanged since (False if edited by hand or unreadable)."""
    try:
        with open(path, encoding="utf-8") as f: old = json.load(f)
    except (OSError, ValueError): return False
    return isinstance(old, dict) and old.get("made_by") == MARK and old.get("fingerprint") == fingerprint(old)


def samples(args):
    """The Office files named, or found one level deep in the folders named (lock files and hidden files skipped)."""
    out = []
    for a in args:
        p = os.path.abspath(os.path.expanduser(a))
        if os.path.isdir(p):
            out += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(KINDS) and not f.startswith(("~$", "."))
                          and os.path.isfile(os.path.join(p, f)))
        elif os.path.isfile(p):
            if not p.lower().endswith(KINDS): sys.exit(f"{os.path.basename(p)}: use .docx, .pptx or .xlsx samples.")
            out.append(p)
        else: sys.exit(f"No file or folder at {p}")
    return out


def summary(style):
    """One line: what the style says, e.g. "docx body Garamond 13pt, title Garamond 25pt; pptx font Garamond"."""
    parts = []
    for ext in KINDS:
        sect = style.get(ext[1:])
        if not sect: continue
        bits = []
        for part, v in sect.items():
            if isinstance(v, dict) and part != "margins_in":
                bits.append(f"{part} " + " ".join(x for x in (v.get("font"), f"{v['size']:g}pt" if "size" in v else None) if x))
            elif part == "line_spacing": bits.append(f"line spacing {v}")
            elif part == "color": bits.append(f"text color {v}")
            elif part == "margins_in": bits.append("margins " + "/".join(f"{x:g}" for x in v.values()) + " in")
        parts.append(f"{ext[1:]} " + ", ".join(bits))
    return "; ".join(parts) or "nothing consistent enough to save"


def main(argv):
    flags = {a for a in argv if a.startswith("--")}
    args = [a for a in argv if not a.startswith("--")]
    if not args or flags - {"--json", "--write", "--force"}: sys.exit(__doc__.splitlines()[0])
    files = samples(args)
    if "--write" in flags:
        if len(args) != 1 or not os.path.isdir(os.path.expanduser(args[0])):
            sys.exit("--write needs one folder (the context folder the style.json goes in).")
    if not files: sys.exit(f"No .docx, .pptx or .xlsx samples in {', '.join(args)}.")
    style, left_out = build(files)
    style.update({"from": [os.path.basename(f) for f in files], "made": datetime.date.today().isoformat(), "made_by": MARK})
    style["fingerprint"] = fingerprint(style)
    if "--write" in flags:
        folder = os.path.abspath(os.path.expanduser(args[0]))
        dst = os.path.join(folder, "style.json")
        if os.path.exists(dst) and not made_by_script(dst) and "--force" not in flags:
            sys.exit(f"Kept {os.path.basename(folder)}/style.json: it was written or changed by hand (--force replaces it).")
        text = json.dumps(style, indent=1) + "\n"
        try:
            with open(dst, encoding="utf-8") as f: same = json.load(f)
            same = {k: v for k, v in same.items() if k not in ("made", "fingerprint")} == \
                   {k: v for k, v in style.items() if k not in ("made", "fingerprint")}
        except (OSError, ValueError): same = False
        if not same:
            with open(dst, "w", encoding="utf-8") as f: f.write(text)
        print(f"style.json {'unchanged' if same else 'saved'} ({len(files)} sample{'s' if len(files) != 1 else ''}): {summary(style)}")
        return
    if "--json" in flags: print(json.dumps(style, indent=1)); return
    print(f"{len(files)} sample{'s' if len(files) != 1 else ''}: " + ", ".join(style["from"]))
    print("Style: " + summary(style))
    if left_out: print("Left out (no choice reached 70%):\n  " + "\n  ".join(left_out))


if __name__ == "__main__":
    main(sys.argv[1:])
