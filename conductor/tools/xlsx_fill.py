#!/usr/bin/env python3
"""xlsx_fill.py <model.xlsx|.xlsm> --fills <fills.json> [--out <copy.xlsx>] [--json]: writes numbers or text into given cells of a copy of an Excel model, each with its source, and never touches a formula; saves "<name> — filled.xlsx" next to it (or --out) plus "<copy> — sources.md" listing every cell, value and source.

fills.json is a list: [{"cell": "Income Statement!C5", "value": 1234.5, "source": "10-K FY2025, p. 45"}, ...].
A sheet name with spaces can be quoted the Excel way ('Income Statement'!C5) or not. A value is a number or text.

Refused (exit 1, nothing written): a cell that holds a formula, a cell inside a merged range (other than its top-left
cell), a sheet that doesn't exist, a bad cell address, a cell listed twice, a fill with no source.

Two ways, picked by what the workbook has (2026-12-19, the user's call):
- The quick way, for a plain .xlsx: saved through openpyxl, each source also added as a cell comment.
- The careful way, when the workbook has anything openpyxl would lose on save (charts, pictures, pivot tables,
  slicers, form controls, sparklines, Power Query, embedded files... the same list xlsx_colors.py checks) or is a
  .xlsm: only the filled cells are changed, inside the file itself; every other part stays byte for byte. No cell
  comments this way (the sources list has them), and Excel recalculates formulas when the copy is opened.
Either way the copy is reopened and checked: every formula and every cell not filled is as it was and each filled
cell holds its value. If not, the copy is deleted. A typed value that gets replaced is listed ("Model!B9: 0.21 -> 0.25").
"""
import datetime, json, math, os, posixpath, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import check_out, couldnt_open, need
from xlsx_colors import lossy_parts

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CELL = re.compile(r"^([A-Z]{1,3})([1-9][0-9]{0,6})$")


def usage(msg=""):
    sys.exit((msg + "\n" if msg else "") + __doc__.splitlines()[0])


def col_num(letters):
    n = 0
    for ch in letters: n = n * 26 + ord(ch) - 64
    return n


def split_ref(ref):
    """'Income Statement'!C5 or Income Statement!C5 -> ("Income Statement", "C5")."""
    if not isinstance(ref, str) or "!" not in ref: sys.exit(f"{ref!r} isn't a cell like Sheet!C5.")
    sheet, cell = ref.rsplit("!", 1)
    if len(sheet) > 1 and sheet[0] == sheet[-1] == "'": sheet = sheet[1:-1].replace("''", "'")
    cell = cell.replace("$", "").upper()
    if not CELL.match(cell): sys.exit(f"{ref}: {cell!r} isn't a cell address like C5.")
    return sheet, cell


def read_fills(path):
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as f: rows = json.load(f)
    except (OSError, ValueError) as e: sys.exit(f"couldn't read {os.path.basename(path)}: {str(e).splitlines()[0][:120]}")
    if not isinstance(rows, list) or not rows: sys.exit("fills.json must be a list of {cell, value, source}.")
    out, seen = [], set()
    for r in rows:
        if not isinstance(r, dict): sys.exit("Each fill must be {\"cell\": ..., \"value\": ..., \"source\": ...}.")
        sheet, cell = split_ref(r.get("cell"))
        v, src = r.get("value"), r.get("source")
        if isinstance(v, bool) or not isinstance(v, (int, float, str)) or (isinstance(v, float) and not math.isfinite(v)):
            sys.exit(f"{r.get('cell')}: the value must be a number or text.")
        if isinstance(v, str) and v.lstrip().startswith("="):
            sys.exit(f"{r.get('cell')}: text starting with = would be a formula ({v[:40]}). This tool only types inputs.")
        if not isinstance(src, str) or not src.strip(): sys.exit(f"{r.get('cell')}: every fill needs a source (where the number came from).")
        if (sheet, cell) in seen: sys.exit(f"{r.get('cell')} is listed twice.")
        seen.add((sheet, cell)); out.append({"sheet": sheet, "cell": cell, "value": v, "source": src.strip(), "ref": r["cell"]})
    return out


