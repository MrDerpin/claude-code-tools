# CRA — Claude Research Agent

**CRA version: 2.10** (built 2026-11-24). One file that sets up a complete equity-research workspace in any folder.

## How to use this (plain English)
CRA is a research assistant setup in a single file. Drop it in a folder, ask Claude to set it up, and that folder
turns into an organized equity-research workspace: one folder per company, a copy of your Excel model for each,
filings folders, and tools that file your downloads, turn SEC web pages into PDFs and fill in your models.

**Set up a new research folder (one time)**
1. Make a new, empty folder (Google Drive is best, so it syncs everywhere).
2. Put `CRA.md` in it.
3. Put your Excel model template in it too. Claude will move it into `Context/`.
4. Open Claude Code in that folder and say: **"Set up CRA from CRA.md."**
5. When Claude asks, tell it the companies you cover: name, ticker, exchange and sector (e.g. "Broadcom, AVGO,
   NASDAQ, 3 – Connectivity Silicon"), or hand it a spreadsheet with those columns.

That's it. Claude creates `Coverage/<Sector>/<Company>/`, a copy of your model for each company, and the four
filings folders (Annual, Quarterly, 8-K, Misc.).

**Things you can say after that**
- "Add coverage for Marvell, MRVL, NASDAQ, under 3 – Connectivity Silicon."
- "Tidy up." Run this after dropping downloaded filings loose in the main folder. Claude works out what each
  one is, renames it and files it in the right company folder.
- Downloaded an SEC filing as a web page (.htm)? Drop it in and say "Tidy up". It becomes a PDF automatically.
  A downloaded .htm is only the main document, so to get the exhibits too (like the earnings press release),
  ask: "Get Broadcom's 8-K from 4 March 2021 from EDGAR."
- "Build the As Reported tab for AVGO." Or: "Update AVGO with the new quarter."
- "Check my CRA setup." Use this on a new computer, or if something seems broken.

**Keeping it up to date**
- The master copy of `CRA.md` lives in your main Research folder, and Claude rebuilds it whenever the tools
  change. To update another folder, copy the newer `CRA.md` into it and say **"Update CRA."** Your rules,
  models and filings are never overwritten. Old versions of tools are backed up first.
- The version number and the Changelog (near the bottom) show what changed.

**Good to know**
- Save filings as PDF or .htm. Don't print them from the SEC's interactive viewer (links with `ix?doc=`),
  because that only captures the cover page.
- It needs a Mac with Python and Google Chrome. If anything's missing, Claude gives you the exact command to run.
- The model builder expects the same column layout as the original template (1Q21 in column C, annual columns
  from AV), so a different template may need the builder adjusted.
- Close a model in Excel before Claude writes to it.
- Claude never deletes your files. Anything it tidies is only moved or renamed.
- You don't need to read anything below this section. It's for Claude.

## For Claude: install or update
You are reading CRA, a portable research-agent package. Read only the sections above "Embedded files"; never
read the embedded files themselves (they're large; the installer extracts them).

**Install into this folder** (the user says "set up CRA", or the folder has no `.claude/scripts/`):
1. Run, from the folder that holds CRA.md:
   ```
   python3 - <<'PY'
   import re, pathlib
   t = pathlib.Path("CRA.md").read_text(encoding="utf-8")
   m = re.search(r'path="[.]claude/scripts/cra_install[.]py".*?-->\n`````\w*\n(.*?)\n`````', t, re.S)
   p = pathlib.Path(".claude/scripts"); p.mkdir(parents=True, exist_ok=True)
   (p / "cra_install.py").write_text(m.group(1) + "\n", encoding="utf-8")
   PY
   python3 .claude/scripts/cra_install.py
   ```
2. If the user put an Excel template loose in the folder, move it into `Context/` (ask first if there are
   several .xlsx files). Then rerun `python3 .claude/scripts/cra_setup.py --fix`; it fills `{{TEMPLATE}}` in
   CLAUDE.md once there's exactly one template in `Context/`.
3. For anything the setup check reports as MISSING, give the user the exact command it prints (don't install
   packages yourself). Rerun until READY.
4. Ask the user for the coverage list (company, exchange, ticker, sector; whether it reports half-yearly; the
   legal name if it differs from the company name), then run `new_coverage.py` for each (or `--csv`). Show a
   `--dry-run` first.
5. Tell the user, in plain terms, what was created and the things they can say (see the guide above).

**Update** (the user says "update CRA", or `cra_setup.py` says CRA.md is newer than what's installed): run
`python3 .claude/scripts/cra_install.py` (it uses this CRA.md). It updates scripts (backing up the old ones),
never overwrites CLAUDE.md, mappings or settings. If it saved `.claude/cra/CLAUDE.packaged.md`, show the user
the rule differences against their CLAUDE.md and merge only what they approve.

**Every session**: the folder's own CLAUDE.md holds the working rules; follow it. Run
`python3 .claude/scripts/cra_setup.py` at the start of a session on a computer you haven't checked yet.

## Toolkit
Scripts live in `.claude/scripts/`; run them from the folder root. Generated from each script's own description.

| Script | What it does | How to run |
|---|---|---|
| `cra_install.py` | Install or update CRA (Claude Research Agent) from CRA.md into the folder CRA.md sits in. | `python3 .claude/scripts/cra_install.py [--dry-run] [--cra path/to/CRA.md]` |
| `build_as_reported.py` | Fill the `Financials (As Reported)` tab of a coverage model from cached EDGAR data. | `python3 .claude/scripts/build_as_reported.py <TICKER> --preview`<br>`python3 .claude/scripts/build_as_reported.py <TICKER> --write [--no-sources] [--no-checks]` |
| `cra_pack.py` | Rebuild CRA.md (Claude Research Agent): one portable file holding the user guide, the install steps, the toolkit table, the rules (CLAUDE.md, made folder-neutral) and every script, so it can be dropped into any folder and installed with cra_install.py. | `python3 .claude/scripts/cra_pack.py [--note "what changed"] [--version X.Y] [--check]` |
| `cra_setup.py` | CRA setup check: make sure this computer can run Claude Research Agent toolkit. | `python3 .claude/scripts/cra_setup.py`<br>`python3 .claude/scripts/cra_setup.py --fix` |
| `edgar_fetch.py` | Download 10-Q/10-K filing data from SEC EDGAR into .claude/cache/<TICKER>/. | `python3 .claude/scripts/edgar_fetch.py <TICKER> <CIK> <earliest report date YYYY-MM-DD>` |
| `edgar_rpages.py` | Parse EDGAR-rendered XBRL statement pages (R<n>.htm) cached by edgar_fetch.py. | (used by other scripts) |
| `filing_pdf.py` | Read the primary financial statements straight from filing PDFs in a company's Filings folders. | (used by other scripts) |
| `filing_to_pdf.py` | Convert HTML filings (.htm/.html, incl. inline-XBRL) into PDFs, printed with headless Google Chrome. | `python3 .claude/scripts/filing_to_pdf.py "<path>/8-K Broadcom 04-03-21.htm" [more files or folders ...]`<br>`python3 .claude/scripts/filing_to_pdf.py --edgar --cik 1730168 --form 8-K --report-date 2021-01-04 [--report-date ...]` |
| `link_revenue_tab.py` | Fill the Revenue tab's segment blocks with links to the As Reported tab. | `python3 .claude/scripts/link_revenue_tab.py <TICKER>` |
| `new_coverage.py` | Add coverage companies: company folder, a copy of the master model template, and the Filings folders. | `python3 .claude/scripts/new_coverage.py --sector "3 – Connectivity Silicon" --company Broadcom --exchange NASDAQ --ticker AVGO [--alias "Broadcom Inc"]`<br>`python3 .claude/scripts/new_coverage.py --sector "1 – Substrates & Epi" --company IQE --exchange AIM --ticker IQE --interim` |
| `pdftext.swift` | Print the text of a PDF (first N pages) using macOS PDFKit. | `pdftext <file.pdf> [maxPages]` |
| `rebase_on_template.py` | Rebuild a coverage model on the current master template, keeping its content. | `python3 .claude/scripts/rebase_on_template.py <TICKER> [--dry-run]` |
| `tidy_research.py` | Tidy up Research: file loose company filings into Coverage, move everything else loose into Misc. | `python3 .claude/scripts/tidy_research.py`<br>`python3 .claude/scripts/tidy_research.py --apply` |

## What a computer needs
| Need | Why | How to get it |
|---|---|---|
| macOS | `pdftext` uses Apple's PDFKit; `filing_to_pdf.py` uses the Mac Chrome path | Elsewhere: `pip install pypdf` for PDF reading, and edit `CHROME` in `filing_to_pdf.py` |
| Python 3.10+ with `openpyxl` and `requests` (`pypdf` optional) | Every script | Miniconda; `cra_setup.py` prints the exact pip command (the user runs installs) |
| Google Chrome | `filing_to_pdf.py` prints HTML filings to PDF | google.com/chrome |
| `swiftc` (Xcode Command Line Tools) | Compiles `pdftext` from `pdftext.swift` | `xcode-select --install` |
| `SEC_USER_AGENT` environment variable | Only for EDGAR downloads | The user adds `export SEC_USER_AGENT="<Name> <email>"` to `~/.zshrc`; run EDGAR scripts via `zsh -i -c '...'`. Never write its value into any file. |

## Keeping CRA up to date
In the source folder (the user's main Research folder), whenever a script is added, changed or removed, or
CLAUDE.md changes, run in the same session:
`python3 .claude/scripts/cra_pack.py --note "<one line on what changed and anything a computer needs to do>"`
It rebuilds CRA.md, bumps the version and adds a Changelog entry. A new dependency also goes into
"What a computer needs" (in `cra_pack.py`) and the checks in `cra_setup.py`. Keep CRA.md portable: no secrets,
emails, or computer-specific paths.

## Changelog
- **2.10 — 2026-11-24** Filings guide: Sumitomo data books, scanned PDFs
  - Changed: Filings Folders.md.
- **2.9 — 2026-11-24** Filings guide: Japan conventions (Tanshin naming, March fiscal years, Timely Disclosures)
  - Changed: Filings Folders.md.
- **2.8 — 2026-11-24** Filings guide: Taiwan consolidated annual statements naming
  - Changed: Filings Folders.md.
- **2.7 — 2026-11-24** Non-US announcement folders use local names (RNS Announcements / Material Information / Timely Disclosures); H2 = FY - H1 for half-year reporters
  - Changed: CLAUDE.md, Filings Folders.md.
- **2.6 — 2026-11-24** Filings Folders guide: conventions for non-US filers downloaded from Bloomberg (Taiwan quarterlies, UK interims and announcements)
  - Changed: CLAUDE.md, Filings Folders.md.
- **2.5 — 2026-11-24** tidy_research: recognize title-case 'Form 10-K' cover pages (Bloomberg PDFs) instead of labeling them 'Annual Report'
  - Changed: tidy_research.py.
- **2.4 — 2026-11-24** AVGO mapping model path updated for the new sector folders
  - Changed: AVGO.json.
- **2.3 — 2026-11-24** Coverage reorganized into six numbered sectors (Substrates & Epi, Optical Components, Connectivity Silicon, Compute Silicon, Networking Systems, Analog & MCU); example commands updated
  - Changed: cra_pack.py, new_coverage.py, Scripts.md.
- **2.2 — 2026-11-23** Renamed to Claude Research Agent (no personal name) so CRA.md can be shared as part of the Claude Toolkit.
  - Changed: cra_install.py, cra_pack.py, cra_setup.py, CLAUDE.md, Scripts.md.
- **2.1 — 2026-11-23** CLAUDE.md split into a directory: task how-tos moved to Directory/*.md (packed as kind=guide; installer writes them if missing, saves a review copy if they differ). tidy_research.py protects Directory/. New Directory/Scripts.md replaces looking up scripts in CRA.md.
  - Added: Filings Folders.md, Model Building.md, Scripts.md, Tidy Up Research.md.
  - Changed: cra_install.py, cra_pack.py, tidy_research.py, CLAUDE.md.
- **2.0 — 2026-11-22** CRA.md is now a self-contained installer (rules + every script + plain-English guide); CLAUDE.md is the rulebook again. New: cra_install.py, cra_pack.py, new_coverage.py. Tidy-up converts loose .htm filings to PDF. rebase_on_template.py finds the template in Context/ by itself; tidy_research.py reads extra company names from .claude/aliases.json.
  - Added: AVGO.json, build_as_reported.py, cra_install.py, cra_pack.py, cra_setup.py, edgar_fetch.py, edgar_rpages.py, filing_pdf.py, filing_to_pdf.py, link_revenue_tab.py, new_coverage.py, pdftext.swift, rebase_on_template.py, tidy_research.py, settings.json, CLAUDE.md.
- **1.0 — 2026-11-22**
  - `CLAUDE.md` renamed to `CRA.md`. `CLAUDE.md` is now a stub that imports it (`@CRA.md`); run `cra_setup.py --fix` to create the stub on a computer that only has CRA.md.
  - Added "Start here", "Setup", "Toolkit", "Keeping CRA up to date" and this Changelog.
  - New `cra_setup.py` (setup check, Toolkit drift, per-computer version tracking in `.claude/machines/`).
  - New `filing_to_pdf.py` (HTML filings → PDF, locally or from EDGAR).
  - `tidy_research.py` now also protects `CRA.md`.
  - Toolkit at 1.0: `cra_setup.py`, `tidy_research.py`, `filing_to_pdf.py`, `build_as_reported.py`, `filing_pdf.py`, `edgar_fetch.py`, `edgar_rpages.py`, `link_revenue_tab.py`, `rebase_on_template.py`, `pdftext.swift`.

## Embedded files
Generated by `cra_pack.py` and extracted by `cra_install.py`. Don't edit by hand; `kind`: script = always updated, rules = CLAUDE.md template (written only if missing), guide = Directory/ task guide (written if missing; if it differs, the packaged copy is saved for review), seed = written only if missing.

<!-- cra:file path=".claude/scripts/cra_install.py" kind="script" sha256="a2d0128598e81f1374b5eddd2baf90e63b10e828747284d0dd6d3aec81b09bcf" -->
`````python
"""Install or update CRA (Claude Research Agent) from CRA.md into the folder CRA.md sits in.

Usage (from the folder that holds CRA.md):
  python3 .claude/scripts/cra_install.py [--dry-run] [--cra path/to/CRA.md]

What it does:
  - Scripts (.claude/scripts/*): written. An existing script that differs is first backed up to
    .claude/backups/<name>_<YYYY-MM-DD>.<ext>, so an update never loses local edits.
  - Rules (CLAUDE.md): written only if the folder has none, with {{ROOT}} set to this folder's name and
    {{TEMPLATE}} set to the template in Context/ (if there is one yet). If CLAUDE.md already exists, the
    packaged rules are saved to .claude/cra/CLAUDE.packaged.md for review instead; nothing is overwritten.
  - Task guides (Directory/*.md): same as rules. Written if missing; if a guide already exists and differs,
    the packaged copy is saved to .claude/cra/Directory/<name> for review instead.
  - Seeds (.claude/settings.json, .claude/mappings/*.json, .claude/aliases.json): written only if missing.
  - Creates Coverage/, Context/ and Misc/ if missing, compiles pdftext on macOS (if swiftc is available),
    and records the installed CRA version in .claude/cra/installed.json.
Never deletes anything, never touches filings or models.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

BLOCK = re.compile(r'<!-- cra:file path="([^"]+)" kind="(\w+)" sha256="(\w+)" -->\n`````[\w-]*\n(.*?)\n`````\n', re.S)


def sha(text):
    return hashlib.sha256((text + "\n").encode("utf-8")).hexdigest()


def find_template(root):
    ctx = root / "Context"
    c = sorted(p for p in ctx.glob("*.xlsx") if not p.name.startswith("~$")) if ctx.is_dir() else []
    return c[0].name if len(c) == 1 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cra", default=None)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cra = Path(a.cra).resolve() if a.cra else (Path.cwd() / "CRA.md")
    if not cra.exists():
        cra = Path(__file__).resolve().parents[2] / "CRA.md"
    if not cra.exists():
        sys.exit("CRA.md not found: run this from the folder that holds CRA.md, or pass --cra.")
    root = cra.parent
    text = cra.read_text(encoding="utf-8")
    m = re.search(r"CRA version:\s*\**\s*([\d.]+)", text)
    version = m.group(1) if m else "?"
    blocks = BLOCK.findall(text)
    if not blocks:
        sys.exit("No embedded files found in CRA.md (is it a complete copy?).")
    dry = a.dry_run
    print(f"CRA {version}: installing into {root}\n")
    today = date.today().isoformat()

    for rel, kind, digest, body in blocks:
        if sha(body) != digest:
            sys.exit(f"CRA.md looks damaged: checksum mismatch for {rel}. Get a fresh copy.")
        dest = root / rel
        content = body + "\n"
        if kind == "guide":
            content = content.replace("{{ROOT}}", root.name)
            tpl = find_template(root)
            if tpl:
                content = content.replace("{{TEMPLATE}}", tpl)
            if dest.exists():
                if dest.read_text(encoding="utf-8") != content:
                    side = root / ".claude" / "cra" / rel
                    print(f"  keep    {rel} (exists; packaged copy saved to {side.relative_to(root)} for review)")
                    if not dry:
                        side.parent.mkdir(parents=True, exist_ok=True)
                        side.write_text(content, encoding="utf-8")
                else:
                    print(f"  same    {rel}")
                continue
            print(f"  write   {rel}")
        elif kind == "rules":
            content = content.replace("{{ROOT}}", root.name)
            tpl = find_template(root)
            if tpl:
                content = content.replace("{{TEMPLATE}}", tpl)
            if dest.exists():
                if dest.read_text(encoding="utf-8") != content:
                    side = root / ".claude" / "cra" / "CLAUDE.packaged.md"
                    print(f"  keep    {rel} (exists; packaged rules saved to {side.relative_to(root)} for review)")
                    if not dry:
                        side.parent.mkdir(parents=True, exist_ok=True)
                        side.write_text(content, encoding="utf-8")
                else:
                    print(f"  same    {rel}")
                continue
            print(f"  write   {rel}" + ("" if tpl else "  ({{TEMPLATE}} left in place until a template is in Context/)"))
        elif kind == "seed":
            if dest.exists():
                print(f"  keep    {rel} (exists)")
                continue
            print(f"  write   {rel}")
        else:  # script
            if dest.exists():
                old = dest.read_text(encoding="utf-8", errors="replace")
                if old.rstrip("\n") == body:
                    print(f"  same    {rel}")
                    continue
                bak = root / ".claude" / "backups" / f"{dest.stem}_{today}{dest.suffix}"
                n = 2
                while bak.exists():
                    bak = bak.with_name(f"{dest.stem}_{today}_{n}{dest.suffix}")
                    n += 1
                print(f"  update  {rel} (old copy -> {bak.relative_to(root)})")
                if not dry:
                    bak.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dest, bak)
            else:
                print(f"  write   {rel}")
        if not dry:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

    for d in ("Coverage", "Context", "Misc"):
        if not (root / d).exists():
            print(f"  create  {d}/")
            if not dry:
                (root / d).mkdir()

    swift = root / ".claude" / "scripts" / "pdftext.swift"
    tool = swift.with_suffix("")
    if sys.platform == "darwin" and swift.exists() and not dry:
        need = not tool.exists() or tool.stat().st_mtime < swift.stat().st_mtime
        if not need:
            try:
                subprocess.run([str(tool)], capture_output=True, timeout=20)
            except OSError:
                need = True
        if need:
            swiftc = shutil.which("swiftc")
            if swiftc:
                r = subprocess.run([swiftc, "-O", str(swift), "-o", str(tool)], capture_output=True, text=True)
                print("  compile .claude/scripts/pdftext" + ("" if r.returncode == 0 else f"  FAILED: {r.stderr[:200]}"))
            else:
                print("  SKIP    pdftext: no swiftc (run `xcode-select --install`, then rerun the installer)")

    if not dry:
        st = root / ".claude" / "cra" / "installed.json"
        st.parent.mkdir(parents=True, exist_ok=True)
        st.write_text(json.dumps({"cra_version": version, "installed": datetime.now().isoformat(timespec="seconds"),
                                  "files": {rel: d for rel, _, d, _ in blocks}}, indent=1))
    print(f"\n{'Dry run: nothing written.' if dry else 'Done.'} Next: python3 .claude/scripts/cra_setup.py --fix")


if __name__ == "__main__":
    main()
`````

<!-- cra:file path=".claude/scripts/build_as_reported.py" kind="script" sha256="208a23c8ccc9ec73bb585906c22a86fa69023b63a1fde4436017705a06bd5413" -->
`````python
"""Fill the `Financials (As Reported)` tab of a coverage model from cached EDGAR data.

Usage:
  python3 build_as_reported.py <TICKER> --preview          # compute, verify labels, run checks; no writes
  python3 build_as_reported.py <TICKER> --write [--no-sources] [--no-checks]

Inputs:  .claude/mappings/<TICKER>.json, .claude/cache/<TICKER>/ (from edgar_fetch.py)
Output:  the model file named in the mapping, filled in place after a backup to .claude/backups/.
"""
import html
from copy import copy
import json
import re
import shutil
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from edgar_rpages import filing_reports, parse_r  # noqa: E402

RESEARCH = Path(__file__).resolve().parents[2]
CL = RESEARCH / ".claude"
TEMPLATE_FIRST_FY, TEMPLATE_LAST_FY = 2021, 2031
TOL = 0.5  # $mn tolerance for checks (filings round to $1mn)


# ---------------------------------------------------------------- periods
def col_letter(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def q_col(fy, q):
    return 3 + (fy - TEMPLATE_FIRST_FY) * 4 + (q - 1)  # C = 1Q21


def a_col(fy):
    return 48 + (fy - TEMPLATE_FIRST_FY)  # AV = FY21


def build_periods(filings):
    fy_ends = sorted(date.fromisoformat(f["reportDate"]) for f in filings if f["form"] == "10-K")
    periods = {}
    qcount = defaultdict(int)
    for f in sorted(filings, key=lambda f: f["reportDate"]):
        if f["form"] not in ("10-Q", "10-K"):
            continue
        end = date.fromisoformat(f["reportDate"])
        fy_end = next((d for d in fy_ends if d >= end), None)
        fy = fy_end.year if fy_end else fy_ends[-1].year + 1
        if f["form"] == "10-K":
            q = 4
        else:
            qcount[fy] += 1
            q = qcount[fy]
        if not (TEMPLATE_FIRST_FY <= fy <= TEMPLATE_LAST_FY):
            continue
        periods[f"{q}Q{fy % 100:02d}"] = {"fy": fy, "q": q, "end": end, "filing": f}
    ends = {fy: p["end"] for p in periods.values() for fy in [p["fy"]] if p["q"] == 4}
    for p in periods.values():
        p["fy_end"] = ends.get(p["fy"])
    return periods


# ---------------------------------------------------------------- signs
_TOK = r"(\(\s*\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d+)?\s*\)|\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d+)?(?![\d.,]\d)|—)"


def filing_text(fdir, f):
    p = fdir / f["primaryDocument"]
    t = html.unescape(re.sub(r"<[^>]+>", " ", p.read_text(errors="ignore")))
    return re.sub(r"\s+", " ", t).replace("’", "'")


def printed_signs(text, labels, values):
    """Find `label v1 v2 ...` in the printed filing; return the printed sign of each value
    (+1/-1, None for a dash), or None if the row can't be located."""
    want = [None if v is None else abs(v) for v in values]
    n = len(values)
    for label in labels:
        lab = re.escape(label.replace("’", "'").rstrip(":"))
        for m in re.finditer(lab + r"\s*((?:" + _TOK + r"\s*){%d})" % n, text):
            toks = re.findall(_TOK, m.group(1))
            if len(toks) != n:
                continue
            signs, ok = [], True
            for tok, w in zip(toks, want):
                if tok == "—":
                    ok = ok and (w in (None, 0))
                    signs.append(None)
                    continue
                a = float(re.sub(r"[^\d.]", "", tok))
                if w is None or abs(a - w) > 1e-6:
                    ok = False
                    break
                signs.append(-1 if tok.startswith("(") else 1)
            if ok:
                return signs
    return None


# ---------------------------------------------------------------- facts
def load_entries(ticker, mapping, filings, sign_log=None):
    cache = CL / "cache" / ticker
    entries = []
    label_alts = defaultdict(set)  # tag -> mapping labels, used to locate rows in the printed filing
    for sec in mapping["sections"]:
        for row in sec["rows"]:
            for t in row.get("tags", []):
                if row.get("label"):
                    label_alts[t].add(row["label"])
    for order, f in enumerate(sorted(filings, key=lambda f: f["filingDate"])):
        fdir = cache / f["accessionNumber"].replace("-", "")
        reports = filing_reports(fdir)
        text = None
        for page, spec in mapping["pages"].items():
            for fn, cat, name in reports:
                if cat != spec["category"] or "Parenthetical" in name:
                    continue
                if not all(re.search(p, name, re.I) for p in spec["patterns"]):
                    continue
                p = parse_r(fdir / fn)
                if not p:
                    continue
                if "Thousands" in p["title"]:
                    raise SystemExit(f"Unexpected scale on {fdir}/{fn}: {p['title']}")
                for r in p["rows"]:
                    if r["abstract"] or not r["tag"]:
                        continue
                    if page in SNAPSHOT_PAGES and not r["member"] and any(v not in (None, 0) for v in r["values"]):
                        # make signs match the printed statement (EDGAR's rendering can miss negated labels)
                        if text is None:
                            text = filing_text(fdir, f)
                        signs = printed_signs(text, [r["label"]] + sorted(label_alts.get(r["tag"], [])), r["values"])
                        if signs is None:
                            if sign_log is not None:
                                sign_log.append((f["form"], f["reportDate"], page, r["label"], "not located in printed filing"))
                        else:
                            new = [None if v is None else (abs(v) * s if s else v) for v, s in zip(r["values"], signs)]
                            if new != r["values"] and sign_log is not None:
                                sign_log.append((f["form"], f["reportDate"], page, r["label"], f"sign corrected to printed filing: {r['values']} -> {new}"))
                            r["values"] = new
                    for col, v in zip(p["columns"], r["values"]):
                        if v is None:
                            continue
                        entries.append({"order": order, "filing": f, "page": page, "file": fn, "tag": r["tag"],
                                        "member": r["member"], "label": r["label"], "months": col["months"],
                                        "end": col["end"], "value": v})
    return entries


SNAPSHOT_PAGES = ("IS", "BS", "CF")  # statements: every line of a period comes from one filing


def latest_snapshot(entries):
    """(page, months, end) -> filing order of the latest filing presenting that column on that page."""
    snap = {}
    for e in entries:
        k = (e["page"], e["months"], e["end"])
        snap[k] = max(snap.get(k, -1), e["order"])
    return snap


def row_facts(row, entries, snap=None):
    """{(months, end): [entry, ...]} sorted oldest filing first; selection = last.

    On the primary statements only the latest filing that presents a period is used for that period, so a
    later regrouping of lines (e.g. a line folded into "Other") never mixes with the older presentation.
    Older values are kept in the list for the restatement log."""
    tags = row.get("tags", [])
    member = row.get("member", "")
    lre = row.get("label_re")
    out = defaultdict(list)
    for e in entries:
        if e["page"] not in row["pages"] or e["tag"] not in tags or e["member"] != member:
            continue
        if lre and not re.search(lre, e["label"], re.I):
            continue
        out[(e["months"], e["end"])].append(e)
    if snap is not None:
        for k in list(out):
            lst = out[k]
            stat = [e for e in lst if e["page"] in SNAPSHOT_PAGES]
            if not stat:
                continue
            latest = snap[(stat[0]["page"], k[0], k[1])]
            if not any(e["order"] == latest for e in stat):
                # the latest presentation of this period no longer shows this line: keep history only
                out[k] = [dict(e, superseded=True) for e in lst]
    for k in out:
        # latest filing wins; within a filing prefer earlier tag in the mapping's list
        out[k].sort(key=lambda e: (e["order"], -tags.index(e["tag"])))
    return out


def pick(facts, months, end, any_months=False):
    if any_months:
        cands = [v for (m, e), v in facts.items() if e == end and not v[-1].get("superseded")]
        if not cands:
            return None
        return max(cands, key=lambda lst: lst[-1]["order"])[-1]
    lst = facts.get((months, end))
    return lst[-1] if lst and not lst[-1].get("superseded") else None


# ---------------------------------------------------------------- values
def compute(mapping, periods, entries):
    """Returns rows: list of dicts with 'values' {period_label: (value, note, src_entry)} and 'annual'."""
    by_fy = defaultdict(dict)
    for lab, p in periods.items():
        by_fy[p["fy"]][p["q"]] = p
    result = []
    present = {(e["page"], e["months"], e["end"]) for e in entries}
    snap = latest_snapshot(entries)
    for sec in mapping["sections"]:
        for row in sec["rows"]:
            r = dict(row, section=sec["name"], values={}, annual={}, facts={})
            if row["kind"] in ("header", "sum_total"):
                result.append(r)
                continue
            facts = row_facts(row, entries, snap)
            r["facts"] = facts
            kind = row["kind"]
            for fy, qs in by_fy.items():
                disc = {}
                for q in (1, 2, 3, 4):
                    p = qs.get(q)
                    if not p:
                        continue
                    lab = f"{q}Q{fy % 100:02d}"
                    end = p["end"]
                    val = None
                    if kind in ("instant", "cash_end"):
                        e = pick(facts, None, end, any_months=True)
                        val = (e["value"], None, e) if e else None
                    elif kind in ("eps", "shares"):
                        if q < 4:
                            e = pick(facts, 3, end)
                            val = (e["value"], None, e) if e else None
                    elif kind == "cash_begin":
                        if q == 1:
                            e = pick(facts, 3, end)
                            val = (e["value"], None, e) if e else None
                        else:
                            val = ("PREV_END", "Prior quarter's ending cash", None)
                    elif kind == "flow":
                        # Cash flow lines: a line not presented on a statement that exists = nil for that period
                        nil_ok = lambda m, e_: any(pg in ("CF", "SUPP") and (pg, m, e_) in present for pg in row["pages"])  # noqa: E731
                        if q < 4:
                            e = pick(facts, 3, end)
                            if e:
                                val = (e["value"], None, e)
                            else:
                                ytd = pick(facts, 3 * q, end)
                                prev = pick(facts, 3 * (q - 1), qs[q - 1]["end"]) if q > 1 and qs.get(q - 1) else None
                                if ytd and q == 1:
                                    val = (ytd["value"], None, ytd)
                                elif ytd and prev:
                                    val = (ytd["value"] - prev["value"], f"Derived: {3*q}M YTD - {3*(q-1)}M YTD", ytd)
                                elif ytd and q > 1 and qs.get(q - 1) and nil_ok(3 * (q - 1), qs[q - 1]["end"]):
                                    val = (ytd["value"], f"Derived: {3*q}M YTD; line not presented in the {3*(q-1)}M YTD statement (nil)", ytd)
                                    r.setdefault("nil_notes", []).append(lab)
                                elif not ytd and nil_ok(3 * q, end):
                                    disc[q] = 0.0  # used only to derive Q4; the cell stays empty
                                    r.setdefault("nil_used", []).append(lab)
                        else:
                            a = pick(facts, 12, p["fy_end"])
                            if a and all(disc.get(k) is not None for k in (1, 2, 3)):
                                val = (a["value"] - sum(disc[k] for k in (1, 2, 3)),
                                       "Derived: fiscal year (10-K) minus Q1-Q3", a)
                            elif not a and nil_ok(12, p["fy_end"]) and all(disc.get(k) is not None for k in (1, 2, 3)) \
                                    and any(disc[k] != 0 for k in (1, 2, 3)):
                                val = (-sum(disc[k] for k in (1, 2, 3)),
                                       "Derived: line not presented in the 10-K cash flow statement (nil for the year) minus Q1-Q3", None)
                                r.setdefault("nil_annual", []).append(lab)
                    if val is not None:
                        r["values"][lab] = val
                        disc[q] = val[0] if not isinstance(val[0], str) else None
                # flow rows whose 10-K annual exists but whose quarters are incomplete: hard-code the annual
                if kind == "flow" and qs.get(4):
                    a = pick(facts, 12, qs[4]["end"])
                    have = [f"{q}Q{fy % 100:02d}" in r["values"] for q in (1, 2, 3, 4)]
                    if a and not all(have) and a["value"] != 0:
                        r.setdefault("annual_hardcode", {})[fy] = (a["value"], a)
                # annual hard-codes for per-share and share counts
                if kind in ("eps", "shares") and qs.get(4):
                    e = pick(facts, 12, qs[4]["end"])
                    if e:
                        r["annual"][fy] = (e["value"], e)
                # annual filing value for the SUM check
                if kind == "flow" and qs.get(4):
                    e = pick(facts, 12, qs[4]["end"])
                    if e:
                        r["annual"][fy] = (e["value"], e)
            result.append(r)
    # Totals built as =SUM of the flow rows above them (back to the previous header or total).
    for i, r in enumerate(result):
        if r["kind"] != "sum_total":
            continue
        comps = []
        for x in reversed(result[:i]):
            if x["section"] != r["section"] or x["kind"] in ("header", "sum_total"):
                break
            comps.insert(0, x)
        r["components"] = comps
        for lab in periods:
            vs = [x["values"].get(lab) for x in comps]
            if comps and all(v is not None for v in vs):
                r["values"][lab] = (sum(v[0] for v in vs), "=SUM of the rows above", None)
    # Stock splits: per-share values and share counts taken from filings made before a split are put on the
    # latest basis (mapping "splits": [{"ratio": 10, "first_post_split_period_end": "YYYY-MM-DD"}]).
    # The as-filed value goes in the cell comment and the review log.
    for sp in mapping.get("splits", []):
        cutoff, ratio = date.fromisoformat(sp["first_post_split_period_end"]), sp["ratio"]
        for r in result:
            if r["kind"] not in ("eps", "shares"):
                continue
            adj = (lambda v: round(v * ratio, 6)) if r["kind"] == "shares" else (lambda v: round(v / ratio, 6))
            for lab, (v, note, e) in list(r["values"].items()):
                if e and date.fromisoformat(e["filing"]["reportDate"]) < cutoff:
                    msg = f"Split-adjusted for the {ratio}-for-1 split: as filed {v:,} ({src(e)})"
                    r["values"][lab] = (adj(v), msg, e)
                    r.setdefault("split_adjusted", []).append(lab)
            for fy, (v, e) in list(r["annual"].items()):
                if e and date.fromisoformat(e["filing"]["reportDate"]) < cutoff:
                    r["annual"][fy] = (adj(v), e)
                    r.setdefault("annual_notes", {})[fy] = f"Split-adjusted for the {ratio}-for-1 split: as filed {v:,} ({src(e)})"
                    r.setdefault("split_adjusted", []).append(f"FY{fy % 100:02d}")
    # resolve cash_begin PREV_END to numbers for checks
    ends = {}
    for r in result:
        if r["kind"] == "cash_end":
            ends = {k: v[0] for k, v in r["values"].items()}
    order = sorted(periods, key=lambda k: periods[k]["end"])
    for r in result:
        if r["kind"] == "cash_begin":
            r["num"] = {}
            for i, lab in enumerate(order):
                v = r["values"].get(lab)
                if v and v[0] == "PREV_END":
                    r["num"][lab] = ends.get(order[i - 1]) if i > 0 else None
                elif v:
                    r["num"][lab] = v[0]
    return result


def num(r, lab):
    if r is None:
        return None
    if "num" in r:
        return r["num"].get(lab)
    v = r["values"].get(lab)
    return None if v is None else v[0]


# ---------------------------------------------------------------- labels
def verify_labels(ticker, result, filings):
    cache = CL / "cache" / ticker
    texts = {}
    problems = []
    for r in result:
        if r["kind"] == "header":
            continue
        allents = [e for lst in r["facts"].values() for e in lst]
        if not allents:
            problems.append((r["section"], r["label"], "no data found in any filing"))
            continue
        last = max(allents, key=lambda e: e["order"])
        if r["label"] is None:
            r["label"] = last["label"]
            continue
        f = last["filing"]
        key = f["accessionNumber"]
        if key not in texts:
            p = cache / key.replace("-", "") / f["primaryDocument"]
            t = html.unescape(re.sub(r"<[^>]+>", " ", p.read_text(errors="ignore")))
            texts[key] = re.sub(r"\s+", " ", t).replace("’", "'")
        want = re.sub(r"\s+", " ", r["label"]).replace("’", "'").rstrip(":")
        if want.lower() not in texts[key].lower():
            problems.append((r["section"], r["label"], f"not found verbatim in {f['form']} {f['reportDate']}"))
    return problems


# ---------------------------------------------------------------- checks
def find(result, section, label, nth=0, kind=None):
    hits = [r for r in result if r["section"] == section and r["label"] == label and (kind is None or r["kind"] == kind)]
    return hits[nth] if len(hits) > nth else None


def run_checks(result, periods):
    IS, BS, CF, SEG = "INCOME STATEMENT", "BALANCE SHEET", "CASH FLOW STATEMENT", "SEGMENT DATA"
    R = lambda s, l, n=0: find(result, s, l, n)  # noqa: E731
    checks = []  # (name, period, lhs, rhs)

    def add(name, lab, total, parts, signs=None):
        if total is None:
            return
        t = num(total, lab)
        if t is None:
            return
        vals = []
        for i, p in enumerate(parts):
            if p is None:
                continue
            v = num(p, lab)
            if v is not None:
                vals.append(v * (signs[i] if signs else 1))
        if not vals:
            return
        checks.append((name, lab, t, sum(vals)))

    labs = sorted(periods, key=lambda k: periods[k]["end"])
    for lab in labs:
        # Balance sheet
        add("BS: Assets = Liabilities + equity", lab, R(BS, "Total assets"),
            [R(BS, "Total liabilities"), R(BS, "Preferred stock dividend obligation"), R(BS, "Total stockholders’ equity")])
        add("BS: Total liabilities and equity = Total assets", lab, R(BS, "Total liabilities and equity"), [R(BS, "Total assets")])
        add("BS: Total current assets", lab, R(BS, "Total current assets"),
            [R(BS, l) for l in ("Cash and cash equivalents", "Trade accounts receivable, net", "Inventory", "Other current assets")])
        add("BS: Total assets", lab, R(BS, "Total assets"),
            [R(BS, l) for l in ("Total current assets", "Property, plant and equipment, net", "Goodwill", "Intangible assets, net", "Other long-term assets")])
        add("BS: Total current liabilities", lab, R(BS, "Total current liabilities"),
            [R(BS, l) for l in ("Accounts payable", "Employee compensation and benefits", "Short-term debt", "Other current liabilities")])
        add("BS: Total liabilities", lab, R(BS, "Total liabilities"),
            [R(BS, l) for l in ("Total current liabilities", "Long-term debt", "Other long-term liabilities")])
        eq = [r for r in result if r["section"] == BS and r["kind"] == "instant"]
        i0 = next(i for i, r in enumerate(eq) if r.get("xbrl_tags", r["tags"])[0] == "us-gaap:PreferredStockValue")
        add("BS: Total stockholders' equity", lab, R(BS, "Total stockholders’ equity"), eq[i0:i0 + 5])
        # Income statement
        add("IS: Products + Subscriptions = Total net revenue", lab, R(IS, "Total net revenue"), [R(IS, "Products"), R(IS, "Subscriptions and services")])
        add("IS: Total cost of revenue", lab, R(IS, "Total cost of revenue"),
            [R(IS, "Cost of products sold"), R(IS, "Cost of subscriptions and services"),
             R(IS, "Amortization of acquisition-related intangible assets", 0), R(IS, "Restructuring charges")])
        add("IS: Gross margin", lab, R(IS, "Gross margin"), [R(IS, "Total net revenue"), R(IS, "Total cost of revenue")], [1, -1])
        add("IS: Total operating expenses", lab, R(IS, "Total operating expenses"),
            [R(IS, "Research and development"), R(IS, "Selling, general and administrative"),
             R(IS, "Amortization of acquisition-related intangible assets", 1), R(IS, "Restructuring and other charges")])
        add("IS: Operating income", lab, R(IS, "Operating income"), [R(IS, "Gross margin"), R(IS, "Total operating expenses")], [1, -1])
        add("IS: Income before income taxes", lab, R(IS, "Income before income taxes"),
            [R(IS, "Operating income"), R(IS, "Interest expense"), R(IS, "Other income, net")])
        if num(R(IS, "Income from continuing operations"), lab) is not None:
            add("IS: Income from continuing operations", lab, R(IS, "Income from continuing operations"),
                [R(IS, "Income before income taxes"), R(IS, "Provision for income taxes")], [1, -1])
            add("IS: Net income", lab, R(IS, "Net income"),
                [R(IS, "Income from continuing operations"), R(IS, "Loss from discontinued operations, net of income taxes")])
        else:
            add("IS: Net income", lab, R(IS, "Net income"),
                [R(IS, "Income before income taxes"), R(IS, "Provision for income taxes")], [1, -1])
        add("IS: Net income attributable to common stock", lab, R(IS, "Net income attributable to common stock"),
            [R(IS, "Net income"), R(IS, "Dividends on preferred stock")])
        # Net income ties IS <-> CF
        add("NI: Income statement = cash flow statement", lab, R(CF, "Net income"), [R(IS, "Net income")])
        # Cash flow
        ops = [r for r in result if r["section"] == CF]
        idx = {id(r): i for i, r in enumerate(ops)}
        cfo, cfi, cff = R(CF, "Net cash provided by operating activities"), R(CF, "Net cash used in investing activities"), R(CF, "Net cash used in financing activities")
        add("CF: Operating activities", lab, cfo, ops[:idx[id(cfo)]])
        add("CF: Investing activities", lab, cfi, ops[idx[id(cfo)] + 1: idx[id(cfi)]])
        add("CF: Financing activities", lab, cff, ops[idx[id(cfi)] + 1: idx[id(cff)]])
        add("CF: Net change in cash", lab, R(CF, "Net change in cash and cash equivalents"), [cfo, cfi, cff])
        add("CF: Ending cash = beginning + net change", lab, R(CF, "Cash and cash equivalents at end of period"),
            [R(CF, "Cash and cash equivalents at beginning of period"), R(CF, "Net change in cash and cash equivalents")])
        add("Cash: CF ending cash = BS cash", lab, R(CF, "Cash and cash equivalents at end of period"), [R(BS, "Cash and cash equivalents")])
        # Segments
        add("Segments: product segments = total revenue (IS)", lab, R(IS, "Total net revenue"),
            [R(SEG, "Semiconductor solutions", 0), R(SEG, "Infrastructure software", 0)])
        add("Segments: geographic regions = total revenue (IS)", lab, R(IS, "Total net revenue"),
            [R(SEG, l) for l in ("Americas", "Asia Pacific", "Europe, the Middle East and Africa")])
        add("Segments: segment total revenue = IS revenue", lab, R(IS, "Total net revenue"), [R(SEG, "Total net revenue", 0)])
        add("Segments: total operating income = IS operating income", lab, R(IS, "Operating income"), [R(SEG, "Total operating income")])
        old = R(SEG, "Unallocated expenses")
        if num(old, lab) is not None:
            add("Segments: operating income build", lab, R(SEG, "Total operating income"),
                [R(SEG, "Semiconductor solutions", 1), R(SEG, "Infrastructure software", 1), old])
        else:
            add("Segments: operating income build", lab, R(SEG, "Total operating income"),
                [R(SEG, "Semiconductor solutions", 1), R(SEG, "Infrastructure software", 1),
                 R(SEG, "Stock-based compensation"), R(SEG, "Amortization of acquisition-related intangible assets"),
                 R(SEG, "Restructuring and other charges"), R(SEG, "Acquisition-related costs")], [1, 1, -1, -1, -1, -1])
    # Annual: four quarters sum to the 10-K figure
    for r in result:
        if r["kind"] != "flow":
            continue
        for fy, (v, e) in r["annual"].items():
            name = f"Annual = 10-K: {r['section'].title()} / {r['label']}"
            if fy in r.get("annual_hardcode", {}):
                checks.append((name + " (hard-coded)", f"FY{fy % 100:02d}", v, r["annual_hardcode"][fy][0]))
            else:  # mirrors Excel's SUM, which treats empty cells as zero
                qs = [num(r, f"{q}Q{fy % 100:02d}") for q in (1, 2, 3, 4)]
                checks.append((name, f"FY{fy % 100:02d}", v, sum(x or 0 for x in qs)))
    return checks


# ---------------------------------------------------------------- review log
def review_log(result, periods):
    log = []
    lab_of = {}
    for lab, p in periods.items():
        if p["q"] == 4:
            lab_of[(12, p["end"])] = f"FY{p['fy'] % 100:02d}"
        elif p["q"] > 1:
            lab_of[(3 * p["q"], p["end"])] = f"{3 * p['q']}M YTD to {lab}"
        lab_of[(3, p["end"])] = lab
        lab_of[(None, p["end"])] = lab
    for r in result:
        if r["kind"] == "header":
            continue
        for (m, end), lst in r.get("facts", {}).items():
            k = (m, end)
            if k not in lab_of:
                continue
            first, last = lst[0], lst[-1]
            if last.get("superseded"):
                continue
            if abs(first["value"] - last["value"]) > 1e-9:
                ratio = first["value"] / last["value"] if last["value"] else None
                typ = "Restatement"
                if r["kind"] in ("eps", "shares") and ratio and (abs(ratio - 10) < 0.6 or abs(ratio - 0.1) < 0.006):
                    typ = "Restatement (10-for-1 stock split, July 2024)"
                log.append((typ, r["section"], r["label"], lab_of[k],
                            f"Original {first['value']:,} ({src(first)}) -> {last['value']:,} ({src(last)})"))
    for r in result:
        for fy, (v, e) in r.get("annual_hardcode", {}).items():
            log.append(("Annual hard-coded", r["section"], r["label"], f"FY{fy % 100:02d}",
                        f"10-K reports {v:,} for the year but not every quarter was presented, so the annual cell is "
                        f"hard-coded from {src(e)} instead of =SUM."))
        if r.get("nil_notes"):
            log.append(("Derived (line absent = nil)", r["section"], r["label"], ", ".join(r["nil_notes"]),
                        "Line not presented in the prior year-to-date cash flow statement; discrete quarter = current YTD."))
        if r.get("nil_used"):
            log.append(("Derived (line absent = nil)", r["section"], r["label"], ", ".join(r["nil_used"]),
                        "Line not presented in this quarter's cash flow statement; treated as nil only to derive Q4. Cell left empty."))
    for r in result:
        if r.get("split_adjusted"):
            log.append(("Split-adjusted", r["section"], r["label"], ", ".join(r["split_adjusted"]),
                        "Pre-split filing values put on the post-split basis; as-filed value in each cell comment."))
    for r in result:
        if r.get("unusual"):
            hit = [lab for lab in sorted(periods, key=lambda k: periods[k]["end"])
                   if num(r, lab) not in (None, 0)]
            if hit:
                log.append(("Possible unusual item", r["section"], r["label"], f"{hit[0]}..{hit[-1]}",
                            f"Non-zero in {len(hit)} quarters. Flag for your review."))
    labs = sorted(periods, key=lambda k: periods[k]["end"])
    for r in result:
        if r["kind"] == "header":
            continue
        have = [lab for lab in labs if r["values"].get(lab) is not None]
        if not have:
            log.append(("Missing", r["section"], r["label"], "all", "No data found in any filing"))
            continue
        i0, i1 = labs.index(have[0]), labs.index(have[-1])
        gaps = [lab for lab in labs[i0:i1 + 1] if r["values"].get(lab) is None]
        if r["kind"] in ("eps", "shares"):
            q4 = [g for g in gaps if g.startswith("4Q")]
            gaps = [g for g in gaps if not g.startswith("4Q")]
            if q4:
                log.append(("Missing (by rule)", r["section"], r["label"], ", ".join(q4),
                            "Q4 per-share/share counts are not reported and cannot be derived by subtraction. Left empty; annual figure hard-coded."))
        if gaps:
            log.append(("Missing", r["section"], r["label"], ", ".join(gaps),
                        "Not reported in the filings for these periods (line not presented, or Q4 not derivable). Left empty."))
    return log


def src(e):
    """Human-readable source of a value: the filing PDF name, or the EDGAR form and filing date."""
    f = e["filing"]
    return f.get("src") or f"{f['form']} filed {f['filingDate']}"


# ---------------------------------------------------------------- edit tracking
def managed_cells(wb):
    """Cells the builder owns: B1 and row-6 month labels on header tabs, and As Reported from row 9 down."""
    for ws in wb.worksheets:
        if ws.title != "Formatting" and ws["B6"].value == "Month":
            yield ws, ws["B1"]
            for col in range(3, 47):
                yield ws, ws.cell(6, col)
    ws = wb[AR]
    for row in ws.iter_rows(min_row=9, max_row=max(ws.max_row, 9), min_col=2, max_col=58):
        for c in row:
            yield ws, c


def jsonable(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


def snapshot(wb):
    return {f"{ws.title}!{c.coordinate}": jsonable(c.value) for ws, c in managed_cells(wb)}


def snapshot_file(mapping):
    return CL / "cache" / mapping["ticker"] / "last_write.json"


# ---------------------------------------------------------------- write
CUR = '_(* #,##0.0_);_(* \\(#,##0.0\\);_(* "-"??_);_(@_)'  # 1 decimal everywhere (per your request)
FMT = {"flow": CUR, "instant": CUR, "cash_begin": CUR, "cash_end": CUR, "eps": CUR, "shares": CUR}
AR = "Financials (As Reported)"


def write(mapping, periods, result):
    import openpyxl
    from openpyxl.comments import Comment
    from openpyxl.styles import Font

    model = RESEARCH / mapping["model"]
    lock = model.parent / ("~$" + model.name)
    if lock.exists():
        raise SystemExit(f"{model.name} looks open in Excel ({lock.name} exists). Close it and rerun.")
    company = mapping["company"]
    bdir = CL / "backups" / company
    bdir.mkdir(parents=True, exist_ok=True)
    backup = bdir / f"{model.stem}_{date.today().isoformat()}.xlsx"
    i = 2
    while backup.exists():
        backup = bdir / f"{model.stem}_{date.today().isoformat()}_{i}.xlsx"
        i += 1
    shutil.copy2(model, backup)

    wb = openpyxl.load_workbook(model)
    # Edits you made by hand since the last write: any builder-owned cell whose value no longer matches what
    # the builder wrote. They are re-applied after writing (never overwritten) and listed in the report.
    prev = json.loads(snapshot_file(mapping).read_text()) if snapshot_file(mapping).exists() else {}
    now = snapshot(wb)
    user_edits = {k: now.get(k) for k, v in prev.items() if now.get(k) != v}
    font = lambda bold=False: Font(name="Aptos Narrow", size=10, bold=bold, color="FF000000")  # noqa: E731
    hist = sorted(periods, key=lambda k: periods[k]["end"])
    # headers: B1 + row-6 fiscal month labels across C:AT on every tab whose B6 is "Month" (not Formatting);
    # annual row 6 stays blank. Same logic as rebase_on_template.py so reruns match the master template.
    if "month_labels" not in mapping:
        raise SystemExit("Add \"month_labels\" (one per fiscal quarter, e.g. [\"Jan\",\"May\",\"Aug\",\"Oct\"]) to the mapping.")
    from rebase_on_template import apply_headers
    for ws in wb.worksheets:
        if ws.title != "Formatting" and ws["B6"].value == "Month":
            ws["B1"].value = mapping["header"]
    apply_headers(wb, mapping)

    ws = wb[AR]
    hdr_styles = {c: ws.cell(9, c)._style for c in range(2, 59)}
    plain = ws.cell(10, 3)._style  # an untouched body cell from the template
    # clear the data area (row 11 down) so nothing from an earlier layout survives; your hand edits
    # are re-applied after writing
    for row in ws.iter_rows(min_row=11, max_row=max(ws.max_row, 11), min_col=2, max_col=58):
        for c in row:
            c.value, c.comment = None, None
            c._style = plain
    for rr in range(11, ws.max_row + 1):
        ws.row_dimensions[rr].height = None

    # assign rows: first section uses the template's row-9 header; later sections get header + blank
    rownum, r, first = {}, 11, True
    sec_hdr = {}
    for sec in mapping["sections"]:
        if not first:
            r += 1
            sec_hdr[sec["name"]] = r
            r += 2
        first = False
        prev_kind = None
        for x in [x for x in result if x["section"] == sec["name"]]:
            if x["kind"] == "header" and prev_kind == "sum_total":
                r += 1  # blank row between a total and the next block
            rownum[id(x)] = r
            r += 1
            prev_kind = x["kind"]
    for name, hr in sec_hdr.items():
        for c, st in hdr_styles.items():
            ws.cell(hr, c)._style = st
        ws.cell(hr, 2).value = name
        ws.row_dimensions[hr].height = ws.row_dimensions[9].height

    end_row = next(rownum[id(x)] for x in result if x["kind"] == "cash_end")
    for x in result:
        rr = rownum[id(x)]
        lc = ws.cell(rr, 2)
        lc.value, lc.font = x["label"], font(bool(x.get("bold")) or x["kind"] == "header")
        if x["kind"] == "header":
            continue
        fmt = FMT["flow" if x["kind"] == "sum_total" else x["kind"]]
        for lab in hist:
            v = x["values"].get(lab)
            if v is None:
                continue
            p = periods[lab]
            col = q_col(p["fy"], p["q"])
            c = ws.cell(rr, col)
            if x["kind"] == "sum_total":
                rows_ = [rownum[id(y)] for y in x["components"]]
                c.value = f"=SUM({col_letter(col)}{min(rows_)}:{col_letter(col)}{max(rows_)})"
            elif v[0] == "PREV_END":
                c.value = f"={col_letter(col - 1)}{end_row}"
            else:
                c.value = v[0]
            c.number_format, c.font = fmt, font(bool(x.get("bold")))
            if v[1] and (v[1].startswith(("Derived: fiscal year", "Split-adjusted")) or "not presented" in v[1]):
                c.comment = Comment(v[1], "Model builder")
        for fy in range(TEMPLATE_FIRST_FY, TEMPLATE_LAST_FY + 1):
            c = ws.cell(rr, a_col(fy))
            q1, q4 = col_letter(q_col(fy, 1)), col_letter(q_col(fy, 4))
            if x["kind"] in ("flow", "sum_total"):
                if fy in x.get("annual_hardcode", {}):
                    v, e = x["annual_hardcode"][fy]
                    c.value = v
                    c.comment = Comment(f"Hard-coded from {src(e)}: "
                                        "not every quarter of this year presents the line.", "Model builder")
                else:
                    c.value = f"=SUM({q1}{rr}:{q4}{rr})"
            elif x["kind"] in ("instant", "cash_end"):
                c.value = f"={q4}{rr}"
            elif x["kind"] == "cash_begin":
                c.value = f"={q1}{rr}"
            elif x["kind"] in ("eps", "shares"):
                if fy in x["annual"]:
                    c.value = x["annual"][fy][0]
                    if fy in x.get("annual_notes", {}):
                        c.comment = Comment(x["annual_notes"][fy], "Model builder")
                else:
                    continue
            c.number_format, c.font = fmt, font(bool(x.get("bold")))
    written = snapshot(wb)
    kept, dropped = [], []
    for k, v in user_edits.items():
        sheet, coord = k.split("!")
        ws_ = wb[sheet]
        label_key = f"{sheet}!B{''.join(ch for ch in coord if ch.isdigit())}"
        if sheet == AR and coord[:1] != "B" and int(''.join(ch for ch in coord if ch.isdigit())) >= 9 \
                and written.get(label_key) != prev.get(label_key):
            dropped.append((k, v, "row layout changed since your edit; value is in the backup"))
            continue
        if written.get(k) == v:
            continue  # the builder now writes the same value: no override needed
        ws_[coord].value = v
        kept.append((k, written.get(k), v))
    wb.save(model)
    snapshot_file(mapping).write_text(json.dumps(written, default=str))
    return model, backup, kept, dropped


# ---------------------------------------------------------------- main
def load_source(ticker, mapping, source):
    """Return (periods, entries, filings, label_problems, sign_log) for the chosen source."""
    if source == "filings":
        from filing_pdf import load_entries_pdf
        entries, filings, notes = load_entries_pdf(mapping)
        periods = build_periods(filings)
        problems = [(n[0], n[1], n[2], n[3]) for n in notes]
        for lab, p in periods.items():  # the folder's period labels must agree with the date logic
            if p["filing"].get("label") != lab:
                problems.append(("Period mismatch", p["filing"]["primaryDocument"], "", f"file says {p['filing'].get('label')}, dates say {lab}"))
        for sec in mapping["sections"]:
            for row in sec["rows"]:
                printed = sorted(row.get("_printed", []))
                if not printed:
                    continue
                if row.get("label") is None:
                    row["label"] = printed[-1][1]
                elif row["label"].lower() != printed[-1][1].replace("’", "'").lower().replace("'", "’") and \
                        row["label"].replace("’", "'").lower() != printed[-1][1].replace("’", "'").lower():
                    problems.append(("Label differs from latest filing", "", sec["name"], f"model: {row['label']} | latest printed: {printed[-1][1]}"))
        return periods, entries, filings, problems, []
    filings = json.loads((CL / "cache" / ticker / "filings.json").read_text())
    periods = build_periods(filings)
    sign_log = []
    entries = load_entries(ticker, mapping, filings, sign_log)
    return periods, entries, filings, None, sign_log


def main():
    ticker = sys.argv[1]
    args = sys.argv[2:]
    mode = "--write" if "--write" in args else "--preview"
    mapping = json.loads((CL / "mappings" / f"{ticker}.json").read_text())
    source = args[args.index("--source") + 1] if "--source" in args else mapping.get("source", "edgar")
    periods, entries, filings, problems, sign_log = load_source(ticker, mapping, source)
    result = compute(mapping, periods, entries)
    if problems is None:
        problems = verify_labels(ticker, result, filings)
    checks = run_checks(result, periods)
    log = review_log(result, periods)
    fails = [c for c in checks if c[3] is None or abs(c[2] - c[3]) > TOL]
    labs = sorted(periods, key=lambda k: periods[k]["end"])
    print(f"SOURCE: {source} ({len(filings)} filings)")
    print("PERIODS:", ", ".join(f"{l}={periods[l]['end']}" for l in labs))
    print(f"\nREADER/LABEL NOTES ({len(problems)}):")
    for p in problems:
        print("  ", p)
    if "--compare-edgar" in args and source != "edgar":
        ref_map = json.loads((CL / "mappings" / f"{ticker}.json").read_text())
        rp, re_, rf, _, _ = load_source(ticker, ref_map, "edgar")
        ref = compute(ref_map, rp, re_)
        diffs, same, only = [], 0, []
        for a, b in zip(result, ref):
            if a["kind"] == "header":
                continue
            for lab in labs:
                va, vb = num(a, lab), num(b, lab)
                if va is None and vb is None:
                    continue
                if va is None or vb is None or abs(va - vb) > 1e-6:
                    diffs.append((a["section"][:2], a["label"][:50], lab, va, vb))
                else:
                    same += 1
            for fy in set(a.get("annual", {})) | set(b.get("annual", {})):
                va, vb = a["annual"].get(fy, (None,))[0], b["annual"].get(fy, (None,))[0]
                if va is None or vb is None or abs(va - vb) > 1e-6:
                    diffs.append((a["section"][:2], a["label"][:50], f"FY{fy % 100:02d}", va, vb))
                else:
                    same += 1
        print(f"\nCOMPARE TO EDGAR: {same} values identical, {len(diffs)} differ  (section, line, period, filings, edgar)")
        for d in diffs:
            print("  ", d)
    if mode == "--preview":
        for sec in mapping["sections"]:
            print(f"\n== {sec['name']}")
            for r in [x for x in result if x["section"] == sec["name"]]:
                if r["kind"] == "header":
                    print(f"   {r['label']}")
                    continue
                have = [l for l in labs if r["values"].get(l) is not None]
                rng = f"{have[0]}..{have[-1]} ({len(have)})" if have else "NO DATA"
                print(f"   {(r['label'] or '')[:58]:58} {rng:20} {labs[-1]}={num(r, labs[-1])}")
    print(f"\nCHECKS: {len(checks) - len(fails)} pass, {len(fails)} fail")
    for c in fails:
        print("   FAIL", c)
    if sign_log:
        fixed = [x for x in sign_log if x[4].startswith("sign corrected")]
        print(f"SIGNS: {len(fixed)} rows corrected to the printed filing, {len(sign_log) - len(fixed)} not located")
    if mode == "--preview":
        print("\nREVIEW LOG:")
        for l in log:
            print("  ", l)
    if mode == "--write":
        model, backup, kept, dropped = write(mapping, periods, result)
        print(f"WROTE {model}\nBACKUP {backup}")
        print(f"YOUR EDITS KEPT ({len(kept)}): (cell, builder value, your value)")
        for k in kept:
            print("  ", k)
        for d in dropped:
            print("   NOT CARRIED", d)
        out = CL / "cache" / ticker / "review_log.json"
        out.write_text(json.dumps({"source": source, "checks": [list(map(str, c)) for c in checks], "log": log,
                                   "reader_notes": problems, "signs": sign_log}, indent=1, default=str))
        print("LOG", out)


if __name__ == "__main__":
    main()
`````

<!-- cra:file path=".claude/scripts/cra_pack.py" kind="script" sha256="1606b164e995064270d0c206416f20abb4b7834ccb5a9b3d4d5e904f658af920" -->
`````python
"""Rebuild CRA.md (Claude Research Agent): one portable file holding the user guide, the install steps,
the toolkit table, the rules (CLAUDE.md, made folder-neutral) and every script, so it can be dropped into
any folder and installed with cra_install.py.

Usage (from the folder whose toolkit is the source, i.e. the Research folder):
  python3 .claude/scripts/cra_pack.py [--note "what changed"] [--version X.Y] [--check]
      --check   only report whether CRA.md is up to date (exit 1 if not); writes nothing

Version: if anything packaged changed since the current CRA.md, the minor version goes up (1.4 -> 1.5) unless
--version is given, and a dated Changelog entry is added listing the changed files plus the --note.
Packs: .claude/scripts/*.py and *.swift (scripts), CLAUDE.md (rules), Directory/*.md (task guides), .claude/settings.json,
.claude/aliases.json and .claude/mappings/*.json (seeds). Never packs backups, cache, logs or machine state.
"""
import argparse
import ast
import hashlib
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CL = ROOT / ".claude"
OUT = ROOT / "CRA.md"
FENCE = "`````"
BLOCK = re.compile(r'<!-- cra:file path="([^"]+)" kind="(\w+)" sha256="(\w+)" -->\n`````[\w-]*\n(.*?)\n`````\n', re.S)
# Make the rules folder-neutral: (pattern, replacement). Each must match the live CLAUDE.md at least once.
GENERIC = [
    (r"`Research/` contains only `Freshman Year/`, ", "`{{ROOT}}/` contains only "),
    (r"`Freshman Year/`, ", ""),
    (r"`Research/`", "`{{ROOT}}/`"),
    (r"Tidy up Research", "Tidy up {{ROOT}}"),
    (r"tidy up Research", "tidy up {{ROOT}}"),
    (r"Model Format Template—GDrive\.xlsx", "{{TEMPLATE}}"),
]
LANG = {".py": "python", ".swift": "swift", ".json": "json", ".md": "markdown"}

USER_GUIDE = """## How to use this (plain English)
CRA is a research assistant setup in a single file. Drop it in a folder, ask Claude to set it up, and that folder
turns into an organized equity-research workspace: one folder per company, a copy of your Excel model for each,
filings folders, and tools that file your downloads, turn SEC web pages into PDFs and fill in your models.

**Set up a new research folder (one time)**
1. Make a new, empty folder (Google Drive is best, so it syncs everywhere).
2. Put `CRA.md` in it.
3. Put your Excel model template in it too. Claude will move it into `Context/`.
4. Open Claude Code in that folder and say: **"Set up CRA from CRA.md."**
5. When Claude asks, tell it the companies you cover: name, ticker, exchange and sector (e.g. "Broadcom, AVGO,
   NASDAQ, 3 – Connectivity Silicon"), or hand it a spreadsheet with those columns.

That's it. Claude creates `Coverage/<Sector>/<Company>/`, a copy of your model for each company, and the four
filings folders (Annual, Quarterly, 8-K, Misc.).

**Things you can say after that**
- "Add coverage for Marvell, MRVL, NASDAQ, under 3 – Connectivity Silicon."
- "Tidy up." Run this after dropping downloaded filings loose in the main folder. Claude works out what each
  one is, renames it and files it in the right company folder.
- Downloaded an SEC filing as a web page (.htm)? Drop it in and say "Tidy up". It becomes a PDF automatically.
  A downloaded .htm is only the main document, so to get the exhibits too (like the earnings press release),
  ask: "Get Broadcom's 8-K from 4 March 2021 from EDGAR."
- "Build the As Reported tab for AVGO." Or: "Update AVGO with the new quarter."
- "Check my CRA setup." Use this on a new computer, or if something seems broken.

**Keeping it up to date**
- The master copy of `CRA.md` lives in your main Research folder, and Claude rebuilds it whenever the tools
  change. To update another folder, copy the newer `CRA.md` into it and say **"Update CRA."** Your rules,
  models and filings are never overwritten. Old versions of tools are backed up first.
- The version number and the Changelog (near the bottom) show what changed.

**Good to know**
- Save filings as PDF or .htm. Don't print them from the SEC's interactive viewer (links with `ix?doc=`),
  because that only captures the cover page.
- It needs a Mac with Python and Google Chrome. If anything's missing, Claude gives you the exact command to run.
- The model builder expects the same column layout as the original template (1Q21 in column C, annual columns
  from AV), so a different template may need the builder adjusted.
- Close a model in Excel before Claude writes to it.
- Claude never deletes your files. Anything it tidies is only moved or renamed.
- You don't need to read anything below this section. It's for Claude.
"""

CLAUDE_GUIDE = """## For Claude: install or update
You are reading CRA, a portable research-agent package. Read only the sections above "Embedded files"; never
read the embedded files themselves (they're large; the installer extracts them).

**Install into this folder** (the user says "set up CRA", or the folder has no `.claude/scripts/`):
1. Run, from the folder that holds CRA.md:
   ```
   python3 - <<'PY'
   import re, pathlib
   t = pathlib.Path("CRA.md").read_text(encoding="utf-8")
   m = re.search(r'path="[.]claude/scripts/cra_install[.]py".*?-->\\n`````\\w*\\n(.*?)\\n`````', t, re.S)
   p = pathlib.Path(".claude/scripts"); p.mkdir(parents=True, exist_ok=True)
   (p / "cra_install.py").write_text(m.group(1) + "\\n", encoding="utf-8")
   PY
   python3 .claude/scripts/cra_install.py
   ```
2. If the user put an Excel template loose in the folder, move it into `Context/` (ask first if there are
   several .xlsx files). Then rerun `python3 .claude/scripts/cra_setup.py --fix`; it fills `{{TEMPLATE}}` in
   CLAUDE.md once there's exactly one template in `Context/`.
3. For anything the setup check reports as MISSING, give the user the exact command it prints (don't install
   packages yourself). Rerun until READY.
4. Ask the user for the coverage list (company, exchange, ticker, sector; whether it reports half-yearly; the
   legal name if it differs from the company name), then run `new_coverage.py` for each (or `--csv`). Show a
   `--dry-run` first.
5. Tell the user, in plain terms, what was created and the things they can say (see the guide above).

**Update** (the user says "update CRA", or `cra_setup.py` says CRA.md is newer than what's installed): run
`python3 .claude/scripts/cra_install.py` (it uses this CRA.md). It updates scripts (backing up the old ones),
never overwrites CLAUDE.md, mappings or settings. If it saved `.claude/cra/CLAUDE.packaged.md`, show the user
the rule differences against their CLAUDE.md and merge only what they approve.

**Every session**: the folder's own CLAUDE.md holds the working rules; follow it. Run
`python3 .claude/scripts/cra_setup.py` at the start of a session on a computer you haven't checked yet.
"""

NEEDS = """## What a computer needs
| Need | Why | How to get it |
|---|---|---|
| macOS | `pdftext` uses Apple's PDFKit; `filing_to_pdf.py` uses the Mac Chrome path | Elsewhere: `pip install pypdf` for PDF reading, and edit `CHROME` in `filing_to_pdf.py` |
| Python 3.10+ with `openpyxl` and `requests` (`pypdf` optional) | Every script | Miniconda; `cra_setup.py` prints the exact pip command (the user runs installs) |
| Google Chrome | `filing_to_pdf.py` prints HTML filings to PDF | google.com/chrome |
| `swiftc` (Xcode Command Line Tools) | Compiles `pdftext` from `pdftext.swift` | `xcode-select --install` |
| `SEC_USER_AGENT` environment variable | Only for EDGAR downloads | The user adds `export SEC_USER_AGENT="<Name> <email>"` to `~/.zshrc`; run EDGAR scripts via `zsh -i -c '...'`. Never write its value into any file. |
"""

KEEPING = """## Keeping CRA up to date
In the source folder (the user's main Research folder), whenever a script is added, changed or removed, or
CLAUDE.md changes, run in the same session:
`python3 .claude/scripts/cra_pack.py --note "<one line on what changed and anything a computer needs to do>"`
It rebuilds CRA.md, bumps the version and adds a Changelog entry. A new dependency also goes into
"What a computer needs" (in `cra_pack.py`) and the checks in `cra_setup.py`. Keep CRA.md portable: no secrets,
emails, or computer-specific paths.
"""


def sha(text):
    return hashlib.sha256((text + "\n").encode("utf-8")).hexdigest()


def generic_rules(texts):
    """Make CLAUDE.md and the Directory guides folder-neutral. A pattern only has to match in one of them."""
    out = list(texts)
    for pat, rep in GENERIC:
        total = 0
        for i, t in enumerate(out):
            out[i], n = re.subn(pat, rep, t)
            total += n
        if total == 0:
            print(f"  NOTE rules: pattern not found (CLAUDE.md wording changed?): {pat}")
    return out


def collect():
    files = []  # (rel, kind, body)
    scripts = sorted(p for p in (CL / "scripts").iterdir() if p.suffix in (".py", ".swift"))
    inst = [p for p in scripts if p.name == "cra_install.py"]
    for p in inst + [p for p in scripts if p.name != "cra_install.py"]:
        files.append((f".claude/scripts/{p.name}", "script", p.read_text(encoding="utf-8").rstrip("\n")))
    rules = ROOT / "CLAUDE.md"
    if not rules.exists():
        sys.exit("CLAUDE.md not found in the source folder.")
    guides = sorted((ROOT / "Directory").glob("*.md")) if (ROOT / "Directory").is_dir() else []
    texts = generic_rules([rules.read_text(encoding="utf-8")] + [g.read_text(encoding="utf-8") for g in guides])
    files.append(("CLAUDE.md", "rules", texts[0].rstrip("\n")))
    for g, t in zip(guides, texts[1:]):
        files.append((f"Directory/{g.name}", "guide", t.rstrip("\n")))
    for p in [CL / "settings.json", CL / "aliases.json"] + sorted((CL / "mappings").glob("*.json")):
        if p.exists():
            files.append((str(p.relative_to(ROOT)), "seed", p.read_text(encoding="utf-8").rstrip("\n")))
    for rel, _, body in files:
        if "\n" + FENCE in "\n" + body:
            sys.exit(f"{rel} contains a line starting with {FENCE}; can't embed it safely.")
    return files


def toolkit_table(files):
    rows = ["## Toolkit", "Scripts live in `.claude/scripts/`; run them from the folder root. Generated from each "
            "script's own description.", "", "| Script | What it does | How to run |", "|---|---|---|"]
    for rel, kind, body in files:
        if kind != "script":
            continue
        name = Path(rel).name
        doc = ""
        if name.endswith(".py"):
            try:
                doc = ast.get_docstring(ast.parse(body)) or ""
            except SyntaxError:
                pass
        else:
            m = re.search(r"//\s*(.+)", body)
            doc = m.group(1) if m else ""
        first = re.split(r"(?<=\.)\s(?=[A-Z])", " ".join(doc.split("\n\n")[0].split()), maxsplit=1)[0] if doc else ""
        uses = [u.strip() for u in re.findall(r"^\s*((?:zsh -i -c ')?python3 [^\n#]+?)\s*(?:#.*)?$", doc, re.M)][:2]
        if not uses and "Usage:" in doc:
            uses = [doc.split("Usage:")[1].strip().splitlines()[0]]
        uses = [re.sub(r"python3 (?!\.claude/)(\w+\.py)", r"python3 .claude/scripts/\1", u) for u in uses]
        how = "<br>".join(f"`{u}`" for u in uses) if uses else "(used by other scripts)"
        rows.append(f"| `{name}` | {first.replace('|', '/')} | {how.replace('|', '/')} |")
    return "\n".join(rows) + "\n"


def previous():
    if not OUT.exists():
        return None, {}, ""
    t = OUT.read_text(encoding="utf-8")
    m = re.search(r"CRA version:\s*\**\s*([\d.]+)", t)
    manifest = {rel: d for rel, _, d, _ in BLOCK.findall(t)}
    cl = re.search(r"^## Changelog\n(.*?)(?=^## Embedded files|\Z)", t, re.S | re.M)
    return (m.group(1) if m else None), manifest, (cl.group(1).strip() if cl else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--note", default="")
    ap.add_argument("--version")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    files = collect()
    prev_ver, prev_man, prev_cl = previous()
    man = {rel: sha(body) for rel, _, body in files}
    added = sorted(set(man) - set(prev_man))
    removed = sorted(set(prev_man) - set(man))
    changed = sorted(r for r in man if r in prev_man and man[r] != prev_man[r])
    if not (added or removed or changed or a.version) and prev_ver:
        print(f"CRA.md is up to date (version {prev_ver}).")
        return
    if a.check:
        print(f"CRA.md is out of date (version {prev_ver}): "
              + "; ".join(x for x in (f"added {', '.join(added)}" if added else "",
                                     f"changed {', '.join(changed)}" if changed else "",
                                     f"removed {', '.join(removed)}" if removed else "") if x))
        sys.exit(1)
    if a.version:
        ver = a.version
    elif prev_ver:
        major, minor = (prev_ver.split(".") + ["0"])[:2]
        ver = f"{major}.{int(minor) + 1}"
    else:
        ver = "1.0"
    bits = [f"Added: {', '.join(Path(x).name for x in added)}." if added else "",
            f"Changed: {', '.join(Path(x).name for x in changed)}." if changed else "",
            f"Removed: {', '.join(Path(x).name for x in removed)}." if removed else ""]
    entry = f"- **{ver} — {date.today().isoformat()}**" + (f" {a.note}" if a.note else "") + \
            "".join(f"\n  - {b}" for b in bits if b)
    changelog = entry + ("\n" + prev_cl if prev_cl else "")

    parts = [f"# CRA — Claude Research Agent\n\n**CRA version: {ver}** (built {date.today().isoformat()}). "
             "One file that sets up a complete equity-research workspace in any folder.\n",
             USER_GUIDE, CLAUDE_GUIDE, toolkit_table(files), NEEDS, KEEPING,
             "## Changelog\n" + changelog + "\n",
             "## Embedded files\nGenerated by `cra_pack.py` and extracted by `cra_install.py`. Don't edit by hand; "
             "`kind`: script = always updated, rules = CLAUDE.md template (written only if missing), guide = Directory/ task guide (written if missing; "
             "if it differs, the packaged copy is saved for review), seed = written only if missing.\n"]
    for rel, kind, body in files:
        parts.append(f'<!-- cra:file path="{rel}" kind="{kind}" sha256="{sha(body)}" -->\n'
                     f"{FENCE}{LANG.get(Path(rel).suffix, '')}\n{body}\n{FENCE}\n")
    OUT.write_text("\n".join(parts), encoding="utf-8")
    st = CL / "cra" / "installed.json"
    st.parent.mkdir(parents=True, exist_ok=True)
    import json
    st.write_text(json.dumps({"cra_version": ver, "source": True, "files": man}, indent=1))
    print(f"Wrote CRA.md version {ver} ({OUT.stat().st_size // 1024} KB, {len(files)} files).")
    for b in bits:
        if b:
            print("  " + b)


if __name__ == "__main__":
    main()
`````

<!-- cra:file path=".claude/scripts/cra_setup.py" kind="script" sha256="22d4e34d6fc91d710ff9504c1f56d02dc90e4590d74e6127cf3ac68632b2f028" -->
`````python
"""CRA setup check: make sure this computer can run Claude Research Agent toolkit.

Usage (from anywhere inside the Research folder or with the full path):
  python3 .claude/scripts/cra_setup.py          # check only: prints OK / MISSING / ACTION for each item
  python3 .claude/scripts/cra_setup.py --fix    # also do the safe fixes (see below)

Checks:
  - CLAUDE.md (the rules) exists; fills {{ROOT}} / {{TEMPLATE}} placeholders left by the installer (--fix)
  - the master template is in Context/; CRA.md vs what's installed (update needed? repack needed?)
  - Python 3.10+ and the packages the scripts import (openpyxl, requests; pypdf optional)
  - Google Chrome (filing_to_pdf.py), pdftext runs on this Mac (compiled from pdftext.swift), swiftc
  - SEC_USER_AGENT is set (only needed for EDGAR pulls; run via: zsh -i -c 'python3 ...cra_setup.py')
  - Research folder layout and the master template
  - Which CRA version this computer was last set up for (.claude/machines/<computer>.json)

--fix only does safe, local things: fills the CLAUDE.md placeholders, recompiles pdftext from
pdftext.swift if it doesn't run here, and records this computer's setup state. It never installs
packages (it prints the exact pip command instead), never edits CRA.md, and never touches filings or models.
"""
import argparse
import importlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[1]
CRA = RESEARCH / "CRA.md"
RULES = RESEARCH / "CLAUDE.md"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
REQUIRED_PKGS = {"openpyxl": "openpyxl", "requests": "requests"}
OPTIONAL_PKGS = {"pypdf": "pypdf"}
LAYOUT = ["Coverage", "Context", "Misc"]

results = []  # (status, item, detail)


def report(status, item, detail=""):
    results.append((status, item, detail))


def cra_version():
    m = re.search(r"CRA version:\s*\**\s*([\d.]+)", CRA.read_text()) if CRA.exists() else None
    return m.group(1) if m else None


def template():
    ctx = RESEARCH / "Context"
    cands = sorted(p for p in ctx.glob("*.xlsx") if not p.name.startswith("~$")) if ctx.is_dir() else []
    if RULES.exists():
        for name in re.findall(r"`Context/([^`]+\.xlsx)`", RULES.read_text()):
            if (ctx / name).exists():
                return ctx / name
    return cands[0] if len(cands) == 1 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args()

    # rules + template + CRA state
    ver = cra_version()
    if not RULES.exists():
        report("MISSING", "CLAUDE.md", "no rules file: run the installer (see CRA.md, 'For Claude: install or update')")
    else:
        rules = RULES.read_text()
        tpl = template()
        fills = {"{{ROOT}}": RESEARCH.name, "{{TEMPLATE}}": tpl.name if tpl else None}
        todo = [k for k in fills if k in rules]
        if todo and a.fix and all(fills[k] for k in todo):
            for k in todo:
                rules = rules.replace(k, fills[k])
            RULES.write_text(rules)
            report("FIXED", "CLAUDE.md", "filled " + ", ".join(todo))
        elif todo:
            report("ACTION", "CLAUDE.md", "placeholders left: " + ", ".join(todo)
                   + ("" if tpl else " (put the master .xlsx template in Context/, then --fix)"))
        else:
            report("OK", "CLAUDE.md", "rules in place")
    tpl = template()
    report("OK" if tpl else "MISSING", "model template", f"Context/{tpl.name}" if tpl else
           "put exactly one master .xlsx template in Context/")
    inst_p = RESEARCH / ".claude" / "cra" / "installed.json"
    inst = json.loads(inst_p.read_text()) if inst_p.exists() else {}
    if not CRA.exists():
        report("INFO", "CRA.md", "not in this folder (only needed to install or update)")
    elif inst.get("source"):
        r = subprocess.run([sys.executable, str(HERE / "cra_pack.py"), "--check"], capture_output=True, text=True)
        report("OK" if r.returncode == 0 else "ACTION", "CRA.md (source)", r.stdout.strip()
               + ("" if r.returncode == 0 else " Run: python3 .claude/scripts/cra_pack.py --note \"...\""))
    elif inst.get("cra_version") != ver:
        report("ACTION", "CRA update", f"CRA.md is version {ver}, installed is {inst.get('cra_version', 'none')}. "
                                       "Run: python3 .claude/scripts/cra_install.py")
    else:
        report("OK", "CRA", f"version {ver} installed")

    # platform + python
    if platform.system() != "Darwin":
        report("ACTION", "macOS", f"this is {platform.system()}. pdftext (PDFKit) and the Chrome path are macOS-only; "
                                  "PDF reading falls back to pypdf, and filing_to_pdf.py needs CHROME edited.")
    else:
        report("OK", "macOS", f"{platform.mac_ver()[0]} {platform.machine()}")
    py_ok = sys.version_info >= (3, 10)
    report("OK" if py_ok else "MISSING", "Python", f"{sys.version.split()[0]} at {sys.executable}"
           + ("" if py_ok else ". Need 3.10+ (install Miniconda: https://docs.conda.io/en/latest/miniconda.html)"))
    missing = []
    for mod, pip in REQUIRED_PKGS.items():
        try:
            v = getattr(importlib.import_module(mod), "__version__", "?")
            report("OK", f"package {mod}", v)
        except ImportError:
            missing.append(pip)
            report("MISSING", f"package {mod}", "")
    if missing:
        report("ACTION", "install packages", f"{sys.executable} -m pip install {' '.join(missing)}")
    for mod, pip in OPTIONAL_PKGS.items():
        try:
            importlib.import_module(mod)
            report("OK", f"package {mod} (optional)", "")
        except ImportError:
            report("INFO", f"package {mod} (optional)", f"not installed; pdftext is used instead "
                                                        f"(on non-Macs: {sys.executable} -m pip install {pip})")

    # tools
    report("OK" if Path(CHROME).exists() else "MISSING", "Google Chrome",
           "" if Path(CHROME).exists() else "needed by filing_to_pdf.py: install from google.com/chrome")
    swiftc = shutil.which("swiftc")
    tool, src = HERE / "pdftext", HERE / "pdftext.swift"
    runs = False
    if tool.exists():
        try:
            r = subprocess.run([str(tool)], capture_output=True, text=True, timeout=20)
            runs = "Usage" in (r.stdout + r.stderr) or r.returncode in (0, 1)
        except (OSError, subprocess.TimeoutExpired):
            runs = False
    if runs:
        report("OK", "pdftext", "runs on this computer")
    elif a.fix and swiftc and src.exists():
        subprocess.run([swiftc, "-O", str(src), "-o", str(tool)], check=False, capture_output=True)
        report("FIXED" if tool.exists() else "MISSING", "pdftext", "recompiled from pdftext.swift")
    else:
        report("MISSING", "pdftext", ("run with --fix to recompile it" if swiftc else
                                      "needs swiftc: run `xcode-select --install`, then --fix"))

    # SEC user agent
    ua = os.environ.get("SEC_USER_AGENT")
    report("OK" if ua else "ACTION", "SEC_USER_AGENT",
           "set" if ua else "not set (only needed for EDGAR). add to ~/.zshrc: "
                            "export SEC_USER_AGENT=\"<Name> <email>\"; then run scripts via zsh -i -c '...'")

    # layout
    for rel in LAYOUT:
        p = RESEARCH / rel
        report("OK" if p.exists() else "MISSING", f"Research/{rel}", "" if p.exists() else
               "Google Drive may still be syncing, or the folder isn't the full Research folder")

    # per-computer state
    machines = RESEARCH / ".claude" / "machines"
    name = re.sub(r"[^\w.-]", "_", socket.gethostname().split(".")[0])
    state_p = machines / f"{name}.json"
    prev = json.loads(state_p.read_text()) if state_p.exists() else {}
    if prev.get("cra_version") and ver and prev["cra_version"] != ver:
        report("INFO", "CRA updated", f"this computer was set up for CRA {prev['cra_version']}; now {ver}. "
                                      "Read the Changelog entries since then.")
    elif not prev:
        report("INFO", "this computer", f"first setup check on '{name}'")
    blocking = [r for r in results if r[0] == "MISSING"]
    if a.fix:
        machines.mkdir(parents=True, exist_ok=True)
        state_p.write_text(json.dumps({"computer": name, "cra_version": ver, "checked": datetime.now().isoformat(timespec="seconds"),
                                       "python": sys.executable, "ready": not blocking}, indent=1))

    width = max(len(i) for _, i, _ in results)
    for s, i, d in results:
        print(f"  {s:<7} {i:<{width}}  {d}")
    print(f"\n{'READY' if not blocking else 'NOT READY'}: {len(blocking)} missing item(s)."
          + ("" if a.fix else " Run with --fix to apply the safe fixes and record this computer's setup."))
    sys.exit(1 if blocking else 0)


if __name__ == "__main__":
    main()
`````

<!-- cra:file path=".claude/scripts/edgar_fetch.py" kind="script" sha256="8c82c016b09656c9601abdf246ef5e54b03ff9588a96c869577b437fda536889" -->
`````python
"""Download 10-Q/10-K filing data from SEC EDGAR into .claude/cache/<TICKER>/.

Usage: python3 edgar_fetch.py <TICKER> <CIK> <earliest report date YYYY-MM-DD>

Reads the User-Agent from the SEC_USER_AGENT environment variable (set by the user).
For each filing it saves: FilingSummary.xml and every R<n>.htm statement page EDGAR renders
from the filing's XBRL, plus the XBRL instance. Stays well under SEC's 10 requests/second.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

UA = os.environ.get("SEC_USER_AGENT")
if not UA:
    sys.exit("SEC_USER_AGENT is not set. Add it to ~/.zshrc and run via: zsh -i -c '...'")
H = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate"}
ROOT = Path(__file__).resolve().parents[1] / "cache"
_last = [0.0]


def get(url):
    wait = 0.25 - (time.time() - _last[0])  # <= 4 requests/second
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    for attempt in range(8):
        r = requests.get(url, headers=H, timeout=60)
        if r.status_code == 200:
            return r
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
    r.raise_for_status()


def main(ticker, cik, earliest):
    cik = str(int(cik))
    out = ROOT / ticker
    out.mkdir(parents=True, exist_ok=True)
    sub = get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json").json()
    (out / "submissions.json").write_text(json.dumps(sub))
    rec = sub["filings"]["recent"]
    filings = []
    for i, form in enumerate(rec["form"]):
        if form in ("10-Q", "10-K", "10-Q/A", "10-K/A") and rec["reportDate"][i] >= earliest:
            filings.append({k: rec[k][i] for k in ("form", "reportDate", "filingDate", "accessionNumber", "primaryDocument")})
    filings.sort(key=lambda f: f["filingDate"])
    (out / "filings.json").write_text(json.dumps(filings, indent=1))
    for f in filings:
        acc = f["accessionNumber"].replace("-", "")
        fdir = out / acc
        fdir.mkdir(exist_ok=True)
        base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}"
        fs = fdir / "FilingSummary.xml"
        if not fs.exists():
            fs.write_bytes(get(f"{base}/FilingSummary.xml").content)
        xml = fs.read_text()
        for name in re.findall(r"<HtmlFileName>(R\d+\.htm)</HtmlFileName>", xml):
            p = fdir / name
            if not p.exists():
                p.write_bytes(get(f"{base}/{name}").content)
        idx = fdir / "index.json"
        if not idx.exists():
            idx.write_bytes(get(f"{base}/index.json").content)
        inst = [i["name"] for i in json.loads(idx.read_text())["directory"]["item"] if i["name"].endswith("_htm.xml")]
        for name in inst + [f["primaryDocument"]]:
            p = fdir / name
            if not p.exists():
                p.write_bytes(get(f"{base}/{name}").content)
        print(f["form"], f["reportDate"], f["filingDate"], f["accessionNumber"], "ok")


if __name__ == "__main__":
    main(*sys.argv[1:4])
`````

<!-- cra:file path=".claude/scripts/edgar_rpages.py" kind="script" sha256="3dbdbdb0bc6495fc2d32a2e0edf1c49a45b400b82469a3d1fc4e6ec102de3343" -->
`````python
"""Parse EDGAR-rendered XBRL statement pages (R<n>.htm) cached by edgar_fetch.py.

parse_r(path) -> {"title", "columns": [{"months", "end", "header"}], "rows": [row]}
  row = {"label", "tag", "member", "values": [float|None per column], "abstract"}
  `member` is the dimension member section the row sits under ("" for the total / no dimension),
  e.g. "Semiconductor Solutions" or "Products | Americas".
Values are as presented on the page (EDGAR applies negated labels, so signs match the filing).
"""
import html
import re
from datetime import datetime
from pathlib import Path

MONTHS = {"3": 3, "6": 6, "9": 9, "12": 12}


def _text(c):
    return html.unescape(re.sub(r"<[^>]+>", " ", c)).replace("\xa0", " ").strip()


def _num(s):
    s = s.replace("$", "").replace(",", "").replace("€", "").strip()
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").strip()
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def _date(s):
    s = re.sub(r"\s+", " ", s).strip()
    m = re.match(r"([A-Z][a-z]{2})\.? (\d{1,2}), (\d{4})", s)
    if not m:
        return None
    return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%b %d %Y").date()


def parse_r(path):
    x = Path(path).read_text(errors="replace")
    x = x.split("<div style=\"display: none;\">")[0]  # drop the definition pop-ups
    table = re.search(r'<table class="report".*?</table>', x, re.S)
    if not table:
        return None
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", table.group(0), re.S)
    header_rows, body = [], []
    for r in rows:
        (header_rows if "<th" in r else body).append(r)
    # Build the column list from the header rows.
    title = _text(re.findall(r"<th[^>]*>(.*?)</th>", header_rows[0], re.S)[0])
    groups = []  # (months, span)
    dates = []
    for i, hr in enumerate(header_rows):
        cells = re.findall(r"<th([^>]*)>(.*?)</th>", hr, re.S)
        if i == 0:
            cells = cells[1:]
        for attrs, c in cells:
            t = _text(c)
            span = int((re.search(r'colspan="(\d+)"', attrs) or [None, 1])[1])
            m = re.match(r"(\d+) Months Ended", t)
            if m:
                groups.append((int(m.group(1)), span))
            elif _date(t):
                dates.append((_date(t), t, span))
            elif i == 0 and t:
                groups.append((None, span))  # e.g. a lone date header is handled below
    columns = []
    units = [months for months, span in groups for _ in range(span)]
    if groups and len(units) == sum(sp for _, _, sp in dates):
        k = 0  # a date header can span extra footnote columns; it takes the period of its first unit
        for d, h, sp in dates:
            columns.append({"months": units[k], "end": d, "header": h})
            k += sp
    else:  # instant-only pages such as the balance sheet
        columns = [{"months": None, "end": d, "header": h} for d, h, _ in dates]
    out_rows, member, member_label = [], "", ""
    for r in body:
        tds = re.findall(r"<td([^>]*)>(.*?)</td>", r, re.S)
        if not tds:
            continue
        lab_html = tds[0][1]
        label = _text(lab_html)
        ref = re.search(r"defref_([^']+)'", lab_html)
        ref = ref.group(1) if ref else ""
        # skip footnote-marker cells (class "th"), which some filings insert before the values
        vals = [_num(re.sub(r"\[\d+\]", "", _text(c))) for a, c in tds[1:] if 'class="th"' not in a and 'class="fn"' not in a]
        if "=" in ref:  # dimension member header, e.g. us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsMember
            member, member_label = ref, label
            continue
        m = re.match(r"([\w-]+?)_(\w+)$", ref)
        tag = f"{m.group(1)}:{m.group(2)}" if m else ""
        if not tag and all(v is None for v in vals):
            continue  # footnote / spacer rows
        abstract = all(v is None for v in vals) and (tag.endswith("Abstract") or tag.endswith("LineItems") or tag.endswith("Table"))
        out_rows.append({"label": label, "tag": tag, "member": member, "member_label": member_label,
                         "values": vals[: len(columns)], "abstract": abstract})
    return {"title": title, "columns": columns, "rows": out_rows}


def filing_reports(fdir):
    """Return [(file, category, shortname)] from a filing's FilingSummary.xml."""
    x = (Path(fdir) / "FilingSummary.xml").read_text()
    out = []
    for r in re.findall(r"<Report[^>]*>(.*?)</Report>", x, re.S):
        h = re.search(r"<HtmlFileName>(.*?)</HtmlFileName>", r)
        n = re.search(r"<ShortName>(.*?)</ShortName>", r)
        c = re.search(r"<MenuCategory>(.*?)</MenuCategory>", r)
        if h and n:
            out.append((h.group(1), c.group(1) if c else "", html.unescape(n.group(1))))
    return out


def find_report(fdir, *patterns, category=None, exclude=("Parenthetical",)):
    for f, cat, name in filing_reports(fdir):
        if category and cat != category:
            continue
        if any(e.lower() in name.lower() for e in exclude):
            continue
        if all(re.search(p, name, re.I) for p in patterns):
            return f, name
    return None, None
`````

<!-- cra:file path=".claude/scripts/filing_pdf.py" kind="script" sha256="fd4104ee850c24ac6ccbb9eed693be82dcaf055698b053538a4e2b213ee510af" -->
`````python
"""Read the primary financial statements straight from filing PDFs in a company's Filings folders.

Filings are expected to be named by tidy_research.py: "<Form> <Company> <Period>.pdf" in
Coverage/<Sector>/<Company>/Filings — <Company>/(Annual|Quarterly|Interim) Filings — <Company>/.

load_entries_pdf(mapping) returns (entries, filings, notes) in the same shape build_as_reported.py's
EDGAR loader produced, so the period logic, checks and workbook writer are shared:
  entry = {order, filing, page, file, tag, member, label, months, end, value}
Each mapping row gets a key "pdf:<n>" used as its tag. Rows are matched by the label exactly as printed
(plus the aliases in the row's "pdf" matchers), using the section header above it as context when a
label repeats (e.g. "Basic" under per-share vs. weighted-average shares).
"""
import re
import subprocess
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[1]
TOOL = HERE / "pdftext"

TITLES = {
    "IS": re.compile(r"CONSOLIDATED STATEMENTS? OF (OPERATIONS|INCOME)\b", re.I),
    "BS": re.compile(r"CONSOLIDATED BALANCE SHEETS?\b", re.I),
    "CF": re.compile(r"CONSOLIDATED STATEMENTS? OF CASH FLOWS\b", re.I),
    "SUPP": re.compile(r"^Supplemental Cash Flow Information$", re.I),
}
GROUPS = [  # longest phrases first
    (re.compile(r"Three Fiscal Quarters Ended|Nine Months Ended", re.I), 9),
    (re.compile(r"Two Fiscal Quarters Ended|Six Months Ended", re.I), 6),
    (re.compile(r"Fiscal Years? Ended|Years? Ended|Twelve Months Ended", re.I), 12),
    (re.compile(r"Fiscal Quarters? Ended|Three Months Ended|Quarters? Ended", re.I), 3),
]
DATE = re.compile(r"([A-Z][a-z]+\.? \d{1,2}, \d{4})")
NUM = r"\d{1,3}(?:,\d{3})*(?:\.\d+)?"
TOK = r"(?:\$\s*)?(?:\(\s*\$?\s*" + NUM + r"\s*\)|" + NUM + r"|—)"
TRAIL = re.compile(r"(?:^|\s)(" + TOK + r")\s*$")


def norm(s):
    s = s.replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-")
    s = re.sub(r"\s*\(\d\)\s*$", "", s)  # footnote marker
    return re.sub(r"\s+", " ", s).strip().rstrip(":").strip().lower()


def to_num(tok):
    t = tok.replace("$", "").replace(",", "").replace(" ", "")
    if t == "—":
        return 0.0
    neg = t.startswith("(")
    v = float(t.strip("()"))
    return -v if neg else v


_DICT = None


def _dictionary():
    """English word list used to repair ligatures (macOS ships one at /usr/share/dict/words)."""
    global _DICT
    if _DICT is None:
        p = Path("/usr/share/dict/words")
        _DICT = {w.strip().lower() for w in p.read_text().splitlines()} if p.exists() else set()
        _DICT |= {"software", "thereafter", "attributable", "officer", "effective", "affiliate"}
    return _DICT


def pdf_lines(path, cache_dir):
    cache_dir.mkdir(parents=True, exist_ok=True)
    c = cache_dir / (path.stem + ".txt")
    if not c.exists() or c.stat().st_mtime < path.stat().st_mtime:
        out = subprocess.run([str(TOOL), str(path), "400"], capture_output=True, text=True, timeout=300).stdout
        c.write_text(out)
    txt = unicodedata.normalize("NFKC", c.read_text())
    # PDFKit turns ligatures (ti, tt, ft, fi, fl, ff, ffi, ffl) into NUL. For each damaged word, use the
    # spelling that appears intact elsewhere in the same document; fall back to "ti".
    words = Counter(w.lower() for w in re.findall(r"[A-Za-z]+", txt))
    dictionary = _dictionary()
    def fix(m):
        w = m.group(0)
        cands = [w.replace("\x00", lig) for lig in ("ti", "tt", "ft", "fi", "fl", "ff", "ffi", "ffl")]
        best = max(cands, key=lambda c: (words.get(c.lower(), 0), c.lower() in dictionary))
        if words.get(best.lower(), 0) or best.lower() in dictionary:
            return best
        return w.replace("\x00", "ti")
    txt = re.sub(r"[A-Za-z]*\x00[A-Za-z\x00]*", fix, txt)
    return [l.strip() for l in txt.splitlines() if l.strip()]


def split_tokens(line):
    toks = []
    rest = line
    while True:
        m = TRAIL.search(rest)
        if not m:
            break
        toks.insert(0, m.group(1))
        rest = rest[: m.start()].rstrip()
    return rest.strip(), toks


def find_block(lines, kind):
    """Return (header_lines, body_lines) of the first real occurrence of a statement."""
    title = TITLES[kind]
    for i, l in enumerate(lines):
        if not title.search(l) or (kind == "IS" and re.search(r"COMPREHENSIVE", l, re.I)):
            continue
        if kind != "SUPP" and not re.sub(r"[^A-Za-z]", "", l).isupper():
            continue  # table-of-contents entries are mixed case; statement page headings are upper case
        for j in range(i + 1, min(i + 20, len(lines))):
            if any(t.search(lines[j]) for k2, t in TITLES.items() if k2 != "SUPP"):
                break
            if lines[j].lower().startswith("(in millions"):
                hdr_end, j0 = j, j
                while j + 1 < len(lines) and re.match(r"^([A-Z][a-z]+ \d{1,2},|20\d\d)$", lines[j + 1]):
                    j += 1  # column dates printed after the "(In millions)" caption
                extra = lines[j0 + 1: j + 1]
                if kind == "SUPP":  # short note table: ends at the first line without numbers
                    end = next((k for k in range(j + 1, min(j + 15, len(lines))) if not split_tokens(lines[k])[1]), j + 1)
                    return lines[i + 1: hdr_end] + extra, lines[j + 1: end]
                end = next((k for k in range(j + 1, min(j + 200, len(lines)))
                            if lines[k].lower().startswith("the accompanying notes")), None)
                if end is None:
                    break
                return lines[i + 1: hdr_end] + extra, lines[j + 1: end]
    return None, None


def parse_columns(hdr, fy_end=None):
    text = " ".join(hdr)
    if fy_end is not None and not re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) \d", text):
        years = re.findall(r"\b(20\d\d)\b", text)
        if years and re.search(r"Fiscal Years?|Years? Ended", text):
            return [{"months": 12, "end": fy_end.get(int(y))} for y in years]
    mds = re.findall(r"\b(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}),", text)
    years = re.findall(r"\b(20\d\d)\b", text)
    if len(mds) != len(years):
        return None
    dates = [datetime.strptime(f"{m} {d} {y}", "%B %d %Y").date() for (m, d), y in zip(mds, years)]
    groups = []
    taken = []
    for rx, months in GROUPS:
        for m in rx.finditer(text):
            if any(a <= m.start() < b for a, b in taken):
                continue
            taken.append((m.start(), m.end()))
            groups.append((m.start(), months))
    groups = [g for _, g in sorted(groups)]
    if not groups:
        return [{"months": None, "end": d} for d in dates]
    if len(dates) % len(groups):
        return None
    per = len(dates) // len(groups)
    return [{"months": groups[i // per], "end": d} for i, d in enumerate(dates)]


def split_label(label, k, vocab):
    """Split a stacked label like "Products Subscriptions and services Total net revenue" into exactly k
    known line items, or return None."""
    words = label.split()
    best = {0: []}
    for i in range(len(words)):
        if i not in best:
            continue
        for j in range(i + 1, len(words) + 1):
            if norm(" ".join(words[i:j])) in vocab and j not in best:
                best[j] = best[i] + [" ".join(words[i:j])]
    parts = best.get(len(words))
    return parts if parts and len(parts) == k else None


def parse_rows(body, n, vocab=frozenset()):
    """Yield (label, context, values). Joins wrapped labels and values pushed to the next line, and splits
    stacked labels whose numbers are printed as separate rows underneath."""
    rows, context, pending_label, cur = [], "", "", None
    for line in body:
        lab, toks = split_tokens(line)
        if cur is None and toks and not lab and len(toks) == n and rows:
            rows[-1].append(list(toks))  # an extra row of numbers under a stacked label
            continue
        if cur is not None and len(cur[2]) < n:
            if toks and not lab:
                cur[2].extend(toks)
                if len(cur[2]) >= n:
                    rows.append(cur)
                    cur = None
                continue
            rows.append(cur)  # incomplete row; reported by the caller
            cur = None
        if not toks:
            if re.match(r"commitments and contingencies", lab, re.I):
                pending_label = ""
                continue
            if lab.endswith(":"):
                context, pending_label = lab, ""
            elif lab.isupper():
                pending_label = ""
            else:
                pending_label = (pending_label + " " + lab).strip()
            continue
        label = (pending_label + " " + lab).strip()
        pending_label = ""
        cur = [label, context, list(toks)]
        if len(toks) >= n:
            rows.append(cur)
            cur = None
    if cur is not None:
        rows.append(cur)
    out = []
    for r in rows:
        l, c, v, extras = r[0], r[1], r[2], r[3:]
        if extras:
            parts = split_label(l, 1 + len(extras), vocab)
            if parts:
                for pl, pv in zip(parts, [v] + extras):
                    out.append((pl, c, [to_num(t) for t in pv]))
                continue
            l = l + " [stacked label could not be split]"
        out.append((l, c, [to_num(t) for t in v]))
    return out


def local_filings(mapping):
    cdir = RESEARCH / mapping["model"]
    fdir = cdir.parent / f"Filings — {mapping['company']}"
    out = []
    for p in sorted(fdir.glob("*/*.pdf")):
        m = re.match(rf"(10-K|10-Q|20-F|40-F)(-A)? {re.escape(mapping['company'])} (\dQ\d\d)$", p.stem)
        if m:
            out.append({"form": m.group(1) + (m.group(2) or ""), "label": m.group(3), "path": p})
    return out


def cover_end(lines):
    text = " ".join(lines[:80])
    m = re.search(r"(?:quarterly period|fiscal year|year) ended\s+([A-Z][a-z]+ \d{1,2}, \d{4})", text, re.I)
    return datetime.strptime(m.group(1), "%B %d, %Y").date() if m else None


def matchers(mapping):
    """[(page, row, [(labelset, context_regex)])] for the three statements."""
    pages = {"INCOME STATEMENT": ["IS"], "BALANCE SHEET": ["BS"], "CASH FLOW STATEMENT": ["CF"], "SEGMENT DATA": ["SEG"]}
    out, n = [], 0
    for sec in mapping["sections"]:
        for row in sec["rows"]:
            if row["kind"] in ("header", "sum_total") or sec["name"] not in pages:
                continue
            key = f"pdf:{n}"
            n += 1
            row["xbrl_tags"] = row.get("xbrl_tags", row.get("tags", []))
            row["tags"], row["member"], row["label_re"] = [key], "", None
            row["pages"] = list(row.get("pdf_pages") or pages[sec["name"]])
            specs = row.get("pdf") or [{"labels": [row["label"]]}]
            out.append((row, key, [({norm(l) for l in s.get("labels", [])}, tuple(norm(x) for x in s.get("prefixes", [])),
                                    re.compile(s["context"], re.I) if s.get("context") else None) for s in specs]))
    return out


def load_entries_pdf(mapping):
    files = local_filings(mapping)
    cache = RESEARCH / ".claude" / "cache" / mapping["ticker"] / "pdftext"
    rows = matchers(mapping)
    entries, notes, filings = [], [], []
    parsed = []
    for f in files:
        lines = pdf_lines(f["path"], cache)
        end = cover_end(lines)
        fil = {"form": f["form"], "reportDate": end.isoformat() if end else "", "filingDate": f["path"].name,
               "accessionNumber": f["path"].name, "primaryDocument": f["path"].name, "label": f["label"],
               "src": f["path"].name}
        if not end:
            notes.append(("Unreadable", f["path"].name, "", "period end date not found on the cover"))
            continue
        filings.append(fil)
        parsed.append((fil, lines))
    parsed.sort(key=lambda x: (x[0]["reportDate"], x[0]["form"] != "10-K"))
    fy_end = {}
    for fil, _ in parsed:
        if fil["form"].startswith("10-K"):
            d = datetime.strptime(fil["reportDate"], "%Y-%m-%d").date()
            fy_end[d.year if d.month > 6 else d.year - 1] = d  # fiscal year named by the calendar year it mostly falls in
    geo_rows = {row.get("geo_col"): (row, key) for row, key, specs in rows if "GEO" in row["pages"]}
    for order, (fil, lines) in enumerate(parsed):
        if geo_rows:
            grids, gnotes = extract_geo(lines, fy_end)
            notes += [("Region table", fil["primaryDocument"], "GEO", str(n)) for n in gnotes]
            for months, end, vals in grids:
                for col, (row, key) in geo_rows.items():
                    entries.append({"order": order, "filing": fil, "page": "GEO", "file": fil["primaryDocument"],
                                    "tag": key, "member": "", "label": row["label"], "months": months,
                                    "end": end, "value": vals[col]})
        blocks = [(p, find_block(lines, p)) for p in ("IS", "BS", "CF", "SUPP")]
        if any("SEG" in row["pages"] for row, key, specs in rows):
            blocks += [("SEG", b) for b in extract_seg(lines)]
        for page, (hdr, body) in blocks:
            if hdr is None:
                if page not in ("SUPP", "SEG"):
                    notes.append(("Statement not found", fil["primaryDocument"], page, ""))
                continue
            cols = parse_columns(hdr, fy_end if page == "SEG" else None)
            if not cols:
                notes.append(("Columns not parsed", fil["primaryDocument"], page, " | ".join(hdr)[:200]))
                continue
            seen = {}
            vocab = frozenset(l for row, key, specs in rows if page in row["pages"] for ls, px, cx in specs for l in ls)
            for label, ctx, vals in parse_rows(body, len(cols), vocab):
                cands = [(row, key) for row, key, specs in rows if page in row["pages"]
                         and any((norm(label) in ls or (px and norm(label).startswith(px))) and (cx is None or cx.search(ctx))
                                 for ls, px, cx in specs)]
                if not cands:
                    if page not in ("SUPP", "SEG"):
                        notes.append(("Unmapped line", fil["primaryDocument"], page, f"{label} [{ctx}] {vals}"))
                    continue
                k = seen.get(norm(label), 0)
                seen[norm(label)] = k + 1
                row, key = cands[min(k, len(cands) - 1)]
                if len(vals) != len(cols):
                    notes.append(("Incomplete line", fil["primaryDocument"], page, f"{label}: {len(vals)} values for {len(cols)} columns"))
                    continue
                row.setdefault("_printed", []).append((fil["reportDate"], label))
                for col, v in zip(cols, vals):
                    if col["end"] is None:
                        continue  # a fiscal year outside the filings on hand
                    entries.append({"order": order, "filing": fil, "page": page, "file": fil["primaryDocument"],
                                    "tag": key, "member": "", "label": label, "months": col["months"],
                                    "end": col["end"], "value": v})
    return entries, filings, notes


# ---------------------------------------------------------------- note tables (segments, regions)
PERIOD_LINE = re.compile(r"^(Fiscal Quarter|Two Fiscal Quarters|Three Fiscal Quarters|Fiscal Year) Ended ([A-Z][a-z]+ \d{1,2}, \d{4})$"
                         r"|^Fiscal Year (20\d\d)$")
PERIOD_MONTHS = {"Fiscal Quarter": 3, "Two Fiscal Quarters": 6, "Three Fiscal Quarters": 9, "Fiscal Year": 12}


def extract_geo(lines, fy_end):
    """Revenue-by-region grids: one per period, columns Americas | Asia Pacific | EMEA | Total.
    Returns [(months, end, [americas, apac, emea, total])]. Grids whose regions don't add to their total
    are skipped and reported."""
    out, notes, seen = [], [], set()
    for i, l in enumerate(lines):
        if not l.startswith("Americas"):
            continue
        per = None
        for j in list(range(i - 1, max(i - 5, 0), -1)) + list(range(i + 1, min(i + 4, len(lines)))):
            m = PERIOD_LINE.match(lines[j])
            if m:
                if m.group(2):
                    per = (PERIOD_MONTHS[m.group(1)], datetime.strptime(m.group(2), "%B %d, %Y").date())
                else:
                    end = fy_end.get(int(m.group(3)))
                    per = (12, end) if end else None
                break
        if not per or per in seen:
            continue
        for k in range(i + 1, min(i + 14, len(lines))):
            lab, toks = split_tokens(lines[k])
            if lab == "Total" and len(toks) == 4:
                v = [to_num(t) for t in toks]
                if abs(sum(v[:3]) - v[3]) > 1.5:
                    notes.append(("Region grid doesn't add up", per, v))
                else:
                    out.append((per[0], per[1], v))
                    seen.add(per)
                break
    return out, notes


def extract_seg(lines):
    """(header, body) blocks of the Segment Information note's tables."""
    starts = [i for i, l in enumerate(lines) if re.match(r"^\d+\.\s*Segment Information$", l)]
    if not starts:
        return []
    i0 = starts[-1]
    blocks = []
    for j in range(i0, min(i0 + 200, len(lines))):
        if j > i0 and re.match(r"^\d+\.\s+[A-Z][A-Za-z ,]+$", lines[j]):
            break  # next note
        if not lines[j].lower().startswith("(in millions"):
            continue
        h = j - 1  # header: the date/period lines just above "(In millions)"
        while h > i0 and (re.search(r"Ended|^Fiscal Years?$|^[A-Z][a-z]+ \d{1,2},$|^(20\d\d\s*)+$|^[A-Z][a-z]+ \d{1,2}, 20\d\d", lines[h])) \
                and len(lines[h]) < 90:
            h -= 1
        body = []
        for k in range(j + 1, min(j + 40, len(lines))):
            lab, toks = split_tokens(lines[k])
            if lines[k].lower().startswith("(in millions") or (not toks and len(lines[k]) > 90):
                break
            body.append(lines[k])
        blocks.append((lines[h + 1: j], body))
        if re.search(r"Net revenue by country|Significant Customer", " ".join(body)):
            break
    return blocks
`````

<!-- cra:file path=".claude/scripts/filing_to_pdf.py" kind="script" sha256="fca31a37f9d78bb1c15b65fabce5fc497234aa620d2d7bf2de3535705ba41942" -->
`````python
"""Convert HTML filings (.htm/.html, incl. inline-XBRL) into PDFs, printed with headless Google Chrome.

Usage:
  # 1) Local files: writes "<same name>.pdf" next to each file (never overwrites).
  python3 filing_to_pdf.py "<path>/8-K Broadcom 04-03-21.htm" [more files or folders ...]
      --out <dir>          write the PDFs here instead of next to the source
      --base <EDGAR url>   folder URL the .htm came from, used to fetch images that aren't on disk

  # 2) Straight from EDGAR: fetches the main document plus every .htm exhibit (press release etc.),
  #    combines them into one PDF (same layout as the existing Filings PDFs) and writes it to Research/,
  #    named "<form> <report date> filed <acceptance time>.pdf". Run tidy_research.py afterwards to
  #    identify, rename and file it. Needs SEC_USER_AGENT, so run via: zsh -i -c 'python3 ...'
  python3 filing_to_pdf.py --edgar --cik 1730168 --form 8-K --report-date 2021-01-04 [--report-date ...]
  python3 filing_to_pdf.py --edgar --cik 1730168 --accession 0001730168-21-000026
      --out <dir>          write somewhere other than Research/

Never deletes or overwrites anything. EDGAR downloads are cached in .claude/cache/edgar_docs/<accession>/
and stay under 4 requests/second.
"""
import argparse
import base64
import json
import mimetypes
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[1]
CACHE = HERE.parent / "cache" / "edgar_docs"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SKIP_DOC = re.compile(r"^(R\d+\.htm|FilingSummary|.*_(cal|def|lab|pre)\.xml|.*\.xsd|.*-index)", re.I)
PRINT_CSS = "<style>@page{size:letter;margin:0.5in}body{zoom:0.85}</style>"
_last = [0.0]


# ---------------------------------------------------------------- EDGAR
def _get(url):
    import requests
    ua = os.environ.get("SEC_USER_AGENT")
    if not ua:
        sys.exit("SEC_USER_AGENT is not set. Run via: zsh -i -c 'python3 .claude/scripts/filing_to_pdf.py ...'")
    for attempt in range(8):
        wait = 0.25 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        r = requests.get(url, headers={"User-Agent": ua, "Accept-Encoding": "gzip, deflate"}, timeout=60)
        if r.status_code == 200:
            return r.content
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
    sys.exit(f"EDGAR kept refusing {url}")


def _cached(acc_dir, name, url):
    p = acc_dir / name
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(_get(url))
    return p


def edgar_filings(cik):
    """Every filing in the company's EDGAR submissions history (recent + older pages)."""
    cik10 = f"{int(cik):010d}"
    sub = json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik10}.json"))
    blocks = [sub["filings"]["recent"]]
    for f in sub["filings"].get("files", []):
        blocks.append(json.loads(_get(f"https://data.sec.gov/submissions/{f['name']}")))
    out = []
    for b in blocks:
        for i in range(len(b["form"])):
            out.append({k: b[k][i] for k in ("form", "reportDate", "filingDate", "acceptanceDateTime",
                                             "accessionNumber", "primaryDocument")})
    return out


def edgar_docs(cik, f):
    """Download the filing's main document and .htm exhibits (in index order). Returns (paths, base url)."""
    acc = f["accessionNumber"].replace("-", "")
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc}/"
    acc_dir = CACHE / acc
    idx = json.loads(_cached(acc_dir, "index.json", base + "index.json").read_text())
    names = [i["name"] for i in idx["directory"]["item"]]
    htm = [n for n in names if n.lower().endswith((".htm", ".html")) and not SKIP_DOC.match(n)]
    order = [f["primaryDocument"]] + [n for n in htm if n != f["primaryDocument"]]
    return [_cached(acc_dir, n, base + n) for n in order], base, acc_dir


# ---------------------------------------------------------------- HTML -> PDF
def _decode(b):
    for enc in ("utf-8", "cp1252"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", errors="replace")


def _inline_images(doc, src_dir, base_url, acc_dir):
    """Embed relative <img> sources as data URIs so Chrome needs no network access."""
    missing = []

    def sub(m):
        src = m.group(2)
        if src.startswith(("data:", "http:", "https:")):
            return m.group(0)
        p = (src_dir / src) if src_dir else None
        if not (p and p.exists()) and base_url:
            try:
                p = _cached(acc_dir or (CACHE / "_images"), Path(src).name, base_url.rstrip("/") + "/" + src)
            except SystemExit:
                p = None
        if not (p and p.exists()):
            missing.append(src)
            return m.group(0)
        mime = mimetypes.guess_type(p.name)[0] or "image/jpeg"
        return f'{m.group(1)}data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}{m.group(3)}'

    doc = re.sub(r'(<img\b[^>]*?\bsrc\s*=\s*["\'])([^"\']+)(["\'])', sub, doc, flags=re.I)
    return doc, missing


def _body(doc):
    doc = re.sub(r"<ix:header>.*?</ix:header>", "", doc, flags=re.S | re.I)  # hidden XBRL data
    m = re.search(r"<body[^>]*>(.*)</body>", doc, re.S | re.I)
    return m.group(1) if m else doc


def _styles(doc):
    return "\n".join(re.findall(r"<style[^>]*>.*?</style>", doc, re.S | re.I))


def combine(paths, base_url=None, acc_dir=None):
    """One printable HTML page: the main document, then each exhibit starting on a new page."""
    styles, parts, missing = [], [], []
    for i, p in enumerate(paths):
        doc, miss = _inline_images(_decode(Path(p).read_bytes()), Path(p).parent, base_url, acc_dir)
        missing += miss
        styles.append(_styles(doc))
        brk = '<div style="page-break-before:always"></div>' if i else ""
        parts.append(brk + _body(doc))
    # No doctype on purpose: EDGAR documents are laid out for quirks mode (standards mode adds line height,
    # so every EDGAR page overflows and leaves near-blank pages). The @page margin + zoom make each EDGAR
    # page fit one Letter page, matching the browser-printed PDFs already in the Filings folders.
    html = ('<html><head><meta charset="utf-8">' + "\n".join(styles) + PRINT_CSS +
            "</head><body>" + "\n".join(parts) + "</body></html>")
    return html, missing


def print_pdf(html, out):
    if not Path(CHROME).exists():
        sys.exit(f"Google Chrome not found at {CHROME}")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "filing.html"
        page.write_text(html, encoding="utf-8")
        partial = Path(tmp) / "out.pdf"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                        f"--user-data-dir={tmp}/profile", "--no-pdf-header-footer", "--virtual-time-budget=10000",
                        f"--print-to-pdf={partial}", page.as_uri()],
                       capture_output=True, timeout=180)
        if not partial.exists() or partial.stat().st_size < 1000:
            sys.exit(f"Chrome did not produce a PDF for {out.name}")
        if out.exists():  # re-check right before writing: never overwrite
            print(f"  SKIPPED {out.name}: already exists")
            return False
        out.write_bytes(partial.read_bytes())
    return True


def pages(p):
    return len(re.findall(rb"/Type\s*/Page[^s]", Path(p).read_bytes()))


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", help="local .htm/.html files or folders")
    ap.add_argument("--out", help="output folder")
    ap.add_argument("--base", help="EDGAR folder URL for fetching images missing on disk (local mode)")
    ap.add_argument("--edgar", action="store_true")
    ap.add_argument("--cik")
    ap.add_argument("--form", default="8-K")
    ap.add_argument("--report-date", action="append", default=[], help="YYYY-MM-DD (repeatable)")
    ap.add_argument("--accession", action="append", default=[], help="repeatable")
    a = ap.parse_args()
    out_dir = Path(a.out) if a.out else None

    if a.edgar:
        if not a.cik or not (a.report_date or a.accession):
            sys.exit("--edgar needs --cik and at least one --report-date or --accession")
        allf = edgar_filings(a.cik)
        want = [f for f in allf if f["accessionNumber"] in a.accession or
                (f["reportDate"] in a.report_date and f["form"] in (a.form, a.form + "/A"))]
        for d in a.report_date:
            if not any(f["reportDate"] == d for f in want):
                print(f"  NOT FOUND on EDGAR: {a.form} with report date {d}")
        dest = out_dir or RESEARCH
        for f in sorted(want, key=lambda f: f["acceptanceDateTime"]):
            paths, base, acc_dir = edgar_docs(a.cik, f)
            html, missing = combine(paths, base, acc_dir)
            filed = f["acceptanceDateTime"][:19].replace(":", "-")
            out = dest / f"{f['form'].replace('/A', '-A')} {f['reportDate']} filed {filed}.pdf"
            if out.exists():
                print(f"  SKIPPED {out.name}: already exists")
                continue
            if print_pdf(html, out):
                docs = ", ".join(p.name for p in paths)
                print(f"  wrote {out.name}  ({pages(out)} pages; {f['accessionNumber']}: {docs})"
                      + (f"  [images not found: {', '.join(missing)}]" if missing else ""))
        return

    if not a.files:
        ap.print_help()
        return
    srcs = []
    for s in map(Path, a.files):
        srcs += sorted(x for x in s.iterdir() if x.suffix.lower() in (".htm", ".html")) if s.is_dir() else [s]
    for s in srcs:
        out = (out_dir or s.parent) / (s.stem + ".pdf")
        if out.exists():
            print(f"  SKIPPED {s.name}: {out.name} already exists")
            continue
        html, missing = combine([s], a.base)
        if print_pdf(html, out):
            print(f"  wrote {out}  ({pages(out)} pages)" + (f"  [images not found: {', '.join(missing)}]" if missing else ""))


if __name__ == "__main__":
    main()
`````

<!-- cra:file path=".claude/scripts/link_revenue_tab.py" kind="script" sha256="cf8cd29dc35ad3a271ae9a457c8a7918c090a2de686fe713c5b0e941ad5a3b7b" -->
`````python
"""Fill the Revenue tab's segment blocks with links to the As Reported tab.

Usage: python3 link_revenue_tab.py <TICKER>

Each block on the Revenue tab is: a header row, placeholder rows (e.g. "Product Segment"), and a total row
("Total Revenue (...)"). The mapping's "revenue_tab" lists, per block, the header text on the Revenue tab
and the As Reported header whose rows feed it:
  "revenue_tab": [{"revenue_header": "Revenue by Product Segment:", "placeholder": "Product Segment",
                   "as_reported_header": "Net revenue by segment:"}, ...]
- Unused placeholder rows are deleted (extra ones inserted if needed) so the total sits right under the rows.
  Whole rows move, so column A markers stay with their rows.
- Segment rows: label as filed; historical quarter cells = green links to As Reported; annual = SUM of quarters.
- Total row: =SUM of the rows above in every quarter column; annual = SUM of quarters.
- Backs up the model first. Nothing else on the tab is changed.
"""
import json
import shutil
import sys
from copy import copy
from datetime import date
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_as_reported import AR, CL, CUR, RESEARCH, a_col, col_letter, q_col, TEMPLATE_FIRST_FY, TEMPLATE_LAST_FY  # noqa: E402

REV = "Revenue"
GREEN = "FF008000"


def find_rows(ws, text, start=1, col=2, prefix=False):
    out = []
    for r in range(start, ws.max_row + 1):
        v = ws.cell(r, col).value
        if isinstance(v, str) and (v.startswith(text) if prefix else v == text):
            out.append(r)
    return out


def main():
    ticker = sys.argv[1]
    mapping = json.loads((CL / "mappings" / f"{ticker}.json").read_text())
    model = RESEARCH / mapping["model"]
    if (model.parent / ("~$" + model.name)).exists():
        raise SystemExit(f"{model.name} looks open in Excel. Close it and rerun.")
    wb = openpyxl.load_workbook(model)
    ws, ar = wb[REV], wb[AR]

    # historical quarter columns = the As Reported columns that hold data
    hist_cols = sorted({c.column for row in ar.iter_rows(min_row=11, min_col=3, max_col=46) for c in row
                        if c.value is not None})
    last_hist = max(hist_cols)

    plans = []
    for blk in mapping["revenue_tab"]:
        h = find_rows(ws, blk["revenue_header"])[0]
        ph = [r for r in find_rows(ws, blk["placeholder"], h + 1) if r < h + 30]
        rows_ph = list(range(h + 1, max(ph) + 1)) if ph else []
        total = next(r for r in range(h + 1, h + 40) if str(ws.cell(r, 2).value or "").startswith("Total"))
        a_h = find_rows(ar, blk["as_reported_header"])[0]
        src = []
        for r in range(a_h + 1, ar.max_row + 1):
            v = ar.cell(r, 2).value
            if not v or str(v).startswith("Total") or str(v).endswith(":"):
                break
            src.append((r, v))
        plans.append({"header": h, "slots": total - h - 1, "total": total, "src": src})

    # structural changes bottom-up so earlier row numbers stay valid
    for p in sorted(plans, key=lambda p: -p["header"]):
        need, have = len(p["src"]), p["slots"]
        if have > need:
            ws.delete_rows(p["header"] + 1 + need, have - need)
        elif have < need:
            ws.insert_rows(p["header"] + 1 + have, need - have)
        shift = need - have
        for q in plans:  # blocks below this one move
            if q["header"] > p["header"]:
                q["header"] += shift
                q["total"] += shift
        p["total"] += shift

    for p in plans:
        first, last = p["header"] + 1, p["header"] + len(p["src"])
        style_src = ws.cell(p["total"], 2)
        for i, (ar_row, label) in enumerate(p["src"]):
            r = first + i
            lab = ws.cell(r, 2)
            lab.value = label
            lab.font = Font(name="Aptos Narrow", size=10, bold=False)
            for col in range(3, 47):
                c = ws.cell(r, col)
                c.value = f"='{AR}'!{col_letter(col)}{ar_row}" if col in hist_cols else None
                c.number_format = CUR
                c.font = Font(name="Aptos Narrow", size=10, color=GREEN)
            for fy in range(TEMPLATE_FIRST_FY, TEMPLATE_LAST_FY + 1):
                c = ws.cell(r, a_col(fy))
                c.value = f"=SUM({col_letter(q_col(fy, 1))}{r}:{col_letter(q_col(fy, 4))}{r})"
                c.number_format, c.font = CUR, Font(name="Aptos Narrow", size=10)
        t = p["total"]
        for col in range(3, 47):
            c = ws.cell(t, col)
            c.value = f"=SUM({col_letter(col)}{first}:{col_letter(col)}{last})"
            c.number_format = CUR
            c.font = Font(name="Aptos Narrow", size=10, bold=bool(style_src.font.b))
        for fy in range(TEMPLATE_FIRST_FY, TEMPLATE_LAST_FY + 1):
            c = ws.cell(t, a_col(fy))
            c.value = f"=SUM({col_letter(q_col(fy, 1))}{t}:{col_letter(q_col(fy, 4))}{t})"
            c.number_format, c.font = CUR, Font(name="Aptos Narrow", size=10, bold=bool(style_src.font.b))
        p["rows"] = (first, last)

    bdir = CL / "backups" / mapping["company"]
    stem = f"{model.stem}_{date.today().isoformat()}"
    backup, i = bdir / f"{stem}.xlsx", 2
    while backup.exists():
        backup, i = bdir / f"{stem}_{i}.xlsx", i + 1
    shutil.copy2(model, backup)
    wb.save(model)
    print("SAVED", model, "\nBACKUP", backup)
    for p in plans:
        print(f"  block at row {p['header']}: rows {p['rows'][0]}-{p['rows'][1]} linked, total row {p['total']}")


if __name__ == "__main__":
    main()
`````

<!-- cra:file path=".claude/scripts/new_coverage.py" kind="script" sha256="0c7beb5a24eb20c892e58b4fe453349d11a33d3973eb1d6a9c9ae7cc20d4b872" -->
`````python
"""Add coverage companies: company folder, a copy of the master model template, and the Filings folders.

Usage:
  python3 new_coverage.py --sector "3 – Connectivity Silicon" --company Broadcom --exchange NASDAQ --ticker AVGO [--alias "Broadcom Inc"]
  python3 new_coverage.py --sector "1 – Substrates & Epi" --company IQE --exchange AIM --ticker IQE --interim
  python3 new_coverage.py --csv coverage.csv      # columns: sector,company,exchange,ticker[,interim][,alias]
      --dry-run   print what would be created, create nothing

For each company it creates (skipping anything that already exists, never overwriting):
  Coverage/<Sector>/<Company> [<Exchange>꞉ <Ticker>]/
      <Ticker> Model.xlsx                       byte-for-byte copy of the master template in Context/
      Filings — <Company>/
          Annual Filings — <Company>/
          Quarterly Filings — <Company>/        (Interim Filings — <Company>/ with --interim, for half-year reporters)
          8K Filings — <Company>/
          Misc. Filings — <Company>/
The "꞉" is U+A789 (a real ":" can't go in a file name). --alias adds the company's legal name(s) to
.claude/aliases.json so tidy_research.py recognises its filings even when the legal name differs from <Company>.
"""
import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COLON = "꞉"


def find_template(root=ROOT):
    """The master template: the .xlsx in Context/ named in CLAUDE.md, else the only .xlsx in Context/."""
    ctx = Path(root) / "Context"
    cands = sorted(p for p in ctx.glob("*.xlsx") if not p.name.startswith("~$")) if ctx.is_dir() else []
    rules = Path(root) / "CLAUDE.md"
    if rules.exists():
        for name in re.findall(r"`Context/([^`]+\.xlsx)`", rules.read_text()):
            if (ctx / name).exists():
                return ctx / name
    if len(cands) == 1:
        return cands[0]
    if not cands:
        sys.exit("No model template found: put the master .xlsx template in Context/.")
    sys.exit("Several .xlsx files in Context/ and CLAUDE.md doesn't name one: " + ", ".join(c.name for c in cands))


def clean(s):
    s = s.strip().replace(":", COLON).replace("/", "-")
    if not s:
        sys.exit("empty field")
    return s


def add(root, sector, company, exchange, ticker, interim=False, aliases=(), dry=False):
    sector, company, exchange, ticker = map(clean, (sector, company, exchange, ticker))
    cdir = root / "Coverage" / sector / f"{company} [{exchange}{COLON} {ticker}]"
    fdir = cdir / f"Filings — {company}"
    subs = ["Annual", "Interim" if interim else "Quarterly", "8K", "Misc."]
    todo = [cdir, fdir] + [fdir / f"{s} Filings — {company}" for s in subs]
    model = cdir / f"{ticker} Model.xlsx"
    existing = [d for d in (root / "Coverage").glob(f"*/*[[]*{COLON} {ticker}[]]") if d != cdir] if (root / "Coverage").is_dir() else []
    if existing:
        print(f"  NOTE {ticker} already has a folder elsewhere: {existing[0].relative_to(root)} (not creating a second one)")
        return
    for d in todo:
        if d.exists():
            print(f"  exists  {d.relative_to(root)}/")
        else:
            print(f"  create  {d.relative_to(root)}/")
            if not dry:
                d.mkdir(parents=True)
    if model.exists():
        print(f"  exists  {model.relative_to(root)}")
    else:
        tpl = find_template(root)
        print(f"  copy    {tpl.relative_to(root)} -> {model.relative_to(root)}")
        if not dry:
            shutil.copy2(tpl, model)
    if aliases:
        af = root / ".claude" / "aliases.json"
        data = json.loads(af.read_text()) if af.exists() else {}
        new = [a for a in aliases if a and a not in data.get(company, [])]
        if new:
            print(f"  alias   {company}: {', '.join(new)}")
            if not dry:
                data.setdefault(company, []).extend(new)
                af.parent.mkdir(parents=True, exist_ok=True)
                af.write_text(json.dumps(data, indent=1, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sector")
    ap.add_argument("--company")
    ap.add_argument("--exchange")
    ap.add_argument("--ticker")
    ap.add_argument("--interim", action="store_true", help="half-year reporter: Interim instead of Quarterly folder")
    ap.add_argument("--alias", action="append", default=[], help="legal name as printed on filings (repeatable)")
    ap.add_argument("--csv")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    rows = []
    if a.csv:
        with open(a.csv, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                r = {k.strip().lower(): (v or "").strip() for k, v in r.items()}
                rows.append((r["sector"], r["company"], r["exchange"], r["ticker"],
                             r.get("interim", "").lower() in ("1", "y", "yes", "true", "x"),
                             [x.strip() for x in r.get("alias", "").split(";") if x.strip()]))
    elif all((a.sector, a.company, a.exchange, a.ticker)):
        rows.append((a.sector, a.company, a.exchange, a.ticker, a.interim, a.alias))
    else:
        ap.print_help()
        return
    for row in rows:
        print(f"{row[1]} [{row[2]}: {row[3]}]")
        add(ROOT, *row, dry=a.dry_run)
    if a.dry_run:
        print("\nDry run: nothing created.")


if __name__ == "__main__":
    main()
`````

<!-- cra:file path=".claude/scripts/pdftext.swift" kind="script" sha256="aa2d32799e9b2afea1ae10de7af6b6a2653c33fd6587c0b62f72959a4d06914d" -->
`````swift
// Print the text of a PDF (first N pages) using macOS PDFKit. Usage: pdftext <file.pdf> [maxPages]
import Foundation
import PDFKit
let args = CommandLine.arguments
guard args.count > 1, let doc = PDFDocument(url: URL(fileURLWithPath: args[1])) else { exit(1) }
let maxPages = args.count > 2 ? Int(args[2]) ?? 40 : 40
var out = ""
for i in 0..<min(doc.pageCount, maxPages) { out += (doc.page(at: i)?.string ?? "") + "\n" }
print(out)
`````

<!-- cra:file path=".claude/scripts/rebase_on_template.py" kind="script" sha256="0d97e9e2889a3dc343f36301626e7c5968aaa0219075b0d2cee8c1d73f72a88d" -->
`````python
"""Rebuild a coverage model on the current master template, keeping its content.

Usage: python3 rebase_on_template.py <TICKER> [--dry-run]

- Starts from a fresh copy of the master template in Context/ (the master is only read).
- Financials (As Reported): template header block (rows 1-8), the model's rows 9+ carried over
  (values, styles, comments, row heights).
- Tabs listed in the mapping's "keep_tabs" are carried over whole from the model (user-built content).
- Every other tab is the template's version.
- Headers: B1 = company header on tabs with the template's "Company Name (Exchange: Ticker)" placeholder,
  row 6 = the mapping's "month_labels" (one per fiscal quarter, repeated across C:AT) on every tab whose
  B6 is "Month", except Formatting. Annual columns stay blank.
- Backs up the model to .claude/backups/<Company>/ before saving in place.
"""
import json
import shutil
import sys
from copy import copy
from datetime import date
from pathlib import Path

import openpyxl

RESEARCH = Path(__file__).resolve().parents[2]
CL = RESEARCH / ".claude"
from new_coverage import find_template  # noqa: E402  (the one master .xlsx in Context/)
TEMPLATE = find_template(RESEARCH)
AR = "Financials (As Reported)"
PLACEHOLDER = "Company Name (Exchange: Ticker)"


def copy_cell(src, dst):
    dst.value = src.value
    if src.has_style:
        dst.font, dst.border, dst.fill = copy(src.font), copy(src.border), copy(src.fill)
        dst.number_format, dst.alignment, dst.protection = src.number_format, copy(src.alignment), copy(src.protection)
    dst.comment = copy(src.comment) if src.comment else None


def clear_sheet(ws):
    for rng in list(ws.merged_cells.ranges):
        ws.unmerge_cells(str(rng))
    for row in ws.iter_rows():
        for c in row:
            c.value, c.comment = None, None
            c.style = "Normal"


def copy_rows(src, dst, first_row):
    for row in src.iter_rows(min_row=first_row):
        for c in row:
            copy_cell(c, dst.cell(c.row, c.column))
    for r, dim in src.row_dimensions.items():
        if r >= first_row and dim.height:
            dst.row_dimensions[r].height = dim.height
    for rng in src.merged_cells.ranges:
        if rng.min_row >= first_row:
            dst.merge_cells(str(rng))


def apply_headers(wb, mapping):
    labels = mapping["month_labels"]
    for ws in wb.worksheets:
        if ws["B1"].value == PLACEHOLDER:
            ws["B1"].value = mapping["header"]
        if ws.title == "Formatting" or ws["B6"].value != "Month":
            continue
        for i in range(44):  # quarter columns C:AT
            c = ws.cell(6, 3 + i)
            c.value = labels[i % 4]
            c.number_format = "mmm-yy"
            f = copy(c.font)
            f.name, f.size = "Aptos Narrow", 10
            c.font = f
            al = copy(c.alignment)
            al.horizontal = "right"
            c.alignment = al
        for col in range(48, 59):  # annual columns AV:BF stay blank
            ws.cell(6, col).value = None


def main():
    ticker = sys.argv[1]
    dry = "--dry-run" in sys.argv
    mapping = json.loads((CL / "mappings" / f"{ticker}.json").read_text())
    model = RESEARCH / mapping["model"]
    lock = model.parent / ("~$" + model.name)
    if lock.exists():
        raise SystemExit(f"{model.name} looks open in Excel ({lock.name} exists). Close it and rerun.")
    old = openpyxl.load_workbook(model)
    new = openpyxl.load_workbook(TEMPLATE)  # in memory only; saved to the model path, never to the template
    global TEMPLATE_ROW9, TEMPLATE_ROW9_HEIGHT
    ref = openpyxl.load_workbook(TEMPLATE)[AR]
    TEMPLATE_ROW9 = {c: ref.cell(9, c) for c in range(2, 59)}
    TEMPLATE_ROW9_HEIGHT = ref.row_dimensions[9].height

    copy_rows(old[AR], new[AR], 9)
    # section headers (row 9 and every later section name) take the template's row-9 style
    tpl_row9 = {c: new_tpl_style for c, new_tpl_style in TEMPLATE_ROW9.items()}
    names = {sec["name"] for sec in mapping["sections"]} | {"INCOME STATEMENT"}
    for r in range(9, new[AR].max_row + 1):
        if new[AR].cell(r, 2).value in names:
            for c, src in tpl_row9.items():
                v = new[AR].cell(r, c).value
                copy_cell(src, new[AR].cell(r, c))
                new[AR].cell(r, c).value = v
            new[AR].row_dimensions[r].height = TEMPLATE_ROW9_HEIGHT
    for name in mapping.get("keep_tabs", []):
        if name in old.sheetnames and name in new.sheetnames:
            clear_sheet(new[name])
            copy_rows(old[name], new[name], 1)
            new[name].freeze_panes = new[name].freeze_panes  # template's freeze pane is kept
    apply_headers(new, mapping)

    if dry:
        print("dry run: nothing saved")
        return new
    bdir = CL / "backups" / mapping["company"]
    bdir.mkdir(parents=True, exist_ok=True)
    stem = f"{model.stem}_{date.today().isoformat()}"
    backup, i = bdir / f"{stem}.xlsx", 2
    while backup.exists():
        backup, i = bdir / f"{stem}_{i}.xlsx", i + 1
    shutil.copy2(model, backup)
    new.save(model)
    print("SAVED", model, "\nBACKUP", backup)


if __name__ == "__main__":
    main()
`````

<!-- cra:file path=".claude/scripts/tidy_research.py" kind="script" sha256="33a93a8975f7cb25960aef5c3af23667274695c66b561f80dc7b2a06adad3b41" -->
`````python
"""Tidy up Research: file loose company filings into Coverage, move everything else loose into Misc.

Usage:
  python3 tidy_research.py            # dry run: print the plan, move nothing
  python3 tidy_research.py --apply    # carry out the plan (only if there are no conflicts or questions... see below)
  options: --root <dir> (default: Research), --coverage <dir> (default: <root>/Coverage)

Rules (see Directory/Tidy Up Research.md):
- Never touches Freshman Year, Coverage, Context, Misc, Directory, CRA.md, CLAUDE.md, .claude, hidden files (".*"), or Office
  lock files ("~$*").
- Filings are identified from their contents: inline-XBRL cover tags (dei:*) when present, otherwise the
  cover-page text (form, registrant, period). The file name is never enough on its own.
- HTML filings (.htm/.html) are converted to PDF with filing_to_pdf.py and the PDF is filed; the original
  .htm is moved to Misc/Converted HTML/.
- Filings are renamed "<Form> <Company> <Period>" (e.g. "10-Q Marvell 1Q26.pdf", "10-K Broadcom 4Q26.pdf",
  "8-K Broadcom 05-03-26.htm") and moved to Coverage/<Sector>/<Company>/Filings — <Company>/<subfolder>.
- Anything that looks like a filing but can't be identified with confidence stays in Research and is
  listed under ASK.
- Never deletes or overwrites. If any destination name is taken (or two items would land on the same
  name), nothing is moved: the conflicts are listed under ASK.
- --apply moves the planned items only when the plan has no conflicts. Items listed under ASK for being
  unidentified stay where they are either way.
"""
import argparse
import hashlib
import html
import subprocess
import re
import shutil
import sys
import zipfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

RESEARCH = Path(__file__).resolve().parents[2]
PROTECTED = {"Freshman Year", "Coverage", "Context", "Misc", "Directory", "CRA.md", "CLAUDE.md", ".claude"}

# Legal / common names that identify each coverage company (folder name is always included).
ALIASES = {
    "AMD": ["Advanced Micro Devices"], "Arm": ["Arm Holdings", "ARM Holdings"], "Broadcom": ["Broadcom Inc"],
    "Cisco": ["Cisco Systems"], "Intel": ["Intel Corporation"], "Marvell": ["Marvell Technology"],
    "NVIDIA": ["NVIDIA Corporation"], "Qualcomm": ["QUALCOMM Incorporated", "Qualcomm Incorporated"],
    "GlobalFoundries": ["GLOBALFOUNDRIES"], "TSMC": ["Taiwan Semiconductor Manufacturing"],
    "Tower Semiconductor": ["Tower Semiconductor Ltd"], "AXT": ["AXT, Inc", "AXT Inc"], "GlobalWafers": ["GlobalWafers Co"],
    "IQE": ["IQE plc", "IQE PLC"], "JX Advanced Metals": ["JX Advanced Metals Corporation"],
    "LandMark Optoelectronics": ["LandMark Optoelectronics Corporation"], "Sumitomo Electric": ["Sumitomo Electric Industries"],
    "Micron": ["Micron Technology"], "Penguin Solutions": ["Penguin Solutions, Inc", "SMART Global Holdings"],
    "Rambus": ["Rambus Inc"], "SK hynix": ["SK hynix Inc", "SK Hynix"], "Samsung": ["Samsung Electronics"],
    "Sandisk": ["Sandisk Corporation", "SanDisk Corporation"], "Western Digital": ["Western Digital Corporation"],
    "ASML": ["ASML Holding"], "Applied Materials": ["Applied Materials, Inc"], "Canon": ["Canon Inc"],
    "KLA": ["KLA Corporation"], "Lam Research": ["Lam Research Corporation"], "Nikon": ["Nikon Corporation"],
    "Tokyo Electron": ["Tokyo Electron Limited"], "Analog Devices": ["Analog Devices, Inc"],
    "Applied Optoelectronics": ["Applied Optoelectronics, Inc"], "Astera Labs": ["Astera Labs, Inc"],
    "Coherent": ["Coherent Corp", "II-VI Incorporated"], "Credo": ["Credo Technology"], "MACOM": ["MACOM Technology Solutions"],
    "MaxLinear": ["MaxLinear, Inc"], "Microchip": ["Microchip Technology"], "Nokia": ["Nokia Corporation", "Nokia Oyj"],
    "Semtech": ["Semtech Corporation"], "Texas Instruments": ["Texas Instruments Incorporated"],
}
# Extra legal names per company, added by new_coverage.py --alias (lets tidy-up recognise any coverage company).
_alias_file = RESEARCH / ".claude" / "aliases.json"
if _alias_file.exists():
    import json
    for _c, _names in json.loads(_alias_file.read_text()).items():
        ALIASES.setdefault(_c, [])
        ALIASES[_c] += [n for n in _names if n not in ALIASES[_c]]
CONVERTED = "Converted HTML"  # where the original .htm goes after tidy-up files its PDF
SEC_FORMS = ["10-K", "10-Q", "20-F", "40-F", "6-K", "8-K", "DEF 14A", "S-1", "F-1"]
SUBFOLDER = {"10-K": "Annual", "20-F": "Annual", "40-F": "Annual", "Annual Report": "Annual",
             "10-Q": "Quarterly", "Quarterly Report": "Quarterly", "8-K": "8K",
             "Interim Report": "Interim", "Half-year Report": "Interim"}
DATE_RE = r"([A-Z][a-z]+\.? \d{1,2}, \d{4}|\d{1,2} [A-Z][a-z]+ \d{4})"
FILING_HINTS = re.compile(
    r"SECURITIES AND EXCHANGE COMMISSION|ANNUAL REPORT PURSUANT|QUARTERLY REPORT PURSUANT|FORM\s+(10-K|10-Q|20-F|40-F|6-K|8-K)"
    r"|\b(annual|interim|half[- ]year(ly)?|quarterly) (financial )?report\b|consolidated financial statements", re.I)
NAME_HINTS = re.compile(r"10-?K|10-?Q|20-?F|40-?F|6-?K|8-?K|annual[ _-]?report|interim|half[ _-]?year|quarterly|earnings|filing", re.I)


# ---------------------------------------------------------------- reading
def read_text(p):
    """Return (text, raw_html_or_None, note). text is None when the file can't be read."""
    ext = p.suffix.lower()
    try:
        if ext in (".htm", ".html", ".xhtml", ".xml"):
            raw = p.read_text(errors="ignore")
            # drop inline-XBRL hidden data (contexts, units) so the text starts at the cover page
            vis = re.sub(r"<ix:header>.*?</ix:header>", " ", raw, flags=re.S | re.I)
            vis = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", vis, flags=re.S | re.I)
            t = html.unescape(re.sub(r"<[^>]+>", " ", vis))
            return re.sub(r"\s+", " ", t), raw, None
        if ext in (".txt", ".md", ".csv"):
            return re.sub(r"\s+", " ", p.read_text(errors="ignore")), None, None
        if ext == ".docx":
            with zipfile.ZipFile(p) as z:
                x = z.read("word/document.xml").decode(errors="ignore")
            return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))), None, None
        if ext == ".pdf":
            try:
                from pypdf import PdfReader
                t = " ".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages[:40])
            except ImportError:  # fall back to macOS PDFKit (compiled from pdftext.swift)
                tool = Path(__file__).resolve().parent / "pdftext"
                if not tool.exists():
                    return None, None, "PDF can't be read: compile .claude/scripts/pdftext.swift or pip install pypdf"
                t = subprocess.run([str(tool), str(p), "40"], capture_output=True, text=True, timeout=120).stdout
            if len(t.strip()) < 200:
                return None, None, "PDF has no extractable text (scanned image?)"
            return re.sub(r"\s+", " ", t), None, None
    except Exception as e:  # unreadable file: treated as unknown, never moved to Misc blindly
        return None, None, f"could not read file: {e}"
    return "", None, None  # other types (images, spreadsheets, archives...): no text to inspect


