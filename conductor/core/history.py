"""History: one row per task (a prompt to the main agent, a dashboard drop, a Worker job), with its back-and-forth
and its Workers, built from durable files only. Also tidy() (one readable line from a prompt, no model) and the
overlap check (is someone already doing this?)."""
import json, os, re, time

from .config import STATE, model_label
from .registry import is_main, live_main, session_name, workers
from .store import alive, d, read_json, write_json


def current_task(sid):
    return (read_json(os.path.join(d("current"), (sid or "x") + ".json"), {}) or {}).get("task")


_PREFIX = re.compile(r"^(task from \S+, passed on by [^:]+:|follow-up\s*\d*[.:]|do this after t\d+[^.]*\.|new task t\d+ from [^.]+\.)\s*", re.I)


_LEADIN = re.compile(r"^((start|do) this (only )?after\b|small (bug|fix|change), fold it into t\d+|fold (it|this) into t\d+|additions to t\d+[^:]*:?$|"
                     r"(follow-up|task t\d+)\b[^.]*\.$)", re.I)


def tidy(text, n=120):
    """One readable line from a prompt or a reply, without a model: drop markdown and stock prefixes, skip tiny
    lead-in sentences, keep the first real sentence or two, cut at a word."""
    t = re.sub(r"```.*?```", " ", str(text or ""), flags=re.S)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"\*\*|__|^#+\s*|^\s*[-*>]\s+|^\s*\d+[.)]\s+|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", t, flags=re.M)
    lines = [l.strip() for l in t.splitlines() if l.strip() and not re.fullmatch(r"[|:\- ]+", l.strip())]
    t = " ".join(lines)
    for _ in range(4):
        u = _PREFIX.sub("", t)
        if u == t: break
        t = u
    parts = re.split(r"(?<=[.!?])\s+", t)
    out = ""
    for p_ in parts:
        if not out and len(parts) > 1 and (len(p_) < 20 or _LEADIN.match(p_)): continue   # "OK." / "Do this after t7." lead-ins
        out = (out + " " + p_).strip()
        if len(out) >= 50: break
    out = out or t
    return out if len(out) <= n else out[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def history_rows(limit=300):
    """History tab rows: one per task (a dashboard drop or typed task, or a prompt given to the main agent; records from
    before 2026-12-18 also have Orchestrator drops and assigns), newest first, each with its back-and-forth and its
    Workers. Built from durable files only."""
    events, legacy = {}, []
    links = read_json(os.path.join(d(), "history_links.json"), {}) or {}
    try:
        for l in open(os.path.join(d(), "task_events.jsonl")):
            try: e = json.loads(l)
            except Exception: continue
            events.setdefault(e["task"], []).append(e)
    except OSError: pass
    events_live = set(events)
    ws = {}
    try:
        for l in open(os.path.join(d(), "history.jsonl")):
            try: h = json.loads(l)
            except Exception: continue
            if "parent" in h: ws[(h["id"], h.get("t"))] = h
            elif h["id"] in links: ws[(h["id"], h.get("t"))] = {**h, **links[h["id"]]}   # linked by history --backfill
            else: legacy.append(h)   # older lines (before History) carry no owner; used only to fill old Orchestrator drops
    except OSError: pass
    done_summary, old_feed = {}, []
    try:
        for l in open(os.path.join(d(), "activity.jsonl")):
            if not any(k in l for k in ('"done"', '"judge"', '"tell"', '"ask"')): continue
            try: e = json.loads(l)
            except Exception: continue
            m = re.match(r"(w\d+) finished: (.*)", e.get("text", ""))
            if e.get("kind") == "done" and m: done_summary[m.group(1)] = m.group(2)
            elif e.get("kind") in ("judge", "tell", "ask"): old_feed.append(e)
    except OSError: pass
    for w in workers(): ws[(w["id"], w.get("spawned_at"))] = {**w, "t": w.get("spawned_at"), "brief": w.get("task", "")}
    def wrow(w):
        if not w.get("summary"): w = {**w, "summary": done_summary.get(w["id"], "")}
        has = os.path.exists(os.path.join(STATE, "results", w["id"] + ".md"))
        return {"id": w["id"], "role": w.get("role", ""), "model": model_label(w.get("model")), "status": w.get("status", ""),
                "in_progress": w.get("status") in ("starting", "working", "idle", "needs_you"),
                "summary": tidy(w.get("summary") or "", 160), "report": os.path.join(STATE, "results", w["id"] + ".md") if has else "",
                "t": w.get("t") or 0}
    by_task = {}
    orphans = []
    for w in ws.values():
        (by_task.setdefault(w["task_id"], []) if w.get("task_id") else orphans).append(w)
    # tasks from before task_events.jsonl: take their back-and-forth from the activity feed (while it still holds it)
    w2task = {w["id"]: tid for tid, wl in by_task.items() for w in wl}
    for e in old_feed:
        txt = e.get("text", "")
        if e["kind"] == "judge":
            m = re.match(r"[^:]+: (?:running )?(t\d+)\b", txt) or re.match(r".* gave up on (t\d+)\b", txt)
            tid = m.group(1) if m else None
        else: tid = w2task.get(e.get("who"))
        if tid and tid not in events_live:
            events.setdefault(tid, []).append({"task": tid, "t": e["t"], "old": True, "text": re.sub(r"^(?:Conductor|Controller|Follow-up) → ", "Follow-up to ", txt)})
    def outcome_of(tid):
        return (read_json(os.path.join(d("outcomes"), tid + ".json"), {}) or {}).get("text", "")
    busy = set()   # tasks the working main agent's current turn is on
    for fn in os.listdir(d("sessions")):
        ss = read_json(os.path.join(d("sessions"), fn)) or {}
        if is_main(ss) and ss.get("status") in ("working", "waiting") and alive(ss.get("pid")):
            busy.update((read_json(os.path.join(d("current"), ss["id"] + ".json"), {}) or {}).get("turn", []))
    rows = []
    def add(tid, owner, created, prompt, outcome, kind, pending=False):
        wl = sorted(by_task.get(tid, []), key=lambda w: w.get("t") or 0)
        if not outcome and wl: outcome = "; ".join(tidy(w.get("summary"), 80) for w in wl if w.get("summary"))
        live = pending or tid in busy or any(w.get("status") in ("starting", "working", "idle", "needs_you") for w in wl)
        rows.append({"id": tid, "kind": kind, "owner": owner, "created": created, "prompt": tidy(prompt, 120), "in_progress": live,
                     "prompt_full": str(prompt or "")[:4000], "outcome_full": str(outcome or "")[:6000],
                     "outcome": tidy(outcome, 140) if outcome else "",
                     "events": [{"t": e["t"], "text": e["text"]} for e in sorted(events.get(tid, []), key=lambda e: e["t"])
                                if not e.get("old") or (created or 0) - 60 <= e["t"] <= (created or 0) + 6 * 3600],
                     "workers": [wrow(w) for w in wl]})
    used = set()
    for fn in sorted(os.listdir(d("inbox")), key=lambda f: int(re.sub(r"\D", "", f) or 0)):
        t = read_json(os.path.join(d("inbox"), fn))
        if not t or "id" not in t: continue
        if t.get("to") == "judge" and t["id"] not in by_task:   # drops before 2026-12-18: the Orchestrator's Worker started right after
            w = next((h for h in sorted(legacy, key=lambda h: h.get("t") or 0) if h["id"] not in used
                      and t.get("created", 0) <= (h.get("t") or 0) <= t.get("created", 0) + 900), None)
            if w:
                used.add(w["id"])
                by_task[t["id"]] = [{**w, "summary": w.get("summary") or done_summary.get(w["id"], "")}]
        owner = t.get("to_name") if t.get("to") not in (None, "", "judge") and t.get("to_name") else "Orchestrator"
        prompt = t.get("note") or (f"{len(t.get('files') or [])} file(s): " + ", ".join(os.path.basename(f) for f in t.get("files") or []))
        add(t["id"], owner, t.get("created", 0), prompt, outcome_of(t["id"]), "assign" if t.get("via") == "judge-chat" else "drop",
            pending=t.get("status") == "routing" or (t.get("to") not in (None, "", "judge") and not t.get("delivered")))
    for fn in os.listdir(d("tasks")):
        t = read_json(os.path.join(d("tasks"), fn))
        if t and "id" in t: add(t["id"], t.get("owner_name") or "Bob", t.get("created", 0), t.get("prompt", ""), outcome_of(t["id"]), "prompt")
    for w in orphans:   # Workers with no task (learn, older Inbox runs): their own row
        tid = "w:" + w["id"]
        by_task[tid] = [w]
        owner = w.get("parent_name") or ("Orchestrator" if w.get("parent") == "judge" else session_name(w.get("parent")) if w.get("parent") else "Inbox")
        add(tid, owner, w.get("t") or 0, w.get("brief") or w.get("task") or "", w.get("summary") or "", "worker")
    rows.sort(key=lambda r: -(r["created"] or 0))
    return rows[:limit]


_OVERLAP_STOP = set("""the a an and or but for with from into onto this that these those then than there their them they you your
    his her its our out off over under about after before again just only also very more most some any each every
    please could would should can will may might must have has had been being were was are is be do does did done
    make made want wants need needs it's i'm don't can't one two all not no yes what when where which who how why
    user judge bob conductor task tasks file files folder doc docs""".split())


def _words(t):
    return {w for w in re.findall(r"[a-z0-9][a-z0-9'\-]{3,}", (t or "").lower()) if w not in _OVERLAP_STOP}


def overlap_report(task, files=(), hours=1.0):
    """Lines describing current work and the last `hours` of finished work that may already cover `task`."""
    tw = _words(task) | {os.path.basename(f).lower() for f in files}
    names = {os.path.basename(f).lower() for f in files}
    def hit(text):
        ws = _words(text); low = (text or "").lower()
        common = tw & ws
        fhit = any(n and n in low for n in names)
        score = len(common) / max(1, min(len(tw), 12))
        return (fhit or score >= 0.34 or len(common) >= 5), sorted(common)[:8], fhit
    out = ["Active now:"]
    ws_all = workers()
    for c in [m for m in [live_main()] if m]:
        say = (read_json(os.path.join(d("say"), c["id"] + ".json"), {}) or {}).get("say", "")
        cur = read_json(os.path.join(d("current"), c["id"] + ".json"), {}) or {}
        ct = cur.get("task"); prompt = ""
        if ct:
            tp = os.path.join(d("tasks"), ct + ".json"); ip = os.path.join(d("inbox"), ct + ".json")
            prompt = ((read_json(tp, {}) or {}).get("prompt") or (read_json(ip, {}) or {}).get("note") or "")
        m, common, fh = hit(prompt + " " + say)
        out.append(f"- {c.get('name')} ({c.get('status') or 'unknown'}): {tidy(say or c.get('activity') or '', 140)}"
                   + (f" — task {ct}: {tidy(prompt, 120)}" if prompt else "")
                   + (f"  << POSSIBLE MATCH ({'same file' if fh else ', '.join(common)})" if m else ""))
    for w in ws_all:
        if w.get("status") not in ("starting", "working", "idle", "needs_you"): continue
        m, common, fh = hit(w.get("task") or "")
        owner = session_name(w.get("parent")) if w.get("parent") else "Inbox"
        out.append(f"- {w['id']} ({w.get('role')}, for {owner}, {w.get('status')}): {tidy(w.get('task') or '', 120)}"
                   + (f"  << POSSIBLE MATCH ({'same file' if fh else ', '.join(common)})" if m else ""))
    if len(out) == 1: out.append("- nobody is working right now")
    out.append(f"Finished in the last {hours:g} hour(s) that may already cover it:")
    since, n = time.time() - hours * 3600, 0
    for r in history_rows(200):
        if (r.get("created") or 0) < since or r.get("in_progress"): continue
        text = " ".join([r.get("prompt_full") or r.get("prompt") or "", r.get("outcome_full") or r.get("outcome") or ""] +
                        [(w.get("summary") or "") + " " + (w.get("task") or "") for w in r.get("workers") or []])
        m, common, fh = hit(text)
        if not m or _words(task) == _words(r.get("prompt_full") or r.get("prompt") or "") and not common: continue
        reps = [os.path.join(STATE, "results", w["id"] + ".md") for w in r.get("workers") or [] if os.path.exists(os.path.join(STATE, "results", w["id"] + ".md"))]
        out.append(f"- {r['id']} by {r.get('owner')} at {time.strftime('%-I:%M %p', time.localtime(r['created']))}: {tidy(r.get('prompt') or '', 110)}"
                   f" → {tidy(r.get('outcome') or 'no outcome yet', 150)}" + (f" Reports: {', '.join(reps)}" if reps else "")
                   + f" ({'same file' if fh else 'shares: ' + ', '.join(common)})")
        n += 1
        if n >= 6: break
    if n == 0: out.append("- nothing similar")
    return out


def history_backfill():
    """Fill History from the main agent's own transcripts (prompts before the hook recorded them, and each turn's final
    reply as the outcome). No model calls. Hook-recorded outcomes win; prompts already recorded aren't duplicated."""
    import datetime as dt
    have = [read_json(os.path.join(d("tasks"), f)) or {} for f in os.listdir(d("tasks"))]
    lp = os.path.join(d(), "history_links.json"); links = read_json(lp, {}) or {}
    added = outs = 0
    for fn in os.listdir(d("sessions")):
        s = read_json(os.path.join(d("sessions"), fn)) or {}
        tp = s.get("transcript")
        if not is_main(s) or not tp or not os.path.exists(tp): continue
        turns, cur = [], None
        for line in open(tp, encoding="utf-8", errors="replace"):
            try: e = json.loads(line)
            except Exception: continue
            m = e.get("message") or {}
            if e.get("type") == "user" and (e.get("origin") or {}).get("kind") == "human":
                c = m.get("content")
                txt = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict) and x.get("type") == "text")
                try: ts = dt.datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp()
                except Exception: ts = time.time()
                cur = {"t": ts, "prompt": txt.strip(), "tasks": re.findall(r"New task (t\d+) from", txt), "last": "", "workers": []}
                turns.append(cur); continue
            if not cur: continue
            if e.get("type") == "assistant" and isinstance(m, dict):
                txt = "".join(x.get("text", "") for x in m.get("content") or [] if isinstance(x, dict) and x.get("type") == "text").strip()
                if txt: cur["last"] = txt
            else:
                for t_ in re.findall(r"\[(?:Dashboard task|Task) (t\d+)[\] ]", line):
                    if t_ not in cur["tasks"]: cur["tasks"].append(t_)
                cur["workers"] += [w_ for w_ in re.findall(r"Spawned (w\d+) \u2014 ", line) if w_ not in cur["workers"]]
        if s.get("status") == "working" and turns: turns = turns[:-1]   # that turn is still running; the Stop hook records it
        for tr in turns:
            ids = list(tr["tasks"])
            if not re.match(r"New task t\d+ from", tr["prompt"]) and tr["prompt"]:
                dup = next((h for h in have if h.get("owner") == s["id"] and h.get("prompt", "")[:200] == tr["prompt"][:200]
                            and abs(h.get("created", 0) - tr["t"]) < 60), None)
                if dup: ids.insert(0, dup["id"])
                else:
                    tid = "p%d" % int(tr["t"] * 1000)
                    rec = {"id": tid, "kind": "prompt", "owner": s["id"], "owner_name": s.get("name") or "Bob",
                           "created": tr["t"], "prompt": tr["prompt"][:2000], "backfilled": True}
                    write_json(os.path.join(d("tasks"), tid + ".json"), rec); have.append(rec); ids.insert(0, tid); added += 1
            for w_ in tr["workers"]:   # exact: the main agent's own `conductor spawn` output in that turn
                if ids: links.setdefault(w_, {"task_id": ids[0],
                                              "parent": s["id"], "parent_name": s.get("name") or "Bob"})
            for tid in ids:
                op = os.path.join(d("outcomes"), tid + ".json")
                if tr["last"] and not os.path.exists(op):
                    write_json(op, {"text": tr["last"][:6000], "t": tr["t"], "by": s.get("name"), "backfilled": True}); outs += 1
    write_json(lp, links)
    return added, outs
