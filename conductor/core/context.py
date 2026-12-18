"""The context folder (context/): one bucket per kind of work, each with a README and, once learned, a NOTES.md.
Also the no-model matcher that files dropped examples into the right bucket."""
import os, re, shutil, time

from .config import EXAMPLES, HOME, OLD_EXAMPLES
from .ports import buckets as plugin_buckets


# Core buckets: one folder each in context-template/ (its README gives the title and "Use for" line). They're learn
# buckets (a NOTES.md from `conductor learn`) except those in CORE_KINDS marked False: plain context, hand-written files and
# memory pointers that conductor never writes into beyond a README. Other buckets come from a plugin's context port
# (core/ports.py), with "learn": false in its plugin.json for plain context, and only for plugins the user added
# (2026-12-18: a new install has just you/; Writing, Modeling, Equity Research and PowerPoint bring theirs when added).
# Studying and Recruiting have their own Desktop folders instead (studying_folder, recruiting_folder in config.json).
# The folder shows on the Desktop as Context, a link install.sh makes to this one (macOS asks apps for permission to
# read the real Desktop, and a rebuilt app would be asked again).
CORE_KINDS = {
    "you": ("You", "Your preferences, background and memory: what the main agent and every Worker should know about you.", False),
}
CORE_ORDER = ("you", "writing", "modeling", "equity-research", "powerpoint")   # Context tab order; other template folders follow


MIGRATE = {"writing": "writing", "formatting": "writing", "models": "modeling", "decks": "powerpoint",
           "emails": "writing", "writeups": "writing", "powerpoints": "powerpoint"}


SKIP_NAMES = {"README.md", "NOTES.md", ".DS_Store"}


TEMPLATE = os.path.join(HOME, "context-template")


def _readme_title(dpath, default):
    try:
        for line in open(os.path.join(dpath, "README.md")):
            if line.startswith("# "): return line[2:].strip() or default
    except OSError: pass
    return default


def _readme_use_for(dpath):
    try:
        for line in open(os.path.join(dpath, "README.md")):
            if line.lower().startswith("use for:"): return line.split(":", 1)[1].strip()
    except OSError: pass
    return ""


def _pretty(k): return k.replace("-", " ").replace("_", " ").capitalize()


def known_kinds():
    """bucket -> (title, Use for, learn?, template README path): the core buckets in CORE_ORDER, then each plugin's."""
    tdirs = sorted(k for k in os.listdir(TEMPLATE) if os.path.isdir(os.path.join(TEMPLATE, k)) and not k.startswith(".")) if os.path.isdir(TEMPLATE) else []
    out = {}
    for k in [k for k in CORE_ORDER if k in tdirs or k in CORE_KINDS] + [k for k in tdirs if k not in CORE_ORDER]:
        tdir = os.path.join(TEMPLATE, k)
        t, desc, learn = CORE_KINDS.get(k) or (_readme_title(tdir, _pretty(k)), _readme_use_for(tdir) or _pretty(k).lower(), True)
        out[k] = (t, desc, learn, os.path.join(tdir, "README.md"))
    for b in plugin_buckets():
        if b["bucket"] in out: continue
        tdir = os.path.dirname(b["template"]) if b["template"] else ""
        out[b["bucket"]] = (_readme_title(tdir, _pretty(b["bucket"])), _readme_use_for(tdir) or _pretty(b["bucket"]).lower(),
                            b["learn"], b["template"])
    return out


