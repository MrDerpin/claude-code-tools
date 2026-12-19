"""No-model routing for dashboard drops (2026-12-18, the user's ask: "if its a mundane task just dont let the smaller
worker edit but have it make concise and brief suggestions").

A drop whose note clearly asks for one small check, with files that all fit it, skips the main agent and goes straight to
a suggestions-only Worker (core/workers.do_spawn, spec["suggest_only"]). Everything else (no files, no note, a long or
multi-step note, a request to change/write/build something, two kinds of check at once, mixed file types, a playbook
that isn't available) goes to the main agent as before. The rules are data: config.json "drop_rules" replaces a rule by
name ("off": true drops it) or adds new ones; "drop_rules_enabled": false turns routing off.

A rule: name, playbook, label (what the app says: "Sent to the Proofreader"), ext (every dropped file must have one of
these), any (the note must contain one of these words or phrases, whole words), unless (none of these may appear),
model (optional; never above Sonnet), ask (what to do, added to the Worker's brief), how (optional: replaces the
"concise, brief suggestions" sentence, e.g. for a summary).
"""
import os, re

from .config import cfg

MAX_WORDS = 25   # a longer note is a real brief: the main agent reads it

# Words that mean "change, write or build something", or a second step: those go to the main agent.
BLOCKERS = ["fix", "fixes", "correct", "change", "changes", "edit", "edits", "rewrite", "rework", "redo", "write", "draft",
            "build", "make", "create", "add", "update", "replace", "apply", "insert", "delete", "remove", "rename", "move",
            "convert", "translate", "send", "email", "merge", "combine", "restructure", "polish", "clean up", "tidy",
            "shorten", "expand", "cut", "then", "after that", "afterwards", "and also", "compare"]
NOT_BLOCKERS = ["make sure"]   # taken out of the note before BLOCKERS are looked for ("make sure there are no typos")

RULES = [
    {"name": "proofread", "playbook": "proofread", "label": "the Proofreader", "model": "haiku",
     "ext": [".docx", ".md", ".txt", ".pdf"],
     "any": ["proofread", "proof read", "proof", "typo", "typos", "grammar", "spelling", "look over", "look it over",
             "look this over", "look through", "read through", "once over", "one more look", "check", "check it",
             "double check", "double-check"],
     "unless": ["number", "numbers", "fact", "facts", "figures", "source", "sources", "citation", "citations", "math",
                "formula", "formulas", "format", "formatting", "layout", "voice", "tone", "summarize", "summarise", "summary"],
     "ask": "Proofread it: typos, grammar, doubled or missing words, inconsistent names/terms/number formats, broken references."},
    {"name": "deck-check", "playbook": "deck-polish", "label": "the Deck Polisher", "ext": [".pptx"],
     "any": ["check", "check it", "look over", "look it over", "look this over", "look through", "once over",
             "one more look", "double check", "double-check", "review", "alignment", "aligned", "overflow", "fonts"],
     "unless": ["number", "numbers", "fact", "facts", "content", "story", "narrative", "summarize", "summarise", "summary"],
     "ask": "Look over the slides: alignment, consistent fonts and colors, text overflow, tables/charts, footers. Content stays as written."},
    {"name": "model-format", "playbook": "model-formatting", "label": "the Model Formatter", "ext": [".xlsx", ".xlsm"],
     "any": ["format", "formatting", "formats", "colors", "colours", "color coding", "colour coding", "number formats"],
     "unless": ["formula", "formulas", "calculation", "calculations", "numbers wrong", "error", "errors", "build"],
     "ask": "Check the formatting: font colors (inputs, formulas, links), number formats, layout, print setup. Don't judge what it calculates."},
    {"name": "summarize", "playbook": "reading-summarizer", "label": "the Reading Summarizer", "ext": [".pdf", ".docx"],
     "any": ["summarize", "summarise", "summary", "sum up", "tl;dr", "tldr"],
     "unless": [],
     "ask": "Summarize it for the user.",
     "how": " Put the summary in your report: 5-8 short bullets, most important first, key numbers, and quotes with page "
            "numbers. Don't write a reading note or touch INDEX.md."},
]


def _has(text, phrase):
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?![a-z0-9])", text) is not None


def _clean(r):
    """A rule as given, or None if it's unusable (a typo in config.json never breaks a drop)."""
    if not isinstance(r, dict) or not isinstance(r.get("playbook"), str) or not r["playbook"]: return None
    for k in ("ext", "any", "unless"):
        v = r.get(k, [])
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v): return None
    if not r.get("ext") or not r.get("any"): return None
    return {**r, "ext": [x.lower() if x.startswith(".") else "." + x.lower() for x in r["ext"]]}


def rules():
    """The rule table in use: the built-in RULES with config.json "drop_rules" on top (same name replaces, fields
    merged; "off": true drops it; a new name is added). [] when "drop_rules_enabled" is false."""
    c = cfg()
    if c.get("drop_rules_enabled") is False: return []
    table = [dict(r) for r in RULES]
    extra = c.get("drop_rules") or []
    for o in extra if isinstance(extra, list) else []:
        if not isinstance(o, dict): continue
        name = o.get("name") or o.get("playbook")
        i = next((n for n, r in enumerate(table) if r["name"] == name), None)
        if o.get("off"):
            if i is not None: table.pop(i)
            continue
        if i is not None: table[i] = {**table[i], **o}
        else: table.append({**o, "name": name})
    return [r for r in map(_clean, table) if r]


def match(note, files, available):
    """(rule, "") when the drop clearly asks for one small check that a rule covers, else (None, why it goes to the
    main agent). `available` is the set of playbook ids that exist now (core + added plugins')."""
    text = " ".join((note or "").lower().split())
    if not files: return None, "no files"
    if not text: return None, "no note"
    if len(text.split()) > MAX_WORDS: return None, "long note"
    if any(not os.path.isfile(f) for f in files): return None, "a folder"
    plain = text
    for p in NOT_BLOCKERS: plain = re.sub(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", " ", plain)
    if any(_has(plain, b) for b in BLOCKERS): return None, "asks to change or build something, or has more than one step"
    exts = {os.path.splitext(f)[1].lower() for f in files}
    hits = []
    for r in rules():
        if r["playbook"] not in available or not exts <= set(r["ext"]): continue
        if any(_has(text, k) for k in r["any"]) and not any(_has(text, k) for k in r.get("unless", [])): hits.append(r)
    if len({r["playbook"] for r in hits}) != 1: return None, ("no rule fits" if not hits else "more than one kind of check")
    return hits[0], ""
