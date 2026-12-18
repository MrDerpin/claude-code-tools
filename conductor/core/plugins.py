"""Dashboard plugins: the installed ones (read through core/ports.py), whether each is available here, plus
not-yet-installed ones from plugins/catalog.json. Also Studying's term setup."""
import json, os, time

from .config import CONFIG_PATH, EXAMPLES, HOME, cfg, die, short_path
from .playbooks import playbooks
from .ports import PLUGINS, added_ids, display_key, installed, plugin_file, sections
from .store import write_json


def plugin_list():
    """Installed plugins, each with available + why (a missing app or data folder hides it in the app)."""
    out = []
    for p in installed():
        m = dict(p["manifest"])
        m["id"], m["available"], m["why"] = p["id"], True, ""
        if m.get("opens") == "app" and not os.path.isdir(m.get("app", "")):
            m["available"], m["why"] = False, f"{os.path.basename(m.get('app', '')) or 'Its app'} isn't installed."
        req = m.get("requires")
        if req and not any(os.path.exists(os.path.join(base, req)) for base in (p["dir"], HOME)):
            m["available"], m["why"] = False, f"{req} is missing."
        if m.get("folder_config"):   # a plugin with its own folder (Studying, Recruiting): opens either way, so its window can set it up
            m["folder"] = plugin_folder(m)
            m["folder_ready"] = bool(m["folder"]) and os.path.isdir(m["folder"])
        if m.get("setup") == "track":
            m["track"], m["tracks"] = cfg().get("recruiting_track") or "", list(recruiting_tracks())
        need = m.get("needs_config")
        if need:
            folder = os.path.expanduser(cfg().get(need) or "")
            m["folder"] = folder
            if not folder or not os.path.isdir(folder):
                m["available"], m["why"] = False, f"Set {need} in config.json to an existing folder."
        out.append(m)
    roles = {pb["id"]: pb.get("role", pb["id"]) for pb in playbooks()}
    ids = added_ids()
    for m in out:
        m["installed"] = True; m.setdefault("section", "general")
        m["added"] = ids is None or m["id"] in ids   # not added: the Plugins page shows an Add button
        if m.get("view") == "work":   # work plugins: their Workers by role name, and Studying's term setup
            m["worker_roles"] = [roles[w] for w in m.get("workers", []) if w in roles]
            if m.get("setup") == "terms": m["terms"] = cfg().get("study_terms") or {}
    try:
        with open(os.path.join(PLUGINS, "catalog.json")) as f: cat = json.load(f)
    except (OSError, ValueError): cat = {}
    have = {m["id"] for m in out}
    for c in cat.get("plugins", []):   # known but not installed here: listed, greyed, on the Plugins page
        if c.get("id") not in have: out.append({**c, "installed": False, "available": False, "why": "Not installed"})
    secs = sections()
    return sorted(out, key=lambda m: display_key(m, secs))


def plugin_add(a):
    """plugins add <id>: adds an installed plugin (what the Plugins page's Add button runs). Its context folders are made
    in context/ (Desktop/Context) right away; a plugin with its own folder (Studying, Recruiting) asks for it when opened."""
    from .context import ensure_examples, known_kinds
    pid = a[0] if a else ""
    have = [p["id"] for p in installed()]
    if pid not in have: die(f"No plugin called '{pid}'. Plugins: {', '.join(have)}")
    ids = added_ids()
    if ids is not None and pid not in ids: _save_config(plugins_added=sorted(ids | {pid}))
    before = set(os.listdir(EXAMPLES)) if os.path.isdir(EXAMPLES) else set()
    ensure_examples(known_kinds())
    made = sorted(set(os.listdir(EXAMPLES)) - before - {"README.md", "INDEX.md"})
    name = next(p["manifest"].get("name", pid) for p in installed() if p["id"] == pid)
    print(f"Added {name}." + (f" New context folder{'s' if len(made) > 1 else ''}: {', '.join(made)}." if made else ""))


def plugin_remove(a):
    """plugins remove <id>: takes a plugin off your list. Its context folder and files stay where they are."""
    pid = a[0] if a else ""
    have = [p["id"] for p in installed()]
    if pid not in have: die(f"No plugin called '{pid}'. Plugins: {', '.join(have)}")
    ids = added_ids()
    ids = set(have) if ids is None else ids
    if pid in ids: _save_config(plugins_added=sorted(ids - {pid}))
    print(f"Removed {pid} from your plugins. Its folders and files were left as they are.")


def plugin_folder(m):
    """A plugin's own folder: the config.json key it names (folder_config), else its folder_default; expanded."""
    return os.path.expanduser(cfg().get(m.get("folder_config", "")) or m.get("folder_default", ""))


def _arg(a, flag):
    return a[a.index(flag) + 1] if flag in a and a.index(flag) + 1 < len(a) else ""


def _save_config(**changes):
    try:
        with open(CONFIG_PATH) as f: raw = json.load(f)
    except (OSError, ValueError): raw = {}
    raw.update(changes); write_json(CONFIG_PATH, raw)