def _migrate_old_examples():
    """One-time move of the old examples/ folders into context/ buckets (2026-12-03): writing -> writing, formatting ->
    writing (writing/formatting until t43), models -> modeling, decks -> powerpoint, anything else -> context/<same name>. Moves the user's
    files and NOTES.md, never overwrites a file already in context/, and leaves examples/ as a stub that points here."""
    if not os.path.isdir(OLD_EXAMPLES) or os.path.exists(os.path.join(OLD_EXAMPLES, ".moved-to-context")): return
    for k in sorted(os.listdir(OLD_EXAMPLES)):
        src = os.path.join(OLD_EXAMPLES, k)
        if k.startswith(".") or not os.path.isdir(src): continue
        dst = os.path.join(EXAMPLES, MIGRATE.get(k, k)); os.makedirs(dst, exist_ok=True)
        for f in os.listdir(src):
            if f in ("README.md", ".DS_Store") or os.path.exists(os.path.join(dst, f)): continue
            shutil.move(os.path.join(src, f), os.path.join(dst, f))
    for name, text in (("README.md", "# Moved\n\nYour work examples now live in the context folder: " + EXAMPLES + "\n"),
                       ("INDEX.md", "# Moved\n\nWorkers: read " + os.path.join(EXAMPLES, "INDEX.md") + " instead.\n"),
                       (".moved-to-context", time.strftime("%Y-%m-%d") + "\n")):
        with open(os.path.join(OLD_EXAMPLES, name), "w") as f: f.write(text)


def _bucket_dirs(kinds):
    """Every section folder: the known buckets plus any other top-level folder the user added (or a removed plugin left)."""
    top = sorted(k for k in os.listdir(EXAMPLES) if os.path.isdir(os.path.join(EXAMPLES, k)) and not k.startswith("."))
    return [k for k in kinds if os.path.isdir(os.path.join(EXAMPLES, k))] + [k for k in top if k not in kinds]


def ensure_examples(kinds=None):
    """Make sure context/ has its buckets, each with a README. Moves an old examples/ folder in first. Seeds each README
    from its template (context-template/ for You, the plugin's context-template/ for the rest), else writes a short one.
    Only ever creates folders and missing README.md files and writes INDEX.md: it never touches CONTEXT.md or any file
    the user (or an agent) puts in a bucket, and never deletes a bucket whose plugin was removed."""
    kinds = kinds or known_kinds()
    os.makedirs(EXAMPLES, exist_ok=True)
    _migrate_old_examples()
    for k, (title, desc, _learn, tp) in kinds.items():
        dpath = os.path.join(EXAMPLES, k); os.makedirs(dpath, exist_ok=True)
        rp = os.path.join(dpath, "README.md")
        if os.path.exists(rp): continue
        if tp and os.path.exists(tp): shutil.copy2(tp, rp); continue
        tail = ("Drop 2–3 examples here, then click Learn. A Worker writes NOTES.md, the short rules other Workers read."
                if _learn else "Put files here for the main agent and Workers to read. Nothing here is rewritten by the app.")
        with open(rp, "w") as f: f.write(f"# {title}\n\nUse for: {desc}\n\n{tail}\n")
    top = os.path.join(EXAMPLES, "README.md")
    if not os.path.exists(top):
        with open(top, "w") as f:
            f.write("# Your context\n\nyou/ holds your preferences and memory. Each plugin you add (Writing, Modeling, Equity Research, "
                    "PowerPoint) brings its own folder here. Drop 2–3 examples of your own work into a folder, then click Learn "
                    "(or run `conductor learn`). A Worker writes a short NOTES.md of rules there; other Workers read only those notes.\n\n"
                    "Add a section by creating a new folder here, or by dropping files with a new description in the dashboard.\n")
    for k in _bucket_dirs(kinds):
        dpath = os.path.join(EXAMPLES, k); rp = os.path.join(dpath, "README.md")
        if not os.path.exists(rp):
            name = k.replace("-", " ").replace("_", " ")
            with open(rp, "w") as f:
                f.write(f"# {name.capitalize()}\n\nUse for: {name}\n\nAdd 2–3 examples, then click Learn From My Examples.\n")


def _use_for(dpath, kind, kinds):
    """What a folder's examples are for: the README's 'Use for:' line, else the known description, else the folder name."""
    return _readme_use_for(dpath) or (kinds[kind][1] if kind in kinds else kind.replace("-", " ").replace("_", " "))


