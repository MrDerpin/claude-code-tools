"""Which Claude models this Mac's Claude Code login can use (2026-12-18: people have different plans, and the dropdowns
should list only what works). Claude Code has no command that lists them, so `conductor models --refresh` sends each
model in MODEL_CHOICES a one-word request (no tools, no hooks or plugins from user settings, no saved session) and checks
which model actually answered: Claude Code answers a request for a model the account can't use with a different one.
Results go in state/models.json; the dropdowns only read that file. Each check costs a fraction of a cent."""
import json, os, shutil, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor

from .config import MODEL_CHOICES
from .store import d, read_json, write_json

STALE_AFTER = 7 * 86400   # `models --if-stale` (the app at launch) checks again after a week


def _path(): return os.path.join(d(), "models.json")


def probe(model):
    """True if `model` answered itself, False if another model answered for it, None if the check couldn't run
    (offline, not logged in, claude missing)."""
    cwd = tempfile.mkdtemp(prefix="conductor-model-check-")   # an empty folder: no project settings either
    try:
        r = subprocess.run(["claude", "-p", "--setting-sources", "project", "--model", model, "--system-prompt", "Reply with OK.",
                            "--tools", "", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                            "--output-format", "json", "OK"], cwd=cwd, capture_output=True, text=True, timeout=90)
        out = json.loads(r.stdout or "{}")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    if not isinstance(out, dict) or out.get("is_error"): return None
    used = {(v or {}).get("canonicalModel") or k for k, v in (out.get("modelUsage") or {}).items()}
    return (model in used) if used else None


def cached():
    return read_json(_path(), {}) or {}


def refresh():
    """Checks every model in MODEL_CHOICES at once and saves {available, unavailable, checked}. A model whose check
    couldn't run keeps its last result; if no check ran at all, nothing is saved (nothing gets hidden on a guess)."""
    with ThreadPoolExecutor(max_workers=len(MODEL_CHOICES)) as ex:
        res = dict(zip(MODEL_CHOICES, ex.map(probe, MODEL_CHOICES)))
    old = cached()
    if all(v is None for v in res.values()): return {**old, "error": "Couldn't check: is Claude Code logged in?"}
    was_out = set(old.get("unavailable") or [])
    out = [m for m in MODEL_CHOICES if res[m] is False or (res[m] is None and m in was_out)]
    data = {"available": [m for m in MODEL_CHOICES if m not in out], "unavailable": out, "checked": time.time()}
    write_json(_path(), data)
    return data


def stale():
    return time.time() - (cached().get("checked") or 0) > STALE_AFTER


def usable():
    """The models the dropdowns list: every choice except the ones a check found this login can't use. A model never
    checked (just added to MODEL_CHOICES, or no check has run yet) is listed."""
    out = set(cached().get("unavailable") or [])
    return [m for m in MODEL_CHOICES if m not in out]
