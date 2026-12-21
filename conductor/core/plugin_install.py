"""Installing a plugin from a link (Plugins page > Add from link…, `conductor plugins preview|install|uninstall`).

A GitHub link (github.com/<owner>/<repo>, or .../tree/<branch>/<folder> for a plugin in a subfolder), any .git URL, or a
local folder / file:// URL is fetched with `git clone --depth 1` into state/plugin-downloads/, read, and described in
plain English: Context folders, Workers, scripts, skills, connectors and the author's own "permissions" list. Nothing
from the download is ever run here (no scripts, no installs): only files are read. Install copies the folder to
plugins/<id>/, records where it came from in plugins/<id>/.source.json and adds it. Only plugins with a .source.json can
be uninstalled (moved to the Trash); the ones that shipped with Conductor can only be removed from your list.

Claude Code itself would run parts of a plugin folder it loads with --plugin-dir (Workers of a plugin with skills/ get
one): hooks, MCP and language servers, slash commands, subagents. A plugin from a link can't have any of them
(claude_code_parts()), and install rewrites its .claude-plugin/plugin.json down to name, description and version, so
the only thing Claude Code can load from it is its skills (2026-12-18).
"""
import json, os, re, shutil, subprocess, sys, tempfile, time

from .config import HOME, PLAYBOOKS, cfg, die
from .connectors import describe as connector_describe, match as connector_match, specs as connector_specs
from .context import _readme_title, _readme_use_for
from .playbooks import parse_front
from .plugins import _save_config, find_plugin, plugin_add
from .ports import PLUGINS, added_ids, installed, manifest_at, source, tool_list
from .store import d, write_json

MAX_FILE = 20 * 1024 * 1024
MAX_TOTAL, MAX_FILES = 50 * 1024 * 1024, 2000   # the whole plugin
OLD_DOWNLOAD = 3600                              # leftover downloads (a crash, a killed preview) go after an hour
# What Claude Code loads from a --plugin-dir folder besides skills: never allowed in a plugin from a link.
CC_PATHS = {"hooks/hooks.json": "hooks (commands Claude Code would run by itself)", ".mcp.json": "MCP servers (programs Claude Code would start)",
            ".lsp.json": "language servers (programs Claude Code would start)", "commands": "slash commands",
            "agents": "subagents", "output-styles": "output styles (they change Claude's instructions)",
            "settings.json": "Claude Code settings"}
CC_KEYS = {"hooks", "mcpServers", "lspServers", "commands", "agents", "outputStyles", "settings"}
# What a plugin from a link may have at its top level (everything else is refused, 2026-12-19 audit).
ALLOWED_DIRS = {"skills", "playbooks", "context-template", "tools", ".claude-plugin", ".github"}
ALLOWED_EXT = {".md", ".txt", ".json", ".csv", ".py", ".yml", ".yaml", ".png", ".jpg", ".jpeg", ".svg"}
ALLOWED_DOTFILES = {".gitignore", ".gitattributes", ".editorconfig"}
DOC_STEMS = {"readme", "license", "licence", "copying", "notice", "changelog", "authors"}
CC_FILES = {"skill.md", "claude.md", "claude.local.md", "settings.json", "settings.local.json", ".mcp.json", ".lsp.json",
            "hooks.json", "monitors.json", "agents.md"}   # files Claude Code (or other agents) read on their own
SKILL_KEYS = {"hooks": "commands that run by themselves while the skill is on",
              "allowed-tools": "tools it would use without asking"}
CC_META = {"name", "description", "version", "author", "homepage", "repository", "license", "keywords", "$schema"}
VIEWS = {"work", "ai-check", "recruiting"}   # window types this dashboard has (Plugins.swift)
LICENSES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md", "COPYING")


class Bad(Exception):
    """A link we can't fetch or a download that isn't a plugin; the message is shown to the user as is."""


