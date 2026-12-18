"""Reading and writing state/: small JSON files written atomically, plus the two append-only feeds
(activity.jsonl for the dashboard, task_events.jsonl for History). The only place that knows the file layout."""
import json, os, tempfile, time

from .config import STATE


def d(*parts):
    p = os.path.join(STATE, *parts)
    os.makedirs(p, exist_ok=True)
    return p

def read_json(path, default=None):
    try:
        with open(path) as f: return json.load(f)
    except Exception: return default

def write_json(path, data):
    """Atomic write, skipped when the file already holds exactly this (stage 5: the app watches state/ for changes, so
    an unchanged rewrite would wake it for nothing)."""
    text = json.dumps(data, indent=1)
    try:
        with open(path) as f:
            if f.read() == text: return
    except OSError: pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(fd, "w") as f: f.write(text)
    os.replace(tmp, path)  # atomic: the dashboard never reads half a file

def alive(pid):
    if not pid: return False
    try: os.kill(int(pid), 0); return True
    except ProcessLookupError: return False
    except PermissionError: return True
    except Exception: return False

def log_event(kind, text, who="", color=""):
    try:
        with open(os.path.join(d(), "activity.jsonl"), "a") as f:
            f.write(json.dumps({"t": time.time(), "kind": kind, "who": who, "text": text[:300], "color": color}) + "\n")
    except Exception: pass

def task_event(task_id, text):
    """One line of back-and-forth for a History row (append-only; survives clear and cleanup)."""
    if not task_id: return
    try:
        with open(os.path.join(d(), "task_events.jsonl"), "a") as f:
            f.write(json.dumps({"task": task_id, "t": time.time(), "text": text[:300]}) + "\n")
    except Exception: pass

def tail_events(n):
    p = os.path.join(d(), "activity.jsonl")
    try:
        with open(p, "rb") as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 200_000)); raw = f.read()
    except OSError: return []
    out = []
    for line in raw.splitlines()[-n:]:
        try: out.append(json.loads(line))
        except Exception: pass
    return out
