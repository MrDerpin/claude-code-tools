#!/usr/bin/env python3
"""xlsx_colors.py <file.xlsx|.xlsm> [--out <copy.xlsx>] [--sheets "A,B"] [--check] [--json] [--force]: colors an Excel model's fonts by what each cell is (green = pulls from another tab, blue = typed number, black = same-tab formula) in a copy ("<name> — formatted.xlsx" next to it, or "... (2)" if that's taken); never changes the original. --check/--json only report.

The rules (only the font color changes; bold, size, font, fill, number formats and borders stay exactly as they were):
- Green (008000): a formula that refers to another tab ('Income Statement'!C5, =SUM(BS!C3:C9)+C4, a 3D ref
  Sheet1:Sheet3!A1) or to another workbook ([1]Sheet1!A1, listed in the report). A defined name counts by where it
  points: a name for a range on another tab makes the formula green; a name holding a constant (TaxRate = 0.21) isn't a
  reference. Excel tables are looked up the same way (Table1[Col] on another tab is green).
- Blue (0000FF): a typed number (historicals, growth rates, assumptions), and a formula with no cell references at all
  (=1200+35, =0.05, =ROUND(1/3,2)), which is a hard-code too.
- Black (000000): every other formula (math on the same tab, a link to a cell on the same tab, =TODAY()). A formula that
  uses INDIRECT can't be traced: it stays black and is listed under "can't tell".
- Left alone: text, empty cells, TRUE/FALSE, errors, a formula whose saved result is text or a date (labels, "1Q24"
  period headers, ="FF0000"; this needs the results Excel saves with the file), dates and anything in a date
  number format, red fonts (the user's "unusual" flag) and white fonts (header bars, hidden helpers), and
  hidden sheets unless --sheets names them.
- Year headers are left alone too: a whole number from 1900 to 2100 in a plain format (General or 0, maybe with a
  literal A/E suffix) that sits in a run of at least two year cells across a row or down a column, the years going up
  by 0 or 1 at each step (one blank cell may sit in the run). Labels like "2024E" count toward the run; a formula
  header (=C5+1) counts by its saved value.

A number already in another blue or green shade agrees with the rule and is set to the exact shade on write. An
automatic (no color) or Text 1 font counts as black and isn't touched. --check lists, per sheet, how many cells would be
blue/green/black and the first 30 cells whose color disagrees ("Model!F12 is black but is a typed number").

openpyxl loses some parts of a workbook when it saves one: if the file has charts, pictures or shapes, pivot tables,
slicers, timelines, form controls, threaded comments or dynamic-array data, writing is refused (exit 1, saying what
would be lost) unless --force. --check always works. A .xlsm keeps its macros and its extension. After writing, the copy
is reopened and every cell's value and formula is compared with the original; on any difference the copy is deleted.
"""
import collections, datetime, json, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import check_out, couldnt_open, need

BLUE, GREEN, BLACK = "0000FF", "008000", "000000"
SHADE = {"blue": BLUE, "green": GREEN, "black": BLACK}
WHY = {"blue": "a typed number", "green": "pulls from another tab", "black": "a same-tab formula"}
LIVE_FUNCS = {"TODAY", "NOW", "RAND", "RANDBETWEEN", "RANDARRAY", "ROW", "ROWS", "COLUMN", "COLUMNS", "CELL", "INFO",
              "NA", "SHEET", "SHEETS"}
CELL_RE = re.compile(r"^(\$?[A-Z]{1,3}\$?\d+(:\$?[A-Z]{1,3}\$?\d+)?|\$?[A-Z]{1,3}:\$?[A-Z]{1,3}|\$?\d+:\$?\d+)$", re.I)
YEAR_TEXT = re.compile(r"^(FY|CY)?\s?(\d{4})\s?[AEPFB]?$", re.I)
SHOW = 30

