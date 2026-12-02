"""Conductor hook. Claude Code runs this on SessionStart, UserPromptSubmit, PreToolUse, Notification, Stop and
SessionEnd for every session on this Mac (set in ~/.claude/settings.json). It:
1. keeps state/sessions/<session id>.json current: role, rank, model, what the session is doing right now;
2. guards file edits: before Edit/Write/MultiEdit/NotebookEdit, if a live session with a higher rank (lower number)
   holds a lock on that file, the edit is refused with a note to report to the Conductor instead.
   Ranks: Conductor 0, your own sessions 1, Workers 2+ in spawn order.
It must never break a session: any error just exits 0. Standard library only, so it runs fast with python3 -I.
"""
import hashlib, json, os, re, subprocess, sys, tempfile, time

HOME = os.environ.get("CONDUCTOR_HOME") or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
STATE = os.path.join(HOME, "state")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
LOCK_TTL = 30 * 60


def read_json(p, default=None):
    try:
        with open(p) as f: return json.load(f)
    except Exception: return default

def write_json(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p))
    with os.fdopen(fd, "w") as f: json.dump(data, f, indent=1)
    os.replace(tmp, p)

def alive(pid):
    try: os.kill(int(pid), 0); return True
    except PermissionError: return True
    except Exception: return False

def log_event(kind, text, who, color=""):
    p = os.path.join(STATE, "activity.jsonl")
    try:
        if os.path.exists(p) and os.path.getsize(p) > 2_000_000:  # keep the feed small
            with open(p, "rb") as f: keep = f.read()[-500_000:]
            with open(p, "wb") as f: f.write(keep[keep.find(b"\n") + 1:])
        with open(p, "a") as f:
            f.write(json.dumps({"t": time.time(), "kind": kind, "who": who, "text": text[:300], "color": color}) + "\n")
    except Exception: pass

def claude_pid():
    if os.environ.get("CLAUDE_PID"): return int(os.environ["CLAUDE_PID"])
    pid = os.getppid()
    for _ in range(6):
        try: out = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True, timeout=2).stdout.split(None, 1)
        except Exception: return None
        if len(out) < 2: return None
        if os.path.basename(out[1].strip()) == "claude": return pid
        pid = int(out[0])
    return None

def model_from_transcript(path):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 300_000)); raw = f.read().decode("utf-8", "ignore")
        hits = re.findall(r'"model":"(claude-[a-z0-9.\-]+)"', raw)
        return hits[-1] if hits else None
    except Exception: return None

def short(s, n=90):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"

def describe(tool, ti):
    ti = ti or {}
    base = lambda k: os.path.basename(str(ti.get(k, ""))) or "a file"
    if tool in ("Edit", "MultiEdit", "Write"): return f"Editing {base('file_path')}"
    if tool == "NotebookEdit": return f"Editing {base('notebook_path')}"
    if tool == "Read": return f"Reading {base('file_path')}"
    if tool == "Bash": return short(ti.get("description") or ti.get("command"), 80)
    if tool in ("Grep", "Glob"): return f"Searching for {short(ti.get('pattern'), 50)}"
    if tool == "WebSearch": return f"Searching the web: {short(ti.get('query'), 60)}"
    if tool == "WebFetch": return f"Reading {short(ti.get('url'), 60)}"
    if tool in ("Agent", "Task"): return f"Subagent: {short(ti.get('description'), 60)}"
    if tool == "SendMessage": return f"Messaging {short(ti.get('to'), 30)}"
    if tool.startswith("mcp__"): return "Using " + tool.split("__")[-1].replace("_", " ")
    return f"Using {tool}"

def conductor_name_for(sid):
    """Ted, George, Jeff: the first name no live Conductor is using (an explicit non-generic CONDUCTOR_NAME wins)."""
    env = os.environ.get("CONDUCTOR_NAME") or ""
    try: names = (read_json(os.path.join(HOME, "config.json"), {}) or {}).get("conductor_names") or ["Ted", "George", "Jeff"]
    except Exception: names = ["Ted", "George", "Jeff"]
    if env and env in names: return env
    taken = set()
    sdir = os.path.join(STATE, "sessions")
    for fn in os.listdir(sdir) if os.path.isdir(sdir) else []:
        o = read_json(os.path.join(sdir, fn)) or {}
        if o.get("id") != sid and o.get("role") == "conductor" and o.get("status") != "ended" and alive(o.get("pid") or 0):
            taken.add(o.get("name"))
    return next((n for n in names if n not in taken), env or "Conductor")

