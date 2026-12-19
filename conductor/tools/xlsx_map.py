#!/usr/bin/env python3
"""xlsx_map.py <model.xlsx|.xlsm> [--sheets "A,B"] [--all] [--json]: a model's layout without reading every cell: per tab its size, the period header row (FY2025, 3Q26, 2024A/E, dates), the label column, and each labelled row below it with where its typed cells and formulas sit (or that it's empty, in a blank template); read-only.

Rows whose period cells are all formulas are only counted (--all lists them too). A row line reads
"r12 Revenue: typed C:F · empty G:J · formula AV:BF": C12:F12 hold typed numbers, G12:J12 are empty period cells (where
new historicals go), and the annual columns are formulas. Periods
marked A or E (2025A, 3Q26E) are listed as actual or estimate. Hidden tabs are skipped unless --sheets names them.
"""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import couldnt_open, need

PERIOD = re.compile(r"^(?:(?:FY|CY|F)\s?'?\d{2,4}|[1-4]Q\s?'?\d{2,4}|Q[1-4]\s?'?\d{2,4}|[12]H\s?'?\d{2,4}|H[12]\s?'?\d{2,4}|"
                    r"(?:19|20)\d{2})\s?([AEPFB])?$", re.I)


def usage(msg=""):
    sys.exit((msg + "\n" if msg else "") + __doc__.splitlines()[0])


def col_letters(n):
    s = ""
    while n: n, r = divmod(n - 1, 26); s = chr(65 + r) + s
    return s


def period_of(v):
    """'2025A' / 'FY2026E' / a year number / a date -> (label, 'A'|'E'|''), else None."""
    if isinstance(v, bool) or v is None: return None
    if isinstance(v, (datetime.date, datetime.datetime)): return (v.strftime("%Y-%m-%d"), "")
    if isinstance(v, (int, float)) and float(v).is_integer() and 1900 <= v <= 2100: return (str(int(v)), "")
    if isinstance(v, str):
        m = PERIOD.match(v.strip())
        if m: return (v.strip(), {"A": "A", "E": "E", "P": "E", "F": "E", "B": "E"}.get((m.group(1) or "").upper(), ""))
    return None


def kind(v):
    if v is None or (isinstance(v, str) and not v.strip()): return ""
    if isinstance(v, str) and v.startswith("="): return "formula"
    if isinstance(v, bool): return "text"
    if isinstance(v, (int, float)): return "typed"
    if isinstance(v, (datetime.date, datetime.datetime, datetime.time)): return "date"
    if type(v).__name__ in ("ArrayFormula", "DataTableFormula"): return "formula"
    return "text"


def runs(cols):
    """[3,4,5,7] -> 'C:E, G'."""
    out, start, prev = [], None, None
    for c in sorted(cols) + [None]:
        if start is None: start = prev = c; continue
        if c is not None and c == prev + 1: prev = c; continue
        out.append(col_letters(start) if start == prev else f"{col_letters(start)}:{col_letters(prev)}")
        start = prev = c
    return ", ".join(out)


def period_type(label):
    l = label.upper()
    if re.match(r"^([1-4]Q|Q[1-4])", l): return "quarters"
    if re.match(r"^([12]H|H[12])", l): return "halves"
    if re.match(r"^\d{4}-\d{2}-\d{2}$", l): return "dates"
    return "years"


def period_runs(periods):
    """[{col, label}] -> 'C:AT quarters 1Q21–4Q31 (40); AV:BF years 2021–2031 (11)', a run per type of consecutive columns."""
    out, run = [], []
    def flush():
        if run:
            a, b = run[0], run[-1]
            span = a["col"] if a is b else f"{a['col']}:{b['col']}"
            out.append(f"{span} {period_type(a['label'])} {a['label']}" + ("" if a is b else f"–{b['label']}") + f" ({len(run)})")
    for p in periods:
        if run and (p["n"] != run[-1]["n"] + 1 or period_type(p["label"]) != period_type(run[-1]["label"])): flush(); run = []
        run.append(p)
    flush()
    return "; ".join(out)