# ---- fetching ----
def parse_link(url):
    """(what to clone, branch or None, subfolder or "", display name) for a pasted link."""
    u = (url or "").strip().strip("<>").strip()
    if not u: raise Bad("Paste a link to a plugin, like https://github.com/<owner>/<repo>.")
    if u.startswith("file://") or os.path.isdir(os.path.expanduser(u)):
        return u, None, "", os.path.basename(u.rstrip("/")).removesuffix(".git")
    m = re.match(r"^(?:https?://)?(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/tree/([^/]+)(?:/(.+?))?)?/?(?:[?#].*)?$", u)
    if m:
        owner, repo, branch, sub = m.groups()
        sub = (sub or "").strip("/")
        if ".." in sub.split("/"): raise Bad("That folder path isn't allowed.")
        return f"https://github.com/{owner}/{repo}.git", branch, sub, (sub.rsplit("/", 1)[-1] if sub else repo)
    if re.match(r"^(https://|git@|ssh://)\S+\.git/?$", u):
        return u, None, "", re.split(r"[/:]", u.rstrip("/"))[-1].removesuffix(".git")
    raise Bad("That doesn't look like a plugin link. Paste a GitHub link (https://github.com/<owner>/<repo>, or "
              ".../tree/<branch>/<folder> for a plugin in a subfolder) or a link ending in .git.")


def _git(*args, cwd=None, timeout=120):
    """Run git with no prompts (a private repo fails instead of asking for a password, ssh never asks to trust a host)
    and no hooks. A timeout becomes Bad, so callers only ever see Bad."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1", "GIT_ASKPASS": "true",
           "GIT_SSH_COMMAND": "ssh -oBatchMode=yes -oStrictHostKeyChecking=accept-new"}
    try:
        return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "advice.detachedHead=false", *args],
                              cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env, stdin=subprocess.DEVNULL,
                              encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        took = f"{timeout // 60} minute{'s' if timeout >= 120 else ''}" if timeout >= 60 else f"{timeout} seconds"
        raise Bad(f"Downloading took over {took}. Check your connection and try again.")


def _not_found(stderr, default):
    why = (stderr.strip().splitlines() or [default])[-1]
    if any(x in why.lower() for x in ("not found", "could not read", "authentication", "permission denied", "host key")):
        why = "The link wasn't found, or the repository is private."
    return why


def resolve_tree(target, tree):
    """(branch, folder) for a …/tree/<rest> link, where the branch may itself have slashes (feature/new-ui): the
    longest branch or tag on the remote that <rest> starts with. Bad when none does."""
    r = _git("ls-remote", "--heads", "--tags", "--", target, timeout=60)
    if r.returncode != 0: raise Bad(f"Couldn't download it. {_not_found(r.stderr, 'git ls-remote failed.')}")
    refs = set()
    for line in r.stdout.splitlines():
        ref = line.split("\t", 1)[-1].strip()
        for pre in ("refs/heads/", "refs/tags/"):
            if ref.startswith(pre): refs.add(ref[len(pre):].removesuffix("^{}"))
    best = max((b for b in refs if tree == b or tree.startswith(b + "/")), key=len, default=None)
    if best is None:
        raise Bad(f"The branch in that link ({tree.split('/')[0]}) wasn't found in the repository. Copy the link again from GitHub.")
    return best, tree[len(best):].strip("/")


def _clean_downloads():
    """Delete downloads left behind (a crash or a killed preview) once they're over an hour old."""
    root = d("plugin-downloads")
    for n in os.listdir(root):
        p = os.path.join(root, n)
        try:
            if n.startswith("dl-") and time.time() - os.path.getmtime(p) > OLD_DOWNLOAD: shutil.rmtree(p, ignore_errors=True)
        except OSError: pass