def parse_date(s):
    s = s.replace(".", "")
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


# ---------------------------------------------------------------- identification
def dei_tags(raw):
    out = {}
    if not raw:
        return out
    for name, inner in re.findall(r'<ix:nonNumeric[^>]*name="dei:(\w+)"[^>]*>(.*?)</ix:nonNumeric>', raw, re.S | re.I):
        out.setdefault(name, re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", inner))).strip())
    return out


def match_company(text, companies):
    """Return (company, confident). Registrant line wins; otherwise a clear majority of mentions."""
    head = text[:15000]
    reg = re.search(r"(.{0,160})\(\s*Exact name of registrant", head, re.I)
    if reg:
        hits = [c for c in companies if any(a.lower() in reg.group(1).lower() for a in [c] + ALIASES.get(c, []))]
        if len(hits) == 1:
            return hits[0], True
    counts = Counter()
    for c in companies:
        for a in [c] + ALIASES.get(c, []):
            counts[c] += len(re.findall(r"\b" + re.escape(a) + r"\b", head))
    if not counts or counts.most_common(1)[0][1] == 0:
        return None, False
    (top, n1), *rest = counts.most_common(2) + [(None, 0)]
    n2 = rest[0][1] if rest else 0
    return top, (n1 >= 3 and n1 >= 3 * max(n2, 1))


def fiscal_mentions(text):
    return Counter(int(a or b) for a, b in re.findall(r"\bfiscal (?:year )?(20\d\d)\b|\bFY ?(20\d\d)\b", text, re.I))


def identify(text, raw, companies):
    """Return dict(form, company, period, kind) plus 'problems' (list of reasons it isn't certain)."""
    probs = []
    dei = dei_tags(raw)
    company, sure = (None, False)
    if dei.get("EntityRegistrantName"):
        company, sure = match_company(dei["EntityRegistrantName"] + " (Exact name of registrant", companies)
    if not sure:
        company, sure = match_company(text, companies)
    if not company or not sure:
        probs.append("company not certain" + (f" (best guess {company})" if company else ""))

    # form
    form = None
    if dei.get("DocumentType"):
        form = dei["DocumentType"].replace("/A", "-A")
        if dei.get("AmendmentFlag", "").lower() == "true" and not form.endswith("-A"):
            form += "-A"
    else:
        m = re.search(r"\bFORM\s+(10-K|10-Q|20-F|40-F|6-K|8-K)(/A)?\b", text[:8000])
        # Fallback: some PDFs (e.g. Bloomberg downloads) print "Form 10-K" in title case.
        m = m or re.search(r"\bForm\s+(10-K|10-Q|20-F|40-F|6-K|8-K)(/A)?\b", text[:8000], re.I)
        if m:
            form = m.group(1) + ("-A" if m.group(2) else "")
        else:
            m = re.search(r"\b(Annual Report|Interim Report|Half[- ]year(?:ly)? (?:Financial )?Report|Quarterly Report)\b", text[:4000], re.I)
            if m:
                k = m.group(1).lower()
                form = "Annual Report" if "annual" in k else "Quarterly Report" if "quarterly" in k else \
                       "Half-year Report" if "half" in k else "Interim Report"
    if not form:
        probs.append("filing type not found")
    base_form = (form or "").replace("-A", "")

    # period
    period = None
    if dei.get("DocumentFiscalPeriodFocus") and dei.get("DocumentFiscalYearFocus") and base_form in ("10-K", "10-Q", "20-F", "40-F"):
        fp, fy = dei["DocumentFiscalPeriodFocus"].upper(), int(dei["DocumentFiscalYearFocus"][:4])
        period = {"FY": f"4Q{fy % 100:02d}", "Q1": f"1Q{fy % 100:02d}", "Q2": f"2Q{fy % 100:02d}",
                  "Q3": f"3Q{fy % 100:02d}", "H1": f"1H{fy % 100:02d}"}.get(fp)
    elif base_form in ("10-K", "20-F", "40-F", "Annual Report"):
        m = re.search(r"(?:fiscal )?year ended\s+" + DATE_RE, text[:8000], re.I)
        end = parse_date(m.group(1)) if m else None
        if end:
            fy = end.year
            fm = fiscal_mentions(text[:60000])
            named = fm.most_common(1)[0][0] if fm else None
            if (end.month == 1 and end.day <= 14) or base_form == "Annual Report" and end.month != 12:
                if named in (fy, fy - 1):
                    fy = named
                else:
                    end = None  # fiscal-year naming can't be settled from the text
            if end:
                period = f"4Q{fy % 100:02d}"
    elif base_form in ("10-Q", "Quarterly Report"):
        # Anchor on the cover-page period end; the quarter number comes from the longest year-to-date
        # column ending on that date; the fiscal year is the year the fiscal year ends in.
        m = re.search(r"(?:quarterly period|quarter|period) ended\s+" + DATE_RE, text[:8000], re.I)
        end = parse_date(m.group(1)) if m else None
        if end:
            d = re.escape(m.group(1))
            ytd = text[:200000]
            if re.search(r"(nine months|three fiscal quarters|three quarters)[^.]{0,60}?" + d, ytd, re.I):
                q = 3
            elif re.search(r"(six months|two fiscal quarters|two quarters)[^.]{0,60}?" + d, ytd, re.I):
                q = 2
            elif re.search(r"(three months|fiscal quarter|quarter)[^.]{0,40}?" + d, ytd, re.I):
                q = 1
            else:
                q = None
            if q:
                from datetime import timedelta
                fy_end = end + timedelta(days=91 * (4 - q))
                fy = fy_end.year
                # (Phrases like "second quarter of fiscal 2025" are not used: filings cite prior-year quarters.)
                if not (fy_end.month == 1 and fy_end.day <= 21):  # early-January year ends: naming varies, so ask
                    period = f"{q}Q{fy % 100:02d}"
    elif base_form in ("Interim Report", "Half-year Report"):
        m = re.search(r"six months ended\s+" + DATE_RE, text[:8000], re.I)
        end = parse_date(m.group(1)) if m else None
        if end and end.month == 6:
            period = f"1H{end.year % 100:02d}"  # December year-end reporter
        else:
            m = re.search(r"\b(?:first half|H1) (?:of )?(?:fiscal )?(?:year )?(20\d\d)", text[:8000], re.I)
            if m:
                period = f"1H{int(m.group(1)) % 100:02d}"
    elif base_form in ("8-K", "6-K"):
        m = re.search(r"Date of Report.{0,80}?" + DATE_RE, text[:6000], re.I | re.S) or \
            re.search(r"For the month of\s+([A-Z][a-z]+,? \d{4})", text[:6000])
        if m:
            d = parse_date(m.group(1))
            if d and base_form == "8-K":
                period = d.strftime("%d-%m-%y")  # 8-Ks: "8-K <Company> dd-mm-yy" (report date)
            else:
                period = d.isoformat() if d else datetime.strptime(m.group(1).replace(",", ""), "%B %Y").strftime("%Y-%m")
    elif form:
        period = None
    if form and not period:
        probs.append("fiscal period not certain")
    return {"form": form, "company": company, "period": period, "problems": probs}


# ---------------------------------------------------------------- planning
def company_name(d):
    """Company folders are named "<Company> [<Ticker>]"; the Filings folders and file names use <Company>."""
    return re.sub(r"\s*\[[^\]]*\]$", "", d.name)


def company_dirs(coverage):
    return {company_name(d): d for d in sorted(coverage.glob("*/*"))
            if d.is_dir() and (d / f"Filings — {company_name(d)}").is_dir()}


def subfolder_for(form, company_dir):
    fdir = company_dir / f"Filings — {company_name(company_dir)}"
    kind = SUBFOLDER.get(form.replace("-A", ""), "Misc.")
    cands = [d for d in fdir.iterdir() if d.is_dir() and d.name.startswith(f"{kind} Filings")]
    return cands[0] if len(cands) == 1 else None


def looks_like_filing(p, text, raw=None):
    if raw and re.search(r'name="dei:DocumentType"', raw):
        return True
    return bool((text and FILING_HINTS.search(text[:20000])) or NAME_HINTS.search(p.name))


def plan(root, coverage):
    companies = company_dirs(coverage)
    misc = root / "Misc"
    moves, ask, skipped = [], [], []
    seen_hash = {}
    for p in sorted(root.iterdir(), key=lambda x: (len(x.name), x.name)):  # originals before "(1)" copies
        if p.name in PROTECTED or p.name.startswith(".") or p.name.startswith("~$"):
            skipped.append(p.name)
            continue
        if p.is_file():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            if h in seen_hash:
                ask.append((p, f"identical copy of {seen_hash[h]}; not moved (nothing is ever deleted)"))
                continue
            seen_hash[h] = p.name
        if p.is_dir():
            inner = [f for f in p.rglob("*") if f.is_file() and not f.name.startswith((".", "~$"))]
            if any(f.name.startswith("~$") for f in p.rglob("*")):
                ask.append((p, "folder contains an open Office file (~$ lock file); close it first"))
                continue
            flagged = [f.name for f in inner if looks_like_filing(f, *read_text(f)[:2])]
            if flagged:
                ask.append((p, f"folder contains what look like filings: {', '.join(flagged[:5])}"))
            else:
                moves.append((p, misc / p.name, "not a filing"))
            continue
        text, raw, note = read_text(p)
        if text is None:
            ask.append((p, note))
            continue
        if not looks_like_filing(p, text, raw):
            moves.append((p, misc / p.name, "not a filing"))
            continue
        info = identify(text, raw, list(companies))
        if info["problems"]:
            ask.append((p, "looks like a filing, but " + "; ".join(info["problems"])
                        + f" [found: form={info['form']}, company={info['company']}, period={info['period']}]"))
            continue
        cdir = companies[info["company"]]
        sub = subfolder_for(info["form"], cdir)
        if sub is None:
            ask.append((p, f"{info['form']} for {info['company']}: no matching subfolder in Filings — {info['company']}"))
            continue
        is_html = p.suffix.lower() in (".htm", ".html")
        ext = ".pdf" if is_html else p.suffix.lower()  # HTML filings are filed as PDFs (filing_to_pdf.py)
        new_name = f"{info['form']} {info['company']} {info['period']}{ext}"
        dest = sub / new_name
        if info["form"].startswith("8-K"):
            # Several distinct 8-Ks can share a report date: number them " (2)", " (3)"... in filing order.
            planned = {str(d) for _, d, _ in moves}
            n = 1
            while (dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() != h) or str(dest) in planned:
                n += 1
                dest = sub / f"{info['form']} {info['company']} {info['period']} ({n}){ext}"
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == h:
            ask.append((p, f"identical copy of the already-filed {dest.name}; not moved (nothing is ever deleted)"))
            continue
        moves.append((p, dest, f"{info['form']} {info['company']} {info['period']}"
                      + (f"; converted to PDF, original .htm -> Misc/{CONVERTED}/" if is_html else "")))
    # conflicts: destination exists, or two items target the same name
    seen = Counter(str(d) for _, d, _ in moves)
    conflicts = [(s, d) for s, d, _ in moves if d.exists() or seen[str(d)] > 1]
    return moves, ask, conflicts, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--root", default=str(RESEARCH))
    ap.add_argument("--coverage", default=None)
    a = ap.parse_args()
    root = Path(a.root)
    coverage = Path(a.coverage) if a.coverage else root / "Coverage"
    moves, ask, conflicts, skipped = plan(root, coverage)
    rel = lambda x: str(x.relative_to(root)) if str(x).startswith(str(root)) else str(x)  # noqa: E731
    print(f"Left alone (protected/hidden/lock files): {', '.join(skipped) or 'none'}")
    print(f"\nPLAN ({len(moves)}):")
    for s, d, why in moves:
        print(f"  {s.name}  ->  {rel(d)}   [{why}]")
    print(f"\nASK ({len(ask) + len(conflicts)}):")
    for p, why in ask:
        print(f"  {p.name}: {why}  (staying in {rel(p.parent) or 'Research'})")
    for s, d in conflicts:
        print(f"  {s.name}: destination already taken: {rel(d)}")
    if not a.apply:
        print("\nDry run: nothing moved. Rerun with --apply to carry out the PLAN.")
        return
    if conflicts:
        sys.exit("\nNot applied: resolve the name conflicts above first. Nothing was moved.")
    (root / "Misc").mkdir(exist_ok=True)
    log = root / ".claude" / "logs"
    log.mkdir(parents=True, exist_ok=True)
    with open(log / f"tidy_{date.today().isoformat()}.log", "a") as lf:
        for s, d, why in moves:
            if d.exists():  # re-check right before moving: never overwrite
                print(f"  SKIPPED {s.name}: {rel(d)} appeared meanwhile")
                continue
            if s.suffix.lower() in (".htm", ".html") and d.suffix == ".pdf":
                sys.path.insert(0, str(Path(__file__).resolve().parent))
                from filing_to_pdf import combine, print_pdf
                html_doc, missing = combine([s])
                if not print_pdf(html_doc, d):
                    print(f"  SKIPPED {s.name}: could not write {rel(d)}")
                    continue
                keep = root / "Misc" / CONVERTED
                keep.mkdir(parents=True, exist_ok=True)
                if not (keep / s.name).exists():
                    shutil.move(str(s), str(keep / s.name))
                print(f"  converted {s.name} -> PDF" + (f" (images not found: {', '.join(missing)})" if missing else ""))
            else:
                shutil.move(str(s), str(d))
            lf.write(f"{datetime.now().isoformat(timespec='seconds')}\t{s}\t{d}\t{why}\n")
            print(f"  moved {s.name} -> {rel(d)}")


if __name__ == "__main__":
    main()
`````

<!-- cra:file path="CLAUDE.md" kind="rules" sha256="4f7fbc57d0696aeff81d7e205f1bf64872956bd146541ea7edbe82c258859c56" -->
`````markdown
# Model Builder Rules

## How to use these rules
- Everything here is a default. If I say something different in a session, follow me for that run.
- The data accuracy rules and the Checks tab (in `Directory/Model Building.md`) are the exception: follow those unless I explicitly say to skip them, and say so in your report if I did.
- If something is ambiguous, ask one short question instead of guessing.

## Defaults (edit these or override them in chat)
- Periods: every historical quarter and year the template's columns cover.
- Statements: income statement, balance sheet, cash flow statement, segment data, and other reported KPIs.
- Restatements: use the latest filing's numbers and log the originals.
- Signs: exactly as presented in the filing.
- Units: millions, in the company's reporting currency.

## What this project does
Pull historical financials from company filings into the `Financials (As Reported)` tab of each coverage model. I build the standardized model on my other tabs. Your job is clean, sourced, verified historicals I can link to and change freely.

## Directory
Task how-tos live in `Directory/`, one file per task. Read only the guide for the task at hand, not all of them. When a workflow changes, update its guide (and the "Last updated" date here). When a new kind of task comes up, add a guide and a row below.

| Task | Read |
|---|---|
| Downloading or filing SEC/company filings (incl. non-US filers from Bloomberg) | `Directory/Filings Folders.md` |
| Tidying loose files in Research (tidy_research.py) | `Directory/Tidy Up Research.md` |
| Building or updating a model: modes, tabs, As Reported layout, columns, formatting, Sources and Checks tabs, how a run works | `Directory/Model Building.md` |
| Finding the right script for a job | `Directory/Scripts.md` |

## Folder layout
- `{{ROOT}}/` contains only `Coverage/`, `Context/`, `Misc/`, `Directory/`, `CLAUDE.md`, and `CRA.md`, plus the hidden `.claude/` folder. Don't create any other folders or files at this level.
- `Misc/` holds anything that isn't a filing and doesn't belong in the other folders. See `Directory/Tidy Up Research.md`.
- `Context/{{TEMPLATE}}` is the master template. Never edit, move, or overwrite it. It's the only reference for formatting and structure. Never copy layout or formatting from models in `Coverage/`.
- Company folders are named `<Company> [<Exchange>꞉ <Ticker>]`, e.g. `Broadcom [NASDAQ꞉ AVGO]`. The colon is the lookalike character `꞉` (U+A789), because a real `:` can't go in a file name. Non-US companies use their home exchange and code, e.g. `Sumitomo Electric [TSE꞉ 5802]`. IQE is `AIM` (London's AIM market). Everything inside the folder (Filings folders, file names) still uses plain `<Company>`.
- `Coverage/<Sector>/<Company> [<Exchange>꞉ <Ticker>]/<Ticker> Model.xlsx` are the models, e.g. `AVGO Model.xlsx`. Fill the existing file in place. Don't create new model files or dated copies. The only exception is adding a company (see "Toolkit and CRA").
- `Coverage/<Sector>/<Company> [<Exchange>꞉ <Ticker>]/Filings — <Company>/` holds filings I download manually, in four subfolders: `Annual Filings — <Company>`, `Quarterly Filings — <Company>` (or `Interim Filings — <Company>` for half-yearly reporters such as IQE), `8K Filings — <Company>` (non-US filers use the local name for the 8-K equivalent: `RNS Announcements` for UK, `Material Information` for Taiwan, `Timely Disclosures` for Japan), and `Misc. Filings — <Company>`. See "Filings folders" below.