def map_sheet(ws, vs):
    grid = {}
    for row in ws.iter_rows():
        for c in row:
            if c.value is not None and getattr(c, "column", None): grid[(c.row, c.column)] = c.value
    vals = {}
    if vs is not None:
        for row in vs.iter_rows():
            for c in row:
                if c.value is not None and getattr(c, "column", None): vals[(c.row, c.column)] = c.value
    if not grid: return {"empty": True}
    max_r = max(r for r, _ in grid); max_c = max(c for _, c in grid)
    # header row: the row in the first 40 with the most period-like cells (a formula header counts by its saved value)
    best, header = 1, None
    for r in range(1, min(max_r, 40) + 1):
        n = sum(1 for (rr, c), v in grid.items() if rr == r and period_of(vals.get((rr, c), v) if kind(v) == "formula" else v))
        if n > best and n >= 3: best, header = n, r
    periods = {}
    if header:
        for (r, c), v in grid.items():
            if r != header: continue
            p = period_of(vals.get((r, c), v) if kind(v) == "formula" else v)
            if p: periods[c] = p
    # label column: of the first 6 columns, the one with the most text cells
    counts = {c: sum(1 for (r, cc), v in grid.items() if cc == c and kind(v) == "text") for c in range(1, min(max_c, 6) + 1)}
    label_col = max(counts, key=lambda c: (counts[c], -c)) if counts and max(counts.values()) else None
    data_cols = set(periods) or {c for c in range(1, max_c + 1) if c != label_col}
    rows, formula_only = [], 0
    for r in range(1, max_r + 1):
        if r == header: continue
        typed = [c for c in data_cols if kind(grid.get((r, c))) == "typed"]
        forms = [c for c in data_cols if kind(grid.get((r, c))) == "formula"]
        empty = [c for c in periods if not kind(grid.get((r, c)))] if (typed or forms) else []
        label = ""
        if label_col:
            for c in range(label_col, 0, -1):   # a label may sit one column left (indented outlines)
                v = grid.get((r, c))
                if kind(v) == "text": label = str(v).strip(); break
        if not typed and not forms and not (label and header and r > header): continue
        row = {"row": r, "label": label[:60], "typed": runs(typed), "formula": runs(forms), "empty": runs(empty),
               "n_typed": len(typed), "n_formula": len(forms), "n_empty": len(empty)}
        if forms and not typed and not empty: formula_only += 1
        rows.append(row)
    return {"size": f"A1:{col_letters(max_c)}{max_r}", "header_row": header, "label_col": col_letters(label_col) if label_col else "",
            "periods": [{"col": col_letters(c), "n": c, "label": p[0], "kind": {"A": "actual", "E": "estimate"}.get(p[1], "")}
                        for c, p in sorted(periods.items())],
            "rows": rows, "formula_only_rows": formula_only}


def main(argv):
    if not argv or argv[0].startswith("--"): usage()
    path, opts = argv[0], argv[1:]
    if not path.lower().endswith((".xlsx", ".xlsm")): usage("Give an .xlsx or .xlsm file.")
    if not os.path.isfile(path): sys.exit(f"No such file: {path}")
    sheets = None
    if "--sheets" in opts:
        i = opts.index("--sheets")
        if i + 1 >= len(opts): usage("--sheets needs a list.")
        sheets = [s.strip() for s in opts[i + 1].split(",") if s.strip()]
    openpyxl = need("openpyxl", "pip3 install openpyxl")
    try:
        wb = openpyxl.load_workbook(path, read_only=False, data_only=False)
        wv = openpyxl.load_workbook(path, read_only=False, data_only=True)
    except Exception as e: couldnt_open(path, e)
    names = sheets or [ws.title for ws in wb.worksheets if ws.sheet_state == "visible"]
    missing = [n for n in names if n not in wb.sheetnames]
    if missing: sys.exit(f"No tab named {', '.join(missing)}. Tabs: {', '.join(wb.sheetnames)}")
    hidden = [ws.title for ws in wb.worksheets if ws.sheet_state != "visible" and ws.title not in names]
    out = {"file": os.path.basename(path), "tabs": wb.sheetnames, "hidden": hidden, "sheets": {}}
    for n in names:
        ws = wb[n]
        if not hasattr(ws, "iter_rows"): continue   # a chart sheet
        out["sheets"][n] = map_sheet(ws, wv[n] if n in wv.sheetnames else None)
    if "--json" in opts: print(json.dumps(out, indent=1, default=str)); return
    print(f"{out['file']}: {len(out['tabs'])} tabs" + (f" ({len(hidden)} hidden: {', '.join(hidden)})" if hidden else ""))
    for n, s in out["sheets"].items():
        if s.get("empty"): print(f"\n## {n}: empty"); continue
        ps = s["periods"]
        est = next((p for p in ps if p["kind"] == "estimate"), None)
        pdesc = (f"periods in row {s['header_row']}: {period_runs(ps)}" + (f"; estimates from {est['col']} ({est['label']})" if est else "")
                 ) if ps else "no period header found"
        print(f"\n## {n} ({s['size']}), labels in column {s['label_col'] or '?'}, {pdesc}")
        for r in s["rows"]:
            if r["n_formula"] and not r["n_typed"] and not r["n_empty"] and "--all" not in opts: continue
            parts = [f"{k} {r[k]}" for k in ("typed", "empty", "formula") if r[k]] or ["empty"]
            print(f"  r{r['row']} {r['label'] or '(no label)'}: {' · '.join(parts)}")
        if s["formula_only_rows"] and "--all" not in opts:
            print(f"  + {s['formula_only_rows']} rows of formulas only (--all lists them)")


if __name__ == "__main__":
    main(sys.argv[1:])