def fetch(url):
    """Download a link into a new folder under state/plugin-downloads/. Returns (temp folder, plugin folder, info) where
    info = {url, commit, name}; the caller deletes the temp folder. A plain local folder (not a git repo) is copied."""
    target, branch, sub, name = parse_link(url)
    _clean_downloads()
    tmp = tempfile.mkdtemp(prefix="dl-", dir=d("plugin-downloads"))
    dest = os.path.join(tmp, "repo")
    try:
        local = os.path.expanduser(target)
        if not target.startswith("file://") and os.path.isdir(local) and not os.path.exists(os.path.join(local, ".git")):
            _too_big_to_copy(local)   # a pasted ~ or ~/Documents is refused before anything is copied (2026-12-19 audit)
            shutil.copytree(local, dest, symlinks=True, ignore=shutil.ignore_patterns(".git"))
            commit = ""
        else:
            if os.path.isdir(local) and not target.startswith("file://"): target = "file://" + os.path.abspath(local)
            if shutil.which("git") is None: raise Bad("Installing from a link needs git (install Apple's Command Line Tools: xcode-select --install).")
            if branch:   # …/tree/<branch>/<folder>: the branch may have slashes, so ask the remote which part is the branch
                branch, sub = resolve_tree(target, branch + ("/" + sub if sub else ""))
                if ".." in sub.split("/"): raise Bad("That folder path isn't allowed.")
                name = sub.rsplit("/", 1)[-1] if sub else re.split(r"[/:]", target.rstrip("/"))[-1].removesuffix(".git")
            args = ["clone", "--depth", "1", "--no-recurse-submodules"] + (["--branch", branch] if branch else [])
            if sub: args += ["--filter=blob:none", "--sparse"]
            r = _git(*args, "--", target, dest)
            if r.returncode != 0: raise Bad(f"Couldn't download it. {_not_found(r.stderr, 'git clone failed.')}")
            if sub:
                r = _git("sparse-checkout", "set", "--", sub, cwd=dest)
                if r.returncode != 0: raise Bad(f"Couldn't get the folder {sub} from it.")
            commit = _git("rev-parse", "HEAD", cwd=dest, timeout=30).stdout.strip()
        root = os.path.realpath(os.path.join(dest, sub)) if sub else os.path.realpath(dest)
        if not root.startswith(os.path.realpath(dest)) or not os.path.isdir(root):
            raise Bad(f"There's no folder {sub} in it." if sub else "The download is empty.")
        return tmp, root, {"url": url.strip(), "commit": commit, "name": name}
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


# ---- reading what it would add ----
def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:40].strip("-")


def _short(path):
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def _too_big_to_copy(folder):
    """Raises Bad as soon as a local folder passes the plugin limits (files or total size), without copying anything."""
    n = total = 0
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [x for x in dirnames if x != ".git"]
        for fn in filenames:
            n += 1
            try: total += os.lstat(os.path.join(dirpath, fn)).st_size
            except OSError: pass
            if n > MAX_FILES:
                raise Bad(f"{_short(folder)} has over {MAX_FILES:,} files (the limit is {MAX_FILES:,}), too big to be a plugin. Pick the plugin's own folder.")
            if total > MAX_TOTAL:
                raise Bad(f"{_short(folder)} is over {MAX_TOTAL // (1024 * 1024)} MB (the limit is {MAX_TOTAL // (1024 * 1024)} MB), too big to be a plugin. Pick the plugin's own folder.")


