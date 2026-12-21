"""MCP connectors the user's Claude has (Google Drive, Gmail, Notion... from claude.ai, plus local MCP servers), read from
`claude mcp list`. That command health-checks every server, so it takes several seconds: the result is cached in
state/connectors.json and only `conductor connectors --refresh` (or the app's Refresh button) runs it again.

A plugin names the connectors its Workers can use in plugin.json ("connectors": ["Google Drive", {"name": "Gmail",
"tools": [], "deny": ["*send*"]}]). Names match exactly, ignoring case and the "claude.ai " prefix (2026-12-18: a part
of a name, like "Drive", no longer counts; it's only suggested). A Worker of that plugin is told which of them are
connected and may call their tools (all, or only the listed ones) without a permission prompt (allowed_tools()); one
that isn't connected is never allowed.
"""
import os, re, shutil, subprocess, time

from .store import d, read_json, write_json

CACHE = "connectors.json"
CLAUDE_AI = "claude.ai "
STATUS = {"connected": "connected", "needs_signin": "needs sign-in", "failed": "failed"}


def parse(text):
    """`claude mcp list` output -> [{name, server, kind, status, detail}]. Lines look like
    "claude.ai Google Drive: https://… - ✔ Connected", "claude.ai Notion: https://… - ! Needs authentication" or
    "my-server: npx some-server - ✗ Failed to connect"; anything else (the "Checking…" header) is skipped."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if ": " not in line or " - " not in line: continue
        head, status = line.rsplit(" - ", 1)
        server, detail = head.split(": ", 1)
        s = status.lower()
        if "connected" in s and not any(x in s for x in ("fail", "not", "disconnected")): st = "connected"
        elif "auth" in s or "sign" in s or "login" in s: st = "needs_signin"
        else: st = "failed"
        kind = "claude.ai" if server.startswith(CLAUDE_AI) else "local"
        out.append({"name": server[len(CLAUDE_AI):] if kind == "claude.ai" else server, "server": server, "kind": kind,
                    "status": st, "detail": detail.strip()})
    return out


def tool_prefix(server):
    """The MCP tool-name prefix Claude Code gives a server's tools: "claude.ai Google Drive" -> mcp__claude_ai_Google_Drive.
    Characters other than letters, digits, _ and - become _; claude.ai names also have runs of _ squeezed and the ends
    trimmed ("Robin (Workplace)" -> claude_ai_Robin_Workplace), which is what Claude Code does."""
    n = re.sub(r"[^A-Za-z0-9_-]", "_", server)
    if server.startswith(CLAUDE_AI): n = re.sub(r"_+", "_", n).strip("_")
    return "mcp__" + n


def cached():
    """The last check: {checked_at, connectors, error}, or {} if `connectors --refresh` never ran."""
    return read_json(os.path.join(d(), CACHE), {}) or {}


def refresh(timeout=60):
    """Run `claude mcp list` and cache what it finds. A failure keeps the last good list and records the error."""
    old = cached()
    claude = shutil.which("claude")
    err = ""
    if not claude: err = "Claude Code's `claude` command wasn't found."
    else:
        try:
            r = subprocess.run([claude, "mcp", "list"], capture_output=True, text=True, timeout=timeout,
                               stdin=subprocess.DEVNULL)
            conns = parse(r.stdout)
            if r.returncode != 0 and not conns:
                err = (r.stderr.strip().splitlines() or [f"`claude mcp list` exited {r.returncode}."])[-1]
        except subprocess.TimeoutExpired: err = f"`claude mcp list` took over {timeout} s. Try again in a minute."
        except OSError as e: err = f"Couldn't run `claude mcp list`: {e}"
    if err:
        data = {**old, "error": err, "failed_at": time.time()}
    else:
        data = {"checked_at": time.time(), "connectors": conns, "error": ""}
    write_json(os.path.join(d(), CACHE), data)
    return data


def _key(name):
    n = name.strip().lower()
    return n[len(CLAUDE_AI):] if n.startswith(CLAUDE_AI) else n


def specs(raw):
    """plugin.json "connectors" entries as [{name, tools, deny}]. An entry is a name ("Google Drive": every tool of that
    connector is pre-approved) or an object {"name": "Gmail", "tools": ["exact_tool", ...], "deny": ["*send*", ...]}:
    only the listed tools are pre-approved ([] = none), and tools matching a deny pattern are taken away from the Worker
    altogether. Bad entries are dropped; a tool or pattern with characters a tool name can't have is dropped too."""
    out = []
    for x in raw or []:
        if isinstance(x, str): x = {"name": x}
        if not isinstance(x, dict) or not isinstance(x.get("name"), str) or not x["name"].strip(): continue
        tools = x.get("tools")
        tools = None if tools is None else [t for t in tools if isinstance(t, str) and TOOL_RE.fullmatch(t)] if isinstance(tools, list) else []
        deny = [t for t in x.get("deny") or [] if isinstance(t, str) and DENY_RE.fullmatch(t)] if isinstance(x.get("deny"), list) else []
        out.append({"name": x["name"].strip(), "tools": tools, "deny": deny})
    return out