STUDY_TERMS = {"semester": ["Fall", "Spring"], "quarter": ["Fall", "Winter", "Spring"]}
TERM_LETTER = {"Fall": "F", "Winter": "W", "Spring": "S", "Summer": "Su"}   # F26, W27, S27, Su27 (the user, 2026-12-18)


def plugin_setup_terms(a):
    """plugins setup studying --system semester|quarter [--summer] [--year YYYY] [--folder PATH]: saves the term system
    (study_terms) and the Studying folder (studying_folder, default ~/Desktop/Studying) in config.json, then makes the
    layout: Classes/ (one folder per term of that school year, named F26, W27, S27, Su27), Classes/Archive/ for past
    terms, and Extracurricular/. A term already in Classes/Archive isn't made again. Only creates folders; never moves
    or touches a file already there."""
    system = _arg(a, "--system")
    if system not in STUDY_TERMS: die("Pick --system semester or --system quarter.")
    summer = "--summer" in a
    t = time.localtime()
    year = int(_arg(a, "--year") or (t.tm_year if t.tm_mon >= 7 else t.tm_year - 1))   # school year starting this fall
    terms = STUDY_TERMS[system] + (["Summer"] if summer else [])
    given = _arg(a, "--folder") or cfg().get("studying_folder") or "~/Desktop/Studying"
    root = os.path.expanduser(given)
    classes = os.path.join(root, "Classes"); made = []
    for sub in (os.path.join(classes, "Archive"), os.path.join(root, "Extracurricular")): os.makedirs(sub, exist_ok=True)
    for name in terms:
        code = f"{TERM_LETTER[name]}{(year if name == 'Fall' else year + 1) % 100:02d}"
        if os.path.isdir(os.path.join(classes, code)) or os.path.isdir(os.path.join(classes, "Archive", code)): continue
        os.makedirs(os.path.join(classes, code)); made.append(code)
    _save_config(study_terms={"system": system, "summer": summer, "terms": terms}, studying_folder=given)
    print(f"Studying set to {system}s ({', '.join(terms)}) in {short_path(root)}. "
          + (f"Made {', '.join(made)} in Classes." if made else "Term folders already there.")
          + " Put each class in its term folder (e.g. Classes/S27/FINA 2201); move a finished term into Classes/Archive.")


def recruiting_tracks():
    """Track name -> drill areas, from the recruiting plugin's tracks.json ({} if the plugin is gone)."""
    p = plugin_file("recruiting", "tracks.json")
    try:
        with open(p) as f: t = json.load(f)
    except (TypeError, OSError, ValueError): return {}
    return {k: v for k, v in t.items() if not k.startswith("_") and isinstance(v, list)}


def plugin_setup_recruiting(a):
    """plugins setup recruiting --track "<what you're recruiting for>" [--folder PATH]: saves recruiting_track (and the
    folder, default ~/Desktop/Recruiting, if given or not set yet) in config.json, makes the folder and Technical Prep
    Items/, and starts Technical Prep Items/Technical Prep.md from the plugin's template with that track's areas
    (tracks.json; a track not listed gets its areas built in the first drill). Never overwrites a tracker."""
    track = " ".join(_arg(a, "--track").split())
    if not track: die('Say what you\'re recruiting for, e.g. --track "Investment banking".')
    given = _arg(a, "--folder") or cfg().get("recruiting_folder") or "~/Desktop/Recruiting"
    root = os.path.expanduser(given)
    prep = os.path.join(root, "Technical Prep Items"); os.makedirs(prep, exist_ok=True)
    tracker = os.path.join(prep, "Technical Prep.md")
    started = False
    tpl = plugin_file("recruiting", "tracker-template.md")
    if tpl and not os.path.exists(tracker):
        areas = next((v for k, v in recruiting_tracks().items() if k.lower() == track.lower()), None)
        if areas:
            board = "\n".join(f"| {i}. {x} | – | 4 | | |" for i, x in enumerate(areas, 1))
            body = "\n\n".join(f"## {i}. {x}\n| Question | Level | Notes |\n|---|---|---|" for i, x in enumerate(areas, 1))
        else:
            board = "| (built in the first session) | | | | |"
            body = (f"## Areas\nNot set yet. In the first session, build 5–10 areas for {track} interviews from the question banks "
                    "and common interview topics, then fill in the scoreboard above.")
        with open(tpl) as f: text = f.read()
        text = text.replace("{track}", track).replace("{date}", time.strftime("%Y-%m-%d")).replace("{scoreboard}", board).replace("{areas}", body)
        with open(tracker, "w") as f: f.write(text)
        started = True
    _save_config(recruiting_track=track, recruiting_folder=given)
    print(f"Recruiting for {track}, in {short_path(root)}. " + ("Started Technical Prep Items/Technical Prep.md. " if started else "")
          + "Put your question banks (guides, PDFs, notes) in Technical Prep Items/, then run `conductor drill`.")
