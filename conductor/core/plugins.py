"""Dashboard plugins: the installed ones (read through core/ports.py), whether each is available here, plus
not-yet-installed ones from plugins/catalog.json. Also Studying's term setup."""
import json, os, shutil, time

from .config import EXAMPLES, HOME, cfg, die, raw_config, save_config, short_path
from .playbooks import playbooks
from .ports import PLUGINS, added_ids, display_key, installed, plugin_file, sections, source
from .connectors import label as connector_label, match as connector_match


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
        cmd = setup_command(m)
        if cmd:   # its own folder isn't made yet, or Recruiting has no track: it opens to its setup card
            m["needs_setup"], m["setup_command"] = True, cmd
        out.append(m)
    roles = {pb["id"]: pb.get("role", pb["id"]) for pb in playbooks()}
    ids = added_ids()
    for m in out:
        m["installed"] = True; m.setdefault("section", "general")
        m["added"] = ids is None or m["id"] in ids   # not added: the Plugins page shows an Add button
        src = source(m["id"])   # installed from a link (2026-12-18): the Plugins page offers Uninstall
        if src: m["source_url"] = src.get("url", "")
        if m.get("connectors"):   # "Uses: Google Drive ✓, Gmail (not connected)", from the last `connectors --refresh`
            m["connector_uses"] = [{"name": c["name"], "status": c["status"],
                                    "label": connector_label(c) if c["status"] != "unknown" else c["name"],
                                    "suggestions": c["suggestions"]} for c in connector_match(m["connectors"])]
        if m.get("view") == "work":   # work plugins: their Workers by role name, Studying's term setup and Recruiting's track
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


def setup_command(m):
    """The command that sets up a plugin with its own folder (Studying, Recruiting), or "" when it's set up (or has none)."""
    if not m.get("folder_config"): return ""
    folder = plugin_folder(m)
    if m.get("setup") == "terms" and not (folder and os.path.isdir(folder)):   # the same test as its window's setup card
        return "conductor plugins setup studying --system semester|quarter"
    if m.get("setup") == "track" and not (cfg().get("recruiting_track") and folder and os.path.isdir(folder)):
        return 'conductor plugins setup recruiting --track "<what you\'re recruiting for>"'
    return ""


def find_plugin(pid, verb):
    """An installed plugin by id, ignoring case ({id, dir, manifest}); dies with the list when there's none."""
    have = installed()
    if not pid: die(f"Usage: conductor plugins {verb} <id>  (ids: {', '.join(p['id'] for p in have)})")
    p = next((x for x in have if x["id"].lower() == pid.strip().lower()), None)
    if not p: die(f"No plugin called '{pid}'. Plugins: {', '.join(x['id'] for x in have)}")
    return p


def plugin_add(a):
    """plugins add <id>: adds an installed plugin (what the Plugins page's Add button runs). Its context folders are made
    in context/ (Desktop/Context) right away; a plugin with its own folder (Studying, Recruiting) asks for it when opened."""
    from .context import ensure_examples, known_kinds
    p = find_plugin(a[0] if a else "", "add")
    pid, name = p["id"], p["manifest"].get("name", p["id"])
    ids = added_ids()
    if ids is None or pid in ids: was = True
    else: was = False; _save_config(plugins_added=sorted(ids | {pid}))
    before = set(os.listdir(EXAMPLES)) if os.path.isdir(EXAMPLES) else set()
    ensure_examples(known_kinds())
    made = sorted(set(os.listdir(EXAMPLES)) - before - {"README.md", "INDEX.md"})
    print((f"{name} was already added." if was else f"Added {name}.") + (f" New context folder{'s' if len(made) > 1 else ''}: {', '.join(made)}." if made else ""))
    cmd = setup_command(p["manifest"])
    if cmd: print(f"Set it up before you use it: {cmd}  (or open it on the Plugins page)")
    now = added_ids()
    for sid in p["manifest"].get("suggests", []):   # e.g. Inbox drafts in the voice the Writing plugin learns
        other = next((x for x in installed() if x["id"] == sid), None)
        if other and now is not None and sid not in now:
            print(f"{name} works best with {other['manifest'].get('name', sid)}: conductor plugins add {sid}")


def plugin_remove(a):
    """plugins remove <id>: takes a plugin off your list. Its context folder and files stay where they are."""
    p = find_plugin(a[0] if a else "", "remove")
    pid, name = p["id"], p["manifest"].get("name", p["id"])
    have = [x["id"] for x in installed()]
    ids = added_ids()
    ids = set(have) if ids is None else ids
    if pid not in ids: print(f"{name} wasn't added."); return
    _save_config(plugins_added=sorted(ids - {pid}))
    print(f"Removed {name} from your plugins. Its folders and files were left as they are.")