# Parts of the .xlsx zip that openpyxl drops or rebuilds badly on save: (prefix, what the user would lose).
LOSSY = [("xl/charts/", "charts"), ("xl/drawings/drawing", "pictures, shapes or chart placements"),
         ("xl/media/", "pictures"), ("xl/pivotTables/", "pivot tables"), ("xl/pivotCache/", "pivot table data"),
         ("xl/slicers/", "slicers"), ("xl/slicerCaches/", "slicers"), ("xl/timelines/", "timelines"),
         ("xl/ctrlProps/", "form controls (buttons, drop-downs)"), ("xl/activeX/", "ActiveX controls"),
         ("xl/threadedComments/", "threaded comments (replies)"),
         ("xl/metadata.xml", "dynamic-array data (spilled formulas could turn into old-style array formulas)"),
         ("xl/embeddings/", "embedded objects (Word, PDF or other files inside the workbook)"),
         ("xl/connections.xml", "data connections"), ("xl/queryTables/", "Power Query tables"),
         ("xl/richData/", "pictures in cells")]
# Things inside the sheets themselves that openpyxl drops (it removes each sheet's extLst): (marker, what the user would lose).
LOSSY_IN_SHEETS = [(b"sparklineGroup", "sparklines"), (b"x14:conditionalFormatting", "newer conditional formatting (data bars, icon sets)"),
                   (b"x14:dataValidation", "drop-down lists that read from another tab")]
MINOR = [("xl/webextensions/", "Office add-in panes"), ("customXml/", "SharePoint/custom properties"),
         ("xl/printerSettings/", "saved printer settings")]


def usage(msg=""):
    sys.exit((msg + "\n" if msg else "") + __doc__.splitlines()[0])


# ---------- what a cell is ----------

def _unquote(sheet):
    sheet = sheet.strip()
    if sheet.startswith("'") and sheet.endswith("'"): sheet = sheet[1:-1].replace("''", "'")
    return sheet


def _split_ref(ref):
    """("sheet part" or None, "address part") for an operand like 'Bob''s Sheet'!A1 or Sheet1:Sheet3!A1."""
    if ref.startswith("'"):
        i, n = 1, len(ref)
        while i < n:
            if ref[i] == "'":
                if i + 1 < n and ref[i + 1] == "'": i += 2; continue
                break
            i += 1
        if ref[i + 1:i + 2] == "!": return ref[:i + 1], ref[i + 2:]
        return None, ref
    if "!" in ref:
        k = ref.rfind("!")
        return ref[:k], ref[k + 1:]
    return None, ref


class Classifier:
    """Decides green/blue/black for formulas, resolving defined names and table names against the workbook."""

    def __init__(self, wb):
        self.wb = wb
        self.sheets = {s.lower() for s in wb.sheetnames}
        self.tables = {}
        for ws in wb.worksheets:
            for name in getattr(ws, "tables", {}) or {}: self.tables[name.lower()] = ws.title
        self.names_used = {}

    def _name_text(self, name, ws):
        """The formula text a defined name stands for (sheet-scoped first), or None if there's no such name."""
        for scope in (getattr(ws, "defined_names", None), self.wb.defined_names):
            if not scope: continue
            for k in scope:
                if k.lower() == name.lower():
                    return scope[k].attr_text
        return None

    def refs(self, formula, ws, depth=0):
        """(set of where it reaches: "same"/"other:<sheet>"/"external:<ref>"/"indirect"/"unknown:<name>", parsed ok?)."""
        from openpyxl.formula import Tokenizer
        out = set()
        try: items = Tokenizer(formula if formula.startswith("=") else "=" + formula).items
        except Exception:
            return self._refs_fallback(formula, ws), False
        for t in items:
            if t.type == "FUNC" and t.subtype == "OPEN":
                fn = t.value[:-1].upper().split(".")[-1]
                if fn == "INDIRECT": out.add("indirect")
                elif fn in LIVE_FUNCS: out.add("live")
                continue
            if t.type != "OPERAND" or t.subtype != "RANGE": continue
            sheet, addr = _split_ref(t.value)
            if sheet is not None:
                s = _unquote(sheet)
                if "[" in s and "]" in s: out.add("external:" + t.value)
                elif any(_unquote(p).lower() != ws.title.lower() for p in s.split(":")): out.add("other:" + s)
                else: out.add("same")
                continue
            if CELL_RE.match(addr): out.add("same"); continue
            base = addr.split("[", 1)[0]
            if "[" in addr and (base.lower() in self.tables or not base):
                home = self.tables.get(base.lower(), ws.title)
                out.add("same" if home.lower() == ws.title.lower() else "other:" + home); continue
            text = self._name_text(addr, ws) if depth < 5 else None
            if text is None: out.add("unknown:" + addr); continue
            inner, _ = self.refs(text, ws, depth + 1)
            self.names_used[addr] = text
            out |= inner - {"live"}
        return out, True

    def _refs_fallback(self, formula, ws):
        """Rough read when the tokenizer can't parse a formula: strings removed, then look for Sheet! and A1 refs."""
        body = re.sub(r'"(?:[^"]|"")*"', '""', formula)
        out = set()
        for m in re.finditer(r"('(?:[^']|'')+'|[A-Za-z_][\w.:]*|\[[^\]]+\][^!]*)!", body):
            s = _unquote(m.group(1))
            out.add("external:" + m.group(0) if "[" in s else ("same" if s.lower() == ws.title.lower() else "other:" + s))
        if re.search(r"(?<![\w!])\$?[A-Z]{1,3}\$?\d+(?![\w(])", body, re.I): out.add("same")
        if "INDIRECT(" in body.upper(): out.add("indirect")
        return out

    def classify_formula(self, formula, ws):
        """("green"|"blue"|"black"|None, note or ""). None means it only builds text, so it's left alone."""
        refs, ok = self.refs(formula, ws)
        note = "" if ok else "couldn't fully parse the formula"
        ext = sorted(r[9:] for r in refs if r.startswith("external:"))
        other = sorted({r[6:] for r in refs if r.startswith("other:")})
        if ext: return "green", "links to another workbook: " + ", ".join(ext)
        if other: return "green", note or ("from " + ", ".join(other))
        if "indirect" in refs: return "black", "uses INDIRECT, so where it reads from can't be traced"
        unknown = sorted(r[8:] for r in refs if r.startswith("unknown:"))
        if unknown and not (refs - {"live"} - {"unknown:" + u for u in unknown}):
            return "black", "uses " + ", ".join(unknown) + ", which isn't a defined name or table (a LET variable?)"
        if refs: return "black", note
        if _text_only(formula): return None, ""
        return "blue", note


