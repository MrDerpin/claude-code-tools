"""Conductor hook. Claude Code runs this on SessionStart, UserPromptSubmit, PreToolUse, Notification, Stop and
SessionEnd for every session on this Mac (set in ~/.claude/settings.json). It:
1. keeps state/sessions/<session id>.json current: role, rank, model, what the session is doing right now;
2. guards file edits: before Edit/Write/MultiEdit/NotebookEdit, if a live session with a higher rank (lower number)
   holds a lock on that file, the edit is refused with a note to put the change in its report instead.
   Ranks: the main agent (Bob) and Steve 0, your own sessions 1, Workers 2+ in spawn order;
3. hands the main agent and Steve their notices: dashboard tasks, Worker questions, notes.
It must never break a session: any error just exits 0. Standard library only, so it runs fast with python3 -I.
"""
import hashlib, json, os, re, subprocess, sys, tempfile, time

HOME = os.environ.get("CONDUCTOR_HOME") or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
STATE = os.path.join(HOME, "state")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
LOOK_TOOLS = {"Read", "Grep", "Glob", "LS", "WebFetch", "WebSearch", "NotebookRead", "TodoWrite", "ToolSearch", "Skill"}   # looking, not doing
LOCK_TTL = 30 * 60
MAIN_ROLES = ("main", "conductor")   # "conductor": a session recorded before the 2026-12-18 rename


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

def ensure_session(d, sid):
    path = os.path.join(STATE, "sessions", sid + ".json")
    s = read_json(path)
    if s and s.get("status") != "ended": return s, path
    role = os.environ.get("CONDUCTOR_ROLE") or "solo"   # main (Bob) | dev (Steve) | worker | solo
    if role == "conductor": role = "main"   # the old name for the main agent (before 2026-12-18)
    s = {"id": sid, "pid": claude_pid(), "cwd": d.get("cwd") or os.getcwd(), "role": role,
         "rank": int(os.environ.get("CONDUCTOR_RANK") or (0 if role in MAIN_ROLES + ("dev",) else 1)),
         "worker_id": os.environ.get("CONDUCTOR_WORKER"), "transcript": d.get("transcript_path"),
         "model": model_from_transcript(d.get("transcript_path")), "status": "idle", "activity": "", "activity_at": time.time(), "started_at": time.time()}
    s["name"] = (cfg_value("main_name", "") or "Bob" if role == "main" else
                 (cfg_value("dev_name", "") or os.environ.get("CONDUCTOR_NAME") or "Steve") if role == "dev" else (s["worker_id"] or "session"))
    if s["worker_id"]:
        wp = os.path.join(STATE, "workers", s["worker_id"] + ".json")
        w = read_json(wp)
        if w:
            w.update({"session_id": sid, "pid": s["pid"], "status": "working"})
            write_json(wp, w)
    return s, path

def cfg_value(k, default):
    try: return (read_json(os.path.join(HOME, "config.json"), {}) or {}).get(k) or default
    except Exception: return default

def is_main(s): return s.get("role") in MAIN_ROLES

def color_of(s):
    colors = cfg_value("colors", {}) or {}
    if is_main(s): return colors.get("main") or colors.get("conductor") or "#D97757"
    if s.get("role") == "dev": return colors.get("dev") or "#00A2FF"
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
                    "report and carry on with the rest of your task.")
    write_json(lp, {"path": fp, "session": s["id"], "pid": s.get("pid"), "rank": s.get("rank", 1),
                    "who": s.get("name") or "session", "t": now})
    return None

