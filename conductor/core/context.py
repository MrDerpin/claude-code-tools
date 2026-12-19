"""The context folder (context/): one bucket per kind of work, each with a README and, once learned, a NOTES.md.
Also the no-model matcher that files dropped examples into the right bucket."""
import os, re, shutil, time

from .config import EXAMPLES, HOME, cfg, lines, read_text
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
CORE_ORDER = ("you",)   # Context tab order: you/ first, other template folders next, then each added plugin's


SKIP_NAMES = {"README.md", "NOTES.md", "style.json", ".DS_Store"}   # style.json: measured from the samples, not one itself
OFFICE = (".docx", ".pptx", ".xlsx")


def refresh_style(dpath):
    """Runs tools/style_extract.py --write on a bucket before it's learned (no model, about a second), so every learned
    folder also has style.json: its fonts and sizes, measured. Returns one line to print, or None when the folder has no
    Office samples. Never raises: a failure is reported in the line and learning goes on (2026-12-18)."""
    try: names = os.listdir(dpath)
    except OSError: return None
    if not any(n.lower().endswith(OFFICE) and not n.startswith(("~$", ".")) for n in names): return None
    import subprocess, sys
    kind = os.path.basename(dpath.rstrip("/"))
    try:
        r = subprocess.run([sys.executable, os.path.join(HOME, "tools", "style_extract.py"), dpath, "--write"],
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"{kind}: style.json not updated ({type(e).__name__})."
    out = (r.stdout.strip().splitlines() or [""])[-1] if r.returncode == 0 else \
          (r.stderr.strip().splitlines() or ["style_extract failed"])[-1]
    return f"{kind}: {out}" if r.returncode == 0 or out.startswith("Kept") else f"{kind}: style.json not updated: {out}"


TEMPLATE = os.path.join(HOME, "context-template")


def _readme_title(dpath, default):
    try:
        for line in lines(os.path.join(dpath, "README.md"), encoding="utf-8", errors="replace"):
            if line.startswith("# "): return line[2:].strip() or default
    except OSError: pass
    return default


def _readme_use_for(dpath):
    try:
        for line in lines(os.path.join(dpath, "README.md"), encoding="utf-8", errors="replace"):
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


def left_buckets():
    """Buckets of plugins uninstalled from a link ({bucket: plugin name}, config.json left_buckets, written by
    `plugins uninstall`): handled like a removed plugin's, and never learned (2026-12-18)."""
    v = cfg().get("left_buckets")
    return {k: x for k, x in v.items() if isinstance(k, str)} if isinstance(v, dict) else {}


def _bucket_dirs(kinds):
    """Every section folder: the known buckets plus any other top-level folder the user added (or a removed plugin left).
    A removed or uninstalled plugin's folder that still holds only the README we made is hidden (it comes back if the
    plugin is added again); once it has files of the user's, it stays."""
    top = sorted(k for k in os.listdir(EXAMPLES) if os.path.isdir(os.path.join(EXAMPLES, k)) and not k.startswith("."))
    from .ports import installed
    plugin_buckets_all = {b for p in installed() for b in (os.listdir(os.path.join(p["dir"], "context-template"))
                          if os.path.isdir(os.path.join(p["dir"], "context-template")) else [])} | set(left_buckets())
    def untouched(k):
        return all(f in ("README.md", ".DS_Store") for f in os.listdir(os.path.join(EXAMPLES, k)))
    return [k for k in kinds if os.path.isdir(os.path.join(EXAMPLES, k))] + \
           [k for k in top if k not in kinds and not (k in plugin_buckets_all and untouched(k))]


def ensure_examples(kinds=None):
    """Make sure context/ has its buckets, each with a README. Seeds each README
    from its template (context-template/ for You, the plugin's context-template/ for the rest), else writes a short one.
    Only ever creates folders and missing README.md files and writes INDEX.md: it never touches CONTEXT.md or any file
    the user (or an agent) puts in a bucket, and never deletes a bucket whose plugin was removed."""
    kinds = kinds or known_kinds()
    os.makedirs(EXAMPLES, exist_ok=True)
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


# Context health (2026-12-18). `learn` hands one Haiku Worker (playbooks/learn-style) the whole folder, and it reads every
# sample in full before writing NOTES.md; the READMEs ask for 2-3. A typical sample (a report, a deck's text, a model's
# sheets) is 5-15k tokens, so 10 files already fill about half of Haiku's 200k-token context: past that, Learn either runs
# out of room or skims. 25 MB catches a few huge files (exported data, big decks) that would do the same.
MAX_SAMPLES = 10
MAX_SAMPLE_MB = 25
# Every Worker in that area reads the whole NOTES.md on every job; the playbook asks for at most ~40 short rules
# (~600-1,000 words). 2,500 words is well past that: relearning trims it back.
LONG_NOTES_WORDS = 2500
OLD_NOTES_DAYS = 90
NEEDS_LEARN = ("not learned", "out of date", "long")   # the health states a click on Learn fixes


def _size(path):
    """Bytes in a sample: a file's size, or everything inside a folder. Never follows a symlink the user put in a section."""
    try: st = os.lstat(path)
    except OSError: return 0
    if not os.path.isdir(path) or os.path.islink(path): return st.st_size
    total = 0
    for dp, _, fns in os.walk(path):
        for fn in fns:
            try: total += os.lstat(os.path.join(dp, fn)).st_size
            except OSError: pass
    return total


def _words(path):
    try: return len(read_text(path, encoding="utf-8", errors="replace").split())
    except OSError: return 0


def health(learn, files, size, newest, notes_at, notes_words, now=None):
    """(state, one plain reason) for a bucket. States: ok, empty, too many samples, not learned, out of date, long.
    A plain-context bucket (learn off) can only be empty or ok."""
    now = now or time.time()
    if not files and not (learn and notes_at):
        return "empty", ("Add 2-3 samples of your work, then click Learn." if learn else "Add files you want Workers to read.")
    if not learn: return "ok", ""
    if files and (files > MAX_SAMPLES or size > MAX_SAMPLE_MB * 1e6):
        why = f"{files} samples" if files > MAX_SAMPLES else f"{size / 1e6:.0f} MB of samples"
        return "too many samples", f"{why}: Learn reads all of them at once. Keep your best 2-3 (up to {MAX_SAMPLES})."
    if not notes_at: return "not learned", "Samples are here but no notes yet. Click Learn."
    if files and newest > notes_at: return "out of date", "Samples were added or changed after the notes were written."
    age = int((now - notes_at) // 86400)
    if files and age > OLD_NOTES_DAYS: return "out of date", f"Notes are {age} days old. Relearn to refresh them."
    if notes_words > LONG_NOTES_WORDS:
        return "long", (f"Notes are {notes_words:,} words, and Workers read all of them on every job."
                        + (" Relearn to tighten them." if files else " Trim them by hand."))
    return "ok", ""


def examples_status():
    kinds = known_kinds()
    ensure_examples(kinds)
    left = left_buckets()
    out = []
    now = time.time()
    for k in _bucket_dirs(kinds):
        dpath = os.path.join(EXAMPLES, k)
        learn = kinds[k][2] if k in kinds else k not in left
        files = [f for f in os.listdir(dpath) if f not in SKIP_NAMES and not f.startswith((".", "~$"))]
        newest = max([os.lstat(os.path.join(dpath, f)).st_mtime for f in files] or [0])   # lstat: never follow a symlink the user put in a section
        notes = os.path.join(dpath, "NOTES.md")
        nt = os.path.getmtime(notes) if os.path.exists(notes) and learn else 0
        state = "learned" if nt and nt >= newest else ("ready" if files else ("notes" if nt else "empty"))
        if nt and files and newest > nt: state = "stale"
        if not learn: state = "context" if files else "empty"
        title = kinds[k][0] if k in kinds else _readme_title(dpath, _use_for(dpath, k, kinds))
        size = sum(_size(os.path.join(dpath, f)) for f in files)
        words = _words(notes) if nt else 0
        h, why = health(learn, len(files), size, newest, nt, words, now)
        out.append({"kind": k, "title": title, "desc": _use_for(dpath, k, kinds), "files": len(files), "has_notes": bool(nt),
                    "state": state, "path": dpath, "notes_at": nt or None, "custom": k not in kinds,
                    "learn": learn, "size": size, "notes_words": words,
                    "notes_age_days": round((now - nt) / 86400, 1) if nt else None,
                    "health": h, "health_reason": why, "can_learn": h in NEEDS_LEARN and bool(files)})
    write_examples_index(out)
    return out


def health_summary(st):
    """The Context tab's one-line summary: folders that need something (not learned, out of date, long, too many
    samples), and empty ones counted apart (a new install has several, and they're not a problem)."""
    n = sum(1 for e in st if e.get("health", "ok") not in ("ok", "empty"))
    empty = sum(1 for e in st if e.get("health") == "empty")
    need = f"{n} folder{'s' if n != 1 else ''} need{'s' if n == 1 else ''} attention"
    gone = f"{empty} {'is' if empty == 1 else 'are'} empty"
    text = (f"{need}, {gone}." if n and empty else f"{need}." if n else
            f"Nothing needs attention. {empty} folder{'s' if empty != 1 else ''} {'is' if empty == 1 else 'are'} empty." if empty else "All folders look good.")
    return {"attention": n, "empty": empty, "text": text}


def write_examples_index(st):
    """context/INDEX.md: one line per section so a Worker can pick the right notes without reading them all."""
    rows = ["# Style notes index", "",
            "Generated by the dashboard. Don't edit by hand. Workers: read only the ONE NOTES.md whose \"Use for\" best matches your",
            "task (e.g. a club research model vs a personal coverage model). If none matches, use the general folder your playbook names.", "",
            "| Section | Use for | Notes |", "|---|---|---|"]
    for e in st:
        if e["has_notes"]: rows.append(f"| {e['kind']} | {e['desc'][:140]} | {os.path.join(e['path'], 'NOTES.md')} |")
    text = "\n".join(rows) + "\n"
    p = os.path.join(EXAMPLES, "INDEX.md")
    try:
        if read_text(p) == text: return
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
