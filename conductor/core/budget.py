"""Budget mode (conserve / normal / burn) from the live usage reading, and how many Workers it allows."""
import os, time

from .config import cfg
from .store import read_json


def _num(v):
    try: return float(v) if v is not None else None
    except (TypeError, ValueError): return None


def budget():
    c = cfg()
    rl = read_json(os.path.expanduser(c["rate_limits_path"]), {}) or {}   # written by another tool: trust nothing in it
    rl = rl if isinstance(rl, dict) else {}
    five, week = (x if isinstance(x, dict) else {} for x in (rl.get("five_hour"), rl.get("seven_day")))
    now = time.time()
    used, resets, week_used = _num(five.get("used_percentage")), _num(five.get("resets_at")), _num(week.get("used_percentage"))
    if resets and resets < now: used, resets = None, None  # that window already reset; no fresh reading yet
    mins = round((resets - now) / 60) if resets else None
    if week_used is not None and week_used >= 90: mode, why = "conserve", f"weekly limit at {week_used:.0f}%"
    elif used is None: mode, why = "normal", "no live usage reading (the Claude Usage tool writes it; see rate_limits_path in config.json)"
    elif used >= 85: mode, why = "conserve", f"session {used:.0f}% used"
    elif mins is not None and mins <= 60 and used <= 75:
        mode, why = "burn", f"{mins} min left in the window with {100 - used:.0f}% unused — it's lost at reset"
    else: mode, why = "normal", f"session {used:.0f}% used, resets in {mins} min" if mins is not None else "normal"
    return {"used": used, "resets_at": resets, "minutes_left": mins, "week_used": week_used,
            "mode": mode, "why": why, "cap": min(c["caps"][mode], c["max_workers"]), "max_workers": c["max_workers"]}