COMMON_NUMBERS = {0, 1, 2, 3, 4, 10, 12, 52, 100, 365, 1000, 1000000}


def _plugs(formula):
    """Typed numbers inside a formula that also has cell references (=BJ209+0.5), leaving out the usual 0, 1, 12, 100
    and so on (and year math like -2001). The formula keeps its color; these are listed so the user can decide."""
    from openpyxl.formula import Tokenizer
    try: items = Tokenizer(formula).items
    except Exception: return []
    if not any(t.type == "OPERAND" and t.subtype == "RANGE" for t in items): return []
    out = []
    for t in items:
        if t.type == "OPERAND" and t.subtype == "NUMBER":
            try: n = float(t.value)
            except ValueError: continue
            if n not in COMMON_NUMBERS and not (n.is_integer() and 1900 <= n <= 2100): out.append(t.value)
    return out


def _text_only(formula):
    """True for a formula with no references that's only text ("=\\"FF0000\\"", ="a"&"b")."""
    from openpyxl.formula import Tokenizer
    try: items = Tokenizer(formula).items
    except Exception: return False
    ops = [t for t in items if t.type == "OPERAND"]
    return bool(ops) and all(t.subtype == "TEXT" for t in ops)


# ---------- colors ----------

def _rgb_of(color, theme_rgb):
    """The font color as "RRGGBB", or "auto" (no color set), or None if it can't be resolved."""
    if color is None: return "auto"
    try:
        if color.type == "rgb" and isinstance(color.rgb, str): return color.rgb[-6:].upper()
        if color.type == "indexed":
            from openpyxl.styles.colors import COLOR_INDEX
            if color.indexed in (64, 65): return "auto"
            return COLOR_INDEX[color.indexed][-6:].upper() if color.indexed < len(COLOR_INDEX) else None
        if color.type == "theme":
            return theme_rgb.get(color.theme, "theme")   # a tint counts as its base color
        if color.type == "auto": return "auto"
    except Exception: pass
    return None