## Data accuracy rules
- Source: the filings in the company's Filings folders, read as printed (labels, order and signs exactly as on the statements). Don't pull numbers from EDGAR unless I ask in that session.
- If a period's filing is missing from the folders, list it and ask before building. Don't fill it from elsewhere.
- If I do ask for EDGAR: the User-Agent comes from the `SEC_USER_AGENT` environment variable (run scripts via `zsh -i -c`), and stay under 10 requests per second.
- Q4 is rarely reported. Derive it as annual minus Q1 through Q3, and add a cell comment saying it was derived. For half-year reporters (IQE), derive H2 the same way: annual minus H1.
- 10-Q cash flows are year-to-date. Convert them to discrete quarters before writing them.
- Never estimate, interpolate, or fill gaps. Leave the cell empty and log it.
- Never guess a mapping. Log it as unmapped and move on.

## Environment
- Use the existing conda Python. Don't create virtual environments.
- If a package is missing, give me the exact pip command to run myself.
- Before writing to an xlsx, remind me to close it in Excel.
- Don't use git in this folder.

## Toolkit and CRA
- `CRA.md` (Claude Research Agent) is the portable copy of this whole setup: these rules plus every script and an install guide. I can drop it into any folder to recreate this workspace there.
- Adding a company: `python3 .claude/scripts/new_coverage.py --sector <Sector> --company <Company> --exchange <EXCH> --ticker <TICKER>` (add `--interim` for half-year reporters, `--alias "<legal name>"` if filings use a different name). It creates the company folder, copies the template in as `<Ticker> Model.xlsx`, and makes the four Filings folders. Never overwrites. Do a `--dry-run` first.
- Whenever you add, change or remove a script, or change this file, run `python3 .claude/scripts/cra_pack.py --note "<what changed>"` in the same session. It rebuilds CRA.md, bumps its version and logs the change. Back up a script to `.claude/backups/<script>_<YYYY-MM-DD>.py` before changing it.
- New computer or something not working: `python3 .claude/scripts/cra_setup.py` (add `--fix` for the safe fixes). The full script list is in `Directory/Scripts.md` (don't open CRA.md just to look up a script; it's ~225 KB).
`````

<!-- cra:file path="Directory/Filings Folders.md" kind="guide" sha256="686a77924802f4aaccac61ce22610d06b875459feac57a67bcfecf909e3a0b46" -->
`````markdown
# Filings Folders

