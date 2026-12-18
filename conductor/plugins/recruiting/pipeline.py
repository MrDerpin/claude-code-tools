#!/usr/bin/env python3
"""Recruiting plugin data: reads Applications.md and Networking/Outreach Log.md and prints the pipeline as JSON.

Read-only. Same rules as Recruiting.app's pipeline view (Morning Brief Agent/app/viewer.html, renderPipeline):
firms match on the first word of the name, follow-ups are due 7+ days after the last email.
Usage: python3 -I pipeline.py <recruiting folder>
"""
import datetime, json, os, re, sys

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
APPLIED = {"Applied", "Interviewing", "Superday", "Offer", "Rejected", "Withdrawn"}
REPLIED_ST = {"Replied", "Call set", "Met", "Thanked"}


def read(p):
    try:
        with open(p, encoding="utf-8") as f: return f.read()
    except OSError: return ""


def md_tables(md):
    """-> [{section, rows:[{col: val}]}] for every markdown table, tagged with the nearest '## ' heading."""
    out, section, hdr, cur = [], "", None, None
    for line in md.split("\n"):
        if line.startswith("## "): section, hdr = line[3:].strip(), None; continue
        if not line.startswith("|"): hdr = None; continue
        cells = [c.strip() for c in re.sub(r"^\||\|$", "", line.strip()).split("|")]
        if hdr is None:
            hdr = cells; cur = {"section": section, "rows": []}; out.append(cur); continue
        if all(re.fullmatch(r"-*", c) for c in cells): continue
        cur["rows"].append({h: (cells[i] if i < len(cells) else "") for i, h in enumerate(hdr)})
    return out


def firm_name(s): return re.sub(r"\s*\(.*?\)", "", s or "").strip()
def firm_key(s):
    s = re.sub(r"[^a-z0-9. ]", "", re.sub(r"\(.*?\)", "", (s or "").lower())).strip()
    return s.split()[0] if s.split() else ""


def days_since(s):
    m = re.search(r"([A-Z][a-z]{2}) (\d+), (\d{4})", s or "")
    if not m or m.group(1) not in MON: return None
    d = datetime.date(int(m.group(3)), MON.index(m.group(1)) + 1, int(m.group(2)))
    return (datetime.date.today() - d).days


def link(cell, label=None):
    m = re.search(r"\[([^\]]+)\]\((https?:[^)]+)\)", cell or "")
    return {"label": label or m.group(1), "url": m.group(2)} if m else None


def is_replied(p): return (p.get("Replied") or "").startswith("Yes")
def is_warm(p): return p.get("Status") == "Warm" or is_replied(p) or p.get("Status") in REPLIED_ST


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else ""
    apps_p, out_p = os.path.join(folder, "Applications.md"), os.path.join(folder, "Networking", "Outreach Log.md")
    if not os.path.isfile(apps_p):
        print(json.dumps({"ok": False, "error": "Applications.md not found in the recruiting folder."})); return
    apps, outreach_md = read(apps_p), read(out_p)
    tabs = md_tables(apps)
    summer_t = next((t for t in tabs if re.search(r"summer", t["section"], re.I)), {"section": "Summer", "rows": []})
    summer = summer_t["rows"]
    coop_ts = [t for t in tabs if re.search(r"co-?op", t["section"], re.I)]
    coop = [r for t in coop_ts for r in t["rows"]]
    people = [r for t in md_tables(outreach_md) for r in t["rows"] if r.get("Name")]
    by_firm = {}
    for p in people: by_firm.setdefault(firm_key(p.get("Firm")), []).append(p)
    contacts = lambda r: by_firm.get(firm_key(r.get("Firm")), [])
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
        dates = [x for x in [r.get("Applied") and "Applied " + re.sub(r", \d{4}$", "", r["Applied"]),
                             r.get("Opened") and not r.get("Applied") and "Opened " + re.sub(r", \d{4}$", "", r["Opened"]),
                             r.get("Rounds")] if x]
        links = [l for l in [link(r.get("Careers page")), link(r.get("Cover letter"), "Cover letter")] if l]
        return {"firm": r.get("Firm", ""), "program": r.get("Program", ""), "status": r.get("Status", ""),
                "dates": " · ".join(dates), "notes": r.get("Notes", ""), "links": links,
                "contacts": [person(p) for p in contacts(r)]}

    groups = []
    for name, sts in [("Open", ["Open"]), ("Interviewing", ["Interviewing", "Superday"]), ("Offer", ["Offer"]),
                      ("Applied", ["Applied"]), ("Rejected", ["Rejected", "Withdrawn"])]:
        groups.append({"name": name, "status": sts[0], "rows": [card(r) for r in summer if r.get("Status") in sts]})

    now = datetime.date.today().month - 1
    not_open = [r for r in summer if r.get("Status") == "Not open"]
    months = sorted({r.get("Expected open") or "?" for r in not_open},
                    key=lambda m: (MON.index(m) - now) % 12 if m in MON else 99)
    no_months = [{"month": m, "firms": [dict(card(r), warm=any(is_warm(p) for p in contacts(r)))
                                        for r in not_open if (r.get("Expected open") or "?") == m]} for m in months]

    synced = re.search(r"^Last Outlook scan: (.*)$", outreach_md, re.M)
    print(json.dumps({
        "ok": True, "stats": stats, "attention": attn,
        "no_dates": sum(1 for p in reached if not p.get("Last emailed")),
        "outlook_synced": synced.group(1).strip() if synced else "",
        "summer_label": summer_t["section"], "summer_count": len(summer), "groups": groups, "not_open": no_months,
        "coop_label": coop_ts[0]["section"] if coop_ts else "", "coop": [card(r) for r in coop],
        "updated": max((os.path.getmtime(p) for p in (apps_p, out_p) if os.path.exists(p)), default=0),
    }))


if __name__ == "__main__":
    main()