def _family(rgb):
    """"black"/"blue"/"green"/"red"/"white"/"other" for an RRGGBB (or "auto")."""
    if rgb in ("auto", None): return "black" if rgb == "auto" else "other"
    if not re.fullmatch(r"[0-9A-F]{6}", rgb or ""): return "other"
    r, g, b = int(rgb[:2], 16), int(rgb[2:4], 16), int(rgb[4:], 16)
    if max(r, g, b) < 0x50: return "black"
    if min(r, g, b) > 0xE0: return "white"
    if b > 0x80 and b > r + 0x40 and b > g + 0x30: return "blue"
    if g > 0x50 and g > r + 0x30 and g > b + 0x30: return "green"
    if r > 0x90 and r > g + 0x60 and r > b + 0x60: return "red"
    return "other"


def _theme_colors(path):
    """{theme index: RRGGBB} from the workbook's theme, in Excel's order (0 = Background 1, 1 = Text 1, ...)."""
    order = ["lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"]
    out = {0: "FFFFFF", 1: "000000"}
    try:
        with zipfile.ZipFile(path) as z:
            name = next((n for n in z.namelist() if n.startswith("xl/theme/") and n.endswith(".xml")), None)
            xml = z.read(name).decode("utf-8", "replace") if name else ""
        for i, key in enumerate(order):
            m = re.search(rf"<a:{key}>\s*<a:(?:srgbClr val=\"([0-9A-Fa-f]{{6}})\"|sysClr [^>]*lastClr=\"([0-9A-Fa-f]{{6}})\")", xml)
            if m: out[i] = (m.group(1) or m.group(2)).upper()
    except Exception: pass
    return out


def _describe(rgb, fam):
    if rgb == "auto": return "black (automatic)"
    if fam in ("blue", "green", "black", "red") and rgb == SHADE.get(fam, rgb): return fam
    return f"{fam} ({rgb})" if fam != "other" else f"colored {rgb}"


# ---------- year headers ----------

def _plain_format(fmt):
    f = re.sub(r'"[^"]*"|\\.', "", fmt or "General").strip()
    f = re.sub(r"[AEaePpFfBb]", "", f.replace("General", "G")).replace("G", "General")
    return f in ("General", "@", "") or re.fullmatch(r"0+", f) is not None


def _year_of(value, fmt):
    if isinstance(value, bool): return None
    if isinstance(value, (int, float)) and float(value).is_integer() and 1900 <= value <= 2100 and _plain_format(fmt):
        return int(value)
    if isinstance(value, str):
        m = YEAR_TEXT.match(value.strip())
        if m and 1900 <= int(m.group(2)) <= 2100: return int(m.group(2))
    return None


def year_headers(cells):
    """The (row, col) of number/formula cells that are year headers. `cells` = {(row, col): year or None}."""
    out = set()
    for axis in (0, 1):
        lines = {}
        for (r, c), y in cells.items():
            if y is not None: lines.setdefault((r, c)[axis], []).append(((r, c)[1 - axis], (r, c)))
        for _, pts in lines.items():
            pts.sort()
            run = [pts[0]]
            for p in pts[1:] + [None]:
                if p is not None and p[0] - run[-1][0] <= 2 and 0 <= cells[p[1]] - cells[run[-1][1]] <= 1:
                    run.append(p); continue
                if len(run) >= 2 and cells[run[-1][1]] > cells[run[0][1]]:
                    out.update(rc for _, rc in run)
                run = [p] if p is not None else run
    return out


# ---------- the pass over a workbook ----------

def _formula_of(value):
    """The formula text of a cell value, or None. Handles ArrayFormula and DataTableFormula."""
    if isinstance(value, str) and value.startswith("=") and len(value) > 1: return value
    kind = type(value).__name__
    if kind == "ArrayFormula": return value.text if isinstance(value.text, str) else None
    if kind == "DataTableFormula": return "DATATABLE"
    return None


