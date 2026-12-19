#!/usr/bin/env python3
"""Recruiting plugin data: reads Applications.md and Networking/Outreach Log.md and prints the pipeline as JSON.

Read-only. Applications.md: every table under a '## ' heading containing "summer" is the summer pipeline, every table
under a "co-op" heading is the co-op list. The Outreach Log's tables list contacts (rows with a Name).
Rules: statuses match ignoring case and spacing; a row with no Status counts as Not open; contacts match a firm when
their normalized firm name equals or starts with the firm's (see firm_key); follow-ups are due 7+ days after the last
email. A cell that can't be parsed (a bad date, say) is just left as text. Missing files give an empty pipeline with a
`hint`; starter files are applications-template.md and outreach-log-template.md in this folder.
Usage: python3 -I pipeline.py <recruiting folder>
"""
import datetime, json, os, re, sys

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
# Application statuses, keyed by their normalized (lowercase, single-spaced) form.
APP_STATUS = {s.lower(): s for s in ["Open", "Not open", "Applied", "Interviewing", "Superday", "Offer", "Rejected",
                                      "Withdrawn"]}
APP_STATUS.update({"not yet open": "Not open", "not-open": "Not open", "closed": "Not open"})
APPLIED = {"Applied", "Interviewing", "Superday", "Offer", "Rejected", "Withdrawn"}
# Outreach statuses.
PEOPLE_STATUS = {s.lower(): s for s in ["Warm", "Reached out", "Replied", "Call set", "Met", "Thanked"]}
REPLIED_ST = {"Replied", "Call set", "Met", "Thanked"}
GROUPS = [("Open", ["Open"]), ("Interviewing", ["Interviewing", "Superday"]), ("Offer", ["Offer"]),
          ("Applied", ["Applied"]), ("Rejected", ["Rejected", "Withdrawn"])]
# Column names the script reads; a header that matches one ignoring case is renamed to it.
COLUMNS = ["Firm", "Program", "Status", "Expected open", "Opened", "Applied", "Rounds", "Careers page", "Cover letter",
           "Notes", "Name", "Role", "Coverage", "Last emailed", "Replied"]
COLS = {c.lower(): c for c in COLUMNS}


def read(p):
    """A file's text: UTF-8 (BOM allowed), else Latin-1, else '' if it can't be read."""
    try:
        with open(p, "rb") as f: raw = f.read()
    except OSError: return ""
    try: return raw.decode("utf-8-sig")
    except UnicodeDecodeError: return raw.decode("latin-1")


def split_row(line):
    """'| a | b \\| c |' -> ['a', 'b | c']: splits on unescaped pipes only, then unescapes."""
    s = line.strip()
    if s.startswith("|"): s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"): s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def md_tables(md):
    """-> [{section, rows:[{col: val}]}] for every markdown table, tagged with the nearest '## ' heading."""
    out, section, hdr, cur = [], "", None, None
    for line in md.splitlines():
        if line.startswith("## "): section, hdr = line[3:].strip(), None; continue
        if not line.lstrip().startswith("|"): hdr = None; continue
        cells = split_row(line)
        if hdr is None:
            hdr = [COLS.get(" ".join(c.split()).lower(), c) for c in cells]
            cur = {"section": section, "rows": []}; out.append(cur); continue
        if all(re.fullmatch(r":?-*:?", c) for c in cells): continue
        if not any(cells): continue   # a blank row
        cur["rows"].append({h: (cells[i] if i < len(cells) else "") for i, h in enumerate(hdr)})
    return out


def norm(s): return " ".join((s or "").split()).lower()
def app_status(r):
    """Canonical status of an application row: known ones by name (any case), '' -> Not open, else as written."""
    s = norm(r.get("Status"))
    return "Not open" if not s else APP_STATUS.get(s, " ".join(r.get("Status", "").split()))
def person_status(p):
    s = norm(p.get("Status"))
    return PEOPLE_STATUS.get(s, " ".join((p.get("Status") or "").split()))


def firm_name(s): return re.sub(r"\s*\(.*?\)", "", s or "").strip()
SUFFIXES = {"group", "inc", "llc", "co", "company"}
def firm_key(s):
    """Normalized firm name for matching: no parentheses, lowercase, '.' and "'" dropped, other punctuation as spaces,
    no leading 'the', no trailing group/inc/llc/co/company ('& Co' included). 'The Carlyle Group' -> 'carlyle'."""
    s = re.sub(r"\(.*?\)", " ", (s or "").lower())
    words = re.sub(r"[^a-z0-9 ]", " ", re.sub(r"[.'’]", "", s)).split()
    if words[:1] == ["the"]: words = words[1:]
    while len(words) > 1 and words[-1] in SUFFIXES: words.pop()
    return " ".join(words)