Task guide. `CLAUDE.md` in the folder above still applies, and its rules come first.

## Filings folders
- These folders are the source for every model. My workflow: I download filings (PDFs) → you tidy them into these folders → you build the As Reported tab from them. See Data accuracy rules.
- Rename every file in the Annual and Quarterly/Interim folders to `<Form> <Company> <Period>`, keeping the extension. Examples: `10-Q Marvell 1Q26.pdf`, `10-K Broadcom 4Q26.pdf`.
  - `<Form>` is the filing type as filed: 10-Q, 10-K, 20-F, 6-K, 40-F. Non-SEC filings use the document's own name, e.g. `Annual Report`, `Interim Report`. Write amendments as `10-K-A` because `/` can't go in a file name.
  - `<Company>` is the company folder name.
  - `<Period>` is the fiscal period, like the model's columns: `1Q26` = fiscal Q1 of fiscal 2026. Annual filings use `4Q<YY>`. Half-year reports use `1H<YY>`.
  - Read the period from the filing's cover page. If it isn't clear, leave the file name alone and log it.
  - Never overwrite. If the name is already taken, leave the file as is and log it.
- 8-Ks (and 8-K/As) go in `8K Filings — <Company>`, named `8-K <Company> <dd-mm-yy>` using the cover page's "Date of Report", e.g. `8-K Broadcom 05-03-26.pdf`, `8-K-A Broadcom 22-11-23.pdf`. Dashes because `/` can't go in a file name. Distinct 8-Ks with the same report date get ` (2)`, ` (3)`… in filing order.
- Do this renaming whenever I ask, too, even without a model run. List every rename (old name → new name) in the report.
- Filings are kept as PDFs. To turn `.htm` filings into PDFs, use `.claude/scripts/filing_to_pdf.py`: give it local `.htm` files (writes a PDF next to each), or `--edgar --cik <CIK> --report-date <YYYY-MM-DD>` to fetch a filing with its exhibits from EDGAR into `{{ROOT}}/`, then tidy up. Never print from the SEC's inline viewer (`sec.gov/ix?doc=`): it only captures the cover page.
- Leave `Misc. Filings` alone. Don't rename, move, or delete anything there. (Tidy-up may add new files to it. See `Directory/Tidy Up Research.md`.)