def ensure_session(d, sid):
    path = os.path.join(STATE, "sessions", sid + ".json")
    s = read_json(path)
    if s and s.get("status") != "ended": return s, path
    role = os.environ.get("CONDUCTOR_ROLE") or "solo"   # conductor | worker | judge (hidden) | solo
    s = {"id": sid, "pid": claude_pid(), "cwd": d.get("cwd") or os.getcwd(), "role": role,
         "rank": int(os.environ.get("CONDUCTOR_RANK") or (0 if role == "conductor" else 1)),
         "worker_id": os.environ.get("CONDUCTOR_WORKER"), "transcript": d.get("transcript_path"),
         "model": model_from_transcript(d.get("transcript_path")), "status": "idle", "activity": "", "activity_at": time.time(), "started_at": time.time()}
    s["name"] = conductor_name_for(sid) if role == "conductor" else (s["worker_id"] or "session")
    if s["worker_id"]:
        wp = os.path.join(STATE, "workers", s["worker_id"] + ".json")
        w = read_json(wp)
        if w:
            w.update({"session_id": sid, "pid": s["pid"], "status": "working"})
            write_json(wp, w)
    return s, path

def color_of(s):
    if s.get("role") == "conductor": return "#D97757"
    if s.get("worker_id"):
        w = read_json(os.path.join(STATE, "workers", s["worker_id"] + ".json")) or {}
        return w.get("color", "")
    return "#9AA0A6"

def check_lock(s, fp):
    """Returns a refusal message, or None if this session may edit fp (and then takes/refreshes the lock)."""
    if not fp: return None
    fp = os.path.abspath(os.path.expanduser(fp))
    lp = os.path.join(STATE, "locks", hashlib.sha1(fp.encode()).hexdigest()[:16] + ".json")
    l = read_json(lp)
    now = time.time()
    if l and l.get("session") != s["id"] and alive(l.get("pid")) and now - l.get("t", 0) < LOCK_TTL:
        if l.get("rank", 9) < s.get("rank", 1):
            return (f"{os.path.basename(fp)} is being edited by {l.get('who', 'a higher-priority session')} (rank #{l.get('rank')}), "
                    f"which outranks you (#{s.get('rank')}). Don't edit it another way. Put your proposed change in your "
                    "report for the Conductor and carry on with the rest of your task.")
    write_json(lp, {"path": fp, "session": s["id"], "pid": s.get("pid"), "rank": s.get("rank", 1),
                    "who": s.get("name") or "session", "t": now})
    return None

def pending_notices(s):
    """Requests this Conductor must answer (it owns Workers someone wants), plus outcomes of its own requests."""
    if s.get("role") != "conductor": return "", False
    rdir = os.path.join(STATE, "requests")
    if not os.path.isdir(rdir): return "", False
    msgs, urgent = [], False
    for fn in sorted(os.listdir(rdir)):
        p = os.path.join(rdir, fn); r = read_json(p)
        if not r: continue
        changed = False
        if r["status"] == "open" and s["id"] in r.get("owners", []) and s["id"] not in r.get("notified", []) \
                and s["id"] not in r.get("declined", {}):
            mine = [w for w in (read_json(os.path.join(STATE, "workers", f), {}) or {} for f in os.listdir(os.path.join(STATE, "workers")))
                    if w.get("parent") == s["id"] and w.get("status") in ("starting", "working", "idle")]
            left = max(0, int(r["deadline"] - time.time()))
            msgs.append(f"[Conductor request {r['id']}] {r['from_name']} needs a Worker slot for: \"{r['spec']['task'][:200]}\". "
                        f"Every slot is taken. Your Workers: " + ", ".join(f"{w['id']} ({w.get('role')}: {(w.get('task') or '')[:60]})" for w in mine) +
                        f". You have ~{left}s. If one of yours matters less, run `conductor yield {r['id']} <worker id>`. Otherwise run "
                        f"`conductor decline {r['id']} \"<why>\"`. With no agreement, Judge Bob (hidden) decides, and his ruling is final.")
            r.setdefault("notified", []).append(s["id"]); changed = True; urgent = True
        if r["from"] == s["id"] and r["status"] in ("granted", "denied") and not r.get("outcome_seen"):
            msgs.append(f"[Conductor request {r['id']}] {r['status'].upper()} by {r.get('decided_by')}: {r.get('reason', '')}"
                        + (f" Your Worker {r.get('worker')} is starting." if r.get("worker") else ""))
            r["outcome_seen"] = True; changed = True
        if changed: write_json(p, r)
    wdir = os.path.join(STATE, "workers")
    for fn in (sorted(os.listdir(wdir)) if os.path.isdir(wdir) else []):
        p = os.path.join(wdir, fn); w = read_json(p)
        if not w or w.get("parent") != s["id"] or w.get("status") != "needs_you" or w.get("ask_notified"): continue
        msgs.append(f"[Worker question] {w['id']} ({w.get('role')}) asks: \"{w.get('question', '')}\". Answer with "
                    f"`conductor tell {w['id']} \"<answer>\"`, which resumes it with its context. If only the user can answer, ask them.")
        w["ask_notified"] = True; write_json(p, w); urgent = True
    idir = os.path.join(STATE, "inbox")
    for fn in (sorted(os.listdir(idir)) if os.path.isdir(idir) else []):
        p = os.path.join(idir, fn); t = read_json(p)
        if not t or t.get("to") != s["id"] or t.get("delivered"): continue
        msgs.append(f"[Dashboard task {t['id']}] the user dropped files for you (Judge Bob picked you: {t.get('reason', '')}).\n"
                    + "\n".join(f"- {f}" for f in t["files"]) +
                    f"\nWhat he wants: {t.get('note') or 'no note, so infer the most useful job from the files'}.\n"
                    "Handle it like any request from them: do it yourself or hand it to a Worker, whichever is cheaper. "
                    "If you're mid-task, finish your current step first.")
        t["delivered"] = True; write_json(p, t); urgent = True
    return "\n".join(msgs), urgent