def _norm(v):
    """A cell's content in a form two loads can compare (array and data-table formulas are objects)."""
    if hasattr(v, "text") and hasattr(v, "ref"): return ("array", v.ref, v.text)
    if v is not None and not isinstance(v, (int, float, str, bool, datetime.datetime, datetime.date, datetime.time)):
        return (type(v).__name__, repr(getattr(v, "__dict__", v)))
    return v


def check_cells(wb, fills):
    """Exits if a fill can't go where it says. Returns [(ref, old value)] for typed values that will be replaced."""
    replaced = []
    for f in fills:
        if f["sheet"] not in wb.sheetnames: sys.exit(f"{f['ref']}: No sheet named {f['sheet']} (sheets: {', '.join(wb.sheetnames)}).")
        ws = wb[f["sheet"]]
        if not hasattr(ws, "merged_cells"): sys.exit(f"{f['ref']}: {f['sheet']} is a chart sheet, not cells.")
        c = ws[f["cell"]]
        old = c.value
        if c.data_type == "f" or (isinstance(old, str) and old.startswith("=")) or hasattr(old, "text"):
            sys.exit(f"{f['ref']} holds a formula ({str(getattr(old, 'text', old))[:60]}). This tool only fills typed inputs.")
        for rng in ws.merged_cells.ranges:
            if f["cell"] in rng and f["cell"] != rng.start_cell.coordinate:
                sys.exit(f"{f['ref']} is inside the merged cells {rng.coord}; fill {rng.start_cell.coordinate} instead.")
        if old not in (None, "") and old != f["value"]: replaced.append((f["ref"], old))
    return replaced


def quick_way(src, dst, fills, openpyxl):
    from openpyxl.comments import Comment
    wb = openpyxl.load_workbook(src)
    for f in fills:
        c = wb[f["sheet"]][f["cell"]]
        c.value = f["value"]
        note = f"Source: {f['source']}"
        c.comment = Comment((c.comment.text + "\n" + note) if c.comment else note, "Claude Dashboard")
    wb.save(dst)


def _sheet_parts(z, etree):
    """{sheet name: its part in the zip, like xl/worksheets/sheet1.xml}."""
    wbx = etree.fromstring(z.read("xl/workbook.xml"), etree.XMLParser(resolve_entities=False, no_network=True))
    rels = etree.fromstring(z.read("xl/_rels/workbook.xml.rels"), etree.XMLParser(resolve_entities=False, no_network=True))
    target = {r.get("Id"): r.get("Target") for r in rels}
    out = {}
    for s in wbx.find(f"{{{NS}}}sheets"):
        t = target.get(s.get(f"{{{RNS}}}id"), "")
        out[s.get("name")] = t.lstrip("/") if t.startswith("/") else posixpath.normpath(posixpath.join("xl", t))
    return out


def _set_cell(sheet_data, cell, value, etree):
    """Puts one value in a worksheet's <sheetData>, making the row and cell if they aren't there; keeps the cell's style."""
    letters, row_n = CELL.match(cell).groups()
    row_n = int(row_n)
    row = next((r for r in sheet_data if r.get("r") == str(row_n)), None)
    if row is None:
        row = etree.Element(f"{{{NS}}}row", r=str(row_n))
        later = next((r for r in sheet_data if r.get("r") and int(r.get("r")) > row_n), None)
        later.addprevious(row) if later is not None else sheet_data.append(row)
    row.attrib.pop("spans", None)   # a hint Excel recomputes; stale after a new cell
    c = next((x for x in row if x.get("r") == cell), None)
    if c is None:
        c = etree.Element(f"{{{NS}}}c", r=cell)
        later = next((x for x in row if x.get("r") and col_num(CELL.match(x.get("r")).group(1)) > col_num(letters)), None)
        later.addprevious(c) if later is not None else row.append(c)
    for child in list(c): c.remove(child)
    c.attrib.pop("t", None)
    if isinstance(value, str):
        c.set("t", "inlineStr")
        t = etree.SubElement(etree.SubElement(c, f"{{{NS}}}is"), f"{{{NS}}}t"); t.text = value
        if value != value.strip(): t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    else:
        etree.SubElement(c, f"{{{NS}}}v").text = str(int(value)) if float(value).is_integer() and abs(value) < 1e15 else repr(float(value))