def scan(root):
    """Walk the plugin folder without following links: (problems, warnings, file count). Links that point outside the
    folder (or are absolute), files over 20 MB, and over 50 MB or 2,000 files in all are problems; .git is skipped."""
    problems, warnings, n, total = [], [], 0, 0
    real = os.path.realpath(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [x for x in dirnames if x != ".git"]
        for name in dirnames + filenames:
            p = os.path.join(dirpath, name)
            rel = os.path.relpath(p, root)
            if os.path.islink(p):
                t = os.readlink(p)
                rp = os.path.realpath(p)
                if os.path.isabs(t) or not (rp == real or rp.startswith(real + os.sep)):
                    problems.append(f"{rel} is a link pointing outside the plugin ({t}).")
                continue
            if name in filenames:
                n += 1
                try:
                    size = os.path.getsize(p); total += size
                    if size > MAX_FILE: problems.append(f"{rel} is {size // (1024 * 1024)} MB (the limit is 20 MB).")
                except OSError: pass
    if n > MAX_FILES: problems.append(f"It has {n:,} files (the limit is {MAX_FILES:,}).")
    if total > MAX_TOTAL: problems.append(f"It's {total / (1024 * 1024):.0f} MB in all (the limit is {MAX_TOTAL // (1024 * 1024)} MB).")
    return problems, warnings, n


def data_inside(root, rel):
    """True when a plugin's data script is a relative .py path that stays inside its folder (links followed)."""
    if not isinstance(rel, str) or not rel.endswith(".py") or os.path.isabs(rel) or ".." in rel.replace("\\", "/").split("/"):
        return False
    real = os.path.realpath(root)
    return os.path.realpath(os.path.join(root, rel)).startswith(real + os.sep)


def app_allowed(path):
    """A plugin from a link may only open a .app installed in /Applications or ~/Applications, never one it ships."""
    if not isinstance(path, str) or not path.endswith(".app"): return False
    rp = os.path.realpath(os.path.expanduser(path))
    return any(rp.startswith(os.path.realpath(d) + os.sep) for d in ("/Applications", os.path.expanduser("~/Applications")))


def claude_code_parts(root):
    """(problems, warnings) for the parts of the folder Claude Code would load or run with --plugin-dir besides skills:
    hooks/hooks.json, .mcp.json, .lsp.json, commands/, agents/... and the same in .claude-plugin/plugin.json. Any of them
    stops a link install. Other keys there are dropped at install (only name, description and version are kept)."""
    problems, warnings = [], []
    for rel, what in CC_PATHS.items():
        if os.path.lexists(os.path.join(root, rel)):
            problems.append(f"It has {rel}: {what}. Plugins from a link can't, since Claude Code would load it without asking.")
    flagged = {rel.split("/")[0].lower() for rel in CC_PATHS if os.path.lexists(os.path.join(root, rel))}
    # An allowlist on top (2026-12-19 audit): Claude Code loads more than the list above from a plugin folder (bin/ goes
    # on the Bash PATH; monitors/, workflows/, themes/, a top-level SKILL.md or CLAUDE.md) and may load more later.
    for name in sorted(os.listdir(root)):
        p, low = os.path.join(root, name), name.lower()
        if name in (".git", ".DS_Store") or low in flagged: continue
        if os.path.isdir(p) and not os.path.islink(p):
            if low not in ALLOWED_DIRS:
                problems.append(f"It has a {name}/ folder. A plugin from a link can only have {', '.join(sorted(ALLOWED_DIRS - {'.github'}))}/ "
                                "folders, so nothing in it can be loaded or run without you knowing.")
        elif low in CC_FILES or not (low in ALLOWED_DOTFILES or (not name.startswith(".") and os.path.splitext(low)[1] in ALLOWED_EXT)
                                     or low.split(".")[0] in DOC_STEMS):
            problems.append(f"It has {name} at the top of the folder, which a plugin from a link can't have.")
    cdir = os.path.join(root, ".claude-plugin")
    if os.path.isdir(cdir):
        for name in sorted(set(os.listdir(cdir)) - {"plugin.json", ".DS_Store"}):
            problems.append(f".claude-plugin/{name}: only plugin.json can be there.")
    sdir = os.path.join(root, "skills")
    for sk in sorted(os.listdir(sdir)) if os.path.isdir(sdir) else []:
        sp = os.path.join(sdir, sk, "SKILL.md")
        if not os.path.isfile(sp): continue
        problems += [f"Its skill {sk}: {why}" for why in _skill_frontmatter_problems(sp)]
    cp = os.path.join(root, ".claude-plugin", "plugin.json")
    if os.path.isfile(cp):
        try:
            with open(cp, encoding="utf-8", errors="replace") as f: cm = json.load(f)
        except ValueError: cm = None; warnings.append(".claude-plugin/plugin.json isn't valid JSON; a plain one is written at install.")
        if isinstance(cm, dict):
            for k in sorted(set(cm) & CC_KEYS):
                problems.append(f".claude-plugin/plugin.json sets \"{k}\", which Claude Code would load. Plugins from a link can't.")
            extra = sorted(set(cm) - CC_KEYS - CC_META)
            if extra: warnings.append(f".claude-plugin/plugin.json has {', '.join(extra)}; only its name, description and version are kept.")
    return problems, warnings



# Top-level SKILL.md keys a skill from a link may set (security audit, 2026-12-20). An allowlist, not a blocklist:
# the old check (a regex for hooks/allowed-tools in the first 64 KB) missed a quoted key ("hooks": ...), a YAML merge
# key (<<: *anchor) and front matter longer than 64 KB. Every line at column 0 must now be one of these keys, a
# comment or blank; nested lines can only belong to them.
SKILL_SAFE_KEYS = {"name", "description", "license", "version", "metadata", "when_to_use", "argument-hint"}

def _skill_frontmatter_problems(path):
    with open(path, "rb") as f: raw = f.read()
    if raw.startswith(b"\xef\xbb\xbf"): return ["its SKILL.md starts with a byte-order mark, which hides its settings from this check."]
    text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n")
    if not text.startswith("---"):
        return ["its SKILL.md has settings that don't start on the first line."] if text.lstrip().startswith("---") else []
    lines = text.split("\n")
    if lines[0].strip() != "---": return ["its SKILL.md's first line must be just ---."]
    try: end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration: return ["its SKILL.md's settings block never closes (no second ---)."]
    out = []
    for ln in lines[1:end]:
        if not ln.strip() or ln.startswith((" ", "\t")) or ln.lstrip().startswith("#"): continue
        m = re.match(r"([A-Za-z_-]+)\s*:", ln)
        key = m.group(1).lower() if m else None
        if key in SKILL_KEYS: out.append(f"it sets \"{key}\" ({SKILL_KEYS[key]}). Skills from a link can't.")
        elif key not in SKILL_SAFE_KEYS:
            out.append(f"its SKILL.md settings have \"{ln.strip()[:40]}\"; a skill from a link can only set "
                       + ", ".join(sorted(SKILL_SAFE_KEYS)) + ".")
    return out

def _claude_manifest(root, pid):
    """Write .claude-plugin/plugin.json with only name (the plugin id), description and version, then check it."""
    cp = os.path.join(root, ".claude-plugin", "plugin.json")
    try:
        with open(cp, encoding="utf-8", errors="replace") as f: old = json.load(f)
    except (OSError, ValueError): old = {}
    old = old if isinstance(old, dict) else {}
    new = {"name": pid}
    for k in ("description", "version"):
        if isinstance(old.get(k), str): new[k] = old[k][:300]
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    if os.path.islink(cp) or os.path.isdir(cp): raise Bad(".claude-plugin/plugin.json isn't a plain file.")
    with open(cp, "w", encoding="utf-8") as f: json.dump(new, f, indent=2); f.write("\n")
    with open(cp, encoding="utf-8") as f: check = json.load(f)
    if set(check) - {"name", "description", "version"}: raise Bad("Couldn't write a safe .claude-plugin/plugin.json.")
    leftovers = [rel for rel in CC_PATHS if os.path.lexists(os.path.join(root, rel))]
    if leftovers: raise Bad(f"It has {', '.join(leftovers)}, which Claude Code would load.")


def describe(root, info):
    """Everything the preview shows, as a dict (also what `plugins preview --json` prints)."""
    out = {"url": info["url"], "commit": info.get("commit", ""), "problems": [], "warnings": []}
    raw_id = ""
    try:
        with open(os.path.join(root, "plugin.json"), encoding="utf-8") as f: raw_id = (json.load(f) or {}).get("id", "")
    except Exception: pass
    pid = _slug(raw_id if isinstance(raw_id, str) and raw_id else info.get("name", "")) or "plugin"
    out["id"] = pid
    try: m = manifest_at(root, pid)
    except ValueError as e:
        out["problems"].append(str(e))
        if not os.path.lexists(os.path.join(root, "plugin.json")):   # (a broken one at the top: that's the whole story)
            found = sorted(os.path.relpath(dp, root) for dp, dn, fn in os.walk(root)
                           if "plugin.json" in fn and ".git" not in dp.split(os.sep) and os.path.realpath(dp) != os.path.realpath(root)
                           and os.path.basename(dp) != ".claude-plugin")
            if found: out["problems"].append("plugin.json is in a subfolder: " + ", ".join(found[:5])
                                              + ". Link to that folder instead (…/tree/<branch>/<folder>).")
        problems, _, out["files"] = scan(root)
        out["problems"] += problems + claude_code_parts(root)[0]
        out.update(name=info.get("name", pid), about="", summary=[], ok=False)
        return out
    out["name"], out["about"] = m.get("name", pid), m.get("about", "")
    out["manifest"] = {k: m[k] for k in ("icon", "section", "opens", "view", "data", "app", "folder_default") if k in m}

    # clashes with what's installed
    mine = next((p for p in installed() if p["id"] == pid), None)
    if mine or os.path.exists(os.path.join(PLUGINS, pid)):
        src = source(pid)
        if src and src.get("url", "").rstrip("/") == info["url"].rstrip("/"):
            out["update"] = True
            out["warnings"].append(f"{out['name']} is already installed from this link. Adding it again replaces it with this version (the old one goes to the Trash).")
        elif src:
            out["problems"].append(f"A plugin called '{pid}' is already installed from another link ({src.get('url', '')}). "
                                   f"Uninstall that one first (conductor plugins uninstall {pid}), or ask this plugin's author to rename it (the id in plugin.json).")
        else:
            out["problems"].append(f"Conductor already has a built-in plugin called '{pid}', and built-in plugins can't be uninstalled. "
                                   "Ask this plugin's author to rename it (the id in plugin.json).")

    problems, warnings, out["files"] = scan(root)
    out["problems"] += problems; out["warnings"] += warnings
    problems, warnings = claude_code_parts(root)
    out["problems"] += problems; out["warnings"] += warnings
    summary = []   # [{kind, title, items}] in the order the app shows them

    # Context folders
    tdir = os.path.join(root, "context-template")
    ctx = []
    for b in sorted(os.listdir(tdir)) if os.path.isdir(tdir) else []:
        bp = os.path.join(tdir, b)
        if b.startswith(".") or not os.path.isdir(bp): continue
        use = _readme_use_for(bp)
        ctx.append(f"Desktop/Context/{b} ({_readme_title(bp, b)}{': ' + use if use else ''})")
    if ctx: summary.append({"kind": "context", "title": "Context folders it makes", "items": ctx})
    if m.get("folder_default"):
        summary.append({"kind": "folder", "title": "Its own folder", "items": [f"{m['folder_default']} (made when you first open it)"]})

    # Workers
    pdir = os.path.join(root, "playbooks")
    work = []
    for name in sorted(os.listdir(pdir)) if os.path.isdir(pdir) else []:
        pb = os.path.join(pdir, name, "PLAYBOOK.md")
        if name.startswith((".", "_")) or not os.path.isfile(pb): continue
        h = parse_front(pb) or {}
        work.append(f"{h.get('role') or name} (on {h.get('model') or 'the default Worker model'})" + (f": {h['use_when']}" if h.get("use_when") else ""))
    if work: summary.append({"kind": "workers", "title": "Workers", "items": work})
    own = {n for n in (os.listdir(pdir) if os.path.isdir(pdir) else []) if os.path.isfile(os.path.join(pdir, n, "PLAYBOOK.md"))}
    # Worker names are global (the first one found is spawned), so one already used by core or any other installed
    # plugin, added or not, would stand in for it or be hidden by it (2026-12-19 audit)
    taken = {}
    for owner, folder in [("Conductor", PLAYBOOKS)] + [(p.get("name", p["id"]), os.path.join(p["dir"], "playbooks"))
                                                      for p in installed() if p["id"] != pid]:
        for n in os.listdir(folder) if os.path.isdir(folder) else []:
            if os.path.isfile(os.path.join(folder, n, "PLAYBOOK.md")): taken.setdefault(n.lower(), owner)
    for n in sorted(own):
        if n.lower() in taken and not n.startswith((".", "_")):
            out["problems"].append(f"Its Worker `{n}` has the same name as one {taken[n.lower()]} already has. "
                                   "Ask this plugin's author to rename that playbook folder.")
    claims = [w for w in m.get("workers", []) if w not in own]
    if claims:   # core (or other plugins') Workers its window lists: shown, but its connectors never reach them
        summary.append({"kind": "claims", "title": "Other Workers its window lists (not part of it)",
                        "items": [f"{w}" + (" (its connectors are never given to them)" if m.get("connectors") else "") for w in claims]})

    # scripts
    tdir = os.path.join(root, "tools")
    if os.path.isdir(tdir):
        scripts = [f"tools/{os.path.basename(p)}: {u}" for p, u in tool_list(tdir)]
        if scripts: summary.append({"kind": "tools", "title": "Scripts its Workers can run", "items": scripts})
        for n in sorted(os.listdir(tdir)):
            if n.startswith((".", "_")) or n.endswith(".py") or os.path.isdir(os.path.join(tdir, n)): continue
            out["warnings"].append(f"tools/{n} isn't a Python script. Conductor won't list it, but it would be copied with the plugin.")

    # skills
    sdir = os.path.join(root, "skills")
    sk = []
    root_license = any(os.path.isfile(os.path.join(root, x)) for x in LICENSES)
    for n in sorted(os.listdir(sdir)) if os.path.isdir(sdir) else []:
        if not os.path.isfile(os.path.join(sdir, n, "SKILL.md")): continue
        lic = any(os.path.isfile(os.path.join(sdir, n, x)) for x in LICENSES) or root_license
        sk.append(f"{n} ({'license included' if lic else 'no license'})")
        if not lic: out["warnings"].append(f"The skill {n} has no LICENSE, so you can't tell whether you're allowed to use or share it.")
    if sk: summary.append({"kind": "skills", "title": "Skills (they load into Bob's own session too, not just its Workers')", "items": sk})   # install writes its .claude-plugin/plugin.json
    for n in m.get("skills", []):
        if not os.path.isfile(os.path.join(sdir, n, "SKILL.md")) and not os.path.isfile(os.path.expanduser(f"~/.claude/skills/{n}/SKILL.md")):
            out["warnings"].append(f"It uses the skill {n}, which isn't included and you don't have.")

    # how it opens, and the script it runs for its window
    opens = []
    if m.get("opens") == "window":
        if m.get("view") not in VIEWS:
            out["warnings"].append(f"Its window type '{m.get('view', '')}' isn't one this dashboard has, so Open won't do anything yet.")
        if m.get("data"):
            dp = os.path.join(root, str(m["data"]))
            opens.append(f"Runs {m['data']} (Python) each time its window opens, to read the data it shows.")
            if not data_inside(root, m["data"]):
                out["problems"].append(f"Its data script {m['data']} must be a .py file inside the plugin's own folder.")
            elif not os.path.isfile(dp): out["warnings"].append(f"Its data script {m['data']} is missing.")
        else: opens.append("Opens a dashboard window.")
    elif m.get("opens") == "app":
        opens.append(f"Opens the app {_short(m.get('app', ''))}.")
        if not app_allowed(m.get("app", "")):
            out["problems"].append(f"It opens {m.get('app', '')}, but a plugin from a link can only open an app in /Applications or ~/Applications.")
    if opens: summary.append({"kind": "data", "title": "When you open it", "items": opens})

    # connectors
    if m.get("connector_specs"):   # only exact names count; each line says which of the user's connectors it is
        sp = connector_specs(m["connector_specs"])
        ms = connector_match(sp)
        summary.append({"kind": "connectors", "title": "Connectors its own Workers can use",
                        "items": [connector_describe(x, spec) for x, spec in zip(ms, sp)]})
        out["connectors"] = [{"name": x["name"], "status": x["status"], "connector": (x["connector"] or {}).get("server", ""),
                              "suggestions": x["suggestions"], "tools": spec["tools"], "deny": spec["deny"]} for x, spec in zip(ms, sp)]

    # the author's own list
    if m.get("permissions"):
        summary.append({"kind": "permissions", "title": "What the author says it does", "items": m["permissions"]})
    else:
        out["warnings"].append("The author didn't say what it does with your files (no \"permissions\" list in plugin.json).")
    out["summary"] = summary
    out["ok"] = not out["problems"]
    return out


def _broken(url, e):
    return {"ok": False, "url": (url or "").strip(), "problems": [f"Couldn't read it: {e}"], "warnings": [], "summary": []}


def preview(url):
    """Fetch, describe, clean up. Never raises: a bad link or a download it can't read gives {"ok": False, "problems": [why]}."""
    try: tmp, root, info = fetch(url)
    except Bad as e: return {"ok": False, "url": (url or "").strip(), "problems": [str(e)], "warnings": [], "summary": []}
    except Exception as e: return _broken(url, e)
    try: return describe(root, info)
    except Exception as e: return {**_broken(url, e), "commit": info.get("commit", "")}
    finally: shutil.rmtree(tmp, ignore_errors=True)


def print_preview(p):
    if p.get("name"): print(f"{p['name']} ({p.get('id', '')})" + (f": {p['about']}" if p.get("about") else ""))
    if p.get("commit"): print(f"  From {p['url']} at {p['commit'][:10]}")
    for s in p.get("summary", []):
        print(f"\n{s['title']}:")
        for x in s["items"]: print(f"  - {x}")
    if not p.get("summary") and p.get("name") and p.get("ok"): print("\nIt adds no folders, Workers, scripts or skills.")
    if p.get("warnings"):
        print("\nCheck before adding:")
        for x in p["warnings"]: print(f"  ! {x}")
    if p.get("problems"):
        print("\nCan't add it:")
        for x in p["problems"]: print(f"  x {x}")


# ---- installing and uninstalling ----
def _trash(path):
    """Move a folder to the Trash (~/.Trash), under a name that doesn't clash. Returns where it went."""
    trash = os.path.expanduser("~/.Trash"); os.makedirs(trash, exist_ok=True)
    base = os.path.basename(path.rstrip("/")) + " (Conductor plugin)"
    dest = os.path.join(trash, base)
    if os.path.exists(dest): dest = os.path.join(trash, f"{base} {time.strftime('%H.%M.%S')}")
    shutil.move(path, dest)
    return dest


def install(url, yes=False, commit=None):
    """plugins install <url> [--commit <sha>] [--yes]: preview, then copy the plugin into plugins/<id>/, write
    .source.json and add it. With --commit (the app passes the one its preview showed), nothing is installed unless the
    link still points to exactly that commit."""
    try: tmp, root, info = fetch(url)
    except Bad as e: die(str(e))
    except Exception as e: die(f"Couldn't read it: {e}")
    try:
        got = info.get("commit", "")
        if commit and not (got and len(commit) >= 7 and got.startswith(commit.lower())):
            die(f"The link now points to a different version ({got[:10] or 'a folder with no commit'}) than the one you "
                f"previewed ({commit[:10]}). Nothing was installed: preview it again to see what changed.")
        try: p = describe(root, info)
        except Exception as e: die(f"Couldn't read it: {e}\nNothing was installed.")
        print_preview(p)
        if p["problems"]: die("\nNothing was installed.")
        if not yes:
            if not sys.stdin.isatty(): die("\nRun again with --yes to add it.")
            if input(f"\nAdd {p['name']}? [y/N] ").strip().lower() not in ("y", "yes"): print("Nothing was installed."); return
        pid = p["id"]
        os.makedirs(PLUGINS, exist_ok=True)
        stage = os.path.join(PLUGINS, f".{pid}.installing")   # hidden from installed() until it's complete
        try:
            shutil.rmtree(stage, ignore_errors=True)
            shutil.copytree(root, stage, symlinks=True, ignore=shutil.ignore_patterns(".git", ".source.json"))
            _claude_manifest(stage, pid)   # only name, description, version: Claude Code loads nothing but its skills
            write_json(os.path.join(stage, ".source.json"), {"url": info["url"], "commit": got, "installed_at": time.time()})
            final = os.path.join(PLUGINS, pid)
            if p.get("update") and os.path.exists(final): _trash(final)
            os.rename(stage, final)
        except (Bad, OSError) as e:
            shutil.rmtree(stage, ignore_errors=True)
            die(f"Couldn't install it: {e}\nNothing was installed.")
    finally: shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nInstalled {p['name']} in plugins/{pid}.")
    left = cfg().get("left_buckets") or {}
    try: listed = manifest_at(os.path.join(PLUGINS, pid), pid).get("buckets", [])
    except ValueError: listed = []
    mine = _plugin_buckets(os.path.join(PLUGINS, pid), listed)
    if isinstance(left, dict) and set(left) & mine: _save_config(left_buckets={k: v for k, v in left.items() if k not in mine})
    plugin_add([pid])


def _plugin_buckets(pdir, listed=()):
    """The context buckets a plugin folder makes: its context-template/ folders and the ones plugin.json lists."""
    tdir = os.path.join(pdir, "context-template")
    own = {b for b in (os.listdir(tdir) if os.path.isdir(tdir) else []) if os.path.isdir(os.path.join(tdir, b)) and not b.startswith(".")}
    return own | {b for b in listed if isinstance(b, str) and b and "/" not in b and not b.startswith(".")}


def uninstall(a):
    """plugins uninstall <id>: moves a plugin installed from a link to the Trash and takes it off your list. Its context
    folders and your files in them stay; a folder that holds only the README it made is hidden from then on, and none
    of them gets Learn Workers (context.py, left_buckets in config.json)."""
    p = find_plugin(a[0] if a else "", "uninstall")   # must be installed before anything is touched
    pid, name = p["id"], p["manifest"].get("name", p["id"])
    if not source(pid):
        die(f"{name} came with Conductor, so it can't be uninstalled. To take it off your list: conductor plugins remove {pid}")
    have = [x["id"] for x in installed()]
    others = set()
    for x in installed():
        if x["id"] != pid: others |= _plugin_buckets(x["dir"])
    core_t = os.path.join(HOME, "context-template")
    others |= set(os.listdir(core_t)) if os.path.isdir(core_t) else set()
    mine = sorted(_plugin_buckets(p["dir"], p["manifest"].get("buckets", [])) - others)
    ids = added_ids()
    ids = set(have) if ids is None else ids
    left = cfg().get("left_buckets")
    left = dict(left) if isinstance(left, dict) else {}
    left.update({b: name for b in mine})
    _save_config(plugins_added=sorted(ids - {pid}), **({"left_buckets": left} if mine else {}))
    where = _trash(os.path.join(PLUGINS, pid))
    print(f"Uninstalled {name}: its folder is in the Trash ({_short(where)}). Its context folders and your files were left as they are.")
