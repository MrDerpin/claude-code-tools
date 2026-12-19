#!/usr/bin/env python3
"""edgar_facts.py <TICKER|CIK> [--list [word]] [--concepts A,B] [--forms 10-K,10-Q] [--since 2023] [--all] [--json]: a US-listed company's reported numbers from SEC EDGAR's free XBRL data (only the ticker or company is sent); --list shows which concepts it reports (tag, label, unit, latest period), --concepts prints their values by period.

Use it for the standard figures (revenue, net income, shares, cash...) before reading a whole filing. Each value comes
with its period (start, end and length in days: ~91 = a quarter, ~365 = a year), the form and date of the filing it's
from, and the filing's accession number (cite it as "SEC EDGAR, <form> filed <date>"). A period reported in several
filings shows the latest one (a restated number), with "restated_from" holding the earlier value if it differs; --all
shows every filing. Companies that don't file with the SEC (most non-US listings) aren't there: use their filings.
Results are cached for a day in the temp folder. Set sec_user_agent in config.json to send your own contact with each
request, as the SEC asks of heavy users; by default it sends "Claude Dashboard model builder".
"""
import datetime, json, os, sys, tempfile, time, urllib.parse, urllib.request

FIXTURES = os.environ.get("EDGAR_FIXTURE_DIR")   # tests: saved answers instead of the network


def usage(msg=""):
    sys.exit((msg + "\n" if msg else "") + __doc__.splitlines()[0])


