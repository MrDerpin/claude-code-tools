"""File locks: which session holds which file (taken by the hook before an edit; ranks decide who wins)."""
import hashlib, os, time

from .config import STATE, cfg
from .store import alive, d, read_json


def lock_path(fp): return os.path.join(d("locks"), hashlib.sha1(fp.encode()).hexdigest()[:16] + ".json")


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
