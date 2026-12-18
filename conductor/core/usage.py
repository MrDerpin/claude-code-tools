"""Usage: spending and tokens by period from the Claude Usage ledger, each main agent's share of the 5-hour window,
and monthly usage alerts."""
import json, os, time

from .budget import budget
from .config import SOLO_COLOR, cfg, model_label
from .cost import cost_of, group_paths, scan_logs, transcript_cost, window_logs, worker_cost
from .registry import live_main, workers
from .store import d, log_event, read_json, write_json


USAGE_THRESHOLDS = [50, 80, 90, 95, 98]


def monthly_limit():
    """The plan's monthly cap, only if the usage reading carries one. Claude Code's status line documents
    rate_limits.spend_limit (behind a Claude apps gateway) with period daily|weekly|monthly; any other window whose
    name or period says month counts too. No monthly window -> None (never invent one)."""
    rl = read_json(os.path.expanduser(cfg()["rate_limits_path"]), {}) or {}
    for k, v in rl.items():
        if not isinstance(v, dict) or v.get("used_percentage") is None or not v.get("resets_at"): continue
        if "month" in k.lower() or str(v.get("period", "")).lower() == "monthly":
            if float(v["resets_at"]) < time.time(): return None   # that period already reset; wait for a fresh reading
            return {"key": k, "used": float(v["used_percentage"]), "resets_at": float(v["resets_at"]),
                    "used_usd": v.get("used_usd"), "limit_usd": v.get("limit_usd")}
    return None


def _month_before(ts):
    import calendar
    from datetime import datetime
    r = datetime.fromtimestamp(ts); y, m = (r.year, r.month - 1) if r.month > 1 else (r.year - 1, 12)
    return r.replace(year=y, month=m, day=min(r.day, calendar.monthrange(y, m)[1])).timestamp()


def usage_alerts():
    """Fires each monthly threshold once per period (remembered in state/usage_alerts.json; resets with the period).
    50% only if less than half the month has gone by; 80/90/95/98% regardless. Crossing several at once fires only the
    highest. Returns the alert events of the last 7 days for the app to show (it notifies each id once)."""
    from datetime import datetime
    p = os.path.join(d(), "usage_alerts.json")
    st = read_json(p, {}) or {}
    ml = monthly_limit()
    if ml:
        if st.get("period") != ml["resets_at"]:
            st = {"period": ml["resets_at"], "fired": [], "events": st.get("events", [])}
        start = _month_before(ml["resets_at"])
        elapsed = max(0.0, min(1.0, (time.time() - start) / max(1, ml["resets_at"] - start)))
        due = [t for t in USAGE_THRESHOLDS if ml["used"] >= t and t not in st["fired"] and (t != 50 or elapsed < 0.5)]
        if due:
            top = max(due)
            st["fired"] = sorted(set(st["fired"]) | {t for t in USAGE_THRESHOLDS if t <= top})
            when = datetime.fromtimestamp(ml["resets_at"]).strftime("%b %-d")
            body = (f"{ml['used']:.0f}% of this month's usage is gone and the month is only {elapsed * 100:.0f}% through. "
                    if top == 50 else f"{ml['used']:.0f}% of this month's usage is used. ") + f"It resets {when}."
            st.setdefault("events", []).append({"id": f"usage-{int(ml['resets_at'])}-{top}", "kind": "usage", "at": time.time(),
                                                "title": f"Monthly usage at {top}%", "body": body})
            log_event("usage", f"Monthly usage passed {top}%. {body}", "Usage", SOLO_COLOR)
    st["events"] = [e for e in st.get("events", []) if e.get("at", 0) > time.time() - 7 * 86400]
    write_json(p, st)
    return {"monthly": ml, "alerts": st["events"]}


def usage_shares(owners, ws):
    """% of the 5-hour session used by the main agent and Steve, each with its Workers (session % x their share of this window's spend)."""
    b = budget()
    if b.get("used") is None or not b.get("resets_at"): return {}
    since = float(b["resets_at"]) - 5 * 3600
    sess_tx = lambda sid: (read_json(os.path.join(d("sessions"), (sid or "x") + ".json"), {}) or {}).get("transcript")
    groups = {}
    for c in owners:
        paths = group_paths(c.get("transcript"))
        for w in ws:
            if w.get("parent") == c["id"]: paths += group_paths(sess_tx(w.get("session_id")))
        groups[c["id"]] = paths
    allp = window_logs(since)
    cache = scan_logs(allp + [p for ps in groups.values() for p in ps])
    total = cost_of(cache, allp, since)["cost"]
    if total <= 0: return {}
    return {cid: round(min(b["used"], b["used"] * cost_of(cache, ps, since)["cost"] / total), 2) for cid, ps in groups.items()}