def examples_status():
    kinds = known_kinds()
    ensure_examples(kinds)
    out = []
    for k in _bucket_dirs(kinds):
        dpath = os.path.join(EXAMPLES, k)
        learn = kinds[k][2] if k in kinds else True
        files = [f for f in os.listdir(dpath) if f not in SKIP_NAMES and not f.startswith((".", "~$"))]
        newest = max([os.lstat(os.path.join(dpath, f)).st_mtime for f in files] or [0])   # lstat: never follow a symlink (e.g. studying/F26 -> Desktop)
        notes = os.path.join(dpath, "NOTES.md")
        nt = os.path.getmtime(notes) if os.path.exists(notes) and learn else 0
        state = "learned" if nt and nt >= newest else ("ready" if files else ("notes" if nt else "empty"))
        if nt and files and newest > nt: state = "stale"
        if not learn: state = "context" if files else "empty"
        title = kinds[k][0] if k in kinds else _readme_title(dpath, _use_for(dpath, k, kinds))
        out.append({"kind": k, "title": title, "desc": _use_for(dpath, k, kinds), "files": len(files), "has_notes": bool(nt),
                    "state": state, "path": dpath, "notes_at": nt or None, "custom": k not in kinds,
                    "bucket": k.split("/")[0], "learn": learn})
    write_examples_index(out)
    return out


def write_examples_index(st):
    """examples/INDEX.md: one line per section so a Worker can pick the right notes without reading them all."""
    rows = ["# Style notes index", "",
            "Generated by the dashboard. Don't edit by hand. Workers: read only the ONE NOTES.md whose \"Use for\" best matches your",
            "task (e.g. a PEVC research model vs a personal coverage model). If none matches, use the general folder your playbook names.", "",
            "| Section | Use for | Notes |", "|---|---|---|"]
    for e in st:
        if e["has_notes"]: rows.append(f"| {e['kind']} | {e['desc'][:140]} | {os.path.join(e['path'], 'NOTES.md')} |")
    text = "\n".join(rows) + "\n"
    p = os.path.join(EXAMPLES, "INDEX.md")
    try:
        if open(p).read() == text: return
    except OSError: pass
    with open(p, "w") as f: f.write(text)


_MATCH_STOP = set("a an the of for to and or in on my our your these this that are is as with from at by examples example samples sample "
            "formatting format formatted style notes files file docs doc work".split())


_SYN = {"email": "emails", "mail": "emails", "message": "emails", "writeup": "writeups", "memo": "writeups", "report": "writeups",
        "deck": "powerpoints", "slide": "powerpoints", "powerpoint": "powerpoints", "pptx": "powerpoints", "presentation": "powerpoints",
        "excel": "models", "spreadsheet": "models", "model": "models", "comps": "models", "xlsx": "models"}


def _tokens(text):
    out = set()
    for w in re.findall(r"[a-z0-9]+", text.lower().replace("write-up", "writeup")):
        if w in _MATCH_STOP: continue
        w = _SYN.get(w, _SYN.get(w.rstrip("s"), w.rstrip("s") if len(w) > 3 else w))
        out.add(w)
    return out


def _slug(text): return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60].strip("-")


def match_section(note):
    """Cheap deterministic match of a drop description to existing sections (no model call)."""
    sections = examples_status()
    ns, nt = _slug(note), _tokens(note)
    cands = []
    for e in sections:
        st = _tokens(e["kind"]) | _tokens(e["desc"]) | _tokens(e["title"])
        score = len(nt & st) / len(nt) if nt else 0.0
        if ns == e["kind"] or note.strip().lower() == e["kind"]: score = 1.0
        elif nt and nt <= _tokens(e["kind"]): score = max(score, 0.9)
        cands.append({"name": e["kind"], "title": e["title"], "score": round(score, 2)})
    cands.sort(key=lambda c: -c["score"])
    top = cands[0] if cands else None
    second = cands[1]["score"] if len(cands) > 1 else 0
    clear = bool(top and (top["score"] >= 1.0 or (top["score"] >= 0.6 and top["score"] - second >= 0.2)))
    return {"status": "match" if clear else "unclear", "match": top["name"] if clear else None,
            "candidates": [c for c in cands if c["score"] > 0][:3], "sections": [{"name": e["kind"], "title": e["title"]} for e in sections],
            "suggested_name": " ".join(note.split())[:60]}
