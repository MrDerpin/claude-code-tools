#!/usr/bin/env python3
"""AI Check tab runner: reads plain text on stdin, runs each local AI-writing checker on it, prints JSON.

Every checker here runs on this Mac only (no network, no API keys). The app extracts text from
.docx/.pdf itself and pipes plain text in. Output:
  {"words": n, "results": [{"name", "score" (0-100 float or null), "note", "reasons"}], "average", "median",
   "sentence_lengths": {"label", "sentences", "mean", "sd", "outside_by", "outside", "shorter", "longer", "min", "max"}}
"reasons" is what the checker itself reports (issues, flagged passages, signals), passed on for the Synthesis Worker.
A checker that can't score the text (too short, too long, error) gets score null and a note; it is
left out of the average and median. Scores are the checkers' own numbers, never estimated here.
"sentence_lengths" is not a checker and never enters the average: it is a style signal (how much sentence
length varies, in words), shown next to the scores and passed to the Synthesis Worker as one input.
"""
import json
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "lib")
ENV = dict(os.environ, PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + os.environ.get("PATH", ""))


def run(cmd, text):
    p = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True, env=ENV, timeout=120, cwd=HERE)
    if p.returncode != 0:
        raise RuntimeError((p.stderr.decode("utf-8", "replace").strip().splitlines() or ["exit %d" % p.returncode])[-1])
    return json.loads(p.stdout)


def avoid_ai_writing(text):
    # Deterministic pattern + stylometric engine; `score` is its documented 0-100 AI-pattern score.
    d = run(["node", os.path.join(LIB, "avoid-ai-writing", "bin", "avoid-ai-writing.js")], text)
    if d.get("document_classification") == "UNSCORED" or d.get("tooShort") or d.get("unsupportedScript"):
        return None, "not scored: %s" % d.get("label", "unscored"), {}
    keep = ("type", "text", "severity", "suggestion", "message", "category", "pattern")
    issues = [{k: i[k] for k in keep if i.get(k) not in (None, "")} for i in d.get("issues", [])[:40]]
    passages = [text[r["start"]:r["end"]].strip()[:400] for r in d.get("highlight_sentence_for_ai", [])[:8]
                if isinstance(r.get("start"), int) and isinstance(r.get("end"), int)]
    return float(d["score"]), d.get("label", ""), {"issues": issues, "issue_count": len(d.get("issues", [])), "flagged_passages": passages}


def lynote(text):
    # Lynote's lightweight local analyzer (not their production model, which isn't shipped with weights).
    d = run([sys.executable, "-I", os.path.join(LIB, "ai-text-detector", "scripts", "detect.py"), "--json"], text)
    if d.get("verdict") == "insufficient_text":
        return None, "not scored: needs at least 80 words (got %s)" % d.get("word_count", "?"), {}
    sig = sorted(d.get("signals", []), key=lambda x: x.get("value", 0) * x.get("weight", 0), reverse=True)
    details = {"conclusion": d.get("conclusion", ""), "signals": [{"name": x.get("name"), "strength": round(x.get("value", 0), 2),
               "note": x.get("note", "")} for x in sig], "flagged_passages": None,
               "passages_note": "This checker scores the whole document; it doesn't point to specific sentences."}
    return float(d["score"]), "%s, %s confidence" % (d.get("verdict", "").replace("_", " "), d.get("confidence", "")), details


OUTSIDE_BY = 10   # a sentence counts as "outside" when it is this many words or more from the mean
ABBREV = re.compile(r"(?:\b(?:p|pp|e\.g|i\.e|vs|etc|fig|bros|approx|inc|corp|co|ltd|mr|mrs|ms|dr|st|jr|sr|u\.s|est|ch|vol)\.|\b[A-Z]\.)$", re.I)


def sentences(text):
    """Word counts per sentence. Paragraphs split on line breaks; a short line with no end punctuation
    (a heading, label or table cell) is skipped; sentences end at . ! ? (plus closing quotes or brackets) before a space."""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if not re.search(r"[.!?][\"'\u201d\u2019)\]]*$", line) and len(line.split()) < 8:
            continue
        cur = ""
        for piece in re.split(r"(?<=[.!?])([\"'\u201d\u2019)\]]*)\s+", line + " "):
            if piece is None:
                continue
            cur += piece
            if re.search(r"[.!?][\"'\u201d\u2019)\]]*$", cur) and not ABBREV.search(cur.rstrip("\"'\u201d\u2019)]")):
                n = len(re.findall(r"[A-Za-z0-9$%][^\s]*", cur))
                if n:
                    out.append(n)
                cur = ""
            elif cur and not cur.endswith(" "):
                cur += " "
        n = len(re.findall(r"[A-Za-z0-9$%][^\s]*", cur))
        if n:
            out.append(n)
    return out


def sentence_lengths(text):
    lens = sentences(text)
    if len(lens) < 2:
        return None
    m = statistics.mean(lens)
    sd = statistics.stdev(lens)
    return {"label": "Style signal, not a verdict", "sentences": len(lens), "mean": round(m, 1), "sd": round(sd, 1),
            "outside_by": OUTSIDE_BY, "outside": sum(abs(x - m) >= OUTSIDE_BY for x in lens),
            "shorter": sum(m - x >= OUTSIDE_BY for x in lens), "longer": sum(x - m >= OUTSIDE_BY for x in lens),
            "min": min(lens), "max": max(lens)}


CHECKERS = [
    ("AI Writing Detector (avoid-ai-writing)", avoid_ai_writing),
    ("Lynote AI Text Detector (local)", lynote),
]


def main():
    text = sys.stdin.read()
    results = []
    for name, fn in CHECKERS:
        try:
            score, note, details = fn(text)
        except Exception as e:  # a broken checker shouldn't hide the others
            score, note, details = None, "error: %s" % e, {}
        results.append({"name": name, "score": score, "note": note, "reasons": details})
    scores = [r["score"] for r in results if r["score"] is not None]
    out = {
        "words": len(re.findall(r"\S+", text)),
        "results": results,
        "average": statistics.mean(scores) if scores else None,
        "median": statistics.median(scores) if scores else None,
        "sentence_lengths": sentence_lengths(text),
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
