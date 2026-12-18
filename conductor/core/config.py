"""Paths, config.json and display names/labels. Everything else imports from here; this imports nothing of ours."""
import json, os, re, sys


HOME = os.environ.get("CONDUCTOR_HOME") or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

STATE = os.path.join(HOME, "state")

PLAYBOOKS = os.path.join(HOME, "playbooks")

EXAMPLES = os.path.join(HOME, "context")     # the context folder (was examples/ before 2026-12-03); one bucket per work plugin

OLD_EXAMPLES = os.path.join(HOME, "examples")

CONFIG_PATH = os.path.join(HOME, "config.json")

DEFAULTS = {
    "conductor_model": "claude-opus-5-5",   # the main agent's model (the key kept its old name)
    "dev_model": "",                        # Steve's model; empty = the main agent's (2026-12-18)
    "default_worker_model": "claude-sonnet-5-5",
    "rate_limits_path": "~/Claude Usage/state/rate_limits.json",
    "caps": {"conserve": 1, "normal": 2, "burn": 3},   # public defaults; config.json overrides
    "max_workers": 6,       # hard ceiling across the main agent and Steve; --force can't pass it
    "main_name": "Bob",     # the main agent's display name (2026-12-18: one main agent replaced Controllers + Orchestrator)
    "dev_name": "Steve",    # the developer's display name (2026-12-05): edits the app + core code
    "lock_ttl_minutes": 30,
    "usage_ledger_path": "~/Claude Usage/state/cost_cache.json",
    "colors": {"main": "#D97757", "worker": "#228B22", "dev": "#00A2FF"},   # Settings can change these
    "role_colors": {},          # playbook id -> hex, overrides the playbook's color (set from Settings)
    "notifications": {"enabled": True, "finished": True, "needs_you": True, "usage": True},
}

DEFAULT_COLORS = {"main": "#D97757", "worker": "#228B22", "dev": "#00A2FF"}

OLD_COLOR_KEYS = {"main": "conductor"}   # a color saved before 2026-12-18 under its old key still counts

def _color(k):
    try: saved = json.load(open(CONFIG_PATH)).get("colors") or {}
    except Exception: saved = {}
    v = saved.get(k) or saved.get(OLD_COLOR_KEYS.get(k, ""))
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v) else DEFAULT_COLORS[k]

MAIN_COLOR = _color("main")

WORKER_COLOR = _color("worker")

DEV_COLOR = _color("dev")

MAIN_ROLES = ("main", "conductor")   # "conductor" = a session opened before the 2026-12-18 rename

MN = lambda: cfg().get("main_name") or "Bob"             # the main agent's display name

DN = lambda: cfg().get("dev_name") or "Steve"            # the developer's display name

STEVE_DIR = os.path.join(HOME, "steve")                   # STEVE.md (his manual) + plugins/ (his dev skills, loaded only for them)

SOLO_COLOR = "#9AA0A6"

MODEL_NAMES = {"opus": "Opus", "sonnet": "Sonnet", "haiku": "Haiku", "fable": "Fable"}

def cfg():
    c = dict(DEFAULTS)
    try: c.update(json.load(open(CONFIG_PATH)))
    except Exception: pass
    return c

def model_label(m):
    """'claude-opus-5-5' -> 'Opus 5.5'."""
    if not m: return "?"
    s = str(m).lower()
    fam = next((v for k, v in MODEL_NAMES.items() if k in s), None)
    if not fam: return str(m)
    ver = re.search(r"(\d+)[-.](\d+)", s) or re.search(r"(\d+)", s)
    if not ver: return fam
    return f"{fam} {ver.group(1)}.{ver.group(2)}" if ver.lastindex == 2 else f"{fam} {ver.group(1)}"

def resolve_model(m):
    aliases = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5", "fable": "claude-fable-5-2"}
    aliases.update({model_label(x).lower(): x for x in MODEL_CHOICES})   # "Opus 5.5" works too
    return aliases.get((m or "").strip().lower(), m)

# The models the dashboard's dropdowns offer (2026-12-18: people have different Claude plans). One list, newest first
# within each family; add a new model here and every dropdown shows it.
MODEL_CHOICES = ["claude-fable-5-2", "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]

def main_model(): return resolve_model(cfg()["conductor_model"])
def dev_model(): return resolve_model(cfg().get("dev_model") or cfg()["conductor_model"])

def short_path(p):
    h = os.path.expanduser("~")
    return ("~" + p[len(h):]) if p and p.startswith(h) else (p or "")


def die(msg, code=1):
    print(msg, file=sys.stderr); sys.exit(code)