def main():
    try: d = json.load(sys.stdin)
    except Exception: return
    ev, sid = d.get("hook_event_name", ""), d.get("session_id")
    if not sid: return
    s, path = ensure_session(d, sid)
    now = time.time()
    s["last_seen"] = now
    if not s.get("model"): s["model"] = model_from_transcript(s.get("transcript") or d.get("transcript_path"))
    who = s.get("name") or "session"

    if ev == "SessionStart":
        m = d.get("model")
        s["model"] = (m.get("id") if isinstance(m, dict) else m) or model_from_transcript(s.get("transcript")) or s.get("model")
        s["status"], s["activity"] = "idle", "Started"
        if s["role"] not in ("solo", "judge"): log_event("session", f"{who} is up", who, color_of(s))
    elif ev == "UserPromptSubmit":
        s["status"], s["activity"], s["activity_at"] = "working", "Prompt: " + short(d.get("prompt"), 120), now
        note, _ = pending_notices(s)
        if note:
            write_json(path, s)
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))
            return
        if s["role"] == "conductor": log_event("prompt", f"{who}: {short(d.get('prompt'), 140)}", who, color_of(s))
    elif ev == "PreToolUse":
        tool, ti = d.get("tool_name", ""), d.get("tool_input") or {}
        s["status"], s["activity"], s["activity_at"] = "working", describe(tool, ti), now
        if tool in EDIT_TOOLS:
            refusal = check_lock(s, ti.get("file_path") or ti.get("notebook_path"))
            if refusal:
                log_event("blocked", f"{who} was kept out of {os.path.basename(str(ti.get('file_path') or ti.get('notebook_path')))}", who, color_of(s))
                write_json(path, s)
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                  "permissionDecision": "deny", "permissionDecisionReason": refusal}}))
                return
        note, _ = pending_notices(s)
        if note:
            write_json(path, s)
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": note}}))
            return
    elif ev == "Notification":
        msg = str(d.get("message") or "")
        if "permission" in msg.lower() or d.get("notification_type") == "permission_prompt":
            s["status"], s["activity"], s["activity_at"] = "waiting", "Needs you: " + short(msg, 80), now
        else:   # "Claude is waiting for your input" = just idle at its prompt, nothing to do
            s["status"] = "idle"
    elif ev == "Stop":
        note, urgent = pending_notices(s)
        if note and not d.get("stop_hook_active"):
            write_json(path, s)
            print(json.dumps({"decision": "block", "reason": note}))   # make the Conductor answer before it goes idle
            return
        s["status"], s["activity_at"] = "idle", now
        s["activity"] = "Idle — " + s.get("activity", "").replace("Idle — ", "")
        s["model"] = model_from_transcript(s.get("transcript") or d.get("transcript_path")) or s.get("model")
    elif ev == "SessionEnd":
        s["status"], s["ended_at"] = "ended", now
        for fn in os.listdir(os.path.join(STATE, "locks")) if os.path.isdir(os.path.join(STATE, "locks")) else []:
            lp = os.path.join(STATE, "locks", fn)
            if (read_json(lp) or {}).get("session") == sid:
                try: os.remove(lp)
                except OSError: pass
        if s["role"] not in ("solo", "judge"): log_event("session", f"{who} closed", who, color_of(s))
    write_json(path, s)

if __name__ == "__main__":
    try: main()
    except Exception: pass
    sys.exit(0)