def plugin_set(ids):
    """Makes your plugin list exactly `ids` (the setup window's picks, `conductor welcome save --plugins`) and makes the
    added ones' context folders. Unknown ids stop it before anything changes; a removed plugin's folders stay."""
    from .context import ensure_examples, known_kinds
    have = {p["id"].lower(): p["id"] for p in installed()}
    bad = [i for i in ids if i.lower() not in have]
    if bad: die(f"No plugin called {', '.join(bad)}. Plugins: {', '.join(have.values())}")
    _save_config(plugins_added=sorted({have[i.lower()] for i in ids}))
    ensure_examples(known_kinds())


def plugin_folder(m):
    """A plugin's own folder: the config.json key it names (folder_config), else its folder_default; expanded."""
    return os.path.expanduser(cfg().get(m.get("folder_config", "")) or m.get("folder_default", ""))


def _arg(a, flag):
    return a[a.index(flag) + 1] if flag in a and a.index(flag) + 1 < len(a) else ""


def _save_config(**changes):
    raw = raw_config()   # refuses (and changes nothing) if config.json doesn't parse
    raw.update(changes); save_config(raw)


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
    try: year = int(_arg(a, "--year") or (t.tm_year if t.tm_mon >= 7 else t.tm_year - 1))   # school year starting this fall
    except ValueError: die("--year needs a year, e.g. --year 2026")
    if "--folder" in a and not _arg(a, "--folder"): die("--folder needs a path.")
    terms = STUDY_TERMS[system] + (["Summer"] if summer else [])
    given = _arg(a, "--folder") or cfg().get("studying_folder") or "~/Desktop/Studying"
    root = os.path.abspath(os.path.expanduser(given)); given = short_path(root)   # saved absolute: the app runs from elsewhere
    classes = os.path.join(root, "Classes"); made = []
    if os.path.exists(classes) and not os.path.isdir(classes): die(f"{short_path(classes)} is a file; Studying needs a folder there.")
    for sub in (os.path.join(classes, "Archive"), os.path.join(root, "Extracurricular")): os.makedirs(sub, exist_ok=True)
    for name in terms:
        code = f"{TERM_LETTER[name]}{(year if name == 'Fall' else year + 1) % 100:02d}"
        if os.path.isdir(os.path.join(classes, code)) or os.path.isdir(os.path.join(classes, "Archive", code)): continue
        os.makedirs(os.path.join(classes, code)); made.append(code)
    _save_config(study_terms={"system": system, "summer": summer, "terms": terms}, studying_folder=given)
    print(f"Studying set to {system}s ({', '.join(terms)}) in {short_path(root)}. "
          + (f"Made {', '.join(made)} in Classes." if made else "Term folders already there.")
          + " Put each class in its term folder (e.g. Classes/S27/Corporate Finance); move a finished term into Classes/Archive.")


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
    (tracks.json; a track not listed gets its areas built in the first drill), plus a starter Applications.md and
    Networking/Outreach Log.md from the plugin's templates when they don't exist. Never overwrites a file."""
    track = " ".join(_arg(a, "--track").split())
    if not track: die('Say what you\'re recruiting for, e.g. --track "Investment banking".')
    track = next((k for k in recruiting_tracks() if k.lower() == track.lower()), track)   # a listed track keeps its own spelling
    if "--folder" in a and not _arg(a, "--folder"): die("--folder needs a path.")
    given = _arg(a, "--folder") or cfg().get("recruiting_folder") or "~/Desktop/Recruiting"
    root = os.path.abspath(os.path.expanduser(given)); given = short_path(root)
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
    starters = []   # an applications tracker and an outreach log the pipeline can read, if there aren't any yet
    for tpl_name, dest in (("applications-template.md", os.path.join(root, "Applications.md")),
                           ("outreach-log-template.md", os.path.join(root, "Networking", "Outreach Log.md"))):
        src = plugin_file("recruiting", tpl_name)
        if src and os.path.isfile(src) and not os.path.exists(dest):
            os.makedirs(os.path.dirname(dest), exist_ok=True); shutil.copy2(src, dest); starters.append(os.path.relpath(dest, root))
    old = (cfg().get("recruiting_track") or "").strip()   # read before saving the new one
    _save_config(recruiting_track=track, recruiting_folder=given)
    kept = "" if started or not old or old.lower() == track.lower() else \
        f"Your existing Technical Prep.md (started for {old}) was kept; rename or delete it to start one for {track}. "
    print(f"Recruiting for {track}, in {short_path(root)}. " + ("Started Technical Prep Items/Technical Prep.md. " if started else kept)
          + (f"Started {' and '.join(starters)} (delete the example rows). " if starters else "")
          + "Put your question banks (guides, PDFs, notes) in Technical Prep Items/, then run `conductor drill`.")