## Non-US filers (Bloomberg downloads)
Bloomberg's file names and labels are unreliable for non-US filers (e.g. a full-year results release labeled "Semi annual Report"), so classify from the cover page. tidy_research.py doesn't recognize these formats yet: file them by hand, verifying each cover, and show me the plan first.
- **Annual folder:** the audited annual report, `Annual Report <Company> 4Q<YY>`. Taiwan filers also get the consolidated annual statements here as `Consolidated FS <Company> 4Q<YY>` (Bloomberg: "Annual Consolidated"; that's the model source).
- **Quarterly / Interim folder:** consolidated quarterly statements as `Quarterly Report <Company> <n>Q<YY>` (Taiwan: three/six/nine months = 1Q/2Q/3Q; Bloomberg's "Semi Annual" is just 2Q). Half-year reporters (IQE): `Interim Results <Company> 1H<YY>`. H2 = FY − H1 and Q4 = FY − Q1–Q3, derived in the model.
- **Announcements folder (the 8-K equivalent), named for the local system:** `RNS Announcements — <Company>` (UK), `Material Information — <Company>` (Taiwan, MOPS), `Timely Disclosures — <Company>` (Japan, TDnet). It holds the company's own market announcements, named `<Announcement type> <Company> <dd-mm-yy>` using the date printed on the announcement (not Bloomberg's date), e.g. `Full Year Results IQE 28-05-26`, `Trading Update IQE 17-11-26`.
- **Misc. Filings:** documents that aren't the company's own results or announcements (third-party Form 8.3 holding disclosures, the depositary's F-6), parent-company-only statements (`Parent-Only FS <Company> 4Q<YY>`), and non-identical duplicate copies (suffix ` (duplicate copy)`). Never delete duplicates.
- Japan (JX, Sumitomo): results releases are Kessan Tanshin ("Consolidated Financial Results"), named `Tanshin <Company> <Period>`; the annual one goes in Annual. March fiscal years follow the usual rule (the year the fiscal year ends in): FY ending Mar-2026 = `4Q26`, six months to Sep-2025 = `2Q26`. Japanese companies call that year "FY2025", so watch for it. Forecast revisions and similar notices go in `Timely Disclosures` (named `Forecast Revision <Company> <dd-mm-yy>`). US cross-border forms (Form CB, F-X) go in Misc. Filings. Sumitomo also publishes a bilingual results data book (P/L, B/S summary, segments): file the PDF next to the Tanshin as `Data Book <Company> <Period>`; the Excel version goes there only when no PDF exists for that period, otherwise to Misc. as `(Excel)`. The short slide-style "Supplementary Sheet" goes to Misc. The audited English statements from the integrated report go in Annual as `Consolidated FS <Company> 4Q<YY>`.
- Scanned PDFs (no text layer, e.g. `Quarterly Report LandMark Optoelectronics 1Q23`) can be filed from a rendered cover image, but their numbers must be read from page images at build time.
- Taiwan (GlobalWafers, LandMark): the model uses the **consolidated** statements. "Annual Audited Fin" on Bloomberg is often parent-company-only. Recent annual reports (FY24 on) don't include the statements, so pull the consolidated annual financial statements separately.
`````

<!-- cra:file path="Directory/Model Building.md" kind="guide" sha256="9d30d0ded031d74e973b6fe431ba31b5b644fca1f5a2fdbb2fbd3f6aeb698eb9" -->
`````markdown
# Model Building

Task guide. `CLAUDE.md` in the folder above still applies, and its rules come first.

## Two modes
Both modes write to the existing model file, after saving a backup to `.claude/backups/`.
- **New:** the model is blank (still a copy of the template). Fill its `Financials (As Reported)` tab from scratch.
- **Update:** the model is already filled. Add only new periods, or the line items I ask for, to its `Financials (As Reported)` tab. Never change anything on my other tabs while updating, even if it looks wrong. Tell me instead.

## Tabs
- By default you write only to `Financials (As Reported)`, plus two tabs you create at the end of the workbook: `Sources` and `Checks`.
- Don't touch `Formatting`, `Financials`, `Revenue`, `Schedules`, `DCF`, or `Comps` unless I explicitly ask in that session.
- You may fill B1 on every tab with the company name, exchange, and ticker, e.g. `Marvell Technology (NASDAQ: MRVL)`.
- Leave column A alone. The `*` markers there are mine.
- Revenue tab segment blocks (when I ask): `.claude/scripts/link_revenue_tab.py <TICKER>` links each segment/region row to As Reported (green) with `=SUM` totals underneath, using the mapping's `revenue_tab` list. Rerun it after a rebuild that moves As Reported rows.

## Financials (As Reported) layout
- Keep the existing header rows. B2 stays `FINANCIALS (As Reported)`. Update B3 only if the reporting currency isn't USD.
- Row 5: leave the existing `E` flags as they are.
- Row 6 (Month): the fiscal month labels from the mapping's `month_labels` (e.g. Jan, May, Aug, Oct) across every quarter column, annual columns blank.
- Row 7 (Period): leave the labels. Columns are fiscal periods, so 1Q21 means fiscal Q1 of fiscal 2021.
- Quarters in C:AT, annuals in AV:BF, AU blank. Freeze panes stay as in the template (C8).
- If I've changed a cell on this tab (or B1 / row 6 anywhere) by hand, keep my value. The build tracks what it last wrote, re-applies my edits after writing, and lists them in the report.
- Line items start at row 11. Replace the `Sales` label with the company's revenue label and build down from there.
- Default section order: INCOME STATEMENT, BALANCE SHEET, CASH FLOW STATEMENT, SEGMENT DATA, OTHER REPORTED KPIs. Bold headers with a medium bottom border, like row 9, and one blank row between sections.
- Use the company's own labels and order exactly as filed. Don't rename, combine, or standardize. I do that on my tab.
- Leave future periods empty.

## Annual columns
- Flow rows (income statement, cash flow, segments): `=SUM` of that year's four quarters, matching the pattern in row 11.
- Balance sheet rows: `=` the year's Q4 column. Never sum a balance sheet row.
- Per-share values, share counts, and percentages: hard-code the annual figure if the annual filing reports it. Otherwise leave it empty.
- Stock splits: put per-share values and share counts from pre-split filings on the post-split basis (share counts × ratio, per-share ÷ ratio) via the mapping's `splits` entry, with the as-filed value in each cell's comment. Log every adjusted period.

## Formatting (from the Formatting tab)
- Aptos Narrow, size 10. Column widths: A = 2, B = 50, period columns = 10.
- Black font for historical values, hard-coded or formula. Green (008000) for formulas linking to another tab.
- Blue (0000FF) means projections and red (FF0000) means unusual. Don't apply either yourself.
- Everything to 1 decimal place: currency in millions, per-share values and share counts all use `_(* #,##0.0_);_(* \(#,##0.0\);_(* "-"??_);_(@_)`. Percentages: `0.0%`, stored as decimals. Display only: store full values.
- Section headers and totals bold.

## Sources tab
1. Filings: one row per period, with period label, fiscal period end date, filing type, and file name.
2. Line items: one row per As Reported line, with label as written, statement, and notes.
3. Review log: restatements (original vs. new value), possible unusual items for me to decide on (restructuring, impairments, one-time gains or losses, acquisition charges), and anything unmapped or missing. One row each, with a type column.

## Checks tab
PASS or FAIL formula for each, with the difference next to it:
- Assets = liabilities + equity.
- Net income ties between the income statement and the cash flow statement.
- Segments sum to total revenue, product and geographic separately.
- Reported subtotals equal their components.
- Annual SUM columns equal the annual filing.
- Cash flow ending cash equals balance sheet cash.

openpyxl doesn't calculate formulas, so also run every check in Python and print the results.

## How a run works
1. Tidy up {{ROOT}} if filings are loose, then check the company's Filings folders cover every period. List anything missing and ask before going on.
2. For a new ticker, or new line items on an existing one, show me the proposed mapping and wait for my approval. On reruns with an existing mapping, just go.
3. Run `.claude/scripts/build_as_reported.py <TICKER> --preview`, fix anything it can't read or match, then run it with `--write`.
4. Run the checks.
5. Report back in a plain list: file path, periods filled, check results, and anything in the review log.
6. Never call a run successful if a check failed. Say which ones failed.
`````

<!-- cra:file path="Directory/Scripts.md" kind="guide" sha256="ec509e26bc6dfc557100e11efbe15e7b0987842316f2bd51c8624f1ba52b5b02" -->
`````markdown
# Scripts

Task guide. `CLAUDE.md` in the folder above still applies, and its rules come first.

## Script list
Scripts live in `.claude/scripts/`; run them from the folder root. Generated from each script's own description.

| Script | What it does | How to run |
|---|---|---|
| `cra_install.py` | Install or update CRA (Claude Research Agent) from CRA.md into the folder CRA.md sits in. | `python3 .claude/scripts/cra_install.py [--dry-run] [--cra path/to/CRA.md]` |
| `build_as_reported.py` | Fill the `Financials (As Reported)` tab of a coverage model from cached EDGAR data. | `python3 .claude/scripts/build_as_reported.py <TICKER> --preview`<br>`python3 .claude/scripts/build_as_reported.py <TICKER> --write [--no-sources] [--no-checks]` |
| `cra_pack.py` | Rebuild CRA.md (Claude Research Agent): one portable file holding the user guide, the install steps, the toolkit table, the rules (CLAUDE.md, made folder-neutral) and every script, so it can be dropped into any folder and installed with cra_install.py. | `python3 .claude/scripts/cra_pack.py [--note "what changed"] [--version X.Y] [--check]` |
| `cra_setup.py` | CRA setup check: make sure this computer can run Claude Research Agent toolkit. | `python3 .claude/scripts/cra_setup.py`<br>`python3 .claude/scripts/cra_setup.py --fix` |
| `edgar_fetch.py` | Download 10-Q/10-K filing data from SEC EDGAR into .claude/cache/<TICKER>/. | `python3 .claude/scripts/edgar_fetch.py <TICKER> <CIK> <earliest report date YYYY-MM-DD>` |
| `edgar_rpages.py` | Parse EDGAR-rendered XBRL statement pages (R<n>.htm) cached by edgar_fetch.py. | (used by other scripts) |
| `filing_pdf.py` | Read the primary financial statements straight from filing PDFs in a company's Filings folders. | (used by other scripts) |
| `filing_to_pdf.py` | Convert HTML filings (.htm/.html, incl. inline-XBRL) into PDFs, printed with headless Google Chrome. | `python3 .claude/scripts/filing_to_pdf.py "<path>/8-K Broadcom 04-03-21.htm" [more files or folders ...]`<br>`python3 .claude/scripts/filing_to_pdf.py --edgar --cik 1730168 --form 8-K --report-date 2021-01-04 [--report-date ...]` |
| `link_revenue_tab.py` | Fill the Revenue tab's segment blocks with links to the As Reported tab. | `python3 .claude/scripts/link_revenue_tab.py <TICKER>` |
| `new_coverage.py` | Add coverage companies: company folder, a copy of the master model template, and the Filings folders. | `python3 .claude/scripts/new_coverage.py --sector "3 – Connectivity Silicon" --company Broadcom --exchange NASDAQ --ticker AVGO [--alias "Broadcom Inc"]`<br>`python3 .claude/scripts/new_coverage.py --sector "1 – Substrates & Epi" --company IQE --exchange AIM --ticker IQE --interim` |
| `pdftext.swift` | Print the text of a PDF (first N pages) using macOS PDFKit. | `pdftext <file.pdf> [maxPages]` |
| `rebase_on_template.py` | Rebuild a coverage model on the current master template, keeping its content. | `python3 .claude/scripts/rebase_on_template.py <TICKER> [--dry-run]` |
| `tidy_research.py` | Tidy up {{ROOT}}: file loose company filings into Coverage, move everything else loose into Misc. | `python3 .claude/scripts/tidy_research.py`<br>`python3 .claude/scripts/tidy_research.py --apply` |

Regenerate this table after adding or changing a script (same source as the Toolkit table in CRA.md).
`````

<!-- cra:file path="Directory/Tidy Up Research.md" kind="guide" sha256="3d856f7eaa96a27dafdc08f52cf679bc522720cbf1c23f20c9844dabd3a4eb34" -->
`````markdown
# Tidy Up Research

Task guide. `CLAUDE.md` in the folder above still applies, and its rules come first.

## Tidy up {{ROOT}}
When I say "tidy up {{ROOT}}", run `.claude/scripts/tidy_research.py`. Always do a dry run first and show me the plan, then apply it.
- File any company filing sitting loose in `{{ROOT}}/` into the right company's Filings folder in `Coverage/`:
  - 10-K, 20-F, 40-F and annual reports go to `Annual Filings — <Company>`.
  - 10-Q and quarterly reports go to `Quarterly Filings — <Company>`. Half-year and interim reports go to `Interim Filings — <Company>`.
  - 8-Ks and 8-K/As go to `8K Filings — <Company>`.
  - Other filings, such as 6-K and proxies, go to `Misc. Filings — <Company>`.
- Rename each filing as in `Directory/Filings Folders.md`: `<Form> <Company> <Period>`, e.g. `10-Q Marvell 1Q26.pdf` or `10-K Broadcom 4Q26.pdf`. 8-Ks use the report date as dd-mm-yy, e.g. `8-K Broadcom 05-03-26.pdf`. Other filings without a fiscal period, such as a 6-K, use the report date as YYYY-MM-DD.
- Loose `.htm`/`.html` filings are converted to PDF (exhibits that weren't downloaded can't be included) and the PDF is filed. The original goes to `Misc/Converted HTML/`.
- Identify filings from their contents (company, filing type and fiscal period), not just the file name.
- If something looks like a filing but the company, form or period isn't certain, leave it in `{{ROOT}}/` and ask me. Don't put it in `Misc/`.
- Move everything else that's loose in `{{ROOT}}/` into `Misc/`.
- Never move `Coverage/`, `Context/`, `Misc/`, `CLAUDE.md`, `CRA.md`, `.claude/`, or any hidden system file (anything starting with `.`).
- Never move files starting with `~$`. They're Office lock files for something that's open.
- Never delete or overwrite anything. If a file with the same name already exists at the destination, stop and ask me. Nothing moves until every conflict is resolved.
  - Exception: a byte-identical copy of something already filed (or of another loose file) isn't a conflict. Leave it in `{{ROOT}}/`, list it for me, and file the rest.
- `.claude/backups/<Company>/<Ticker> Model_<YYYY-MM-DD>.xlsx` holds backups. Before writing to any model, save a backup copy here.
- `.claude/scripts/` holds all Python scripts. Reuse existing ones before writing new ones.
- `.claude/mappings/<TICKER>.json` maps each line item to its label as printed in the filings (plus older wordings and, for reference, its XBRL tag). Reuse and extend it.
`````

<!-- cra:file path=".claude/settings.json" kind="seed" sha256="c00e681eda6105fffec7fd98da8647ab23d3b27f66c33ff2c2c43d6a80b584b2" -->
`````json
{
  "permissions": {
    "blockReadsOutsideWorkingDirectories": true,
    "blockWritesOutsideWorkingDirectories": true,
    "disableBypassPermissionsMode": "disable"
  }
}
`````

<!-- cra:file path=".claude/mappings/AVGO.json" kind="seed" sha256="009870815d44081407f88da711912caff65c917a369807d04eacfe8f09e4cf72" -->
`````json
{
  "ticker": "AVGO",
  "cik": 1730168,
  "company": "Broadcom",
  "header": "Broadcom Inc. (NASDAQ: AVGO)",
  "model": "Coverage/3 – Connectivity Silicon/Broadcom [NASDAQ꞉ AVGO]/AVGO Model.xlsx",
  "month_labels": [
    "Jan",
    "May",
    "Aug",
    "Oct"
  ],
  "keep_tabs": [
    "Revenue"
  ],
  "earliest_report_date": "2021-01-01",
  "pages": {
    "IS": {
      "category": "Statements",
      "patterns": [
        "Statements? of (Operations|Income)"
      ]
    },
    "BS": {
      "category": "Statements",
      "patterns": [
        "Balance Sheets"
      ]
    },
    "CF": {
      "category": "Statements",
      "patterns": [
        "Cash Flows"
      ]
    },
    "EPS": {
      "category": "Details",
      "patterns": [
        "Net Income Per Share"
      ]
    },
    "SUPP": {
      "category": "Details",
      "patterns": [
        "Supplemental",
        "Cash Flow"
      ]
    },
    "SEG": {
      "category": "Details",
      "patterns": [
        "Segment Information"
      ]
    },
    "REV": {
      "category": "Details",
      "patterns": [
        "Revenue from Contracts",
        "Disagg|Details\\)$|Revenue from Contracts with Customers 1"
      ]
    }
  },
  "sections": [
    {
      "name": "INCOME STATEMENT",
      "rows": [
        {
          "label": "Products",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ],
          "member": "srt_ProductOrServiceAxis=us-gaap_ProductMember"
        },
        {
          "label": "Subscriptions and services",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ],
          "member": "srt_ProductOrServiceAxis=avgo_SubscriptionsandServicesMember"
        },
        {
          "label": "Total net revenue",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ]
        },
        {
          "label": "Cost of products sold",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "avgo:CostofProductsSold"
          ]
        },
        {
          "label": "Cost of subscriptions and services",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "avgo:CostofSubscriptionsandServices"
          ]
        },
        {
          "label": "Amortization of acquisition-related intangible assets",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "avgo:Amortizationofacquisitionrelatedintangibleassetscostofproductssold"
          ],
          "note": "Within cost of revenue"
        },
        {
          "label": "Restructuring charges",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "avgo:RestructuringChargesCostOfProductsSold"
          ],
          "note": "Within cost of revenue",
          "unusual": true
        },
        {
          "label": "Total cost of revenue",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:CostOfRevenue"
          ]
        },
        {
          "label": "Gross margin",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:GrossProfit"
          ]
        },
        {
          "label": "Research and development",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:ResearchAndDevelopmentExpense"
          ]
        },
        {
          "label": "Selling, general and administrative",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:SellingGeneralAndAdministrativeExpense"
          ]
        },
        {
          "label": "Amortization of acquisition-related intangible assets",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "avgo:Amortizationofacquisitionrelatedintangibleassetsoperatingexpenses"
          ],
          "note": "Within operating expenses"
        },
        {
          "label": "Restructuring and other charges",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:RestructuringSettlementAndImpairmentProvisions"
          ],
          "note": "Earlier label: Restructuring, impairment and disposal charges",
          "unusual": true,
          "pdf": [
            {
              "labels": [
                "Restructuring and other charges",
                "Restructuring, impairment and disposal charges"
              ]
            }
          ]
        },
        {
          "label": "Total operating expenses",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:OperatingExpenses"
          ]
        },
        {
          "label": "Operating income",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:OperatingIncomeLoss"
          ]
        },
        {
          "label": "Interest expense",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:InterestExpense",
            "us-gaap:InterestExpenseNonoperating"
          ]
        },
        {
          "label": "Other income, net",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:OtherNonoperatingIncomeExpense"
          ],
          "note": "Earlier label: Other income (expense), net",
          "pdf": [
            {
              "labels": [
                "Other income, net",
                "Other income (expense), net"
              ]
            }
          ]
        },
        {
          "label": "Income before income taxes",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"
          ],
          "note": "FY24-FY25 filings label it Income from continuing operations before income taxes",
          "pdf": [
            {
              "labels": [
                "Income before income taxes",
                "Income from continuing operations before income taxes",
                "Income (loss) from continuing operations before income taxes"
              ]
            }
          ]
        },
        {
          "label": "Provision for income taxes",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:IncomeTaxExpenseBenefit"
          ],
          "note": "Earlier labels: Provision for (benefit from) income taxes",
          "pdf": [
            {
              "labels": [
                "Provision for income taxes",
                "Provision for (benefit from) income taxes",
                "Benefit from income taxes"
              ]
            }
          ]
        },
        {
          "label": "Income from continuing operations",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:IncomeLossFromContinuingOperationsIncludingPortionAttributableToNoncontrollingInterest"
          ],
          "note": "Presented through the FY25 10-K",
          "pdf": [
            {
              "labels": [
                "Income from continuing operations",
                "Income (loss) from continuing operations"
              ]
            }
          ]
        },
        {
          "label": "Loss from discontinued operations, net of income taxes",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:IncomeLossFromDiscontinuedOperationsNetOfTax"
          ],
          "note": "Presented through the FY25 10-K",
          "unusual": true,
          "pdf": [
            {
              "labels": [
                "Loss from discontinued operations, net of income taxes",
                "Income from discontinued operations, net of income taxes",
                "Income (loss) from discontinued operations, net of income taxes"
              ]
            }
          ]
        },
        {
          "label": "Net income",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:ProfitLoss"
          ],
          "pdf": [
            {
              "labels": [
                "Net income",
                "Net income (loss)"
              ]
            }
          ]
        },
        {
          "label": "Dividends on preferred stock",
          "kind": "flow",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:PreferredStockDividendsIncomeStatementImpact"
          ],
          "note": "Presented through the FY24 10-K"
        },
        {
          "label": "Net income attributable to common stock",
          "kind": "flow",
          "bold": true,
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic"
          ],
          "note": "Presented through the FY24 10-K"
        },
        {
          "label": "Basic income per share:",
          "kind": "header"
        },
        {
          "label": "Income per share from continuing operations",
          "kind": "eps",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:IncomeLossFromContinuingOperationsPerBasicShare"
          ],
          "note": "Presented FY24-FY25. The FY25 10-K prints these lines but does not tag them in XBRL, so FY25 annual is left empty.",
          "pdf": [
            {
              "labels": [
                "Income per share from continuing operations",
                "Income (loss) per share from continuing operations"
              ],
              "context": "^basic"
            }
          ]
        },
        {
          "label": "Loss per share from discontinued operations",
          "kind": "eps",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:IncomeLossFromDiscontinuedOperationsNetOfTaxPerBasicShare"
          ],
          "note": "Presented FY24-FY25. The FY25 10-K prints these lines but does not tag them in XBRL, so FY25 annual is left empty.",
          "pdf": [
            {
              "labels": [
                "Loss per share from discontinued operations",
                "Income per share from discontinued operations"
              ],
              "context": "^basic"
            }
          ]
        },
        {
          "label": "Net income per share",
          "kind": "eps",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:EarningsPerShareBasic"
          ],
          "note": "FY26 10-Qs label it Net income per share: Basic",
          "bold": true,
          "pdf": [
            {
              "labels": [
                "Basic"
              ],
              "context": "^(?!weighted).*per share"
            },
            {
              "labels": [
                "Net income per share",
                "Net income (loss) per share"
              ],
              "context": "^basic"
            }
          ]
        },
        {
          "label": "Diluted income per share:",
          "kind": "header"
        },
        {
          "label": "Income per share from continuing operations",
          "kind": "eps",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:IncomeLossFromContinuingOperationsPerDilutedShare"
          ],
          "note": "Presented FY24-FY25. The FY25 10-K prints these lines but does not tag them in XBRL, so FY25 annual is left empty.",
          "pdf": [
            {
              "labels": [
                "Income per share from continuing operations",
                "Income (loss) per share from continuing operations"
              ],
              "context": "^diluted"
            }
          ]
        },
        {
          "label": "Loss per share from discontinued operations",
          "kind": "eps",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:IncomeLossFromDiscontinuedOperationsNetOfTaxPerDilutedShare"
          ],
          "note": "Presented FY24-FY25. The FY25 10-K prints these lines but does not tag them in XBRL, so FY25 annual is left empty.",
          "pdf": [
            {
              "labels": [
                "Loss per share from discontinued operations",
                "Income per share from discontinued operations"
              ],
              "context": "^diluted"
            }
          ]
        },
        {
          "label": "Net income per share",
          "kind": "eps",
          "pages": [
            "IS"
          ],
          "tags": [
            "us-gaap:EarningsPerShareDiluted"
          ],
          "note": "FY26 10-Qs label it Net income per share: Diluted",
          "bold": true,
          "pdf": [
            {
              "labels": [
                "Diluted"
              ],
              "context": "^(?!weighted).*per share"
            },
            {
              "labels": [
                "Net income per share",
                "Net income (loss) per share"
              ],
              "context": "^diluted"
            }
          ]
        },
        {
          "label": "Weighted-average shares used in per share calculations:",
          "kind": "header"
        },
        {
          "label": "Basic",
          "kind": "shares",
          "pages": [
            "IS",
            "EPS"
          ],
          "tags": [
            "us-gaap:WeightedAverageNumberOfSharesOutstandingBasic"
          ],
          "note": "FY26 values from the Net Income Per Share note (not tagged on the statement page)",
          "pdf": [
            {
              "labels": [
                "Basic"
              ],
              "context": "^weighted"
            }
          ]
        },
        {
          "label": "Diluted",
          "kind": "shares",
          "pages": [
            "IS",
            "EPS"
          ],
          "tags": [
            "us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding"
          ],
          "note": "FY26 values from the Net Income Per Share note (not tagged on the statement page)",
          "pdf": [
            {
              "labels": [
                "Diluted"
              ],
              "context": "^weighted"
            }
          ]
        }
      ]
    },
    {
      "name": "BALANCE SHEET",
      "rows": [
        {
          "label": "Cash and cash equivalents",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:CashAndCashEquivalentsAtCarryingValue"
          ]
        },
        {
          "label": "Trade accounts receivable, net",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:AccountsReceivableNetCurrent"
          ]
        },
        {
          "label": "Inventory",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:InventoryNet"
          ]
        },
        {
          "label": "Other current assets",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:OtherAssetsCurrent"
          ]
        },
        {
          "label": "Total current assets",
          "kind": "instant",
          "bold": true,
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:AssetsCurrent"
          ]
        },
        {
          "label": "Property, plant and equipment, net",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:PropertyPlantAndEquipmentNet"
          ]
        },
        {
          "label": "Goodwill",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:Goodwill"
          ]
        },
        {
          "label": "Intangible assets, net",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:IntangibleAssetsNetExcludingGoodwill"
          ]
        },
        {
          "label": "Other long-term assets",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:OtherAssetsNoncurrent"
          ]
        },
        {
          "label": "Total assets",
          "kind": "instant",
          "bold": true,
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:Assets"
          ]
        },
        {
          "label": "Accounts payable",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:AccountsPayableCurrent"
          ]
        },
        {
          "label": "Employee compensation and benefits",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:EmployeeRelatedLiabilitiesCurrent"
          ]
        },
        {
          "label": "Short-term debt",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:DebtCurrent",
            "us-gaap:LongTermDebtAndCapitalLeaseObligationsCurrent",
            "us-gaap:LongTermDebtCurrent"
          ],
          "note": "Same balance sheet line; labeled Current portion of long-term debt through FY24, Short-term debt from FY25 (commercial paper added). Tag changed with the label.",
          "pdf": [
            {
              "labels": [
                "Short-term debt",
                "Current portion of long-term debt"
              ]
            }
          ]
        },
        {
          "label": "Other current liabilities",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:OtherLiabilitiesCurrent"
          ]
        },
        {
          "label": "Total current liabilities",
          "kind": "instant",
          "bold": true,
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:LiabilitiesCurrent"
          ]
        },
        {
          "label": "Long-term debt",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:LongTermDebtAndCapitalLeaseObligations",
            "us-gaap:LongTermDebtNoncurrent"
          ],
          "note": "XBRL tag changed in 2Q22; same line and label"
        },
        {
          "label": "Other long-term liabilities",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:OtherLiabilitiesNoncurrent"
          ]
        },
        {
          "label": "Total liabilities",
          "kind": "instant",
          "bold": true,
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:Liabilities"
          ]
        },
        {
          "label": "Preferred stock dividend obligation",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "avgo:TemporaryEquityPreferredStockDividendObligation"
          ],
          "note": "Presented through the FY22 10-K (mandatory convertible preferred converted Sept 2022)"
        },
        {
          "label": null,
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:PreferredStockValue"
          ],
          "note": "Label taken verbatim from the latest balance sheet; it embeds share counts",
          "pdf": [
            {
              "prefixes": [
                "Preferred stock, $0.001 par value"
              ]
            }
          ]
        },
        {
          "label": null,
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:CommonStockValue"
          ],
          "note": "Label taken verbatim from the latest balance sheet; it embeds share counts",
          "pdf": [
            {
              "prefixes": [
                "Common stock, $0.001 par value"
              ]
            }
          ]
        },
        {
          "label": "Additional paid-in capital",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:AdditionalPaidInCapital"
          ]
        },
        {
          "label": "Retained earnings",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:RetainedEarningsAccumulatedDeficit"
          ],
          "pdf": [
            {
              "labels": [
                "Retained earnings",
                "Retained earnings (accumulated deficit)"
              ]
            }
          ]
        },
        {
          "label": "Accumulated other comprehensive income",
          "kind": "instant",
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:AccumulatedOtherComprehensiveIncomeLossNetOfTax"
          ],
          "pdf": [
            {
              "labels": [
                "Accumulated other comprehensive income",
                "Accumulated other comprehensive loss",
                "Accumulated other comprehensive income (loss)"
              ]
            }
          ]
        },
        {
          "label": "Total stockholders’ equity",
          "kind": "instant",
          "bold": true,
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"
          ]
        },
        {
          "label": "Total liabilities and equity",
          "kind": "instant",
          "bold": true,
          "pages": [
            "BS"
          ],
          "tags": [
            "us-gaap:LiabilitiesAndStockholdersEquity"
          ],
          "pdf": [
            {
              "labels": [
                "Total liabilities and equity",
                "Total liabilities and stockholders' equity"
              ]
            }
          ]
        }
      ]
    },
    {
      "name": "CASH FLOW STATEMENT",
      "rows": [
        {
          "label": "Net income",
          "kind": "flow",
          "bold": true,
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProfitLoss"
          ],
          "pdf": [
            {
              "labels": [
                "Net income",
                "Net income (loss)"
              ]
            }
          ]
        },
        {
          "label": "Amortization of intangible and right-of-use assets",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "avgo:Amortizationofintangibleandrightofuseassets"
          ]
        },
        {
          "label": "Depreciation",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:Depreciation"
          ]
        },
        {
          "label": "Stock-based compensation",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ShareBasedCompensation"
          ]
        },
        {
          "label": "Deferred taxes and other non-cash taxes",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "avgo:DeferredIncomeTaxesandOtherNoncashTaxExpense"
          ]
        },
        {
          "label": "Loss on debt extinguishment",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:GainsLossesOnExtinguishmentOfDebt"
          ],
          "unusual": true
        },
        {
          "label": "Unrealized gain on investments",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:UnrealizedGainLossOnInvestments"
          ],
          "unusual": true
        },
        {
          "label": "(Gain) loss on investments",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:GainLossOnInvestments"
          ],
          "unusual": true,
          "pdf": [
            {
              "labels": [
                "(Gain) loss on investments",
                "Gain on investments"
              ]
            }
          ]
        },
        {
          "label": "Non-cash restructuring, impairment and disposal charges",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:RestructuringCostsAndAssetImpairmentCharges"
          ],
          "unusual": true
        },
        {
          "label": "Non-cash interest expense",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:AmortizationOfFinancingCostsAndDiscounts"
          ]
        },
        {
          "label": "Other",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:OtherNoncashIncomeExpense"
          ],
          "pdf": [
            {
              "labels": [
                "Other"
              ],
              "context": "^adjustments"
            }
          ]
        },
        {
          "label": "Trade accounts receivable, net",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:IncreaseDecreaseInAccountsReceivable"
          ]
        },
        {
          "label": "Inventory",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:IncreaseDecreaseInInventories"
          ]
        },
        {
          "label": "Accounts payable",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:IncreaseDecreaseInAccountsPayable"
          ]
        },
        {
          "label": "Employee compensation and benefits",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:IncreaseDecreaseInEmployeeRelatedLiabilities"
          ]
        },
        {
          "label": "Other current assets and current liabilities",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:IncreaseDecreaseInOtherCurrentAssetsAndLiabilitiesNet"
          ]
        },
        {
          "label": "Other long-term assets and long-term liabilities",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:IncreaseDecreaseInOtherNoncurrentAssetsAndLiabilitiesNet"
          ]
        },
        {
          "label": "Net cash provided by operating activities",
          "kind": "flow",
          "bold": true,
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:NetCashProvidedByUsedInOperatingActivities"
          ]
        },
        {
          "label": "Acquisitions of businesses, net of cash acquired",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:PaymentsToAcquireBusinessesNetOfCashAcquired"
          ],
          "unusual": true,
          "pdf": [
            {
              "labels": [
                "Acquisitions of businesses, net of cash acquired",
                "Acquisition of business, net of cash acquired"
              ]
            }
          ]
        },
        {
          "label": "Proceeds from sale of business",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProceedsFromDivestitureOfBusinesses"
          ],
          "note": "FY25 10-K label: Proceeds from sales of businesses",
          "unusual": true,
          "pdf": [
            {
              "labels": [
                "Proceeds from sale of business",
                "Proceeds from sales of businesses"
              ]
            }
          ]
        },
        {
          "label": "Proceeds from disposals of property, plant and equipment",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProceedsFromSaleOfPropertyPlantAndEquipment"
          ]
        },
        {
          "label": "Purchases of property, plant and equipment",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:PaymentsToAcquirePropertyPlantAndEquipment"
          ]
        },
        {
          "label": "Purchases of investments",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:PaymentsToAcquireInvestments"
          ]
        },
        {
          "label": "Sales of investments",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProceedsFromSaleMaturityAndCollectionsOfInvestments"
          ],
          "pdf": [
            {
              "labels": [
                "Sales of investments",
                "Proceeds from sales of investments",
                "Proceeds from sale of investment",
                "Proceeds from sale of investments"
              ]
            }
          ]
        },
        {
          "label": "Other",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:PaymentsForProceedsFromOtherInvestingActivities"
          ],
          "pdf": [
            {
              "labels": [
                "Other"
              ],
              "context": "investing"
            }
          ]
        },
        {
          "label": "Net cash used in investing activities",
          "kind": "flow",
          "bold": true,
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:NetCashProvidedByUsedInInvestingActivities"
          ],
          "pdf": [
            {
              "labels": [
                "Net cash used in investing activities",
                "Net cash provided by (used in) investing activities",
                "Net cash provided by investing activities"
              ]
            }
          ]
        },
        {
          "label": "Proceeds from long-term borrowings",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProceedsFromIssuanceOfLongTermDebt"
          ]
        },
        {
          "label": "Payments on debt obligations",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:RepaymentsOfDebt"
          ],
          "note": "Earlier label: Repayment of debt",
          "pdf": [
            {
              "labels": [
                "Payments on debt obligations",
                "Repayment of debt"
              ]
            }
          ]
        },
        {
          "label": "Proceeds from commercial paper, net",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProceedsFromIssuanceOfCommercialPaper"
          ]
        },
        {
          "label": "Other borrowings, net",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProceedsFromRepaymentsOfOtherDebt"
          ]
        },
        {
          "label": "Payments of dividends",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:PaymentsOfDividends"
          ],
          "pdf": [
            {
              "labels": [
                "Payments of dividends",
                "Payment of dividends"
              ]
            }
          ]
        },
        {
          "label": "Repurchases of common stock - repurchase program",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:PaymentsForRepurchaseOfCommonStock"
          ]
        },
        {
          "label": "Shares repurchased for tax withholdings on vesting of equity awards",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:PaymentsRelatedToTaxWithholdingForShareBasedCompensation"
          ]
        },
        {
          "label": "Issuance of common stock",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProceedsFromIssuanceOfCommonStock"
          ]
        },
        {
          "label": "Other",
          "kind": "flow",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:ProceedsFromPaymentsForOtherFinancingActivities"
          ],
          "pdf": [
            {
              "labels": [
                "Other"
              ],
              "context": "financing"
            }
          ]
        },
        {
          "label": "Net cash used in financing activities",
          "kind": "flow",
          "bold": true,
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:NetCashProvidedByUsedInFinancingActivities"
          ],
          "note": "Label varies with sign: Net cash provided by (used in) financing activities",
          "pdf": [
            {
              "labels": [
                "Net cash used in financing activities",
                "Net cash provided by (used in) financing activities",
                "Net cash provided by financing activities"
              ]
            }
          ]
        },
        {
          "label": "Net change in cash and cash equivalents",
          "kind": "flow",
          "bold": true,
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect"
          ]
        },
        {
          "label": "Cash and cash equivalents at beginning of period",
          "kind": "cash_begin",
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
            "us-gaap:CashAndCashEquivalentsAtCarryingValue"
          ],
          "label_re": "beginning",
          "note": "Discrete quarters: beginning = prior quarter's ending cash (10-Qs show beginning of fiscal year)"
        },
        {
          "label": "Cash and cash equivalents at end of period",
          "kind": "cash_end",
          "bold": true,
          "pages": [
            "CF"
          ],
          "tags": [
            "us-gaap:CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
            "us-gaap:CashAndCashEquivalentsAtCarryingValue"
          ],
          "label_re": "end of"
        },
        {
          "label": "Supplemental disclosure of cash flow information:",
          "kind": "header"
        },
        {
          "label": "Cash paid for interest",
          "kind": "flow",
          "pages": [
            "CF",
            "SUPP"
          ],
          "tags": [
            "us-gaap:InterestPaidNet"
          ],
          "note": "10-K: cash flow statement; 10-Q: Supplemental Financial Information note",
          "pdf_pages": [
            "CF",
            "SUPP"
          ]
        },
        {
          "label": "Cash paid for income taxes",
          "kind": "flow",
          "pages": [
            "CF",
            "SUPP"
          ],
          "tags": [
            "us-gaap:IncomeTaxesPaidNet"
          ],
          "note": "10-K: cash flow statement; 10-Q: Supplemental Financial Information note",
          "pdf_pages": [
            "CF",
            "SUPP"
          ]
        }
      ]
    },
    {
      "name": "SEGMENT DATA",
      "rows": [
        {
          "label": "Net revenue by segment:",
          "kind": "header",
          "note": "Segment Information note"
        },
        {
          "label": "Semiconductor solutions",
          "kind": "flow",
          "pdf_pages": [
            "SEG"
          ],
          "pdf": [
            {
              "prefixes": [
                "Semiconductor solutions"
              ],
              "context": "^net revenue"
            },
            {
              "labels": [
                "Net revenue"
              ],
              "context": "^semiconductor solutions"
            }
          ],
          "check": "product"
        },
        {
          "label": "Infrastructure software",
          "kind": "flow",
          "pdf_pages": [
            "SEG"
          ],
          "pdf": [
            {
              "prefixes": [
                "Infrastructure software"
              ],
              "context": "^net revenue"
            },
            {
              "labels": [
                "Net revenue"
              ],
              "context": "^infrastructure software"
            }
          ],
          "check": "product"
        },
        {
          "label": "Total net revenue",
          "kind": "sum_total",
          "bold": true,
          "note": "=SUM of the segments above"
        },
        {
          "label": "Net revenue by region:",
          "kind": "header",
          "note": "Revenue from Contracts with Customers note, revenue by type and region (Total row of each grid)"
        },
        {
          "label": "Americas",
          "kind": "flow",
          "pdf_pages": [
            "GEO"
          ],
          "geo_col": 0,
          "check": "geo"
        },
        {
          "label": "Asia Pacific",
          "kind": "flow",
          "pdf_pages": [
            "GEO"
          ],
          "geo_col": 1,
          "check": "geo"
        },
        {
          "label": "Europe, the Middle East and Africa",
          "kind": "flow",
          "pdf_pages": [
            "GEO"
          ],
          "geo_col": 2,
          "check": "geo"
        },
        {
          "label": "Total",
          "kind": "sum_total",
          "bold": true,
          "note": "=SUM of the regions above"
        }
      ]
    }
  ],
  "not_included": [
    "Revenue and long-lived assets by country (United States, China incl. Hong Kong, Singapore, Taiwan, Other): 10-K only, annual",
    "Revenue reclassed amount (upfront license revenue moved from Subscriptions and services to Products for prior periods): a restatement disclosure, logged in the review log instead",
    "Customer concentration percentages and counts",
    "Remaining performance obligations: the tagged amount mixes total and firmly committed RPO across periods; add only if you want it",
    "Statements of comprehensive income and stockholders' equity"
  ],
  "deferred_sections": [
    {
      "name": "SEGMENT DATA",
      "rows": [
        {
          "label": "Net revenue:",
          "kind": "header"
        },
        {
          "label": "Semiconductor solutions",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsMember",
          "check": "product"
        },
        {
          "label": "Infrastructure software",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_InfrastructureSoftwareMember",
          "check": "product"
        },
        {
          "label": "Total net revenue",
          "kind": "flow",
          "bold": true,
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ]
        },
        {
          "label": "Operating income:",
          "kind": "header"
        },
        {
          "label": "Semiconductor solutions",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:OperatingIncomeLoss"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsMember"
        },
        {
          "label": "Infrastructure software",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:OperatingIncomeLoss"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_InfrastructureSoftwareMember"
        },
        {
          "label": "Unallocated expenses",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:OperatingIncomeLoss"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_UnallocatedExpensesMember",
          "note": "Single line in filings through 3Q25; from the FY25 10-K it is broken out below (shown as positive amounts)"
        },
        {
          "label": "Total operating income",
          "kind": "flow",
          "bold": true,
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:OperatingIncomeLoss"
          ]
        },
        {
          "label": "Semiconductor solutions:",
          "kind": "header",
          "note": "Segment expenses presented from the FY25 10-K (ASU 2023-07)"
        },
        {
          "label": "Cost of revenue",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "avgo:SemiconductorSolutionsCostOfRevenue"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsMember"
        },
        {
          "label": "Research and development",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "avgo:SemiconductorSolutionsResearchAndDevelopment"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsMember"
        },
        {
          "label": "Selling, general and administrative",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "avgo:SemiconductorSolutionsSellingGeneralAndAdministrative"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsMember"
        },
        {
          "label": "Infrastructure software:",
          "kind": "header"
        },
        {
          "label": "Cost of revenue",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "avgo:InfrastructureSoftwareCostOfRevenue"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_InfrastructureSoftwareMember"
        },
        {
          "label": "Research and development",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "avgo:InfrastructureSoftwareResearchAndDevelopment"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_InfrastructureSoftwareMember"
        },
        {
          "label": "Selling, general and administrative",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "avgo:InfrastructureSoftwareSellingGeneralAndAdministrative"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_InfrastructureSoftwareMember"
        },
        {
          "label": "Total:",
          "kind": "header"
        },
        {
          "label": "Cost of revenue",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:CostOfRevenue"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsAndInfrastructureSoftwareMember"
        },
        {
          "label": "Research and development",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:ResearchAndDevelopmentExpense"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsAndInfrastructureSoftwareMember"
        },
        {
          "label": "Selling, general and administrative",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:SellingGeneralAndAdministrativeExpense"
          ],
          "member": "us-gaap_StatementBusinessSegmentsAxis=avgo_SemiconductorSolutionsAndInfrastructureSoftwareMember"
        },
        {
          "label": "Unallocated expenses:",
          "kind": "header"
        },
        {
          "label": "Stock-based compensation",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:AllocatedShareBasedCompensationExpense"
          ]
        },
        {
          "label": "Amortization of acquisition-related intangible assets",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:AmortizationOfIntangibleAssets"
          ]
        },
        {
          "label": "Restructuring and other charges",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:RestructuringCostsAndAssetImpairmentCharges"
          ],
          "unusual": true
        },
        {
          "label": "Acquisition-related costs",
          "kind": "flow",
          "pages": [
            "SEG"
          ],
          "tags": [
            "us-gaap:BusinessCombinationAcquisitionRelatedCosts"
          ],
          "unusual": true
        },
        {
          "label": "Net revenue by region:",
          "kind": "header"
        },
        {
          "label": "Americas",
          "kind": "flow",
          "pages": [
            "REV"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ],
          "member": "srt_StatementGeographicalAxis=srt_AmericasMember",
          "check": "geo"
        },
        {
          "label": "Asia Pacific",
          "kind": "flow",
          "pages": [
            "REV"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ],
          "member": "srt_StatementGeographicalAxis=srt_AsiaPacificMember",
          "check": "geo"
        },
        {
          "label": "Europe, the Middle East and Africa",
          "kind": "flow",
          "pages": [
            "REV"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ],
          "member": "srt_StatementGeographicalAxis=us-gaap_EMEAMember",
          "check": "geo"
        },
        {
          "label": "Total net revenue",
          "kind": "flow",
          "bold": true,
          "pages": [
            "REV"
          ],
          "tags": [
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
          ]
        }
      ]
    },
    {
      "name": "OTHER REPORTED KPIs",
      "rows": [
        {
          "label": "Upfront license revenue",
          "kind": "flow",
          "pages": [
            "REV"
          ],
          "tags": [
            "avgo:UpfrontLicenseRevenue"
          ],
          "note": "Included within Products revenue. Disclosed from 1Q26; the FY25 10-K gives FY25 total ($7,800m) and FY24 ($4,601m) in text only",
          "unusual": true
        }
      ]
    }
  ],
  "source": "filings",
  "splits": [
    {
      "ratio": 10,
      "effective": "2024-07-12",
      "first_post_split_period_end": "2024-08-04",
      "note": "10-for-1 forward split effective July 12, 2024; the 3Q24 10-Q (quarter ended Aug 4, 2024) is the first post-split filing"
    }
  ],
  "revenue_tab": [
    {
      "revenue_header": "Revenue by Product Segment:",
      "placeholder": "Product Segment",
      "as_reported_header": "Net revenue by segment:"
    },
    {
      "revenue_header": "Revenue by Geographical Segment:",
      "placeholder": "Geographical Segment",
      "as_reported_header": "Net revenue by region:"
    }
  ]
}
`````