def same_firm(contact_firm, firm):
    """A contact belongs to a firm when the contact's firm key equals the firm's or starts with it as whole words."""
    c, f = firm_key(contact_firm), firm_key(firm)
    return bool(f) and (c == f or c.startswith(f + " "))


def month_num(name):
    n = (name or "").lower().rstrip(".")
    if len(n) >= 3:
        for i, m in enumerate(MONTHS):
            if m.startswith(n) or (n == "sept" and i == 8): return i + 1
    return None


def parse_date(s, today=None):
    """A date written as 'Sep 1, 2026', 'Sept 1 2026', 'September 1, 2026', '9/1/2026', '9/1/26', '2026-09-01', or
    'Sep 1' (this year, or last year if that's still ahead). None if there isn't one or it isn't a real date."""
    today = today or datetime.date.today()
    s = s or ""
    tries = []
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", s)
    if m: tries.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b", s)
    if m:
        y = int(m.group(3)); tries.append((y + 2000 if y < 100 else y, int(m.group(1)), int(m.group(2))))
    m = next((m for m in re.finditer(r"\b([A-Za-z]{3,9})\.? (\d{1,2})(?:st|nd|rd|th)?(?:,? (\d{4}))?\b", s)
              if month_num(m.group(1))), None)
    if m:
        mo, d = month_num(m.group(1)), int(m.group(2))
        if m.group(3): tries.append((int(m.group(3)), mo, d))
        else:
            try: tries.append((today.year - (datetime.date(today.year, mo, d) > today), mo, d))
            except ValueError: pass
    for y, mo, d in tries:
        try: return datetime.date(y, mo, d)
        except ValueError: continue
    return None


def days_since(s):
    d = parse_date(s)
    return (datetime.date.today() - d).days if d else None


def short_date(s):
    """'Sep 1, 2026' -> 'Sep 1' when it parses; otherwise the text as written."""
    d = parse_date(s)
    return f"{MON[d.month - 1]} {d.day}" if d else (s or "").strip()


URL = r"https?://(?:[^\s()<>\[\]]|\([^\s()<>]*\))+"   # parentheses allowed when balanced: Carlyle_(company)


def link(cell, label=None, bare="Link"):
    """A markdown link [text](url) or a bare URL in a cell -> {label, url} (label: the given one, else the link's text,
    else `bare` for a bare URL), else None."""
    cell = cell or ""
    m = re.search(r"\[([^\]]+)\]\((" + URL + r")\)", cell)
    if m: return {"label": label or m.group(1), "url": m.group(2)}
    m = re.search(URL, cell)
    if m: return {"label": label or bare, "url": m.group(0).rstrip(".,;:!?")}
    return None


def is_replied(p): return norm(p.get("Replied")).startswith("yes")
def is_warm(p): return person_status(p) == "Warm" or is_replied(p) or person_status(p) in REPLIED_ST