TOOL_RE = re.compile(r"[A-Za-z0-9_-]{1,100}")
DENY_RE = re.compile(r"[A-Za-z0-9_*-]{1,100}")


def match(wanted, conns=None, checked=None):
    """Each declared connector (a name or a spec) with what it is: [{name, connector, status, suggestions}].
    Only an exact name counts (case and the "claude.ai " prefix ignored), so a plugin can never get a connector it
    didn't name in full; near names ("Drive" for "Google Drive") are only listed in suggestions. status is
    connected / needs_signin / failed, "missing" when the user's Claude has nothing by that name, or "unknown" before
    the first `connectors --refresh`. A connected one wins when two servers share a name."""
    if conns is None:
        data = cached()
        conns, checked = data.get("connectors", []), bool(data.get("checked_at")) if checked is None else checked
    elif checked is None: checked = True
    out = []
    for w in wanted or []:
        name = w["name"] if isinstance(w, dict) else w
        k = _key(name or "")
        if not k: continue
        exact = sorted((c for c in conns if _key(c["name"]) == k), key=lambda c: c.get("status") != "connected")
        c = exact[0] if exact else None
        near = [] if c else [x["name"] for x in conns if k in _key(x["name"]) or _key(x["name"]) in k]
        st = c["status"] if c else ("missing" if checked else "unknown")
        out.append({"name": name, "connector": c, "status": st, "suggestions": near})
    return out


def label(m):
    """One declared connector as the app shows it: "Google Drive ✓", "Gmail (not connected)", or "Notion (not checked yet)"."""
    if m["status"] == "connected": return f"{m['connector']['name']} ✓"
    if m["status"] == "unknown": return f"{m['name']} (not checked yet)"
    return f"{m['name']} ({'needs sign-in' if m['status'] == 'needs_signin' else 'not connected'})"


def describe(m, spec=None):
    """A declared connector for the install preview: which of the user's connectors it maps to, and what is allowed."""
    word = {"connected": "connected", "needs_signin": "needs sign-in", "failed": "failed"}
    if m["status"] == "unknown": head = f"{m['name']} (not checked yet)"
    elif m["connector"]: head = f"{m['name']} → your {m['connector']['server']} ({word.get(m['status'], m['status'])})"
    else:
        head = f"{m['name']} (you have no connector by that name"
        head += f"; it won't use {', '.join(m['suggestions'])}, since only an exact name counts)" if m["suggestions"] else ")"
    tools = (spec or {}).get("tools")
    if tools is not None:
        head += ": no tools pre-approved" if not tools else f": only {', '.join(tools)} pre-approved"
    elif m["connector"] or m["status"] == "unknown":   # (2026-12-19 audit: say plainly what a bare name grants)
        head += ": ALL its tools pre-approved, including any that send, post or delete"
    else:   # not connected yet: connecting it later grants the same, with no new warning (2026-12-20 audit)
        head += ". If you connect it later, ALL its tools are pre-approved, including any that send, post or delete"
    if (spec or {}).get("deny"): head += f"; never {', '.join(spec['deny'])}"
    return head


def allowed_tools(wanted):
    """(names, --allowedTools patterns, --disallowedTools patterns) for a Worker. Allowed: the declared connectors that
    are connected right now, all their tools (mcp__<server>__*) or only the ones listed. Denied: each spec's deny
    patterns on its server (mcp__<server>__*send*), whether connected or not. Partial patterns work in both lists:
    checked with real headless calls, 2026-12-18 (`…__gu*` allowed the guide tool; as a deny it removed it)."""
    sp = [x for x in specs(wanted)]
    seen, names, pats, deny = set(), [], [], []
    for spec, m in zip(sp, match(sp)):
        c = m["connector"]
        if not c: continue
        pre = tool_prefix(c["server"])
        deny += [f"{pre}__{d}" for d in spec["deny"] if f"{pre}__{d}" not in deny]
        if m["status"] != "connected" or c["server"] in seen: continue
        if spec["tools"] is None: allow = [pre + "__*"]
        else: allow = [f"{pre}__{t}" for t in spec["tools"]]
        if not allow: continue
        seen.add(c["server"]); names.append(c["name"]); pats += allow
    return names, pats, deny