def agent():
    home = os.environ.get("CONDUCTOR_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(home, "config.json"), encoding="utf-8") as f: ua = (json.load(f) or {}).get("sec_user_agent")
    except (OSError, ValueError): ua = None
    return ua if isinstance(ua, str) and ua.strip() else "Claude Dashboard model builder"


def get_json(url, fixture):
    if FIXTURES:
        p = os.path.join(FIXTURES, fixture)
        if not os.path.isfile(p): sys.exit(f"No SEC company found ({fixture} missing).")
        with open(p, encoding="utf-8") as f: return json.load(f)
    req = urllib.request.Request(url, headers={"User-Agent": agent(), "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        sys.exit(f"SEC EDGAR answered {e.code} for {url.split('?')[0]}. Try again in a minute" + (", or set sec_user_agent in config.json." if e.code == 403 else "."))
    except Exception as e: sys.exit(f"Couldn't reach SEC EDGAR: {str(e)[:120]}")


def resolve(who):
    """(cik, name) for a ticker or CIK."""
    if who.isdigit(): return int(who), ""
    q = get_json("https://efts.sec.gov/LATEST/search-index?" + urllib.parse.urlencode({"keysTyped": who}), "search.json") or {}
    for h in (q.get("hits") or {}).get("hits") or []:
        src = h.get("_source") or {}
        if who.upper() in [t.strip().upper() for t in str(src.get("tickers", "")).split(",")]:
            return int(h["_id"]), str(src.get("entity", "")).split(" (")[0]
    sys.exit(f"No SEC company with the ticker {who.upper()}. Try its CIK number, or use its own filings if it isn't SEC-listed.")


def facts(cik):
    name = f"CIK{cik:010d}.json"
    cache = os.path.join(tempfile.gettempdir(), "edgar-facts", name)
    if not FIXTURES and os.path.isfile(cache) and time.time() - os.path.getmtime(cache) < 86400:
        try:
            with open(cache, encoding="utf-8") as f: return json.load(f)
        except (OSError, ValueError): pass   # cut off or unreadable: fetch again
    d = get_json(f"https://data.sec.gov/api/xbrl/companyfacts/{name}", name)
    if not d: sys.exit(f"SEC EDGAR has no XBRL data for CIK {cik} (it may not file 10-Ks and 10-Qs).")
    if not FIXTURES:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        tmp = f"{cache}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f)
        os.replace(tmp, cache)
    return d


def concepts(d):
    """{tag: (taxonomy, label, {unit: [facts]})} across us-gaap, ifrs-full, dei..."""
    out = {}
    for tax, tags in (d.get("facts") or {}).items():
        for tag, v in tags.items(): out.setdefault(tag, (tax, v.get("label") or "", v.get("units") or {}))
    return out


def days(f):
    try:
        return (datetime.date.fromisoformat(f["end"]) - datetime.date.fromisoformat(f["start"])).days + 1 if f.get("start") else 0
    except ValueError: return 0


def rows_for(tag, tax, label, units, forms, since, every):
    out = []
    for unit, fs in units.items():
        fs = [f for f in fs if (not forms or f.get("form") in forms) and (not since or str(f.get("end", ""))[:4] >= since)]
        groups = {}
        for f in fs: groups.setdefault((f.get("start", ""), f.get("end", "")), []).append(f)
        for (start, end), g in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            g.sort(key=lambda f: f.get("filed", ""))
            for f in (g if every else [g[-1]]):
                earlier = [x["val"] for x in g if x.get("filed", "") < f.get("filed", "") and x["val"] != f["val"]]
                out.append({"concept": tag, "taxonomy": tax, "label": label, "unit": unit, "start": start, "end": end,
                            "days": days(f), "value": f["val"], "form": f.get("form"), "filed": f.get("filed"),
                            "accn": f.get("accn"), "restated_from": earlier[0] if earlier and not every else None})
    return out


def main(argv):
    if not argv or argv[0].startswith("--"): usage()
    who, opts = argv[0], argv[1:]
    def val(flag):
        if flag not in opts: return ""
        i = opts.index(flag)
        return opts[i + 1] if i + 1 < len(opts) and not opts[i + 1].startswith("--") else ""
    cik, name = resolve(who)
    d = facts(cik)
    name = d.get("entityName") or name
    cs = concepts(d)
    as_json = "--json" in opts
    if "--list" in opts or "--concepts" not in opts:
        word = val("--list").lower()
        hits = []
        for tag, (tax, label, units) in sorted(cs.items()):
            if word and word not in tag.lower() and word not in label.lower(): continue
            for unit, fs in units.items():
                hits.append({"concept": tag, "taxonomy": tax, "label": label, "unit": unit, "values": len(fs),
                             "latest_end": max((f.get("end", "") for f in fs), default="")})
        if as_json: print(json.dumps({"company": name, "cik": cik, "concepts": hits}, indent=1)); return
        print(f"{name} (CIK {cik}): {len(hits)} concept{'s' if len(hits) != 1 else ''}" + (f" matching '{word}'" if word else ""))
        for h in hits: print(f"  {h['concept']} [{h['unit']}] {h['label']} · {h['values']} values, latest {h['latest_end']}")
        return
    wanted = [c.strip() for c in val("--concepts").split(",") if c.strip()]
    if not wanted: usage("--concepts needs a list, e.g. --concepts Revenues,NetIncomeLoss.")
    missing = [c for c in wanted if c not in cs]
    if missing: sys.exit(f"{name} doesn't report {', '.join(missing)}. Run with --list <word> to find the right concept.")
    forms = {f.strip() for f in val("--forms").split(",") if f.strip()}
    rows = []
    for c in wanted:
        tax, label, units = cs[c]
        rows += rows_for(c, tax, label, units, forms, val("--since"), "--all" in opts)
    if as_json: print(json.dumps({"company": name, "cik": cik, "rows": rows}, indent=1)); return
    print(f"{name} (CIK {cik}). Source: SEC EDGAR XBRL data, pulled {datetime.datetime.now():%Y-%m-%d %H:%M}.")
    for r in rows:
        extra = f" (restated from {r['restated_from']})" if r["restated_from"] is not None else ""
        print(f"  {r['concept']} {r['start'] or '…'} to {r['end']} ({r['days']}d): {r['value']} {r['unit']}{extra} · {r['form']} filed {r['filed']}")


if __name__ == "__main__":
    main(sys.argv[1:])