def pending_notices(s):
    """What the main agent or Steve must see now: its Workers' questions, dashboard tasks for it, and notes left for it."""
    if not (is_main(s) or s.get("role") == "dev"): return "", False   # Steve shares the Worker pool, so he gets the same notices
    msgs, urgent = [], False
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
        files = t.get("files") or []
        msgs.append(f"[Dashboard task {t['id']}] the user " + ("dropped files for you:\n" if files else "typed a task for you, no files.\n") +
                    "".join(f"- {f}\n" for f in files) +
                    f"What he wants: {t.get('note') or 'no note, so infer the most useful job from the files'}.\n" +
                    "Handle it like any request from them: do it yourself or hand parts to Workers (`conductor spawn`), whichever is cheaper. "
                    "If you're mid-task, finish your current step first.")
        t["delivered"] = True; write_json(p, t); urgent = True
        try: set_current(s["id"], t["id"])
        except Exception: pass
    for nm in ([s["name"]] if s.get("name") else []):   # notes left with `conductor note <name>` (and Worker start/end updates) for this session
        np_ = os.path.join(STATE, "notes", nm.lower() + ".json")
        notes = read_json(np_, []) or []
        if notes:
            for x in notes:
                msgs.append(f"[Note for {nm} from {x.get('from', 'someone')}, left {time.strftime('%-I:%M %p', time.localtime(x['t']))}] {x['text']}")
            try:
                os.makedirs(os.path.join(STATE, "notes", "delivered"), exist_ok=True)
                os.replace(np_, os.path.join(STATE, "notes", "delivered", f"{nm.lower()}-{int(time.time())}.json"))
            except OSError: pass
    return "\n".join(msgs), urgent

def _cur_path(sid):
    os.makedirs(os.path.join(STATE, "current"), exist_ok=True)
    return os.path.join(STATE, "current", sid + ".json")

def set_current(sid, task, new_turn=False):
    """The task the main agent is working on now (Workers it spawns attach to it) and every task this turn touched
    (they all get the turn's final reply as their outcome)."""
    c = {} if new_turn else (read_json(_cur_path(sid), {}) or {})
    turn = [t for t in c.get("turn", []) if t != task] + [task]
    write_json(_cur_path(sid), {"task": task, "turn": turn[-6:], "at": time.time()})

def record_prompt(s, prompt):
    p = (prompt or "").strip()
    if not p: return
    m = re.match(r"New task (t\d+) from", p)
    if m: set_current(s["id"], m.group(1), new_turn=True); return   # a dashboard task: the typed wake-up line or the first message
    m = re.match(r"Worker (w\d+) finished\. Its note is attached", p)
    if m:   # the typed wake-up line when a Worker finishes (bin/conductor _wake_parent): the report belongs to that Worker's task
        w = read_json(os.path.join(STATE, "workers", m.group(1) + ".json"), {}) or {}
        if w.get("task_id"): set_current(s["id"], w["task_id"], new_turn=True)
        return
    tid = "p%d" % int(time.time() * 1000)
    os.makedirs(os.path.join(STATE, "tasks"), exist_ok=True)
    write_json(os.path.join(STATE, "tasks", tid + ".json"), {"id": tid, "kind": "prompt", "owner": s["id"],
               "owner_name": s.get("name") or "Bob", "created": time.time(), "prompt": p[:2000]})
    set_current(s["id"], tid, new_turn=True)

def last_reply(transcript):
    """The last assistant text in a transcript (reads only the tail)."""
    try:
        with open(transcript, "rb") as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 400_000)); lines = f.read().split(b"\n")
        for l in reversed(lines):
            if b'"assistant"' not in l: continue
            try: e = json.loads(l)
            except Exception: continue
            m = e.get("message") or {}
            if e.get("type") != "assistant" or not isinstance(m, dict): continue
            txt = "".join(c.get("text", "") for c in (m.get("content") or []) if isinstance(c, dict) and c.get("type") == "text").strip()
            if txt: return txt
    except Exception: pass
    return ""

