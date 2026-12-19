"""Paths, config.json and display names/labels. Everything else imports from here; this imports nothing of ours."""
import json, os, re, sys


HOME = os.environ.get("CONDUCTOR_HOME") or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

STATE = os.path.join(HOME, "state")

PLAYBOOKS = os.path.join(HOME, "playbooks")

EXAMPLES = os.path.join(HOME, "context")     # the context folder (was examples/ before 2026-12-03); one bucket per work plugin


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
    "role_colors": {},          # playbook id -> hex, overrides the playbook's color (set from Settings)
    "notifications": {"enabled": True, "finished": True, "needs_you": True, "usage": True,
                      "weekly_recap": True},   # weekly_recap: Friday-evening cost recap (2026-12-18)
    # Dashboard drops that clearly ask for one small check (proofread a .docx, look over a deck...) skip the main agent
    # and go to a suggestions-only Worker (core/drop_rules.py, 2026-12-18). drop_rules: extra/override rules by name.
    "drop_rules_enabled": True,
    "drop_rules": [],
    "user_name": "",        # what every agent calls the user (2026-12-18; the hook tells Bob, Steve and Workers at start)
    "user_pronouns": "",    # e.g. "she/her", "they/them"; optional
    "user_name_asked": False,   # Bob has asked for the user's name (set by `settings set user_name`, or by Bob when they decline)
    # The app's first-run setup window has been finished (conductor welcome save). True here so an existing install never
    # sees the window on upgrade; config.example.json (where a new install starts) has false. (2026-12-18)
    "setup_done": True,
}

DEFAULT_COLORS = {"main": "#D97757", "worker": "#228B22", "dev": "#00A2FF"}

OLD_COLOR_KEYS = {"main": "conductor"}   # a color saved before 2026-12-18 under its old key still counts

def _color(k):
    try:
        with open(CONFIG_PATH) as f: saved = json.load(f).get("colors") or {}
    except Exception: saved = {}
    v = saved.get(k) or saved.get(OLD_COLOR_KEYS.get(k, ""))
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v) else DEFAULT_COLORS[k]

MAIN_COLOR = _color("main")

WORKER_COLOR = _color("worker")

DEV_COLOR = _color("dev")

MAIN_ROLES = ("main", "conductor")   # "conductor" = a session opened before the 2026-12-18 rename

MN = lambda: cfg().get("main_name") or "Bob"             # the main agent's display name

DN = lambda: cfg().get("dev_name") or "Steve"            # the developer's display name

STEVE_DIR = os.path.join(HOME, "steve")                   # STEVE.md (his manual) + plugins/ (his dev skills, loaded only for him)

SOLO_COLOR = "#9AA0A6"

MODEL_NAMES = {"opus": "Opus", "sonnet": "Sonnet", "haiku": "Haiku", "fable": "Fable"}

def read_text(path, **kw):
    """A file's whole text, closing it straight away."""
    with open(path, **kw) as f: return f.read()

def lines(path, **kw):
    """A file's lines, one at a time; the file closes when the loop ends (or stops early)."""
    with open(path, **kw) as f: yield from f

def raw_config():
    """config.json as saved ({} if there's none). One that doesn't parse stops the command with a clear message: every
    writer starts from this, so a typo must never lead to the file being rewritten without the user's settings."""
    try: c = json.loads(read_text(CONFIG_PATH))
    except FileNotFoundError: return {}
    except (OSError, ValueError) as e: die(f"{CONFIG_PATH} isn't valid JSON ({e}). Fix it, then try again; nothing was changed.")
    return c if isinstance(c, dict) else die(f"{CONFIG_PATH} should hold a JSON object; nothing was changed.")

def save_config(raw):
    """Writes config.json (2 spaces, non-ASCII kept as is, atomically). Callers start from raw_config()."""
    import tempfile
    text = json.dumps(raw, indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(CONFIG_PATH) or ".", prefix=".config.")
    with os.fdopen(fd, "w", encoding="utf-8") as f: f.write(text)
    try: mode = os.stat(CONFIG_PATH).st_mode & 0o777
    except OSError: mode = 0o644
    os.chmod(tmp, mode)   # mkstemp makes it owner-only
    os.replace(tmp, CONFIG_PATH)

def cfg():
    """The settings: defaults, then config.json on top. A broken config.json reads as defaults here (so the dashboard
    keeps working) with one line on stderr; saving refuses until it's fixed (raw_config)."""
    c = dict(DEFAULTS)
    try:
        saved = json.loads(read_text(CONFIG_PATH))
        if isinstance(saved, dict): c.update(saved)
    except FileNotFoundError: pass
    except (OSError, ValueError):
        if not getattr(cfg, "_warned", False):
            cfg._warned = True; print(f"Warning: {CONFIG_PATH} isn't valid JSON; using the defaults until it's fixed.", file=sys.stderr)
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

def checked_model(m):
    """A model name from a command line, resolved ("sonnet", "Opus 5.5" or a full id), or the reason it can't be used.
    Unknown names are refused; a full claude-* id that isn't in MODEL_CHOICES is let through (a newer model)."""
    from .models import cached
    r = resolve_model(m)
    if not r or (r not in MODEL_CHOICES and not str(r).startswith("claude-")):
        return None, f"Unknown model '{m}'. Use one of: " + ", ".join(model_label(x) for x in MODEL_CHOICES) + " (or opus, sonnet, haiku)."
    if r in (cached().get("unavailable") or []):
        return None, f"Your Claude login can't use {model_label(r)} (conductor models)."
    return r, ""

def main_model(): return resolve_model(cfg()["conductor_model"])
def dev_model(): return resolve_model(cfg().get("dev_model") or cfg()["conductor_model"])

def short_path(p):
    h = os.path.expanduser("~")
    return ("~" + p[len(h):]) if p and p.startswith(h) else (p or "")


def die(msg, code=1):
    print(msg, file=sys.stderr); sys.exit(code)