def _grow_dimension(root, cells):
    dim = root.find(f"{{{NS}}}dimension")
    if dim is None or not dim.get("ref"): return
    parts = dim.get("ref").replace("$", "").split(":")
    try:
        (c1, r1), (c2, r2) = [CELL.match(p).groups() for p in (parts[0], parts[-1])]
    except AttributeError: return
    cs, rs = [col_num(c1), col_num(c2)], [int(r1), int(r2)]
    for cell in cells:
        l, r = CELL.match(cell).groups(); cs.append(col_num(l)); rs.append(int(r))
    def letters(n):
        s = ""
        while n: n, k = divmod(n - 1, 26); s = chr(65 + k) + s
        return s
    dim.set("ref", f"{letters(min(cs))}{min(rs)}:{letters(max(cs))}{max(rs)}")


def careful_way(src, dst, fills, etree):
    """Edits only the filled cells inside the zip; everything else is copied byte for byte."""
    changed = {}
    with zipfile.ZipFile(src) as z:
        parts = _sheet_parts(z, etree)
        by_sheet = {}
        for f in fills: by_sheet.setdefault(f["sheet"], []).append(f)
        for sheet, fs in by_sheet.items():
            part = parts.get(sheet)
            if not part or part not in z.namelist(): sys.exit(f"couldn't find {sheet}'s cells inside the file.")
            root = etree.fromstring(z.read(part), etree.XMLParser(resolve_entities=False, no_network=True))
            sd = root.find(f"{{{NS}}}sheetData")
            for f in fs: _set_cell(sd, f["cell"], f["value"], etree)
            _grow_dimension(root, [f["cell"] for f in fs])
            changed[part] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        wbx = etree.fromstring(z.read("xl/workbook.xml"), etree.XMLParser(resolve_entities=False, no_network=True))
        calc = wbx.find(f"{{{NS}}}calcPr")
        if calc is None:
            calc = etree.Element(f"{{{NS}}}calcPr")
            anchor = None
            for tag in ("sheets", "functionGroups", "externalReferences", "definedNames"):
                el = wbx.find(f"{{{NS}}}{tag}")
                if el is not None: anchor = el
            anchor.addnext(calc)
        calc.set("fullCalcOnLoad", "1")   # cached results of formulas are stale now: Excel recalculates on open
        changed["xl/workbook.xml"] = etree.tostring(wbx, xml_declaration=True, encoding="UTF-8", standalone=True)
        with zipfile.ZipFile(dst, "w") as out:
            for item in z.infolist(): out.writestr(item, changed.get(item.filename, z.read(item.filename)))
    return set(changed)


def verify(src, dst, fills, openpyxl, careful_parts=None):
    """True when every formula and unfilled cell matches the original and each filled cell holds its value."""
    keep_vba = src.lower().endswith(".xlsm")
    a, b = openpyxl.load_workbook(src, keep_vba=keep_vba), openpyxl.load_workbook(dst, keep_vba=keep_vba)
    if a.sheetnames != b.sheetnames: return False
    want = {(f["sheet"], f["cell"]): f["value"] for f in fills}
    for name in a.sheetnames:
        wa, wb_ = a[name], b[name]
        if not hasattr(wa, "iter_rows"): continue
        coords = {c.coordinate for row in wa.iter_rows() for c in row} | {c.coordinate for row in wb_.iter_rows() for c in row}
        for co in coords:
            got = wb_[co].value
            if (name, co) in want and isinstance(got, (datetime.datetime, datetime.date, datetime.time)):
                from openpyxl.utils.datetime import to_excel
                got = to_excel(got)   # a number typed into a date-formatted cell reads back as a date
            if (name, co) in want:
                w = want[(name, co)]
                if isinstance(w, str) and got != w: return False
                if not isinstance(w, str) and (not isinstance(got, (int, float)) or abs(got - w) > 1e-9 * max(1, abs(w))): return False
            elif _norm(wa[co].value) != _norm(got): return False
    if careful_parts is not None:
        with zipfile.ZipFile(src) as x, zipfile.ZipFile(dst) as y:
            if x.namelist() != y.namelist(): return False
            if any(x.read(n) != y.read(n) for n in x.namelist() if n not in careful_parts): return False
    return True


def sources_md(dst, src, fills, way):
    lines = [f"# Sources for {os.path.basename(dst)}", "",
             f"Filled {datetime.date.today():%Y-%m-%d} from {os.path.basename(src)} ({way} way). One row per filled cell.", "",
             "| Cell | Value | Source |", "|---|---|---|"]
    esc = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
    lines += [f"| {esc(f['ref'])} | {esc(f['value'])} | {esc(f['source'])} |" for f in fills]
    return "\n".join(lines) + "\n"