def build(folder):
    apps_p, out_p = os.path.join(folder, "Applications.md"), os.path.join(folder, "Networking", "Outreach Log.md")
    missing = [n for n, p in (("Applications.md", apps_p), ("Networking/Outreach Log.md", out_p)) if not os.path.isfile(p)]
    hint = ""
    if missing:
        hint = (f"No {' or '.join(missing)} in your recruiting folder yet. Start {'them' if len(missing) > 1 else 'it'} "
                "from the Recruiting plugin's templates (or ask Claude to), and the pipeline fills in.")
    apps, outreach_md = read(apps_p), read(out_p)   # a missing file reads as '': an empty, valid pipeline
    tabs = md_tables(apps)
    summer_ts = [t for t in tabs if re.search(r"summer", t["section"], re.I)]
    summer = [r for t in summer_ts for r in t["rows"]]
    labels = list(dict.fromkeys(t["section"] for t in summer_ts))
    coop_ts = [t for t in tabs if re.search(r"co-?op", t["section"], re.I)]
    coop = [r for t in coop_ts for r in t["rows"]]
    for r in summer + coop: r["Status"] = app_status(r)
    people = [r for t in md_tables(outreach_md) for r in t["rows"] if r.get("Name")]
    for p in people: p["Status"] = person_status(p)
    contacts = lambda r: [p for p in people if same_firm(p.get("Firm"), r.get("Firm"))]
    count = lambda rows, *st: sum(1 for r in rows if r.get("Status") in st)
    reached = [p for p in people if p.get("Status") != "Warm"]
    replied = [p for p in reached if is_replied(p) or p.get("Status") in REPLIED_ST]

    stats = [["Applied", count(summer, *APPLIED)], ["Waiting", count(summer, "Applied")],
             ["Interviewing", count(summer, "Interviewing", "Superday")], ["Offers", count(summer, "Offer")],
             ["Rejected", count(summer, "Rejected")], ["Open, not applied", count(summer, "Open")],
             ["People contacted", len(reached)], ["Replied", len(replied)]]

    attn = []
    for r in summer:
        if r.get("Status") == "Open":
            attn.append({"tag": "Apply", "title": r.get("Firm", ""), "detail": r.get("Program", ""), "notes": r.get("Notes", "")})
    for p in people:
        if p.get("Status") == "Call set":
            attn.append({"tag": "Call", "title": p.get("Name", ""), "detail": firm_name(p.get("Firm")), "notes": p.get("Notes", "")})
    for p in reached:
        d = days_since(p.get("Last emailed"))
        if p.get("Status") == "Reached out" and not is_replied(p) and (d or 0) >= 7:
            attn.append({"tag": "Follow up", "title": p.get("Name", ""), "detail": firm_name(p.get("Firm")),
                         "notes": f"Last emailed {p.get('Last emailed')}, {d} days ago"})

    def person(p):
        return {"name": p.get("Name", ""), "role": p.get("Role") or p.get("Coverage") or "", "status": p.get("Status", ""),
                "last_emailed": p.get("Last emailed", ""), "warm": p.get("Status") == "Warm", "replied": is_replied(p)}

    def card(r):
        dates = [x for x in [r.get("Applied") and "Applied " + short_date(r["Applied"]),
                             r.get("Opened") and not r.get("Applied") and "Opened " + short_date(r["Opened"]),
                             r.get("Rounds")] if x]
        links = [l for l in [link(r.get("Careers page"), bare="Careers page"),
                             link(r.get("Cover letter"), "Cover letter")] if l]
        return {"firm": r.get("Firm", ""), "program": r.get("Program", ""), "status": r.get("Status", ""),
                "dates": " · ".join(dates), "notes": r.get("Notes", ""), "links": links,
                "contacts": [person(p) for p in contacts(r)]}

    groups = [{"name": name, "status": sts[0], "rows": [card(r) for r in summer if r.get("Status") in sts]}
              for name, sts in GROUPS]
    known = {s for _, sts in GROUPS for s in sts} | {"Not open"}
    other = [card(r) for r in summer if r.get("Status") not in known]
    if other: groups.append({"name": "Other", "status": "Other", "rows": other})   # statuses we don't know, as written

    now = datetime.date.today().month - 1
    def exp_month(r):
        n = month_num((r.get("Expected open") or "").split(" ")[0])
        return MON[n - 1] if n else ((r.get("Expected open") or "").strip() or "?")
    not_open = [r for r in summer if r.get("Status") == "Not open"]
    months = sorted({exp_month(r) for r in not_open}, key=lambda m: ((MON.index(m) - now) % 12, m) if m in MON else (99, m))
    no_months = [{"month": m, "firms": [dict(card(r), warm=any(is_warm(p) for p in contacts(r)))
                                        for r in not_open if exp_month(r) == m]} for m in months]

    synced = re.search(r"^Last Outlook scan: (.*)$", outreach_md, re.M)
    return {
        "ok": True, "stats": stats, "attention": attn,
        "no_dates": sum(1 for p in reached if not p.get("Last emailed")),
        "outlook_synced": synced.group(1).strip() if synced else "",
        "summer_label": " / ".join(labels) if labels else "Summer", "summer_count": len(summer), "groups": groups,
        "not_open": no_months,
        "coop_label": coop_ts[0]["section"] if coop_ts else "", "coop": [card(r) for r in coop],
        "updated": max((os.path.getmtime(p) for p in (apps_p, out_p) if os.path.exists(p)), default=0),
        "hint": hint,
    }


def main():
    print(json.dumps(build(sys.argv[1] if len(sys.argv) > 1 else "")))


if __name__ == "__main__":
    main()
