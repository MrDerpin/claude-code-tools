"""Reading and writing state/: small JSON files written atomically, plus the two append-only feeds
(activity.jsonl for the dashboard, task_events.jsonl for History). The only place that knows the file layout."""
import json, os, tempfile, time

from .config import STATE


def d(*parts):
    p = os.path.join(STATE, *parts)
    os.makedirs(p, exist_ok=True)
    return p

def read_json(path, default=None):
    """A JSON file's contents, or `default` when it's missing, unreadable, or (when a default is given) not the same
    kind of value as the default: a list where an object belongs can't crash the caller."""
    try:
        with open(path) as f: v = json.load(f)
    except Exception: return default
    if default is not None and not isinstance(v, type(default)): return default
    return v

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

class dir_lock:
    """Held while a small state file is read and rewritten, so two processes can't overwrite each other's change. A
    folder is the lock because mkdir is atomic on every OS; one left by a crash expires after `stale` seconds. After
    `wait` seconds it goes ahead anyway (a note is better duplicated than lost)."""
    def __init__(self, path, wait=2, stale=10): self.p, self.wait, self.stale = path, wait, stale
    def __enter__(self):
        for _ in range(int(self.wait / 0.02)):
            try: os.mkdir(self.p); return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.p) > self.stale: os.rmdir(self.p)
                except OSError: pass
                time.sleep(0.02)
        return self   # still busy after 2 s: go ahead rather than lose the note
    def __exit__(self, *a):
        try: os.rmdir(self.p)
        except OSError: pass

def note_key(name):
    """The file name for a session's notes: its name lowercased, anything but letters, digits, - _ . replaced (so a
    name can't point outside notes/). The hook computes the same key."""
    import re
    return re.sub(r"[^\w.-]+", "_", (name or "").strip().lower()).strip("._") or "unnamed"

def notes_lock(name):
    """Taken by the writers of notes/<name>.json and by the hook when it hands them over (the hook has its own copy,
    since it doesn't import core/), so a note written at the same moment is never dropped."""
    return dir_lock(os.path.join(d("notes"), note_key(name) + ".lock"))

def add_note(name, text, sender):
    """Leave a note for the session called `name`; the hook hands it over with that session's next prompt or tool use."""
    p = os.path.join(d("notes"), note_key(name) + ".json")
    with notes_lock(name):
        notes = read_json(p, []) or []
        notes.append({"text": text[:1500], "t": time.time(), "from": sender})
        write_json(p, notes)

def fmt_date(dt, fmt):
    """dt.strftime(fmt), where %-I, %-d and %-m (no leading zero) also work on Windows, whose strftime lacks them."""
    import re
    return dt.strftime(re.sub(r"%-(\w)", lambda m: dt.strftime("%" + m.group(1)).lstrip("0") or "0", fmt))

def clock(t):
    """"3:05 PM" for a timestamp."""
    from datetime import datetime
    return fmt_date(datetime.fromtimestamp(t), "%-I:%M %p")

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
