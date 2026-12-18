"""Settings shown in the dashboard's Settings sheet (names, colors, notifications) and look-alike color warnings."""
import re

from .config import DEFAULT_COLORS, DEFAULTS, DEV_COLOR, DN, MAIN_COLOR, MN, WORKER_COLOR, cfg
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
    named = [(MN(), MAIN_COLOR), ("Developer", DEV_COLOR), ("Worker figures", WORKER_COLOR)] + \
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


def settings_view():
    c = cfg(); n = {**DEFAULTS["notifications"], **(c.get("notifications") or {})}
    return {"main_name": MN(), "dev_name": DN(),
            "colors": {"main": MAIN_COLOR, "worker": WORKER_COLOR, "dev": DEV_COLOR},
            "roles": [{"id": p["id"], "role": p.get("role", p["id"]), "color": p.get("color", ""), "default": p.get("default_color", "")}
                      for p in playbooks()],
            "notifications": n,
            "defaults": {"main_name": DEFAULTS["main_name"], "dev_name": DEFAULTS["dev_name"], "colors": DEFAULT_COLORS},
            "warnings": color_warnings()}
