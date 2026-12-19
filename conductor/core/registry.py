"""Who is running: session records (written by the hook) and Worker records (written by spawn), plus refresh(),
which runs before every read to mark dead processes, archive finished Workers and prune their old files."""
import json, os, re, time

from .config import MAIN_ROLES, STATE
from .cost import worker_cost
from .snapshots import prune as prune_snapshots
from .store import alive, d, read_json, write_json


def sessions():
    out = []
    for fn in os.listdir(d("sessions")):
        if fn.endswith(".json"):
            s = read_json(os.path.join(STATE, "sessions", fn))
            if isinstance(s, dict) and s.get("id"): out.append(s)   # one odd file must not break every command
    return out


def workers():
    out = []
    for fn in os.listdir(d("workers")):
        if fn.endswith(".json"):
            w = read_json(os.path.join(STATE, "workers", fn))
            if isinstance(w, dict) and w.get("id"):
                w.setdefault("task", ""); w.setdefault("role", "Worker"); w.setdefault("rank", 2); out.append(w)
    return sorted(out, key=lambda w: w.get("num", 0) if isinstance(w.get("num"), int) else 0)


def save_worker(w): write_json(os.path.join(d("workers"), w["id"] + ".json"), w)


def my_session():
    """The Claude Code session this command was run from (Bash inherits CLAUDE_PID / CLAUDE_CODE_SESSION_ID)."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if sid:
        s = read_json(os.path.join(d("sessions"), sid + ".json"), {})
        if s: return s
    pid = os.environ.get("CLAUDE_PID")
    for s in sessions():
        if pid and str(s.get("pid")) == pid: return s
    return None


def is_main(s):
    """The main agent (Bob). Sessions opened before 2026-12-18 recorded the old role name "conductor"."""
    return (s or {}).get("role") in MAIN_ROLES


def live_main():
    """The main agent's session, if it's open (the most recently active one, should two ever be open)."""
    ms = [s for s in sessions() if is_main(s) and s.get("status") != "ended" and alive(s.get("pid"))]
    return max(ms, key=lambda s: s.get("activity_at") or 0) if ms else None


def live_dev():
    """Steve, the developer session (role "dev"), if one is open."""
    ds = [s for s in sessions() if s.get("role") == "dev" and s.get("status") != "ended" and alive(s.get("pid"))]
    return max(ds, key=lambda s: s.get("activity_at") or 0) if ds else None


def refresh():
    """Mark dead sessions/workers, drop stale files. Called before every read."""
    now = time.time()
    by_sid = {}
    for s in sessions():
        path = os.path.join(STATE, "sessions", s["id"] + ".json")
        if s.get("status") != "ended" and (s.get("pid") and not alive(s["pid"])
                                            or not s.get("pid") and now - (s.get("last_seen") or s.get("started_at") or now) > 86400):
            s["status"] = "ended"; s["ended_at"] = now; write_json(path, s)   # (no pid recorded: a day without a sign of life)
        if s.get("status") == "ended" and now - s.get("ended_at", now) > 3600:
            try: os.remove(path)
            except OSError: pass
            continue
        by_sid[s["id"]] = s
    for w in workers():
        st = w.get("status")
        if st in ("starting", "working", "idle", "done"):
            s = by_sid.get(w.get("session_id") or "")
            if w.get("pid") and not alive(w["pid"]):
                rp = os.path.join(STATE, "results", w["id"] + ".md")   # after a `tell`, only a report written since counts
                has_report = os.path.exists(rp) and os.path.getmtime(rp) >= (w.get("told_at") or 0)
                w["status"] = "done" if st == "done" or has_report else "exited"
                w["ended_at"] = now; w["pid"] = None; save_worker(w)
            elif st == "starting" and not w.get("session_id") and now - w.get("spawned_at", now) > 180 \
                    and not (w.get("pid") and alive(w["pid"])):   # still running = still starting (it keeps its slot)
                w["status"] = "failed"; w["ended_at"] = now; w["pid"] = None; save_worker(w)
            elif s and st in ("starting", "working", "idle"):
                new = "working" if s.get("status") == "working" else "idle"
                if new != st or w.get("model") != s.get("model"):
                    w["status"] = new
                    if s.get("model"): w["model"] = s["model"]
                    save_worker(w)
        if w.get("status") == "needs_you" and not (w.get("pid") and alive(w["pid"])) and now - (w.get("asked_at") or now) > 86400:
            w.update({"status": "stopped", "ended_at": now, "pid": None,   # a question nobody answered in a day: let it go
                      "summary": w.get("summary") or "Stopped: its question went unanswered for a day."})
            save_worker(w)
        if w.get("status") in ("exited", "stopped", "failed", "done") and not w.get("pid") and now - (w.get("ended_at") or now) > 7200:
            # claim it first: two refreshes at once (the dashboard and a CLI call) must not both write its History row
            src = os.path.join(STATE, "workers", w["id"] + ".json"); claimed = f"{src}.{os.getpid()}.archiving"
            try: os.rename(src, claimed)
            except OSError: continue
            archive_worker(w)
            try: os.remove(claimed)
            except OSError: pass
    prune_worker_files()
    return by_sid


WORKER_FILE = re.compile(r"^w\d+[.\-]")


KEEP_WORKER_FILES_DAYS = 3


def prune_worker_files():
    """2026-12-17: delete a Worker's log (state/logs) and launch files (state/run) once it has left the dashboard and
    the file is 3+ days old. Nothing reads them after that (costs come from the session transcript, reports from
    state/results), and the logs alone had grown to 147 MB. Files of Workers still on the board are never touched."""
    on_board = {fn[:-5] for fn in os.listdir(d("workers")) if fn.endswith(".json")}
    cutoff = time.time() - KEEP_WORKER_FILES_DAYS * 86400
    # small per-session leftovers nothing reads after a few days: delivered notes, status lines, current tasks, wake marks
    live = {fn[:-5] for fn in os.listdir(d("sessions")) if fn.endswith(".json")}
    for folder in ("notes/delivered", "say", "current", "wake"):
        for fn in os.listdir(d(folder)):
            p = os.path.join(STATE, folder, fn)
            if fn[:-5] in live or not os.path.isfile(p): continue
            try:
                if os.path.getmtime(p) < cutoff: os.remove(p)
            except OSError: pass
    prune_snapshots(on_board, cutoff)   # copies of files Workers changed (core/snapshots.py), same 3 days
    for folder in ("logs", "run"):
        for fn in os.listdir(d(folder)):
            if not WORKER_FILE.match(fn) or re.match(r"w\d+", fn).group(0) in on_board: continue
            p = os.path.join(STATE, folder, fn)
            try:
                if os.path.getmtime(p) < cutoff: os.remove(p)
            except OSError: pass


def archive_worker(w):
    """Before a worker leaves the dashboard, keep one line of history (for the Usage tab)."""
    c = worker_cost(w)
    with open(os.path.join(d(), "history.jsonl"), "a") as f:
        f.write(json.dumps({"id": w["id"], "role": w.get("role"), "color": w.get("color"), "model": w.get("model"),
                            "status": w.get("status"), "t": w.get("spawned_at"), "task": (w.get("task") or "")[:120], **c,
                            "parent": w.get("parent") or "", "parent_name": w.get("parent_name") or "", "task_id": w.get("task_id"),
                            "playbook": w.get("playbook"), "summary": (w.get("summary") or "")[:300], "ended_at": w.get("ended_at"),
                            "brief": (w.get("task") or "")[:600]}) + "\n")


def alive_parent(sid):
    """Is this Worker owner (the main agent or Steve) still open?"""
    s = read_json(os.path.join(d("sessions"), sid + ".json"), {}) or {}
    return (is_main(s) or s.get("role") == "dev") and s.get("status") != "ended" and alive(s.get("pid"))


def session_name(sid):
    return (read_json(os.path.join(d("sessions"), (sid or "x") + ".json"), {}) or {}).get("name") or "the main agent"


def live_workers(): return [w for w in workers() if w.get("status") in ("starting", "working", "idle")]