def record_outcome(s, d):
    c = read_json(_cur_path(s["id"]), {}) or {}
    if not c.get("turn"): return
    txt = d.get("last_assistant_message") or last_reply(s.get("transcript") or d.get("transcript_path") or "")
    if not txt: return
    os.makedirs(os.path.join(STATE, "outcomes"), exist_ok=True)
    for t in c["turn"]:
        write_json(os.path.join(STATE, "outcomes", t + ".json"), {"text": txt[:3000], "t": time.time(), "by": s.get("name")})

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
        if s["role"] != "solo": log_event("session", f"{who} is up", who, color_of(s))
    elif ev == "UserPromptSubmit":
        s["status"], s["activity"], s["activity_at"] = "working", "Prompt: " + short(d.get("prompt"), 120), now
        s["turn_start"], s["turn_tools"], s["turn_work"] = now, 0, 0
        if is_main(s):
            try: record_prompt(s, d.get("prompt"))
            except Exception: pass
        note, _ = pending_notices(s)
        if note:
            write_json(path, s)
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))
            return
        if is_main(s): log_event("prompt", f"{who}: {short(d.get('prompt'), 140)}", who, color_of(s))
    elif ev == "PreToolUse":
        tool, ti = d.get("tool_name", ""), d.get("tool_input") or {}
        s["status"], s["activity"], s["activity_at"] = "working", describe(tool, ti), now
        s["turn_tools"] = s.get("turn_tools", 0) + 1
        if tool not in LOOK_TOOLS: s["turn_work"] = s.get("turn_work", 0) + 1   # the final-report nudge counts only these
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
            print(json.dumps({"decision": "block", "reason": note}))   # make it answer before it goes idle
            return
        reply = (d.get("last_assistant_message") or "").strip()
        if is_main(s) and not d.get("stop_hook_active") and s.get("turn_work", 0) > 0 \
                and s.get("turn_start") and s.get("nudged_turn") != s["turn_start"] and not reply.endswith("?"):
            # 2026-12-18: only turns that did work (not just reading or loading a skill), and never when Bob ended by asking
            # The user something: in tutoring those nudges cost an Opus turn each to say "no final report yet".
            say = read_json(os.path.join(STATE, "say", sid + ".json"), {}) or {}
            if not ((say.get("say") or "").lower().startswith("final report") and (say.get("updated") or 0) >= s["turn_start"]):
                s["nudged_turn"] = s["turn_start"]
                try: record_outcome(s, d)   # the real answer is the outcome; the reply to this nudge only replaces it if it's a final report
                except Exception: pass
                write_json(path, s)
                print(json.dumps({"decision": "block", "reason":
                    "No final report this turn. If the job the user gave you is finished, run `conductor say \"Final report. Done: … "
                    "Open: … Needs the user: … (or none)\"` now (under 240 characters), then stop. If you're still mid-job or "
                    "waiting on the user's answer, don't send one; just stop again."}))
                return
        s["status"], s["activity_at"] = "idle", now
        s["activity"] = "Idle — " + s.get("activity", "").replace("Idle — ", "")
        after_nudge = d.get("stop_hook_active") and s.get("nudged_turn") == s.get("turn_start")
        if is_main(s) and (not after_nudge or reply.lower().startswith("final report")):
            try: record_outcome(s, d)
            except Exception: pass
        s["model"] = model_from_transcript(s.get("transcript") or d.get("transcript_path")) or s.get("model")
    elif ev == "SessionEnd":
        s["status"], s["ended_at"] = "ended", now
        for fn in os.listdir(os.path.join(STATE, "locks")) if os.path.isdir(os.path.join(STATE, "locks")) else []:
            lp = os.path.join(STATE, "locks", fn)
            if (read_json(lp) or {}).get("session") == sid:
                try: os.remove(lp)
                except OSError: pass
        if s["role"] != "solo": log_event("session", f"{who} closed", who, color_of(s))
        if is_main(s) or s["role"] == "dev":   # tidy its finished Workers off the dashboard (they're kept in history)
            try: subprocess.Popen([sys.executable, os.path.join(HOME, "bin", "conductor"), "clear", "--parent", sid],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            except Exception: pass
    write_json(path, s)

if __name__ == "__main__":
    try: main()
    except Exception: pass
    sys.exit(0)