def usage_summary():
    """Totals from the Claude Usage ledger (every Claude Code reply on this Mac) + this system's worker history."""
    import datetime as dt
    led = read_json(os.path.expanduser(cfg()["usage_ledger_path"]), {}) or {}
    replies = {}
    for c in led.values():
        for k, v in (c.get("replies") or {}).items():
            if len(v) >= 4: replies[k] = v
    now = dt.datetime.now()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week0 = day0 - dt.timedelta(days=(day0.weekday() + 1) % 7)  # weeks start Sunday, like the Claude Usage app
    month0, year0 = day0.replace(day=1), day0.replace(month=1, day=1)
    b = budget()
    win0 = (float(b["resets_at"]) - 5 * 3600) if b.get("resets_at") else (time.time() - 5 * 3600)
    periods = {"window": win0, "today": day0.timestamp(), "week": week0.timestamp(),
               "month": month0.timestamp(), "year": year0.timestamp()}
    tot = {k: {"cost": 0.0, "tokens": 0} for k in periods}
    days = {}
    first14 = (day0 - dt.timedelta(days=13)).timestamp()
    for _, cost, toks, ts in replies.values():
        for k, start in periods.items():
            if ts >= start: tot[k]["cost"] += cost; tot[k]["tokens"] += toks
        if ts >= first14:
            key = dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
            dd = days.setdefault(key, {"cost": 0.0, "tokens": 0}); dd["cost"] += cost; dd["tokens"] += toks
    # Chart series for every range the Usage tab offers: (key, bucket, count)
    def bucket_start(t, unit):
        x = dt.datetime.fromtimestamp(t)
        if unit == "hour": return x.replace(minute=0, second=0, microsecond=0)
        x = x.replace(hour=0, minute=0, second=0, microsecond=0)
        if unit == "day": return x
        if unit == "week": return x - dt.timedelta(days=(x.weekday() + 1) % 7)
        return x.replace(day=1)
    def step_back(x, unit, n):
        if unit == "hour": return x - dt.timedelta(hours=n)
        if unit == "day": return x - dt.timedelta(days=n)
        if unit == "week": return x - dt.timedelta(weeks=n)
        m = x.month - 1 - n
        return x.replace(year=x.year + m // 12, month=m % 12 + 1)
    fmt = {"hour": "%-I %p", "day": "%-m/%-d", "week": "%-m/%-d", "month": "%b"}
    ranges = [("1D", "hour", 24), ("7D", "day", 7), ("14D", "day", 14), ("1M", "day", 30),
              ("3M", "week", 13), ("6M", "week", 26), ("1Y", "month", 12), ("3Y", "month", 36)]
    all_series = {}
    for key, unit, n in ranges:
        last = bucket_start(time.time(), unit)
        starts = [step_back(last, unit, i) for i in range(n - 1, -1, -1)]
        idx = {b: i for i, b in enumerate(starts)}
        pts = [{"label": b.strftime("%b '%y" if key == "3Y" else fmt[unit]),
                "full": b.strftime({"hour": "%a %-I %p", "day": "%a %b %-d", "week": "Week of %b %-d", "month": "%B %Y"}[unit]),
                "cost": 0.0, "tokens": 0} for b in starts]
        first = starts[0].timestamp()
        for _, cost, toks, ts in replies.values():
            if ts < first: continue
            i = idx.get(bucket_start(ts, unit))
            if i is not None: pts[i]["cost"] += cost; pts[i]["tokens"] += toks
        for p in pts: p["cost"] = round(p["cost"], 4)
        all_series[key] = pts
    series = []
    for i in range(13, -1, -1):
        day = day0 - dt.timedelta(days=i); key = day.strftime("%Y-%m-%d")
        series.append({"date": key, "label": day.strftime("%a %-m/%-d"), **days.get(key, {"cost": 0.0, "tokens": 0})})
    # workers: today's history + whoever is still on the dashboard
    hist = []
    try:
        for line in open(os.path.join(d(), "history.jsonl")):
            try: h = json.loads(line)
            except Exception: continue
            if (h.get("t") or 0) >= day0.timestamp(): hist.append(h)
    except OSError: pass
    on_board = []
    for w in workers():
        on_board.append({"id": w["id"], "role": w.get("role"), "color": w.get("color"), "model": w.get("model"),
                         "status": w.get("status"), "t": w.get("spawned_at"), "task": (w.get("task") or "")[:120], **worker_cost(w)})
    seen_ids = {(h["id"], h.get("t")) for h in on_board}
    rows = on_board + [h for h in hist if (h["id"], h.get("t")) not in seen_ids]
    for r in rows: r["model_label"] = model_label(r.get("model")); r["saved"] = round(r["opus_cost"] - r["cost"], 4)
    rows.sort(key=lambda r: -(r.get("t") or 0))
    c = live_main()
    return {"budget": b, "totals": tot, "days": series, "series": all_series, "workers": rows,
            "workers_cost": round(sum(r["cost"] for r in rows), 4), "workers_saved": round(sum(r["saved"] for r in rows), 4),
            "main_cost": transcript_cost(c.get("transcript")) if c else None,
            "ledger_found": bool(led)}