def analyse(wb, cached, path, sheet_names):
    from openpyxl.cell.cell import TYPE_ERROR
    from openpyxl.styles.numbers import is_date_format
    clf = Classifier(wb)
    theme = _theme_colors(path)
    sheets, mismatches, cant, external, plugs, plan = [], [], [], [], [], []
    kept, kinds = {"red": 0, "white": 0}, collections.Counter()
    nformulas = unsaved = 0
    for name in sheet_names:
        ws, cws = wb[name], (cached[name] if cached is not None and name in cached.sheetnames else None)
        info = {"sheet": name, "blue": 0, "green": 0, "black": 0, "agree": 0, "to_change": 0, "year_headers": 0}
        years, cand = {}, []
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if v is None or isinstance(v, bool) or cell.data_type == TYPE_ERROR: continue
                f = _formula_of(v)
                if f is None and not isinstance(v, (int, float)):
                    if isinstance(v, str): years[(cell.row, cell.column)] = _year_of(v, cell.number_format)
                    continue
                if cell.is_date or is_date_format(cell.number_format): continue
                if f is None: years[(cell.row, cell.column)] = _year_of(v, cell.number_format)
                elif cws is not None and f != "DATATABLE":
                    saved = cws.cell(cell.row, cell.column).value
                    nformulas += 1; unsaved += saved is None
                    if isinstance(saved, (str, datetime.date, datetime.time, datetime.timedelta)):
                        continue   # a formula that shows text or a date (labels, "1Q24" headers) is left alone
                    years[(cell.row, cell.column)] = _year_of(saved, cell.number_format)
                cand.append((cell, f))
        headers = year_headers(years)
        for cell, f in cand:
            if (cell.row, cell.column) in headers: info["year_headers"] += 1; continue
            where = f"{name}!{cell.coordinate}"
            if f is None: want, note = "blue", ""
            elif f == "DATATABLE": want, note = "black", ""
            else:
                want, note = clf.classify_formula(f, ws)
                if want is None: continue
            rgb = _rgb_of(cell.font.color if cell.font else None, theme)
            fam = _family(rgb)
            if fam in ("red", "white"): kept[fam] += 1; continue
            info[want] += 1
            if note and (note.startswith("uses") or note.startswith("couldn't")): cant.append(f"{where}: {note} (left {want})")
            if note.startswith("links to another workbook"): external.append(f"{where}: {note[27:]}")
            if f and f != "DATATABLE" and want != "blue" and _plugs(f): plugs.append(f"{where}: {f[:70]}")
            if fam == want:
                info["agree"] += 1
                if rgb not in ("auto", SHADE[want]) and not (want == "black" and rgb == theme.get(1)):
                    info["to_change"] += 1; plan.append((cell, want))
                continue
            info["to_change"] += 1; plan.append((cell, want))
            what = "a typed number" if f is None else ("a formula with no cell references" if want == "blue" else WHY[want])
            now = _describe(rgb, fam)
            mismatches.append(f"{where} is {now} but is {what}" if want != "green" else f"{where} is {now} but {WHY[want]}")
            kinds[f"{name}: {what if want != 'green' else 'pulls from another tab'}, but {now.split(' (')[0]}"] += 1
        sheets.append(info)
    return {"sheets": sheets, "mismatches": mismatches, "cant_tell": cant, "external_links": external,
            "typed_inside_formulas": plugs, "mismatch_kinds": dict(kinds.most_common()),
            "no_saved_results": nformulas > 0 and unsaved > nformulas / 2, "kept": kept, "names_followed": clf.names_used}, plan


def lossy_parts(path):
    """(things writing would lose, minor things it drops) from the parts inside the .xlsx zip."""
    try:
        with zipfile.ZipFile(path) as z: names = z.namelist()
    except Exception: return [], []
    def hit(table):
        out = []
        for prefix, what in table:
            n = sum(1 for x in names if x.startswith(prefix) and not x.endswith(".rels") and "/_rels/" not in x)
            if n and what not in [w for w, _ in out]: out.append((what, n))
        return [f"{what} ({n} part{'s' if n != 1 else ''})" for what, n in out]
    in_sheets = []
    try:
        with zipfile.ZipFile(path) as z:
            sheets = [x for x in names if x.startswith("xl/worksheets/") and x.endswith(".xml")]
            for marker, what in LOSSY_IN_SHEETS:
                n = sum(1 for x in sheets if marker in z.read(x))
                if n: in_sheets.append(f"{what} (on {n} sheet{'s' if n != 1 else ''})")
    except Exception: pass
    return hit(LOSSY) + in_sheets, hit(MINOR)


def _copy_path(src):
    root, ext = os.path.splitext(src)
    base = root + " \u2014 formatted"; dst, k = base + ext, 2
    while os.path.exists(dst): dst, k = f"{base} ({k}){ext}", k + 1
    return dst


