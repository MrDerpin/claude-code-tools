#!/usr/bin/env python3
"""quotes.py <TICKER> [TICKER ...] [--json]: price, currency, consensus mean price target, next-fiscal-year consensus EPS and EV/revenue for each ticker from Yahoo Finance (public data; only the tickers are sent); foreign listings use Yahoo suffixes like 2330.TW, 7203.T, VOD.L.

"Fwd FY" is the first fiscal year ending 3+ months from today. Prices may be intraday (US) or the last local close.
Cite it as "Yahoo Finance, <date/time>". There's no free forward EBITDA consensus, so no EV/EBITDA. Network errors
are reported per ticker; nothing is written.
"""
import datetime, http.cookiejar, json, re, sys, time, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


class Yahoo:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.crumb = ""

    def get(self, url):
        with self.op.open(urllib.request.Request(url, headers=UA), timeout=20) as r: return r.read().decode()

    def login(self):
        try: self.get("https://fc.yahoo.com")
        except Exception: pass   # it answers 404 but sets the cookie
        self.crumb = self.get("https://query2.finance.yahoo.com/v1/test/getcrumb").strip()

    def fetch(self, sym):
        if not re.fullmatch(r"[A-Z0-9.^=-]{1,15}", sym.upper()): raise ValueError(f"not a ticker: {sym!r}")
        sym = urllib.parse.quote(sym, safe=".^=-")
        chart = json.loads(self.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=1d"))
        qs = json.loads(self.get(f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{sym}"
                                 f"?modules=financialData,earningsTrend,defaultKeyStatistics&crumb={self.crumb}"))
        return chart, qs


def summarize(sym, chart, qs, today=None):
    """Pure: turns Yahoo's two answers into one row (tested offline)."""
    today = today or datetime.date.today()
    raw = lambda d, k: (d.get(k) or {}).get("raw") if isinstance(d, dict) and isinstance(d.get(k), dict) else None
    first = lambda d, k: ((((d or {}).get(k) or {}).get("result") or [None])[0] or {})   # Yahoo sends null for missing parts
    meta = first(chart, "chart").get("meta") or {}
    res = first(qs, "quoteSummary")
    fd, ks = res.get("financialData") or {}, res.get("defaultKeyStatistics") or {}
    trend = {t.get("period"): t for t in (res.get("earningsTrend") or {}).get("trend") or [] if isinstance(t, dict)}
    fwd = None
    for p in ("0y", "+1y"):
        t = trend.get(p)
        if t and t.get("endDate") and (datetime.date.fromisoformat(t["endDate"]) - today).days > 90: fwd = t; break
    eps = raw((fwd or {}).get("earningsEstimate", {}), "avg"); rev = raw((fwd or {}).get("revenueEstimate", {}), "avg")
    ev, price = raw(ks, "enterpriseValue"), meta.get("regularMarketPrice")
    q_ccy, f_ccy = meta.get("currency"), fd.get("financialCurrency")
    if price is None and eps is None and raw(fd, "targetMeanPrice") is None:
        return {"ticker": sym, "no_data": True, "note": "Yahoo has no data for it: check the symbol (foreign listings need a suffix like 7203.T)"}
    same = bool(q_ccy and f_ccy) and (q_ccy == f_ccy or (q_ccy == "GBp" and f_ccy == "GBP"))   # unknown currency: no ratios
    px = price / 100 if price and q_ccy == "GBp" else price  # pence quote vs pound estimates
    pe = round(px / eps, 1) if px and eps and eps > 0 and same else None
    odd = pe is not None and pe > 500  # a P/E this high almost always means a broken EPS value in the feed
    return {"ticker": sym, "price": price, "currency": q_ccy, "as_of": meta.get("regularMarketTime"),
            "pt_mean": raw(fd, "targetMeanPrice"), "analysts": raw(fd, "numberOfAnalystOpinions"),
            "fwd_fy_end": (fwd or {}).get("endDate"), "fwd_eps": eps, "fwd_eps_analysts": raw((fwd or {}).get("earningsEstimate", {}), "numberOfAnalysts"),
            "fwd_pe": pe if pe is not None and pe <= 500 else None,
            "fwd_ev_rev": round(ev / rev, 1) if ev and rev and same else None,
            "reporting_currency": f_ccy,
            "note": "; ".join(x for x in (
                "EPS looks broken in the feed (P/E over 500x): check another source" if odd else "",
                ("price in pence, estimates in pounds" if q_ccy == "GBp" and same else
                     "" if same or not (eps or rev) else
                     f"estimates are in {f_ccy}, the price in {q_ccy}: convert before comparing" if q_ccy and f_ccy else
                     "currency of the estimates unknown: no ratios")) if x)}


def main(argv):
    syms = [a.upper() for a in argv if not a.startswith("--")]
    if not syms: sys.exit(__doc__.splitlines()[0])
    y = Yahoo()
    try: y.login()
    except Exception as e: sys.exit(f"Couldn't reach Yahoo Finance: {e}")
    rows = []
    for s in syms:
        try: rows.append(summarize(s, *y.fetch(s)))
        except Exception as e: rows.append({"ticker": s, "error": str(e)[:120]})
        time.sleep(0.3)
    if "--json" in argv: print(json.dumps(rows, indent=1)); return
    print(f"Source: Yahoo Finance, pulled {datetime.datetime.now():%Y-%m-%d %H:%M} local time.")
    for r in rows:
        if "error" in r: print(f"  {r['ticker']}: couldn't fetch ({r['error']})"); continue
        if r.get("no_data"): print(f"  {r['ticker']}: no data ({r['note']})"); continue
        f = lambda v, p="{:,.2f}": (("{:.3g}" if p == "{:,.2f}" and 0 < abs(v) < 0.1 else p).format(v)
                                    if isinstance(v, (int, float)) else "–")
        print(f"  {r['ticker']}: {f(r['price'])} {r['currency']}  PT {f(r['pt_mean'])} ({r['analysts'] or 0} analysts)  "
              f"FY {r['fwd_fy_end'] or '?'}: EPS {f(r['fwd_eps'])}  P/E {f(r['fwd_pe'], '{:.1f}x')}  EV/Rev {f(r['fwd_ev_rev'], '{:.1f}x')}"
              + (f"  ({r['note']})" if r["note"] else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
