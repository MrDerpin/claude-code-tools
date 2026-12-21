#!/usr/bin/env python3
"""edgar_facts.py <TICKER|CIK> [--list [word] | --concepts A,B | --company | --segments] [--forms 10-K,10-Q] [--since 2021] [--all] [--json]: a US-listed company's reported numbers from SEC EDGAR's free XBRL data (only the ticker or company is sent); --list shows which concepts it reports, --concepts prints their values by period, --company the name, ticker and exchange, --segments the numbers by segment or region.

Use it for the standard figures (revenue, net income, shares, cash...) before reading a whole filing. Each value comes
with its period (start, end and length in days: ~91 = a quarter, ~365 = a year), the form and date of the filing it's
from, and the filing's accession number (cite it as "SEC EDGAR, <form> filed <date>"). A period reported in several
filings shows the latest one (a restated number), with "restated_from" holding the earlier value if it differs; --all
shows every filing. Companies that don't file with the SEC (most non-US listings) aren't there: use their filings.
Only annual and quarterly reports count (10-K, 10-Q, 20-F, 40-F and amendments), not 8-Ks or prospectuses, unless
--forms says otherwise. Results are cached for a day in the temp folder.

--company: the company's name, tickers, exchanges and fiscal year end (for the model's title and ticker cells).
--segments [--concepts A,B] [--since 2021] [--forms 10-K] [--axes all]: numbers broken out by segment, product or region, read from the
filings themselves (the summary data above has company totals only). Default concepts: revenue and operating income.
Each row adds the axis (StatementBusinessSegmentsAxis, ProductOrServiceAxis, StatementGeographicalAxis...) and member
("iPhone", "Americas"); other breakdowns (restatements, eliminations, customers) are left out unless --axes all. A 10-K gives annual segment numbers, a 10-Q the quarter and year to date; a fourth quarter is the
annual figure minus the first three. Downloading filings needs your SEC contact, because the SEC asks anyone doing that
to say who they are: `conductor settings set sec_user_agent "Your Name you@example.com"` (sent with every SEC request,
nowhere else). Without it, --segments stops and says so; the other options send "Claude Dashboard model builder".
"""
import datetime, json, os, re, sys, tempfile, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
MAX_RESPONSE = 200 * 2**20   # bytes; the biggest XBRL instances are tens of MB (security audit, 2026-12-20)

FIXTURES = os.environ.get("EDGAR_FIXTURE_DIR")   # tests: saved answers instead of the network


def usage(msg=""):
    sys.exit((msg + "\n" if msg else "") + __doc__.splitlines()[0])


DEFAULT_UA = "Claude Dashboard model builder"
# Annual and quarterly reports (and their amendments). The summary data also carries numbers from 8-Ks and prospectuses
# (recast or pro forma figures); left in, a later 8-K would win over the audited 10-K. --forms changes this.
PERIODIC = {"10-K", "10-K/A", "10-Q", "10-Q/A", "20-F", "20-F/A", "40-F", "40-F/A"}
# Breakdowns that are segments, products or regions. Others (restatement "as previously reported", eliminations,
# ranges, customers) would read as a segment and mislead; --axes all shows them.
SEGMENT_AXES = {"StatementBusinessSegmentsAxis", "ProductOrServiceAxis", "StatementGeographicalAxis", "SegmentReportingInformationBySegmentAxis"}