def _same_contents(a, b):
    """True if every cell's value/formula matches between two workbooks. Formula objects compare by their text, numbers
    to 12 significant digits (openpyxl rounds the 17th when it saves; Excel keeps 15), and "" counts as empty."""
    def norm(v):
        f = _formula_of(v)
        if f: return ("f", f if f != "DATATABLE" else repr(vars(v)))
        if isinstance(v, float): return ("n", float(f"{v:.12g}"))
        if isinstance(v, int) and not isinstance(v, bool): return ("n", float(v))
        return ("v", "" if v is None else str(v))
    if a.sheetnames != b.sheetnames: return False
    for ws in a.worksheets:
        other = b[ws.title]
        seen = set()
        for row in ws.iter_rows():
            for cell in row:
                if cell.value is None: continue
                seen.add((cell.row, cell.column))
                if norm(cell.value) != norm(other.cell(cell.row, cell.column).value): return False
        for row in other.iter_rows():
            for cell in row:
                if (cell.row, cell.column) not in seen and norm(cell.value) != ("v", ""): return False
    return True


def main(argv):
    opts = {"--out": None, "--sheets": None}
    flags, files, i = set(), [], 0
    while i < len(argv):
        a = argv[i]
        if a in opts:
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"): usage(f"{a} needs a value.")
            opts[a] = argv[i + 1]; i += 2; continue
        if a in ("--check", "--json", "--force"): flags.add(a)
        elif a.startswith("--"): usage(f"Unknown option {a}.")
        else: files.append(a)
        i += 1
    if len(files) != 1: usage()
    src = os.path.abspath(os.path.expanduser(files[0]))
    ext = os.path.splitext(src)[1].lower()
    if ext not in (".xlsx", ".xlsm"): usage("Works on .xlsx and .xlsm files.")
    if not os.path.isfile(src): sys.exit(f"No file at {src}")
    check = "--check" in flags or "--json" in flags
    openpyxl = need("openpyxl")
    import warnings
    warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
    keep_vba = ext == ".xlsm"
    try:
        wb = openpyxl.load_workbook(src, data_only=False, keep_vba=keep_vba, rich_text=True, keep_links=True)
        cached = openpyxl.load_workbook(src, data_only=True, read_only=False)
    except Exception as e: couldnt_open(src, e)

    if opts["--sheets"]:
        wanted = [s.strip() for s in opts["--sheets"].split(",") if s.strip()]
        lookup = {s.lower(): s for s in wb.sheetnames}
        missing = [s for s in wanted if s.lower() not in lookup]
        if missing: sys.exit(f"No sheet named {', '.join(missing)}. Sheets: {', '.join(wb.sheetnames)}")
        names, skipped = [lookup[s.lower()] for s in wanted], []
    else:
        names = [ws.title for ws in wb.worksheets if ws.sheet_state == "visible"]
        skipped = [ws.title for ws in wb.worksheets if ws.sheet_state != "visible"]

    result, plan = analyse(wb, cached, src, names)
    cached.close() if hasattr(cached, "close") else None
    lost, minor = lossy_parts(src)
    result.update(file=os.path.basename(src), hidden_sheets_skipped=skipped, would_lose=lost, also_dropped=minor,
                  mismatch_count=len(result["mismatches"]))
    done = sum(s["blue"] + s["green"] + s["black"] for s in result["sheets"])
    agree = sum(s["agree"] for s in result["sheets"])
    result["checked"], result["agree_pct"] = done, round(100 * agree / done, 1) if done else 100.0
    lock = os.path.join(os.path.dirname(src), "~$" + os.path.basename(src))
    result["open_in_excel"] = os.path.exists(lock)

    if check:
        if "--json" in flags:
            out = dict(result)
            for k in ("mismatches", "cant_tell", "typed_inside_formulas"): out[k] = result[k][:SHOW * 10]
            print(json.dumps(out, indent=1)); return
        print_report(result, writing=False); return

    if lost and "--force" not in flags:
        sys.exit(f"Not writing {os.path.basename(src)}: openpyxl would drop its " + "; ".join(lost) +
                 ". Run with --check to see the report, or --force to write the copy anyway.")
    dst = os.path.abspath(os.path.expanduser(opts["--out"])) if opts["--out"] else _copy_path(src)
    check_out(src, dst)
    if os.path.splitext(dst)[1].lower() != ext: sys.exit(f"--out must keep the {ext} extension.")
    from copy import copy
    from openpyxl.styles.colors import Color
    for cell, want in plan:
        font = copy(cell.font); font.color = Color(rgb="FF" + SHADE[want]); cell.font = font
    try: wb.save(dst)
    except Exception as e: sys.exit(f"couldn't save {os.path.basename(dst)}: {str(e).splitlines()[0][:150] if str(e) else type(e).__name__}")
    try:
        ok = _same_contents(openpyxl.load_workbook(src, keep_vba=keep_vba), openpyxl.load_workbook(dst, keep_vba=keep_vba))
    except Exception: ok = False
    if not ok:
        os.remove(dst)
        sys.exit("The copy's cells didn't match the original after saving, so it was deleted; nothing was changed.")
    print_report(result, writing=True)
    print(f"Recolored {len(plan)} cell{'s' if len(plan) != 1 else ''}. Saved {dst}")
    print("Formulas in the copy show their results once it's opened in Excel (Quick Look and previews show them blank until then).")


