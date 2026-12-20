"""Settings shown in the dashboard's Settings sheet (names, colors, notifications) and look-alike color warnings."""
import re

from .models import cached as models_cached, usable as usable_models
from .config import DEFAULT_COLORS, DEFAULTS, DEV_COLOR, DN, MAIN_COLOR, MN, MODEL_CHOICES, WORKER_COLOR, cfg, dev_model, main_model, model_label
from .playbooks import playbooks


def _oklab(h):
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    q = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * q, 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * q,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * q)


def color_warnings(threshold=10):
    """Pairs of dashboard colors closer than ΔE 10 (OKLab x100). A warning only; nothing is blocked."""
    named = [(MN(), MAIN_COLOR), (DN(), DEV_COLOR), ("Worker figures", WORKER_COLOR)] + \
            [(p.get("role", p["id"]), p.get("color", "")) for p in playbooks()]
    named = [(n, c) for n, c in named if re.fullmatch(r"#[0-9A-Fa-f]{6}", c or "")]
    out = []
    for i in range(len(named)):
        for j in range(i + 1, len(named)):
            if "Worker figures" in (named[i][0], named[j][0]) and j >= 3: continue   # figures sit apart from role colors
            de = 100 * sum((x - y) ** 2 for x, y in zip(_oklab(named[i][1]), _oklab(named[j][1]))) ** 0.5
            if de < threshold: out.append({"a": named[i][0], "b": named[j][0], "delta_e": round(de, 1),
                                           "text": f"{named[i][0]} and {named[j][0]} look alike (ΔE {de:.0f})."})
    return out


def user_text_error(val, what="A name"):
    """Why a user name or pronouns can't be saved, or "" if they can: no control characters (so the hook's one line
    stays one line), at most 40 characters. Empty is allowed (it clears the setting)."""
    if re.search(r"[\x00-\x1f\x7f]", val or ""): return f"{what} can't contain line breaks or control characters."
    if len(val or "") > 40: return f"{what} can be at most 40 characters."
    return ""


def settings_view():
    c = cfg(); n = {**DEFAULTS["notifications"], **(c.get("notifications") or {})}
    return {"main_name": MN(), "dev_name": DN(),
            "user_name": c.get("user_name") or "", "user_pronouns": c.get("user_pronouns") or "",
            "sec_user_agent": c.get("sec_user_agent") or "", "setup_done": bool(c.get("setup_done")),
            "colors": {"main": MAIN_COLOR, "worker": WORKER_COLOR, "dev": DEV_COLOR},
            "roles": [{"id": p["id"], "role": p.get("role", p["id"]), "color": p.get("color", ""), "default": p.get("default_color", "")}
                      for p in playbooks()],
            "notifications": n,
            "models": {"main": main_model(), "dev": dev_model(), "main_label": model_label(main_model()), "dev_label": model_label(dev_model())},
            # only models this login can use (core/models.py), plus a saved one that isn't, so the picker can show it
            "model_choices": [{"id": m, "label": model_label(m), "usable": m in usable_models()}
                              for m in MODEL_CHOICES if m in usable_models() or m in (main_model(), dev_model())],
            "models_checked": models_cached().get("checked") or 0,
            "defaults": {"main_name": DEFAULTS["main_name"], "dev_name": DEFAULTS["dev_name"], "colors": DEFAULT_COLORS},
            "warnings": color_warnings()}
