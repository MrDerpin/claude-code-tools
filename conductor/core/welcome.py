"""First-run setup (2026-12-18): what the app's setup window shows (`conductor welcome status --json`) and saves
(`conductor welcome save`): your Claude login and models, your name and pronouns, your plugins, and five optional
questions whose answers go in context/you/About me.md. Replaces the Quick Start popping up on first launch."""
import json, os, re, subprocess, time

from .config import EXAMPLES, MN, cfg, die, model_label, raw_config, save_config
from .models import cached as models_cached, refresh as models_refresh, stale as models_stale, usable
from .plugins import plugin_list, plugin_set
from .settings import user_text_error

# The five questions: short, all optional, for any kind of user. The answers become context/you/About me.md.
QUESTIONS = [
    {"id": "work", "question": "What do you do?", "hint": "Your work or what you study"},
    {"id": "help", "question": "What do you mostly want Claude's help with?", "hint": "e.g. essays, Excel models, emails, studying"},
    {"id": "answers", "question": "How do you like answers?", "hint": "Short or detailed, and the tone"},
    {"id": "avoid", "question": "Any words or styles you never want in your writing?", "hint": "e.g. no em dashes, no \"delve\""},
    {"id": "always", "question": "Anything else every agent should always know?", "hint": "Anything at all"},
]

PROFILE = "About me.md"


def _signed_in():
    """True/False from `claude auth status --json` (no model call), or None if that couldn't tell."""
    try:
        r = subprocess.run(["claude", "auth", "status", "--json"], capture_output=True, text=True, timeout=20)
        v = json.loads(r.stdout or "{}").get("loggedIn")
        return v if isinstance(v, bool) else None
    except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired):
        return None


def login_status(check=False, force=False):
    """("ok" | "not signed in" | "unknown", models data). Asks Claude Code whether it's signed in (free); the model list
    is core/models.py's cached check, re-run only when `check` and it's over a week old (or `force`, the window's
    Check again). If Claude Code can't say, a fresh model check that worked counts as signed in."""
    signed = _signed_in()
    data = models_cached()
    if check and signed is not False and (force or models_stale() or not data.get("available")):
        data = models_refresh()
        if data.get("error") and signed is None: return "not signed in", data
    if signed is True: return "ok", data
    if signed is False: return "not signed in", data
    if data.get("checked") and data.get("available") and not data.get("error"): return "ok", data
    return "unknown", data


def status(check=False, force=False):
    c = cfg()
    login, data = login_status(check, force)
    plugins = [{"id": m["id"], "name": m.get("name", m["id"]), "about": m.get("about", ""), "added": bool(m.get("added")),
                "available": bool(m.get("available", True)), "why": m.get("why", "")}
               for m in plugin_list() if m.get("installed")]
    return {"setup_done": bool(c.get("setup_done")), "user_name": c.get("user_name") or "", "user_pronouns": c.get("user_pronouns") or "",
            "login": login, "models": [model_label(m) for m in usable()] if login == "ok" else [],
            "models_checked": data.get("checked") or 0, "main_name": MN(), "context_path": EXAMPLES,
            "plugins": plugins, "questions": QUESTIONS}


def _answers(path):
    """{question id: answer} from a JSON file: an object keyed by question id, or a list in question order."""
    try:
        with open(path, encoding="utf-8") as f: raw = json.load(f)
    except (OSError, ValueError) as e: die(f"Couldn't read the answers in {path} ({e}).")
    if isinstance(raw, list): raw = {q["id"]: v for q, v in zip(QUESTIONS, raw)}
    if not isinstance(raw, dict): die("The answers file should hold a JSON object of question id -> answer.")
    return {q["id"]: str(raw.get(q["id"]) or "").strip() for q in QUESTIONS}


SETUP_HEAD = re.compile(r"^## From setup, \d{4}-\d{2}-\d{2}[ \t]*$", re.M)


def write_profile(answers):
    """Writes the answered questions to context/you/About me.md. A file already there keeps everything the user wrote:
    the answers go in a dated "## From setup, <date>" section at its end, which replaces the one an earlier run of the
    setup window added (2026-12-18: running setup again used to pile them up). Returns the path, or "" if nothing was
    answered."""
    got = [(q["question"], answers.get(q["id"], "")) for q in QUESTIONS if answers.get(q["id"])]
    if not got: return ""
    you = os.path.join(EXAMPLES, "you"); os.makedirs(you, exist_ok=True)
    p = os.path.join(you, PROFILE)
    if os.path.exists(p):
        with open(p, encoding="utf-8", errors="replace") as f: old = f.read()
        while True:   # cut out each earlier setup section: its heading up to the next # or ## heading
            m = SETUP_HEAD.search(old)
            if not m: break
            nxt = re.compile(r"^#{1,2} ", re.M).search(old, m.end())
            old = old[:m.start()].rstrip("\n") + ("\n\n" + old[nxt.start():] if nxt else "")
        text = (old.rstrip("\n") + "\n\n" if old.strip() else "") + f"## From setup, {time.strftime('%Y-%m-%d')}\n\n" + "\n\n".join(f"### {q}\n{a}" for q, a in got) + "\n"
        tmp = p + ".setup-tmp"
        with open(tmp, "w", encoding="utf-8") as f: f.write(text)
        os.replace(tmp, p)
    else:
        text = ("# About me\n\nFrom the setup window. Edit it any time: the main agent and Workers read it.\n\n"
                + "\n\n".join(f"## {q}\n{a}" for q, a in got) + "\n")
        with open(p, "x", encoding="utf-8") as f: f.write(text)
    return p


def _arg(a, flag):
    if flag not in a: return None
    i = a.index(flag)
    if i + 1 >= len(a): die(f"{flag} needs a value.")
    return a[i + 1]


def save(a):
    """welcome save [--name X] [--pronouns Y] [--plugins a,b,c] [--answers FILE]: saves what the setup window collected
    and marks setup done. Only what's given changes; everything is checked before anything is written."""
    name, pron, plugs, ans = (_arg(a, f) for f in ("--name", "--pronouns", "--plugins", "--answers"))
    for v, what in ((name, "Your name"), (pron, "Pronouns")):
        err = user_text_error(v or "", what)
        if err: die(err)
    name, pron = (None if v is None else v.strip() for v in (name, pron))
    answers = _answers(ans) if ans else {}
    ids = None if plugs is None else [x.strip() for x in plugs.split(",") if x.strip()]
    if ids is not None: plugin_set(ids)   # refuses unknown ids before anything is saved
    raw = raw_config()
    if name is not None: raw["user_name"] = name
    if pron is not None: raw["user_pronouns"] = pron
    raw["setup_done"] = True
    save_config(raw)
    prof = write_profile(answers)
    print("Setup saved." + (f" Your answers are in {os.path.relpath(prof, EXAMPLES)} in the Context folder." if prof else ""))