def _spread(items, n):
    """Up to n items taken in turn from each sheet ("Sheet!A1 ..."), so one big sheet doesn't fill the list."""
    by = collections.OrderedDict()
    for m in items: by.setdefault(m.split("!", 1)[0], []).append(m)
    out, i = [], 0
    while len(out) < n and any(i < len(v) for v in by.values()):
        out += [v[i] for v in by.values() if i < len(v)][:n - len(out)]; i += 1
    return out


def print_report(r, writing):
    print(f"{r['file']}: {r['checked']:,} cells on {len(r['sheets'])} sheet{'s' if len(r['sheets']) != 1 else ''}; "
          f"{r['agree_pct']}% already match the rule.")
    for s in r["sheets"]:
        yh = f", {s['year_headers']} year headers left alone" if s["year_headers"] else ""
        print(f"  {s['sheet']}: {s['blue']} blue, {s['green']} green, {s['black']} black; "
              f"{s['to_change']} {'changed' if writing else 'to change'}{yh}")
    if r["mismatches"]:
        print(f"Color disagrees with the rule ({r['mismatch_count']}):")
        for k, n in list(r["mismatch_kinds"].items())[:15]: print(f"  {n:>5}  {k}")
        print("  For example:" if r["mismatch_count"] > SHOW else "  The cells:")
        for m in _spread(r["mismatches"], SHOW): print("    " + m)
    if r["cant_tell"]:
        print(f"Can't tell ({len(r['cant_tell'])}):")
        for m in _spread(r["cant_tell"], 10): print("  " + m)
    if r["typed_inside_formulas"]:
        p = r["typed_inside_formulas"]
        print(f"Typed numbers inside formulas, color kept by the rule ({len(p)}" + (f"; {SHOW} shown" if len(p) > SHOW else "") + "):")
        for m in _spread(p, SHOW): print("  " + m)
    if r["external_links"]:
        print(f"Links to other workbooks, colored green ({len(r['external_links'])}):")
        for m in r["external_links"][:10]: print("  " + m)
    if r["names_followed"]:
        print(f"Defined names followed to see where they point: {', '.join(sorted(r['names_followed'])[:15])}"
              + (" ..." if len(r["names_followed"]) > 15 else ""))
    kept = [f"{n} {k}" for k, n in r["kept"].items() if n]
    if kept: print(f"Left alone: {', '.join(kept)} font cells.")
    if r["hidden_sheets_skipped"]: print(f"Hidden sheets skipped: {', '.join(r['hidden_sheets_skipped'])}")
    if r["no_saved_results"]:
        print("Note: most formulas have no saved result (the file was last saved by a script, not Excel), so formula "
              "labels and formula year headers can't be told apart and were colored like numbers. Open and save it in "
              "Excel, then run this again.")
    if r["open_in_excel"]: print("Note: the file is open in Excel (a ~$ lock file is next to it); unsaved changes there aren't in the copy.")
    if r["would_lose"] and not writing: print("Writing would lose: " + "; ".join(r["would_lose"]) + " (refused without --force).")
    if r["also_dropped"]: print(("Dropped in the copy" if writing else "Writing also drops") + ": " + "; ".join(r["also_dropped"]) + " (harmless).")


if __name__ == "__main__":
    main(sys.argv[1:])
