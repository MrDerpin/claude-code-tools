"""Final reports written by a cheap model (2026-12-18, the user's ask: "a worker streamline the rough summary bob gives").

When the main agent ends a turn that did work without sending `conductor say "Final report. …"` himself, the hook
records his last reply as the turn's outcome, writes a job file (state/final_reports/<session>-<turn ms>.json) and
starts `conductor _final_report <session> <turn ms>` in the background. That runs run() below: one headless Haiku call
(no tools, no hooks, no MCP servers, no skills, no saved session, from an empty temp folder, so it never shows up as a
session or a Worker and never counts against the Worker cap) turns the reply into one line, "Final report. Done: …
Open: … Needs the user: …". The line becomes Bob's status line (unless he has said something newer) and the outcome of
the turn's tasks (unless a later turn already replaced it). Any failure leaves the rough outcome as it was.
"""
import json, os, shutil, subprocess, tempfile, time

from .config import MAIN_COLOR, resolve_model
from .store import d, log_event, read_json, write_json

MODEL = "haiku"
MAX_LEN = 240       # = `conductor say`'s cut-off
TIMEOUT = 60
KEEP_JOBS = 2 * 86400

INSTRUCTION = (
    "You turn an AI assistant's last message to its user into a one-line final report for a status dashboard. "
    "Reply with exactly one line of at most 200 characters (shorten each part to fit), in this exact form: "
    "Final report. Done: <what was done>. Open: <what is still open, or none>. Needs the user: <what the user must do, or none>. "
    "Use only facts stated in the text you are given. Don't invent, don't add advice, no markdown, no quotes, nothing "
    "before or after the line.")


def job_path(sid, turn_ms):
    return os.path.join(d("final_reports"), f"{sid}-{turn_ms}.json")   # = the hook's start_final_report()


def _prompt_of(tasks):
    """What the user asked this turn: the prompt of a typed prompt task, or a dashboard task's note."""
    for t in reversed(tasks or []):
        rec = read_json(os.path.join(d("tasks"), t + ".json"), {}) or {}
        if rec.get("prompt"): return str(rec["prompt"])
        rec = read_json(os.path.join(d("inbox"), t + ".json"), {}) or {}
        if rec.get("note"): return str(rec["note"])
    return ""


def clean(text):
    """The model's answer as one valid report line, or "" if it isn't one."""
    lines = [" ".join(l.split()).strip("`\"' *") for l in str(text or "").splitlines()]
    line = next((l for l in lines if l), "")
    if not line: return ""
    if not line.lower().startswith("final report"):
        if "done:" not in line.lower(): return ""
        line = "Final report. " + line
    return line if len(line) <= MAX_LEN else line[: MAX_LEN - 1].rstrip() + "…"


def claude_args(model):
    """The headless call (mirrors core/models.probe): user settings (and so the Conductor hook and plugins) aren't
    loaded, no tools, no MCP servers, no skills list, nothing saved to the session list."""
    return ["claude", "-p", "--setting-sources", "project", "--model", model, "--system-prompt", INSTRUCTION,
            "--tools", "", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
            "--output-format", "json"]


def summarize(reply, prompt=""):
    """One Haiku call: the report line, or "" when the call fails or answers with something else."""
    text = (f"The user's request:\n{prompt[:2000]}\n\n" if prompt else "") + f"The assistant's last message:\n{reply[:6000]}"
    cwd = tempfile.mkdtemp(prefix="conductor-final-report-")   # an empty folder: no project settings or CLAUDE.md either
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("CONDUCTOR_") and k not in ("CLAUDE_PID", "CLAUDE_CODE_SESSION_ID")}
    env["CONDUCTOR_QUIET"] = "1"   # the hook ignores sessions with this set, should it ever run here
    try:
        r = subprocess.run(claude_args(resolve_model(MODEL)), input=text, cwd=cwd, env=env, capture_output=True,
                           text=True, timeout=TIMEOUT)
        out = json.loads(r.stdout or "{}")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return ""
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    if not isinstance(out, dict) or out.get("is_error"): return ""
    return clean(out.get("result"))


def apply(job, line):
    """Write the line as the status line and the turn's outcome, but never over something newer."""
    sid, by, now = job.get("sid") or "", job.get("by") or "Bob", time.time()
    sp = os.path.join(d("say"), sid + ".json")
    say = read_json(sp, {}) or {}
    if (say.get("updated") or 0) <= (job.get("at") or 0):   # he hasn't said anything since the turn ended
        say.update({"say": line, "updated": now, "auto": True})
        write_json(sp, say)
        log_event("say", line, by, MAIN_COLOR)
    for t in job.get("tasks") or []:
        op = os.path.join(d("outcomes"), t + ".json")
        o = read_json(op, {}) or {}
        if o and o.get("text") != job.get("rough"): continue   # a later turn wrote its own outcome
        write_json(op, {"text": line, "t": now, "by": by, "reply": (job.get("rough") or "")[:3000], "auto": True})


def prune():
    folder = d("final_reports")
    for fn in os.listdir(folder):
        p = os.path.join(folder, fn)
        try:
            if time.time() - os.path.getmtime(p) > KEEP_JOBS: os.remove(p)
        except OSError: pass


def run(sid, turn_ms):
    """`conductor _final_report`: summarize one turn. Returns the line, or "" (the rough outcome stays)."""
    p = job_path(sid, turn_ms)
    job = read_json(p, {}) or {}
    if job.get("status") != "running": return ""
    job["pid"] = os.getpid(); write_json(p, job)
    line = ""
    try:
        line = summarize(job.get("reply") or "", _prompt_of(job.get("tasks")))
        if line: apply(job, line)
    finally:
        job.update({"status": "done" if line else "failed", "line": line, "ended": time.time()})
        write_json(p, job)
        prune()
    return line
