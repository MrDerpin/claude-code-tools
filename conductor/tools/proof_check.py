#!/usr/bin/env python3
"""proof_check.py <file.md|.txt|.docx|.pdf> [--json]: lists mechanical slips with where they are (doubled words, double spaces, spaced em dashes, space before punctuation, unbalanced brackets, mixed quote styles and % vs "percent", a term capitalized two ways); read-only.

The Proofreader runs this first and spends its own reading on what a script can't judge (grammar, meaning, tone).
Every hit is a candidate, not a verdict: "that that" or "had had" can be correct.
"""
import collections, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _textio import units

DOUBLED = re.compile(r"\b([A-Za-z']+)\s+\1\b", re.I)
DOUBLE_SPACE = re.compile(r"(?<=\S)  +(?=\S)")
SPACED_DASH = re.compile(r"\S[ \u00a0]+\u2014|\u2014[ \u00a0]+\S")
SPACE_PUNCT = re.compile(r"[^\s|*#>-][ \u00a0]+[,.;:!?](?=\s|$)")
OK_DOUBLES = {"that", "had", "is", "do", "very", "bye", "no", "yes", "ha"}


def check(items):
    hits = []
    add = lambda where, kind, text: hits.append({"where": where, "kind": kind, "text": text.strip()[:90]})
    quotes = collections.Counter(); pct = collections.Counter(); titled = set(); prose = []
    in_code = False
    for where, t in items:
        if t.strip().startswith("```"): in_code = not in_code; continue
        if in_code or not t.strip(): continue
        body = t.lstrip()   # indentation isn't a double space
        for m in DOUBLED.finditer(body):
            if m.group(1).lower() not in OK_DOUBLES: add(where, "doubled word", body[max(0, m.start() - 20):m.end() + 20])
        if DOUBLE_SPACE.search(body) and not body.startswith("|"): add(where, "double space", body)
        for m in SPACED_DASH.finditer(body): add(where, "spaced em dash (closed style: a—b)", body[max(0, m.start() - 20):m.end() + 20])
        for m in SPACE_PUNCT.finditer(body):
            if not re.match(r"\S[ \u00a0]+[.]{3}", body[m.start():]): add(where, "space before punctuation", body[max(0, m.start() - 20):m.end() + 10])
        for o, c in ("()", "[]"):
            if body.count(o) != body.count(c): add(where, f"unbalanced {o}{c}", body)
        quotes["straight"] += body.count('"') + len(re.findall(r"\w'\w", body))
        quotes["curly"] += sum(body.count(ch) for ch in "\u201c\u201d\u2019")
        pct["%"] += len(re.findall(r"\d\s?%", body)); pct["percent"] += len(re.findall(r"\d\s+percent\b", body, re.I))
        prose.append(body)
        for m in re.finditer(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+){1,3}\b", body):
            w = m.group(0).split()   # every 2+ word window: "Morgan Stanley Wealth Management" also checks "Wealth Management"
            titled.update(" ".join(w[i:j]) for i in range(len(w)) for j in range(i + 2, len(w) + 1))
    if quotes["straight"] and quotes["curly"]:
        add("whole file", "mixed quote styles", f"{quotes['straight']} straight vs {quotes['curly']} curly")
    if pct["%"] and pct["percent"]:
        add("whole file", "mixed % and 'percent'", f"{pct['%']} use %, {pct['percent']} use 'percent'")
    alltext = "\n".join(prose)
    for t in sorted(titled):
        if re.search(r"(?<![.!?]\s)\b" + re.escape(t.lower()) + r"\b", alltext):
            add("whole file", "term capitalized two ways", f"{t} / {t.lower()}")
    return hits


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1: sys.exit(__doc__.splitlines()[0])
    path = os.path.abspath(os.path.expanduser(args[0]))
    if not os.path.isfile(path): sys.exit(f"No file at {path}")
    hits = check(units(path))
    if "--json" in argv: print(json.dumps(hits, indent=1)); return
    if not hits: print(f"No mechanical slips found in {os.path.basename(path)}."); return
    print(f"{len(hits)} candidate slip{'s' if len(hits) != 1 else ''} in {os.path.basename(path)} (check each; some are fine):")
    for h in hits: print(f"  {h['where']}: {h['kind']}: {h['text']}")


if __name__ == "__main__":
    main(sys.argv[1:])