def _copy_path(src):
    base, ext = os.path.splitext(src)
    dst, k = f"{base} \u2014 filled{ext}", 2
    while os.path.exists(dst) or os.path.exists(os.path.splitext(dst)[0] + " \u2014 sources.md"):
        dst, k = f"{base} \u2014 filled ({k}){ext}", k + 1
    return dst


def main(argv):
    opts, files, i = {"--fills": "", "--out": ""}, [], 0
    while i < len(argv):
        a = argv[i]
        if a in opts:
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"): usage(f"{a} needs a value.")
            opts[a] = argv[i + 1]; i += 2; continue
        if a == "--json": i += 1; continue
        if a.startswith("--"): usage(f"Unknown option {a}.")
        files.append(a); i += 1
    if len(files) != 1 or not opts["--fills"]: usage()
    src = os.path.abspath(os.path.expanduser(files[0]))
    ext = os.path.splitext(src)[1].lower()
    if ext not in (".xlsx", ".xlsm"): usage("Only .xlsx or .xlsm.")
    if not os.path.isfile(src): sys.exit(f"No file at {src}")
    if os.path.exists(os.path.join(os.path.dirname(src), "~$" + os.path.basename(src))):
        sys.exit(f"{os.path.basename(src)} looks open in Excel (a ~$ lock file is next to it). Close it so the copy has your latest edits.")
    fills = read_fills(opts["--fills"])
    openpyxl = need("openpyxl")
    try: wb = openpyxl.load_workbook(src, keep_vba=(ext == ".xlsm"))
    except Exception as e: couldnt_open(src, e)
    replaced = check_cells(wb, fills)
    dst = os.path.abspath(os.path.expanduser(opts["--out"])) if opts["--out"] else _copy_path(src)
    check_out(src, dst)
    if os.path.splitext(dst)[1].lower() != ext: sys.exit(f"--out must keep the {ext} extension.")
    md_path = os.path.splitext(dst)[0] + " \u2014 sources.md"
    if os.path.lexists(md_path): sys.exit(f"{os.path.basename(md_path)} already exists. Pick another --out name (nothing was written).")
    lost, minor = lossy_parts(src)
    way = "quick" if not lost and not minor and ext == ".xlsx" else "careful"
    try:
        if way == "quick":
            quick_way(src, dst, fills, openpyxl); parts = None
        else:
            parts = careful_way(src, dst, fills, need("lxml.etree", "lxml"))
    except SystemExit:
        if os.path.exists(dst): os.remove(dst)
        raise
    except Exception as e:
        if os.path.exists(dst): os.remove(dst)
        sys.exit(f"couldn't write {os.path.basename(dst)}: {(str(e).splitlines() or [type(e).__name__])[0][:150]}")
    try: ok = verify(src, dst, fills, openpyxl, parts)
    except Exception: ok = False
    if not ok:
        os.remove(dst)
        sys.exit("The copy didn't match the model after writing (a formula or an unfilled cell changed), so it was deleted. Nothing was changed.")
    with open(md_path, "w", encoding="utf-8") as f: f.write(sources_md(dst, src, fills, way))
    result = {"out": dst, "sources": md_path, "way": way, "filled": len(fills),
              "replaced": [{"cell": r, "old": o if isinstance(o, (int, float, str)) else str(o)} for r, o in replaced],
              "kept": lost + minor}
    if "--json" in argv: print(json.dumps(result, indent=1)); return
    how = ("the quick way: each source is also a cell comment" if way == "quick" else
           "the careful way: only those cells changed inside the file" + (f", so its {', '.join(x.split(' (')[0] for x in lost + minor)} are kept exactly" if lost + minor else "")
           + "; Excel recalculates the formulas when you open it")
    print(f"Filled {len(fills)} cell{'s' if len(fills) != 1 else ''} ({how}). Saved {dst}")
    print(f"Sources: {md_path}")
    for r, o in replaced: print(f"  replaced {r}: {o} -> {next(f['value'] for f in fills if f['ref'] == r)}")


if __name__ == "__main__":
    main(sys.argv[1:])
