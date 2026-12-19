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
TITLED = re.compile(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)+\b")
LOWER = re.compile(r"\b[a-z]+(?: [a-z]+)+\b")
SENTENCE_START = re.compile(r"(?:\n|[.!?:])[\s\"\u201c'\u2018(\[*_#>+-]*$")
SMILEY = re.compile(r"[:;8]-?[()]")
LIST_MARK = re.compile(r"(?:^|(?<=\s))\(?[A-Za-z0-9]{1,3}\)(?=\s|$)")
# words that start sentences and phrases: "The Federal" vs "the federal" is just a sentence start, not a term
STARTERS = set("The A An This That These Those In On At Of For And But Or If When As To By With From It Its We Our Their "
               "His Her My Your Some All Each Any No Not So After Before During While Since".split())


def _unbalanced(body, o, c):
    """True if the brackets don't pair up, ignoring smileys like :) and list markers like a) or 2) with no opener."""
    body = SMILEY.sub("", body); depth = 0
    marks = {m.end() - 1 for m in LIST_MARK.finditer(body) if not m.group().startswith(o)}
    for i, ch in enumerate(body):
        if ch == o: depth += 1
        elif ch == c:
            if depth: depth -= 1
            elif o != "(" or i not in marks: return True
    return depth > 0


def _windows(words, lo=2, hi=4):
    """Every run of lo..hi consecutive words, as (start index, phrase)."""
    return [(i, " ".join(words[i:j])) for i in range(len(words)) for j in range(i + lo, min(len(words), i + hi) + 1)]


def check(items):
    hits = []
    add = lambda where, kind, text: hits.append({"where": where, "kind": kind, "text": text.strip()[:90]})
    quotes = collections.Counter(); pct = collections.Counter(); titled = set(); lower = set()
    in_code = False
    for where, t in items:
        if t.strip().startswith(("```", "~~~")): in_code = not in_code; continue
        if in_code or not t.strip(): continue
        body = t.lstrip()   # indentation isn't a double space
        for m in DOUBLED.finditer(body):
            if m.group(1).lower() not in OK_DOUBLES: add(where, "doubled word", body[max(0, m.start() - 20):m.end() + 20])
        if DOUBLE_SPACE.search(body) and not body.startswith("|"): add(where, "double space", body)
        for m in SPACED_DASH.finditer(body): add(where, "spaced em dash (a slip only if your style closes them: a—b)", body[max(0, m.start() - 20):m.end() + 20])
        for m in SPACE_PUNCT.finditer(body):
            if not re.match(r"\S[ \u00a0]+[.]{3}", body[m.start():]): add(where, "space before punctuation", body[max(0, m.start() - 20):m.end() + 10])
        for o, c in ("()", "[]"):
            if _unbalanced(body, o, c): add(where, f"unbalanced {o}{c}", body)
        quotes["straight"] += body.count('"') + len(re.findall(r"\w'\w", body))
        quotes["curly"] += sum(body.count(ch) for ch in "\u201c\u201d\u2019")
        pct["%"] += len(re.findall(r"\d\s?%", body)); pct["percent"] += len(re.findall(r"\d\s+percent\b", body, re.I))
        # one pass, no regex per term: capitalized 2-4 word phrases ("Morgan Stanley Wealth Management" also gives
        # "Wealth Management") and every lowercase 2-4 word phrase, compared once at the end
        for m in TITLED.finditer(body):
            before = body[max(0, m.start() - 12):m.start()] if m.start() > 12 else "\n" + body[:m.start()]
            first = 1 if SENTENCE_START.search(before) else 0   # a sentence's first word is capitalized anyway
            titled.update(ph for i, ph in _windows(m.group(0).split()) if i >= first and ph.split()[0] not in STARTERS)
        for m in LOWER.finditer(body): lower.update(ph for _, ph in _windows(m.group(0).split()))
    if quotes["straight"] and quotes["curly"]:
        add("whole file", "mixed quote styles", f"{quotes['straight']} straight vs {quotes['curly']} curly")
    if pct["%"] and pct["percent"]:
        add("whole file", "mixed % and 'percent'", f"{pct['%']} use %, {pct['percent']} use 'percent'")
    for t in sorted(titled):
        if t.lower() in lower: add("whole file", "term capitalized two ways", f"{t} / {t.lower()}")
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
