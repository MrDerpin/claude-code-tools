"""File locks: which session holds which file (taken by the hook before an edit; ranks decide who wins)."""
import hashlib, os, sys, time

from .config import STATE, cfg
from .store import alive, d, read_json


def lock_path(fp):
    """The lock file for a path. Same key as the hook's check_lock: the real path (links and /tmp vs /private/tmp
    resolved), case-folded on macOS and Windows, whose disks treat MEMO.md and memo.md as one file."""
    fp = os.path.realpath(os.path.expanduser(fp))
    key = fp.lower() if sys.platform in ("darwin", "win32") else fp
    return os.path.join(d("locks"), hashlib.sha1(key.encode()).hexdigest()[:16] + ".json")


def release_locks(sid):
    if not sid: return
    for fn in os.listdir(d("locks")):
        p = os.path.join(STATE, "locks", fn)
        if (read_json(p) or {}).get("session") == sid:
            try: os.remove(p)
            except OSError: pass


def live_locks():
    ttl = cfg()["lock_ttl_minutes"] * 60
    out = []
    for fn in os.listdir(d("locks")):
        p = os.path.join(STATE, "locks", fn)
        l = read_json(p)
        if not l or not alive(l.get("pid")) or time.time() - l.get("t", 0) > ttl:
            try: os.remove(p)
            except OSError: pass
            continue
        out.append(l)
    return sorted(out, key=lambda l: l.get("rank", 9))
