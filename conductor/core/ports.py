"""Plugin ports: the one place core reads a plugin folder (plugins/<id>/). Every port is optional. Core never imports or
runs a plugin's code here, so deleting a plugin folder only takes its ports away (tests/test_plugins.py checks this).

| Port     | The plugin provides                                         | Read by      |
|----------|-------------------------------------------------------------|--------------|
| manifest | plugin.json (name, icon, section, view, buckets, workers...) | plugins.py   |
| workers  | playbooks/<name>/PLAYBOOK.md                                 | playbooks.py |
| context  | context-template/<bucket>/README.md, "learn": false          | context.py   |
| tools    | tools/*.py, the docstring's first line says how to run it    | workers.py   |

Core has a tools/ folder of its own (scripts any playbook can name in a `tools:` header); core_tools() reads it with the
same lister, so a plugin's scripts and core's look the same in a Worker's brief and in `conductor tools`.
| skills   | skills/<name>/SKILL.md and/or "skills": ["<name>", ...]      | workers.py   |
"""
import ast, json, os

from .config import HOME, cfg

PLUGINS = os.path.join(HOME, "plugins")


def installed():
    """Every plugin folder with a readable plugin.json (a JSON object), in display order: [{id, dir, manifest}]."""
    out = []
    for pid in sorted(os.listdir(PLUGINS)) if os.path.isdir(PLUGINS) else []:
        root = os.path.join(PLUGINS, pid)
        try:
            with open(os.path.join(root, "plugin.json")) as f: m = json.load(f)
        except (OSError, ValueError): continue
        if isinstance(m, dict) and not pid.startswith((".", "_")): out.append({"id": pid, "dir": root, "manifest": m})
    secs = sections()
    return sorted(out, key=lambda p: display_key(p["manifest"], secs))


def added_ids():
    """The plugins the user added (config.json "plugins_added"), or None when the key is missing: then every installed
    plugin counts as added (setups from before 2026-12-18). A new install starts with ["ai-check"]."""
    v = cfg().get("plugins_added")
    return {x for x in v if isinstance(x, str)} if isinstance(v, list) else None


def added():
    """The installed plugins the user added (Plugins page > Add, or `conductor plugins add <id>`). Only these bring
    context folders, Workers and tools; the rest are listed on the Plugins page with an Add button."""
    ids = added_ids()
    return [p for p in installed() if ids is None or p["id"] in ids]


def sections():
    """Section ids in display order, from plugins/catalog.json."""
    try:
        with open(os.path.join(PLUGINS, "catalog.json")) as f: cat = json.load(f)
        return [s[0] for s in cat.get("sections", [])] or ["general", "professional", "studying"]
    except (OSError, ValueError, AttributeError, IndexError, TypeError): return ["general", "professional", "studying"]


def display_key(m, secs):
    sec = m.get("section", "general")
    return (secs.index(sec) if sec in secs else 99, m.get("order", 99), m.get("name", ""))


def plugin_file(pid, name):
    """Path of a data file a plugin ships (e.g. recruiting/tracks.json), or None if it or the plugin is gone."""
    path = os.path.join(PLUGINS, pid, name)
    return path if pid and os.path.isfile(path) else None


# ---- workers port ----
def playbook_dirs():
    """[(plugin id, its playbooks/ folder)] for plugins that bring Worker playbooks."""
    return [(p["id"], os.path.join(p["dir"], "playbooks")) for p in added() if os.path.isdir(os.path.join(p["dir"], "playbooks"))]


# ---- context port ----
def buckets():
    """Context buckets the added plugins want, in display order (General plugins' last): [{bucket, plugin, template, learn}].
    A bucket's README template comes from the plugin whose context-template/ has it, added or not, so Equity Research
    (which also lists Modeling's bucket) gets Modeling's README even when Modeling itself isn't added."""
    owners = {}
    for p in installed():
        tdir = os.path.join(p["dir"], "context-template")
        for b in sorted(os.listdir(tdir)) if os.path.isdir(tdir) else []:
            readme = os.path.join(tdir, b, "README.md")
            if os.path.isfile(readme): owners.setdefault(b, readme)
    out, seen = [], {}
    for p in sorted(added(), key=lambda p: p["manifest"].get("section", "general") == "general"):   # work buckets first
        tdir = os.path.join(p["dir"], "context-template")
        own = sorted(b for b in os.listdir(tdir) if os.path.isdir(os.path.join(tdir, b)) and not b.startswith(".")) if os.path.isdir(tdir) else []
        listed = [b for b in p["manifest"].get("buckets", []) if isinstance(b, str)]
        for b in listed + [b for b in own if b not in listed]:
            if "/" in b or b.startswith(".") or not b: continue
            readme = os.path.join(tdir, b, "README.md")
            entry = {"bucket": b, "plugin": p["id"], "template": readme if os.path.isfile(readme) else owners.get(b),
                     "learn": p["manifest"].get("learn", True) is not False}
            if b not in seen: seen[b] = len(out); out.append(entry)
            elif entry["template"] and not out[seen[b]]["template"]: out[seen[b]] = entry   # the owner wins, the place stays
    return out


# ---- tools port ----
def tool_list(tdir, names=None):
    """[(path, usage)] for tdir/*.py, skipping _private.py helpers; only the named ones (without .py), in that order, when
    names is given. The usage is the first line of the module docstring, read without running the file."""
    if not os.path.isdir(tdir): return []
    found = sorted(n for n in os.listdir(tdir) if n.endswith(".py") and not n.startswith(("_", ".")))
    if names is not None: found = [n + ".py" for n in names if n + ".py" in found]
    out = []
    for name in found:
        path = os.path.join(tdir, name)
        try:
            with open(path) as f: doc = ast.get_docstring(ast.parse(f.read())) or ""
        except (OSError, SyntaxError, ValueError): doc = ""
        out.append((path, doc.strip().splitlines()[0] if doc.strip() else name))
    return out


def tools(pid):
    """[(path, usage)] for plugins/<pid>/tools/*.py."""
    return tool_list(os.path.join(PLUGINS, pid, "tools")) if pid else []


def core_tools(names=None):
    """[(path, usage)] for Conductor's own tools/ folder: all of them, or only the named ones (a playbook's `tools:` header)."""
    return tool_list(os.path.join(HOME, "tools"), names)


def header_list(value):
    """A playbook header value like "proof_check, fix_dashes" as a list; "" or "none" gives []."""
    return [x.strip() for x in (value or "").split(",") if x.strip() and x.strip() != "none"]


# ---- skills port ----
def skills(pid):
    """(skill names the plugin's Workers use, the plugin folder to load with --plugin-dir if it has a skills/ folder, else None)."""
    p = next((x for x in installed() if x["id"] == pid), None) if pid else None
    if not p: return [], None
    names = [s for s in p["manifest"].get("skills", []) if isinstance(s, str)]
    sdir = os.path.join(p["dir"], "skills")
    return names, (p["dir"] if os.path.isdir(sdir) else None)