def contact():
    """The user's own SEC contact (config sec_user_agent), or "" if unset."""
    home = os.environ.get("CONDUCTOR_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(home, "config.json"), encoding="utf-8") as f: ua = (json.load(f) or {}).get("sec_user_agent")
    except (OSError, ValueError): ua = None
    return ua.strip() if isinstance(ua, str) and ua.strip() else ""


def agent(): return contact() or DEFAULT_UA


def fetch(url, fixture, binary=False):
    """The bytes (or parsed JSON) at url; None on 404. Tests read EDGAR_FIXTURE_DIR/<fixture> instead."""
    if FIXTURES:
        p = os.path.join(FIXTURES, fixture)
        if not os.path.isfile(p): return None
        with open(p, "rb") as f: data = f.read()
        return data if binary else json.loads(data.decode("utf-8"))
    req = urllib.request.Request(url, headers={"User-Agent": agent(), "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: data = r.read(MAX_RESPONSE + 1)
        if len(data) > MAX_RESPONSE: sys.exit(f"SEC EDGAR sent more than {MAX_RESPONSE // 2**20} MB for {url.split('?')[0]}; stopped.")
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        sys.exit(f"SEC EDGAR answered {e.code} for {url.split('?')[0]}. Try again in a minute" + (
            ", or set your SEC contact: conductor settings set sec_user_agent \"Your Name you@example.com\"." if e.code == 403 else "."))
    except Exception as e: sys.exit(f"Couldn't reach SEC EDGAR: {str(e)[:120]}")
    if binary: return data
    try: return json.loads(data.decode("utf-8"))
    except ValueError: sys.exit(f"SEC EDGAR sent something that isn't data for {url.split('?')[0]} (maybe a busy page). Try again in a minute.")


def get_json(url, fixture):
    return fetch(url, fixture)


def cached(name, max_age, make, valid=lambda data: True):
    """make() through a cache file in the temp folder (written atomically; a cut-off file is fetched again). Only data
    that passes valid() is cached, so a busy or error page is never kept as a filing."""
    path = os.path.join(tempfile.gettempdir(), "edgar-facts", name)
    if not FIXTURES and os.path.isfile(path) and (max_age is None or time.time() - os.path.getmtime(path) < max_age):
        try:
            with open(path, "rb") as f: return f.read()
        except OSError: pass
    data = make()
    if data is not None and not FIXTURES and valid(data):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = f"{path}.{os.getpid()}.tmp"
            with open(tmp, "wb") as f: f.write(data)
            os.replace(tmp, path)
        except OSError: pass   # no cache this time; the data is still good
    return data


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


def submissions(cik):
    """The company's filing list and details (name, tickers, exchanges, fiscal year end): data.sec.gov/submissions."""
    name = f"CIK{cik:010d}.json"
    data = cached("submissions-" + name, 86400,
                  lambda: fetch(f"https://data.sec.gov/submissions/{name}", "submissions-" + name, binary=True))
    if not data: sys.exit(f"SEC EDGAR has no filings listed for CIK {cik}.")
    try: return json.loads(data.decode("utf-8"))
    except ValueError: sys.exit("SEC EDGAR sent a filing list that couldn't be read. Try again in a minute.")


def company_info(cik, sub):
    fye = str(sub.get("fiscalYearEnd") or "")
    month = datetime.date(2000, int(fye[:2]), 1).strftime("%B") if len(fye) == 4 and fye[:2].isdigit() and 1 <= int(fye[:2]) <= 12 else ""
    return {"company": sub.get("name") or "", "cik": cik, "tickers": sub.get("tickers") or [], "exchanges": sub.get("exchanges") or [],
            "fiscal_year_end": f"{month} {int(fye[2:])}" if month and fye[2:].isdigit() else fye, "industry": sub.get("sicDescription") or ""}


SEGMENT_DEFAULT = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax",
                   "SalesRevenueNet", "GrossProfit", "OperatingIncomeLoss"]
XBRLI, XBRLDI, LINK, XLINK = ("{http://www.xbrl.org/2003/instance}", "{http://xbrl.org/2006/xbrldi}",
                              "{http://www.xbrl.org/2003/linkbase}", "{http://www.w3.org/1999/xlink}")


def local(qname): return qname.split("}")[-1].split(":")[-1]


def humanize(member):
    """'aapl:IPhoneMember' -> 'IPhone' (used when the filing's labels aren't available)."""
    m = local(member)
    return re.sub(r"(Segment)?Member$", "", m) or m


def _has_dtd(xml):
    """A DOCTYPE or ENTITY anywhere (a long comment could push one past the first 4 KB): XBRL never has one."""
    return re.search(rb"<!(?i:doctype|entity)", xml) is not None


def parse_instance(xml):
    """[(concept, axis, member qname, start, end, value, unit)] for facts broken out by exactly one dimension."""
    if _has_dtd(xml): return []   # XBRL never needs one; refuse entity tricks
    try: root = ET.fromstring(xml)
    except ET.ParseError: return []
    ctx = {}
    for c in root.iter(XBRLI + "context"):
        dims = [(local(m.get("dimension", "")), (m.text or "").strip()) for m in c.iter(XBRLDI + "explicitMember")]
        # since 2024 (ASU 2023-07) a segment's numbers often also carry ConsolidationItemsAxis = OperatingSegmentsMember
        dims = [d for d in dims if not (d[0] == "ConsolidationItemsAxis" and local(d[1]) == "OperatingSegmentsMember")]
        if len(dims) != 1 or list(c.iter(XBRLDI + "typedMember")): continue
        per = c.find(XBRLI + "period")
        if per is None: continue
        start, end, inst = (per.findtext(XBRLI + k) for k in ("startDate", "endDate", "instant"))
        ctx[c.get("id")] = (dims[0][0], dims[0][1], (start or "").strip(), (end or inst or "").strip())
    out = []
    for el in root:
        ref = el.get("contextRef")
        if ref not in ctx or el.get("{http://www.w3.org/2001/XMLSchema-instance}nil") == "true": continue
        try: v = float((el.text or "").strip())
        except ValueError: continue
        axis, member, start, end = ctx[ref]
        out.append((local(el.tag), axis, member, start, end, int(v) if v.is_integer() else v, el.get("unitRef", "")))
    return out


def parse_labels(xml):
    """{member local name: label} from a filing's label linkbase (the terse label if there is one)."""
    if _has_dtd(xml): return {}
    try: root = ET.fromstring(xml)
    except ET.ParseError: return {}
    out = {}
    for lk in root.iter(LINK + "labelLink"):
        locs = {l.get(XLINK + "label"): l.get(XLINK + "href", "").split("#")[-1] for l in lk.iter(LINK + "loc")}
        labels = {}
        for lab in lk.iter(LINK + "label"):
            labels.setdefault(lab.get(XLINK + "label"), []).append((lab.get(XLINK + "role", ""), (lab.text or "").strip()))
        for arc in lk.iter(LINK + "labelArc"):
            concept = locs.get(arc.get(XLINK + "from"), "")
            name = concept.split("_", 1)[-1] if "_" in concept else concept
            opts = labels.get(arc.get(XLINK + "to"), [])
            best = next((t for r, t in opts if r.endswith("terseLabel")), None) or next((t for r, t in opts if r.endswith("/label")), None)
            if name.endswith("Member") and best: out[name] = re.sub(r" \[Member\]$", "", best)
    return out


def segments(cik, sub, wanted, forms, since, all_axes=False):
    """Segment rows from each 10-K/10-Q since `since`: the latest filing wins for a period, as in rows_for."""
    r = (sub.get("filings") or {}).get("recent") or {}
    filings = []
    for i, form in enumerate(r.get("form") or []):
        if form not in (forms or PERIODIC) or not str(r["reportDate"][i])[:4] >= since or not r.get("isXBRL", [1] * (i + 1))[i]: continue
        filings.append({"form": form, "accn": r["accessionNumber"][i], "filed": r["filingDate"][i], "doc": r["primaryDocument"][i]})
    filings.sort(key=lambda f: f["filed"])
    facts_, skipped, labels = {}, [], {}
    for n, f in enumerate(filings):
        # names from SEC's JSON become a URL and a cache file name: anything odd is skipped, never followed
        if not re.fullmatch(r"[0-9]+(-[0-9]+)*", str(f["accn"])) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._-]*", str(f["doc"])) or ".." in str(f["doc"]):
            skipped.append(f"{f['form']} filed {f['filed']} (unexpected file name)"); continue
        stem = os.path.splitext(f["doc"])[0]
        base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{f['accn'].replace('-', '')}/{stem}"
        def get(suffix, mark, f=f, base=base, stem=stem):
            name = f"{f['accn']}-{stem}{suffix}"
            def make():
                if not FIXTURES: time.sleep(0.15)   # the SEC allows 10 requests a second
                return fetch(base + suffix, name, binary=True)
            data = cached(name, None, make, lambda d: mark in d[:4096])   # a filing never changes
            return data if data and mark in data[:4096] else None
        xml = get("_htm.xml", b"xbrl")
        if not xml: skipped.append(f"{f['form']} filed {f['filed']}"); continue
        if n == len(filings) - 1 or not labels:
            lab = get("_lab.xml", b"linkbase")
            if lab: labels.update(parse_labels(lab))
        for concept, axis, member, start, end, v, unit in parse_instance(xml):
            if concept not in wanted: continue
            if not all_axes and axis not in SEGMENT_AXES and not axis.endswith("SegmentsAxis"): continue
            facts_.setdefault((concept, axis, member, start, end), []).append((f["filed"], v, unit, f))
    # a company that re-cuts its segments reports the period again under new members: per concept, axis and period,
    # only the members of the latest filing that reported it are kept (the old cut would add up twice)
    newest = {}
    for (concept, axis, member, start, end), g in facts_.items():
        for filed, _v, _u, f in g:
            k = (concept, axis, start, end)
            newest[k] = max(newest.get(k, ("", "")), (filed, f["accn"]))
    facts_ = {k: g for k, g in facts_.items() if max((x[0], x[3]["accn"]) for x in g) == newest[(k[0], k[1], k[3], k[4])]}
    rows = []
    for (concept, axis, member, start, end), g in sorted(facts_.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2], kv[0][4], kv[0][3])):
        g.sort(key=lambda x: x[0])
        filed, v, unit, f = g[-1]
        earlier = [x[1] for x in g if x[0] < filed and x[1] != v]
        rows.append({"concept": concept, "axis": axis, "member": local(member), "label": labels.get(local(member)) or humanize(member),
                     "start": start, "end": end, "days": days({"start": start, "end": end}), "value": v, "unit": unit,
                     "form": f["form"], "filed": filed, "accn": f["accn"], "restated_from": earlier[0] if earlier else None})
    return rows, skipped, len(filings)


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
        fs = [f for f in fs if f.get("form") in (forms or PERIODIC) and (not since or str(f.get("end", ""))[:4] >= since)]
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
    as_json = "--json" in opts
    forms = {f.strip() for f in val("--forms").split(",") if f.strip()}
    if "--company" in opts:
        info = company_info(cik, submissions(cik))
        if as_json: print(json.dumps(info, indent=1)); return
        print(f"{info['company']} (CIK {cik}): tickers {', '.join(info['tickers']) or 'none'}; exchanges {', '.join(info['exchanges']) or 'none'}; "
              f"fiscal year ends {info['fiscal_year_end'] or '?'}; {info['industry']}")
        return
    if "--segments" in opts:
        if "@" not in contact():
            sys.exit("Segment numbers come from the filings, and the SEC asks anyone downloading them to say who they are. "
                     "The user can set it once: conductor settings set sec_user_agent \"Their Name their@email.com\" "
                     "(sent only to the SEC). Until then, use filings the user gives you.")
        wanted = [c.strip() for c in val("--concepts").split(",") if c.strip()] or SEGMENT_DEFAULT
        since = val("--since") or str(datetime.date.today().year - 5)
        sub = submissions(cik)
        rows, skipped, n = segments(cik, sub, set(wanted), forms, since, val("--axes") == "all")
        name = sub.get("name") or name
        if as_json: print(json.dumps({"company": name, "cik": cik, "filings": n, "skipped": skipped, "rows": rows}, indent=1)); return
        print(f"{name} (CIK {cik}): {len(rows)} segment values from {n - len(skipped)} filings since {since}. Source: SEC EDGAR filings (XBRL).")
        if skipped: print(f"  No XBRL data found for: {', '.join(skipped)}")
        for r in rows:
            extra = f" (restated from {r['restated_from']})" if r["restated_from"] is not None else ""
            print(f"  {r['concept']} · {r['axis']} · {r['label']} {r['start'] or '…'} to {r['end']} ({r['days']}d): {r['value']} {r['unit']}{extra} · {r['form']} filed {r['filed']}")
        return
    d = facts(cik)
    name = d.get("entityName") or name
    cs = concepts(d)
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
