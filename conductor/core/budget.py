"""Budget mode (conserve / normal / burn) from the live usage reading, and how many Workers it allows."""
import os, time

from .config import cfg
from .store import read_json


def budget():
    c = cfg()
    rl = read_json(os.path.expanduser(c["rate_limits_path"]), {}) or {}
    five, week = rl.get("five_hour") or {}, rl.get("seven_day") or {}
    now = time.time()
    used, resets = five.get("used_percentage"), five.get("resets_at")
    if resets and float(resets) < now: used, resets = None, None  # that window already reset; no fresh reading yet
    mins = round((float(resets) - now) / 60) if resets else None
    week_used = week.get("used_percentage")
    if week_used is not None and week_used >= 90: mode, why = "conserve", f"weekly limit at {week_used:.0f}%"
    elif used is None: mode, why = "normal", "no live usage reading (open any Claude Code session to refresh it)"
    elif used >= 85: mode, why = "conserve", f"session {used:.0f}% used"
    elif mins is not None and mins <= 60 and used <= 75:
        mode, why = "burn", f"{mins} min left in the window with {100 - used:.0f}% unused — it's lost at reset"
    else: mode, why = "normal", f"session {used:.0f}% used, resets in {mins} min" if mins is not None else "normal"
    return {"used": used, "resets_at": resets, "minutes_left": mins, "week_used": week_used,
            "mode": mode, "why": why, "cap": min(c["caps"][mode], c["max_workers"]), "max_workers": c["max_workers"]}
